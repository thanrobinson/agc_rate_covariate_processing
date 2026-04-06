#!/usr/bin/env python3

import csv
import os
import sys
import subprocess
from collections import defaultdict
from osgeo import gdal

CSV_FILE = "soilgrids_download_links.csv"  # change if needed
DOWNLOADS_DIR = "downloads"
OUTPUT_DIR = os.path.join(DOWNLOADS_DIR, "trapezoidal_avg")

# Trapezoidal integration:
# (5*(A+B) + 10*(B+C) + 15*(C+D) + 30*(D+E)) / (2*60)
GDAL_CALC_FORMULA = "(5.0*(A+B)+10.0*(B+C)+15.0*(C+D)+30.0*(D+E))/(2.0*60.0)"


def read_csv_and_group(csv_file):
    """
    Read CSV and return only multi-depth variables, grouped by variable.
    Assumes filenames in CSV are the actual local filenames.
    """
    variables = defaultdict(list)

    with open(csv_file, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row["Depth_Level"] == "Single":
                continue

            variables[row["Variable"]].append(
                {
                    "depth_level": row["Depth_Level"],
                    "filename": row["Filename"],
                }
            )

    # sort sl1, sl2, sl3, sl4, sl5
    for var in variables:
        variables[var].sort(key=lambda x: int(x["depth_level"].replace("sl", "")))

    return dict(variables)


def get_nodata_value(filepath):
    ds = gdal.Open(filepath)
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


def run_gdal_calc(depth_files, output_file, nodata):
    cmd = [
        "gdal_calc.py",
        "-A",
        depth_files[0],
        "-B",
        depth_files[1],
        "-C",
        depth_files[2],
        "-D",
        depth_files[3],
        "-E",
        depth_files[4],
        "--overwrite",
        "--type=Float32",
        "--outfile",
        output_file,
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


def process_variable(variable_name, file_list):
    print(f"\nProcessing {variable_name}")

    if len(file_list) != 5:
        print(
            f"  Skipping {variable_name}: expected 5 depth rasters, got {len(file_list)}"
        )
        return False

    depth_files = [
        os.path.join(DOWNLOADS_DIR, variable_name, item["filename"])
        for item in file_list
    ]

    missing = [f for f in depth_files if not os.path.exists(f)]
    if missing:
        print("  Missing files:")
        for f in missing:
            print(f"    {f}")
        return False

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    output_file = os.path.join(OUTPUT_DIR, f"{variable_name}_trapezoidal_avg.tif")

    if os.path.exists(output_file):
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
            ["gdal_calc.py", "--help"], check=True, capture_output=True, text=True
        )
    except Exception:
        print("ERROR: gdal_calc.py not found on PATH")
        sys.exit(1)


def main():
    print("Local SoilGrids trapezoidal averaging")

    check_gdal_calc()

    if not os.path.exists(CSV_FILE):
        print(f"ERROR: CSV file not found: {CSV_FILE}")
        sys.exit(1)

    variables = read_csv_and_group(CSV_FILE)
    print(f"Found {len(variables)} multi-depth variables")

    success = 0
    failed = 0

    for variable_name in sorted(variables):
        ok = process_variable(variable_name, variables[variable_name])
        if ok:
            success += 1
        else:
            failed += 1

    print("\nSummary")
    print(f"  Successful: {success}")
    print(f"  Failed:     {failed}")
    print(f"  Output dir: {OUTPUT_DIR}")

    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
