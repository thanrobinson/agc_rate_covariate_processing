#!/usr/bin/env python3

import csv
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

CSV_FILE = REPO_ROOT / "config" / "soilgrids_download_links.csv"
ARIA2_INPUT = REPO_ROOT / "config" / "soilgrids_downloads.txt"
DOWNLOAD_ROOT = REPO_ROOT / "data" / "raw" / "soilgrids"


def main() -> None:
    if not CSV_FILE.exists():
        raise FileNotFoundError(f"CSV file not found: {CSV_FILE}")

    ARIA2_INPUT.parent.mkdir(parents=True, exist_ok=True)

    with (
        CSV_FILE.open(newline="", encoding="utf-8") as f_in,
        ARIA2_INPUT.open("w", encoding="utf-8") as f_out,
    ):

        reader = csv.DictReader(f_in)

        for row in reader:
            url = row["Download_URL"]
            filename = row["Filename"]
            variable = row["Variable"]

            target_dir = DOWNLOAD_ROOT / variable

            f_out.write(f"{url}\n")
            f_out.write(f"  dir={target_dir.as_posix()}\n")
            f_out.write(f"  out={filename}\n")

    print(f"✓ aria2 input file written: {ARIA2_INPUT}")


if __name__ == "__main__":
    main()
