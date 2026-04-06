#!/usr/bin/env python3

from pathlib import Path
import argparse
import sys

import xarray as xr
import rioxarray  # noqa: F401


REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = REPO_ROOT / "data" / "raw"
INTERMEDIATE_DIR = REPO_ROOT / "data" / "intermediate"


def normalize_longitude(da: xr.DataArray) -> xr.DataArray:
    """
    Convert 0..360 longitude coordinates to -180..180 and sort.
    """
    if "lon" in da.coords:
        lon = da["lon"]
        if float(lon.max()) > 180:
            da = da.assign_coords(lon=((lon + 180) % 360) - 180).sortby("lon")
    return da


def rename_spatial_dims(da: xr.DataArray) -> xr.DataArray:
    dim_map = {}
    for d in da.dims:
        dl = d.lower()
        if dl in ("longitude", "lon", "x"):
            dim_map[d] = "x"
        elif dl in ("latitude", "lat", "y"):
            dim_map[d] = "y"

    if dim_map:
        da = da.rename(dim_map)
    return da


def infer_crs(da: xr.DataArray, default_crs: str = "EPSG:4326") -> xr.DataArray:
    if da.rio.crs is None:
        da = da.rio.write_crs(default_crs, inplace=False)
    return da


def open_and_extract_variable(nc_path: Path, variable_name: str) -> xr.DataArray:
    ds = xr.open_dataset(nc_path)

    if variable_name not in ds.data_vars:
        available = list(ds.data_vars)
        ds.close()
        raise KeyError(
            f"Variable '{variable_name}' not found in {nc_path.name}. "
            f"Available variables: {available}"
        )

    da = ds[variable_name].load()
    ds.close()
    return da


def build_time_stack(input_dir: Path, variable_name: str) -> xr.DataArray:
    nc_files = sorted(input_dir.glob("*.nc"))
    if not nc_files:
        raise FileNotFoundError(f"No .nc files found in: {input_dir}")

    arrays = []

    for nc_file in nc_files:
        print(f"Reading: {nc_file.name}")
        da = open_and_extract_variable(nc_file, variable_name)
        da = normalize_longitude(da)
        da = rename_spatial_dims(da)

        if "time" in da.dims:
            arrays.append(da)
        else:
            da = da.expand_dims(time=[len(arrays)])
            arrays.append(da)

    return xr.concat(arrays, dim="time")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("subdirectory")
    parser.add_argument("variable")
    parser.add_argument("--default-crs", default="EPSG:4326")
    args = parser.parse_args()

    input_dir = RAW_DATA_DIR / args.subdirectory
    output_dir = INTERMEDIATE_DIR / args.subdirectory / args.variable
    output_dir.mkdir(parents=True, exist_ok=True)

    output_tif = output_dir / f"{args.subdirectory}_{args.variable}_time_mean.tif"

    da = build_time_stack(input_dir, args.variable)
    da = da.squeeze(drop=True)

    if "time" in da.dims:
        da = da.mean(dim="time", skipna=True)

    if "x" not in da.dims or "y" not in da.dims:
        raise ValueError(f"Could not identify spatial dims. Dims: {da.dims}")

    da = da.rio.set_spatial_dims(x_dim="x", y_dim="y", inplace=False)
    da = infer_crs(da, default_crs=args.default_crs)

    da.rio.to_raster(output_tif, compress="LZW")
    print(f"✓ Wrote: {output_tif}")


if __name__ == "__main__":
    main()
