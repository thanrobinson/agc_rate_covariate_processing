#!/usr/bin/env python3

from pathlib import Path
import argparse
import sys

import rasterio


def find_repo_root(start: Path) -> Path:
    for path in [start, *start.parents]:
        if (path / "pyproject.toml").exists():
            return path
    raise FileNotFoundError("Could not find repo root containing pyproject.toml")


REPO_ROOT = find_repo_root(Path(__file__).resolve())
STANDARDIZED_ROOT = REPO_ROOT / "data" / "intermediate" / "standardized"
FINAL_ROOT = REPO_ROOT / "data" / "outputs" / "multiband"


def is_tif(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in {".tif", ".tiff"}


def discover_rasters(input_dir: Path):
    """
    Returns a list of (band_name, raster_path).

    Supports:
    1. input_dir/*.tif
       -> band name from file stem
    2. input_dir/<subfolder>/*.tif
       -> band name from subfolder name
    """
    rasters = []

    direct_tifs = sorted([p for p in input_dir.iterdir() if is_tif(p)])
    if direct_tifs:
        for tif in direct_tifs:
            rasters.append((tif.stem, tif))

    subdirs = sorted([p for p in input_dir.iterdir() if p.is_dir()])
    for subdir in subdirs:
        subdir_tifs = sorted([p for p in subdir.iterdir() if is_tif(p)])
        if len(subdir_tifs) == 0:
            continue
        if len(subdir_tifs) > 1:
            raise ValueError(
                f"Subfolder {subdir} contains multiple TIFFs. "
                "Expected one TIFF per variable subfolder."
            )
        rasters.append((subdir.name, subdir_tifs[0]))

    if not rasters:
        raise FileNotFoundError(f"No GeoTIFFs found in {input_dir}")

    return rasters


def validate_rasters(rasters):
    """
    Ensure all rasters share the same grid characteristics.
    """
    reference = None

    for band_name, path in rasters:
        with rasterio.open(path) as src:
            info = {
                "crs": src.crs,
                "transform": src.transform,
                "width": src.width,
                "height": src.height,
                "count": src.count,
                "dtype": src.dtypes[0],
                "nodata": src.nodata,
            }

            if src.count != 1:
                raise ValueError(
                    f"{path} has {src.count} bands. Expected single-band rasters."
                )

            if reference is None:
                reference = info
            else:
                for key in ("crs", "transform", "width", "height"):
                    if info[key] != reference[key]:
                        raise ValueError(
                            f"{path} does not match reference raster for '{key}'.\n"
                            f"Reference: {reference[key]}\n"
                            f"Current:   {info[key]}"
                        )

    return reference


def build_multiband(input_dir: Path, output_file: Path, overwrite: bool = False):
    rasters = discover_rasters(input_dir)
    print(f"Found {len(rasters)} rasters")
    for band_name, path in rasters:
        print(f"  {band_name}: {path}")

    ref = validate_rasters(rasters)

    if output_file.exists() and not overwrite:
        print(f"Output exists, skipping: {output_file}")
        return

    output_file.parent.mkdir(parents=True, exist_ok=True)

    profile = {
        "driver": "GTiff",
        "height": ref["height"],
        "width": ref["width"],
        "count": len(rasters),
        "dtype": ref["dtype"],
        "crs": ref["crs"],
        "transform": ref["transform"],
        "compress": "lzw",
        "BIGTIFF": "YES",
    }

    if ref["nodata"] is not None:
        profile["nodata"] = ref["nodata"]

    tmp_output = output_file.with_suffix(output_file.suffix + ".tmp")

    try:
        with rasterio.open(tmp_output, "w", **profile) as dst:
            for idx, (band_name, path) in enumerate(rasters, start=1):
                with rasterio.open(path) as src:
                    data = src.read(1)
                    dst.write(data, idx)
                    dst.set_band_description(idx, band_name)

        tmp_output.replace(output_file)
        print(f"✓ Wrote: {output_file}")

    except Exception:
        if tmp_output.exists():
            tmp_output.unlink()
        raise


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Stack standardized single-band GeoTIFFs into one multiband GeoTIFF."
        )
    )
    parser.add_argument(
        "input_subdirectory",
        help=(
            "Subdirectory under data/intermediate/standardized, e.g. soilgrids or NDEP"
        ),
    )
    parser.add_argument(
        "--output-name",
        default=None,
        help="Optional output filename. Default: <input_subdirectory>_multiband.tif",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing output",
    )

    args = parser.parse_args()

    input_dir = STANDARDIZED_ROOT / args.input_subdirectory
    if not input_dir.exists():
        print(f"ERROR: Input directory not found: {input_dir}")
        sys.exit(1)

    output_name = (
        args.output_name or f"{Path(args.input_subdirectory).name}_multiband.tif"
    )
    output_file = FINAL_ROOT / output_name

    print(f"Input dir:  {input_dir}")
    print(f"Output:     {output_file}")

    build_multiband(input_dir, output_file, overwrite=args.overwrite)


if __name__ == "__main__":
    main()
