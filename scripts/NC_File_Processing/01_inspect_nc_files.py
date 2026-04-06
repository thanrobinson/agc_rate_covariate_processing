#!/usr/bin/env python3

from pathlib import Path
import sys
import xarray as xr

# Assumes this script lives in: scripts/NC/
REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = REPO_ROOT / "data" / "raw"


def inspect_first_nc(subdir_name: str) -> None:
    target_dir = RAW_DATA_DIR / subdir_name

    if not target_dir.exists():
        raise FileNotFoundError(f"Directory not found: {target_dir}")

    nc_files = sorted(target_dir.glob("*.nc"))
    if not nc_files:
        raise FileNotFoundError(f"No .nc files found in: {target_dir}")

    nc_path = nc_files[0]

    print(f"\nInspecting first NetCDF file in: {target_dir}")
    print(f"File: {nc_path.name}")

    ds = xr.open_dataset(nc_path)

    print("\nDimensions:")
    for name, size in ds.dims.items():
        print(f"  {name}: {size}")

    print("\nCoordinates:")
    if ds.coords:
        for name, var in ds.coords.items():
            print(f"  {name}: dims={var.dims}, shape={var.shape}, dtype={var.dtype}")
    else:
        print("  None")

    print("\nData variables:")
    if ds.data_vars:
        for name, var in ds.data_vars.items():
            print(f"  {name}: dims={var.dims}, shape={var.shape}, dtype={var.dtype}")
    else:
        print("  None")

    print("\nGlobal attributes:")
    if ds.attrs:
        for key, value in ds.attrs.items():
            print(f"  {key}: {value}")
    else:
        print("  None")

    ds.close()


def main() -> None:
    if len(sys.argv) != 2:
        print("Usage:")
        print("  uv run python scripts/NC/01_inspect_nc_files.py <subdirectory>")
        print("\nExample:")
        print("  uv run python scripts/NC/01_inspect_nc_files.py terra_climate")
        sys.exit(1)

    subdir_name = sys.argv[1]
    inspect_first_nc(subdir_name)


if __name__ == "__main__":
    main()
