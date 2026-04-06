#!/usr/bin/env python3
"""
Generate a CSV of SoilGrids download links.

Outputs a manifest with:
- Variable
- Depth_Level
- Filename
- Download_URL

This manifest is intended to match the local processing workflow, where
multi-depth variables use sl1-sl5 in both the filename and depth label.
"""

from pathlib import Path
import csv
from typing import List, Dict

BASE_URL = "https://files.isric.org/soilgrids/former/2017-03-10/data"
OUTPUT_CSV = Path("config/soilgrids_download_links.csv")

SINGLE_DEPTH_VARS = ["BDTICM", "BDRLOG"]
MULTI_DEPTH_VARS = [
    "BLDFIE",
    "CECSOL",
    "CLYPPT",
    "CRFVOL",
    "OCDENS",
    "OCSTHA",
    "ORCDRC",
    "PHIHOX",
    "PHIKCL",
    "SLTPPT",
    "SNDPPT",
    "WWP",
]
MAX_DEPTH_LEVELS = 5

FIELDNAMES = ["Variable", "Depth_Level", "Filename", "Download_URL"]


def generate_single_depth_links(variables: List[str]) -> List[Dict[str, str]]:
    links = []
    for var in sorted(variables):
        filename = f"{var}_M_250m_ll.tif"
        links.append(
            {
                "Variable": var,
                "Depth_Level": "Single",
                "Filename": filename,
                "Download_URL": f"{BASE_URL}/{filename}",
            }
        )
    return links


def generate_multi_depth_links(
    variables: List[str], max_depths: int
) -> List[Dict[str, str]]:
    links = []
    for var in sorted(variables):
        for depth in range(1, max_depths + 1):
            depth_label = f"sl{depth}"
            filename = f"{var}_M_{depth_label}_250m_ll.tif"
            links.append(
                {
                    "Variable": var,
                    "Depth_Level": depth_label,
                    "Filename": filename,
                    "Download_URL": f"{BASE_URL}/{filename}",
                }
            )
    return links


def write_links_to_csv(links: List[Dict[str, str]], output_file: Path) -> None:
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with output_file.open("w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(links)

    print(f"✓ CSV file created: {output_file}")
    print(f"  Total links: {len(links)}")


def main() -> None:
    print("=" * 70)
    print("ISRIC SoilGrids Download Links Generator")
    print("=" * 70)

    single_depth_links = generate_single_depth_links(SINGLE_DEPTH_VARS)
    multi_depth_links = generate_multi_depth_links(MULTI_DEPTH_VARS, MAX_DEPTH_LEVELS)
    all_links = single_depth_links + multi_depth_links

    write_links_to_csv(all_links, OUTPUT_CSV)

    print("\nDone.")


if __name__ == "__main__":
    main()
