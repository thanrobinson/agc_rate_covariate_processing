#!/usr/bin/env python3
"""
Script to generate a CSV file with download links for SoilGrids GeoTIFF data from ISRIC
Creates a CSV with variable names, depth levels, filenames, and clickable URLs
"""

import csv
from typing import List, Dict

# Configuration
BASE_URL = "https://files.isric.org/soilgrids/former/2017-03-10/data"
OUTPUT_CSV = "soilgrids_download_links.csv"

# Variable definitions
SINGLE_DEPTH_VARS = ["BDTICM", "BDRLOG"]
MULTI_DEPTH_VARS = ["BLDFIE", "CECSOL", "CLYPPT", "CRFVOL", "OCDENS", 
                    "OCSTHA", "ORCDRC", "PHIHOX", "PHIKCL", "SLTPPT", 
                    "SNDPPT", "WWP"]
MAX_DEPTH_LEVELS = 5


def generate_single_depth_links(variables: List[str]) -> List[Dict[str, str]]:
    """
    Generate download links for single-depth variables.
    
    Args:
        variables: List of variable names
        
    Returns:
        List of dictionaries containing variable info and URLs
    """
    links = []
    for var in variables:
        filename = f"{var}_M_250m_ll.tif"
        url = f"{BASE_URL}/{filename}"
        links.append({
            'Variable': var,
            'Depth_Level': 'Single',
            'Filename': filename,
            'Download_URL': url
        })
    return links


def generate_multi_depth_links(variables: List[str], max_depths: int) -> List[Dict[str, str]]:
    """
    Generate download links for multi-depth variables.
    
    Args:
        variables: List of variable names
        max_depths: Maximum number of depth levels
        
    Returns:
        List of dictionaries containing variable info and URLs
    """
    links = []
    for var in variables:
        for depth in range(1, max_depths + 1):
            if var!= 'OCSTHA':
                filename = f"{var}_M_sl{depth}_250m_ll.tif"
                url = f"{BASE_URL}/{filename}"
                links.append({
                    'Variable': var,
                    'Depth_Level': f'sl{depth}',
                    'Filename': filename,
                    'Download_URL': url
                })
            else:
                filename = f"{var}_M_sd{depth}_250m_ll.tif"
                url = f"{BASE_URL}/{filename}"
                links.append({
                    'Variable': var,
                    'Depth_Level': f'sd{depth}',
                    'Filename': filename,
                    'Download_URL': url
                })                
    return links


def write_links_to_csv(links: List[Dict[str, str]], output_file: str) -> None:
    """
    Write download links to a CSV file.
    
    Args:
        links: List of dictionaries with link information
        output_file: Path to output CSV file
    """
    fieldnames = ['Variable', 'Depth_Level', 'Filename', 'Download_URL']
    
    with open(output_file, 'w', newline='', encoding='utf-8') as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(links)
    
    print(f"✓ CSV file created: {output_file}")
    print(f"  Total links: {len(links)}")


def main():
    """Main execution function."""
    print("="*70)
    print("ISRIC SoilGrids Download Links Generator")
    print("="*70)
    
    # Generate links for single-depth variables
    print("\nGenerating links for single-depth variables...")
    single_depth_links = generate_single_depth_links(SINGLE_DEPTH_VARS)
    print(f"  Single-depth links: {len(single_depth_links)}")
    
    # Generate links for multi-depth variables
    print("\nGenerating links for multi-depth variables...")
    multi_depth_links = generate_multi_depth_links(MULTI_DEPTH_VARS, MAX_DEPTH_LEVELS)
    print(f"  Multi-depth links: {len(multi_depth_links)}")
    
    # Combine all links
    all_links = single_depth_links + multi_depth_links
    
    # Write to CSV
    print("\nWriting to CSV file...")
    write_links_to_csv(all_links, OUTPUT_CSV)
    
    print("\n" + "="*70)
    print("Done! You can now open the CSV file and click on the links.")
    print("="*70)


if __name__ == "__main__":
    main()