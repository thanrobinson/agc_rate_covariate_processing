#!/usr/bin/env python3

import csv
import sys
import shutil
import subprocess
from pathlib import Path
from collections import defaultdict
from osgeo import gdal

# ---------------------------------------------------------------------
# Paths relative to repo root
# Assumes script lives in: scripts/SOIL_GRIDS/
# ---------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parents[2]

CSV_FILE = REPO_ROOT / "config" / "soilgrids_download_links.csv"
INPUT_ROOT = REPO_ROOT / "data" / "raw" / "SoilGrids"
OUTPUT_ROOT = REPO_ROOT / "data" / "intermediate" / "SoilGrids"

# Trapezoidal integration:
# (5*(A+B) + 10*(B+C) + 15*(C+D) + 30*(D+E)) / (2*60)
GDAL_CALC_FORMULA = "(5.0*(A+B)+10.0*(B+C)+15.0*(C+D)+30.0*(D+E))/(2.0*60.0)"


def read_csv_and_group(csv_file: Path):
    """
    Read CSV and return:
      - single_depth_vars: list of dicts for single-depth rasters
      - multi_depth_vars: dict grouped by variable for sl1-sl5 rasters

    Assumes filenames in CSV match the actual downloaded filenames.
    """
    single_depth_vars = []
    multi_depth_vars = defaultdict(list)

    with csv_file.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            item = {
                "variable": row["Variable"],
                "depth_level": row["Depth_Level"],
                "filename": row["Filename"],
            }

            if row["Depth_Level"] == "Single":
                single_depth_vars.append(item)
            else:
                multi_depth_vars[row["Variable"]].append(item)

    for var in multi_depth_vars:
        multi_depth_vars[var].sort(
            key=lambda x: int(x["depth_level"].replace("sl", ""))
        )

    return single_depth_vars, dict(multi_depth_vars)


def get_nodata_value(filepath: Path):
    ds = gdal.Open(str(filepath))
    if ds is None:
        print(f"  Warning: could not open {filepath}; using -9999")
        return -9999

    band = ds.GetRasterBand(1)
    nodata = band.GetNoDataValue()
    ds = None

    if nodata is None:
        print(f"  Warning: no NoData found in {filepath}; using -9999")
        return -9999

    return nodata


def run_gdal_calc(depth_files, output_file: Path, nodata):
    cmd = [
        "gdal_calc.py",
        "-A",
        str(depth_files[0]),
        "-B",
        str(depth_files[1]),
        "-C",
        str(depth_files[2]),
        "-D",
        str(depth_files[3]),
        "-E",
        str(depth_files[4]),
        "--overwrite",
        "--type=Float32",
        "--outfile",
        str(output_file),
        "--co",
        "COMPRESS=LZW",
        "--co",
        "BIGTIFF=YES",
        "--NoDataValue",
        str(nodata),
        "--calc",
        GDAL_CALC_FORMULA,
    ]

    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        if result.stdout.strip():
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print("  gdal_calc.py failed")
        if e.stdout:
            print("  stdout:")
            print(e.stdout)
        if e.stderr:
            print("  stderr:")
            print(e.stderr)
        return False


def copy_single_depth_variable(item):
    variable_name = item["variable"]
    filename = item["filename"]

    input_file = INPUT_ROOT / variable_name / filename
    output_dir = OUTPUT_ROOT / variable_name
    output_file = output_dir / filename

    print(f"\nCopying single-depth variable: {variable_name}")

    if not input_file.exists():
        print(f"  Missing file: {input_file}")
        return False

    output_dir.mkdir(parents=True, exist_ok=True)

    if output_file.exists():
        print(f"  Output already exists, skipping: {output_file}")
        return True

    shutil.copy2(input_file, output_file)
    print(f"  Copied: {output_file}")
    return True


def process_multi_depth_variable(variable_name, file_list):
    print(f"\nProcessing multi-depth variable: {variable_name}")

    if len(file_list) != 5:
        print(
            f"  Skipping {variable_name}: expected 5 depth rasters, got {len(file_list)}"
        )
        return False

    depth_files = [INPUT_ROOT / variable_name / item["filename"] for item in file_list]

    missing = [f for f in depth_files if not f.exists()]
    if missing:
        print("  Missing files:")
        for f in missing:
            print(f"    {f}")
        return False

    output_dir = OUTPUT_ROOT / variable_name
    output_dir.mkdir(parents=True, exist_ok=True)

    output_file = output_dir / f"{variable_name}_trapezoidal_avg.tif"

    if output_file.exists():
        print(f"  Output already exists, skipping: {output_file}")
        return True

    nodata = get_nodata_value(depth_files[0])
    print(f"  NoData: {nodata}")

    ok = run_gdal_calc(depth_files, output_file, nodata)
    if ok:
        print(f"  Wrote: {output_file}")
    return ok


def check_gdal_calc():
    try:
        subprocess.run(
            ["gdal_calc.py", "--help"],
            check=True,
            capture_output=True,
            text=True,
        )
    except Exception:
        print("ERROR: gdal_calc.py not found on PATH")
        sys.exit(1)


def main():
    print("Local SoilGrids processing")
    print(f"Repo root:   {REPO_ROOT}")
    print(f"Input root:  {INPUT_ROOT}")
    print(f"Output root: {OUTPUT_ROOT}")

    check_gdal_calc()

    if not CSV_FILE.exists():
        print(f"ERROR: CSV file not found: {CSV_FILE}")
        sys.exit(1)

    single_depth_vars, multi_depth_vars = read_csv_and_group(CSV_FILE)

    print(f"Found {len(single_depth_vars)} single-depth variables")
    print(f"Found {len(multi_depth_vars)} multi-depth variables")

    success = 0
    failed = 0

    # First copy single-depth variables into intermediate
    for item in sorted(single_depth_vars, key=lambda x: x["variable"]):
        ok = copy_single_depth_variable(item)
        if ok:
            success += 1
        else:
            failed += 1

    # Then compute trapezoidal averages for multi-depth variables
    for variable_name in sorted(multi_depth_vars):
        ok = process_multi_depth_variable(
            variable_name, multi_depth_vars[variable_name]
        )
        if ok:
            success += 1
        else:
            failed += 1

    print("\nSummary")
    print(f"  Successful: {success}")
    print(f"  Failed:     {failed}")
    print(f"  Output dir: {OUTPUT_ROOT}")

    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
