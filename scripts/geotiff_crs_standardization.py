#!/usr/bin/env python3

from pathlib import Path
import argparse
import sys

import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject


REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_DATA_DIR = REPO_ROOT / "data" / "raw"
INTERMEDIATE_DIR = REPO_ROOT / "data" / "intermediate"
REFERENCE_DIR = REPO_ROOT / "data" / "reference"

DEFAULT_TEMPLATE = REFERENCE_DIR / "covariate_default_grid.tif"


def get_resampling_method(name: str) -> Resampling:
    mapping = {
        "nearest": Resampling.nearest,
        "bilinear": Resampling.bilinear,
        "cubic": Resampling.cubic,
        "average": Resampling.average,
    }
    if name not in mapping:
        raise ValueError(f"Unsupported resampling method: {name}")
    return mapping[name]


def is_tif(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in {".tif", ".tiff"}


def find_input_rasters(input_dir: Path):
    """
    Return a list of (input_file, relative_output_subpath).

    Handles either:
    1. input_dir/*.tif
    2. input_dir/<subfolder>/*.tif
    """
    direct_tifs = sorted([p for p in input_dir.iterdir() if is_tif(p)])
    subdirs = sorted([p for p in input_dir.iterdir() if p.is_dir()])

    results = []

    if direct_tifs:
        for tif in direct_tifs:
            results.append((tif, Path(tif.name)))

    for subdir in subdirs:
        subdir_tifs = sorted([p for p in subdir.iterdir() if is_tif(p)])
        for tif in subdir_tifs:
            results.append((tif, Path(subdir.name) / tif.name))

    return results


def standardize_one_raster(
    input_file: Path,
    output_file: Path,
    template_file: Path,
    resampling: Resampling,
    overwrite: bool = False,
) -> None:
    if output_file.exists() and not overwrite:
        print(f"  Skipping existing: {output_file}")
        return

    output_file.parent.mkdir(parents=True, exist_ok=True)

    with rasterio.open(template_file) as tmpl:
        dst_crs = tmpl.crs
        dst_transform = tmpl.transform
        dst_width = tmpl.width
        dst_height = tmpl.height

        with rasterio.open(input_file) as src:
            src_nodata = src.nodata

            profile = {
                "driver": "GTiff",
                "height": dst_height,
                "width": dst_width,
                "count": src.count,
                "dtype": src.dtypes[0],
                "crs": dst_crs,
                "transform": dst_transform,
                "compress": "lzw",
            }

            if src_nodata is not None:
                profile["nodata"] = src.nodata

            print(f"  Writing: {output_file}")

            with rasterio.open(output_file, "w", **profile) as dst:
                for band_idx in range(1, src.count + 1):
                    reproject(
                        source=rasterio.band(src, band_idx),
                        destination=rasterio.band(dst, band_idx),
                        src_transform=src.transform,
                        src_crs=src.crs,
                        src_nodata=src.nodata,
                        dst_transform=dst_transform,
                        dst_crs=dst_crs,
                        dst_nodata=src.nodata,
                        resampling=resampling,
                    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Standardize GeoTIFFs to the grid of a template raster in data/reference."
        )
    )
    parser.add_argument(
        "input_subdirectory",
        help=(
            "Subdirectory under data/intermediate or data/raw containing GeoTIFFs "
            "or subfolders of GeoTIFFs"
        ),
    )
    parser.add_argument(
        "--template",
        default=str(DEFAULT_TEMPLATE),
        help="Path to template raster (default: data/reference/bioclim_template.tif)",
    )
    parser.add_argument(
        "--input-root",
        choices=["intermediate", "raw"],
        default="intermediate",
        help="Whether the input_subdirectory lives under data/intermediate or data/raw",
    )
    parser.add_argument(
        "--output-subdir",
        default="standardized",
        help=(
            "Top-level folder under data/intermediate to write outputs into "
            "(default: standardized)"
        ),
    )
    parser.add_argument(
        "--resampling",
        choices=["nearest", "bilinear", "cubic", "average"],
        default="bilinear",
        help="Resampling method (default: bilinear)",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing outputs",
    )

    args = parser.parse_args()

    template_file = Path(args.template)
    if not template_file.is_absolute():
        template_file = REPO_ROOT / template_file

    if not template_file.exists():
        print(f"ERROR: Template raster not found: {template_file}")
        sys.exit(1)

    input_base = INTERMEDIATE_DIR if args.input_root == "intermediate" else RAW_DATA_DIR
    input_dir = input_base / args.input_subdirectory

    if not input_dir.exists():
        print(f"ERROR: Input directory not found: {input_dir}")
        sys.exit(1)

    output_base = INTERMEDIATE_DIR / args.output_subdir / args.input_subdirectory

    rasters = find_input_rasters(input_dir)
    if not rasters:
        print(f"ERROR: No GeoTIFFs found in: {input_dir}")
        sys.exit(1)

    print(f"Template:    {template_file}")
    print(f"Input dir:   {input_dir}")
    print(f"Output base: {output_base}")
    print(f"Found {len(rasters)} rasters")
    print(f"Resampling:  {args.resampling}")

    resampling = get_resampling_method(args.resampling)

    for input_file, rel_path in rasters:
        print(f"\nProcessing: {input_file}")
        output_file = output_base / rel_path
        standardize_one_raster(
            input_file=input_file,
            output_file=output_file,
            template_file=template_file,
            resampling=resampling,
            overwrite=args.overwrite,
        )

    print("\nDone.")


if __name__ == "__main__":
    main()
