#!/usr/bin/env python3
"""
Script to download SoilGrids GeoTIFF files from ISRIC to Google Cloud Storage (PARALLEL VERSION)
Uses concurrent downloads to speed up the process significantly
"""

import csv
import requests
from google.cloud import storage
from typing import List, Dict
import sys
import tempfile
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock

try:
    from osgeo import gdal
    GDAL_AVAILABLE = True
except ImportError:
    GDAL_AVAILABLE = False
    print("Warning: GDAL not available for file verification")

# Configuration - UPDATE THESE VALUES
BUCKET_NAME = "wri_carbonai"  # Replace with your GCS bucket name
GCS_FOLDER = "soilgrids/"  # Folder path within bucket (use "" for root)
CSV_FILE = "soilgrids_download_links.csv"
CHUNK_SIZE = 32 * 1024 * 1024  # 8MB chunks for streaming
MAX_WORKERS = 4  # Number of parallel downloads (adjust based on your bandwidth)

# Optional: Set this if not using default credentials
# CREDENTIALS_PATH = "/path/to/service-account-key.json"

# Thread-safe counters
stats_lock = Lock()
stats = {'successful': 0, 'failed': 0, 'skipped': 0}


def init_gcs_client(credentials_path=None):
    """
    Initialize Google Cloud Storage client.
    
    Args:
        credentials_path: Optional path to service account JSON key
        
    Returns:
        storage.Client object
    """
    if credentials_path:
        return storage.Client.from_service_account_json(credentials_path)
    else:
        # Uses default credentials (gcloud auth application-default login)
        return storage.Client()


def read_csv_links(csv_file: str) -> List[Dict[str, str]]:
    """
    Read download links from CSV file.
    
    Args:
        csv_file: Path to CSV file
        
    Returns:
        List of dictionaries with file information
    """
    links = []
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            links.append(row)
    return links


def verify_geotiff(filepath: str) -> bool:
    """
    Verify that a file is a valid GeoTIFF.
    
    Args:
        filepath: Path to file to verify
        
    Returns:
        True if valid GeoTIFF, False otherwise
    """
    if not GDAL_AVAILABLE:
        print(f"    Warning: Cannot verify file (GDAL not available)")
        return True  # Assume valid if we can't verify
    
    try:
        ds = gdal.Open(filepath)
        if ds is None:
            print(f"    ✗ Verification failed: GDAL could not open file")
            return False
        
        # Check if it has at least one band
        if ds.RasterCount < 1:
            print(f"    ✗ Verification failed: No raster bands found")
            ds = None
            return False
        
        # Check if it has geotransform
        geotransform = ds.GetGeoTransform()
        if geotransform is None:
            print(f"    ✗ Verification failed: No geotransform found")
            ds = None
            return False
        
        ds = None  # Close dataset
        return True
        
    except Exception as e:
        print(f"    ✗ Verification error: {e}")
        return False


def download_to_gcs(item: Dict, bucket_name: str, gcs_folder: str, 
                    file_num: int, total_files: int, timeout: int = 18000) -> Dict:
    """
    Download a file from URL and upload to GCS using a temporary file.
    Thread-safe version for parallel execution with retry logic and verification.
    
    Args:
        item: Dictionary with file information from CSV
        bucket_name: GCS bucket name
        gcs_folder: Folder path in GCS
        file_num: Current file number
        total_files: Total number of files
        timeout: Request timeout in seconds
        
    Returns:
        Dictionary with result information
    """
    variable = item['Variable']
    depth = item['Depth_Level']
    filename = item['Filename']
    url = item['Download_URL']
    destination_blob_name = f"{gcs_folder}{filename}"
    
    result = {
        'filename': filename,
        'status': 'failed',
        'message': '',
        'size_mb': 0
    }
    
    # Maximum retry attempts for download
    MAX_RETRIES = 3
    
    try:
        # Create new client for this thread
        client = storage.Client()
        bucket = client.bucket(bucket_name)
        blob = bucket.blob(destination_blob_name)
        
        # Check if file already exists in GCS
        if blob.exists():
            print(f"[{file_num}/{total_files}] File exists in GCS, verifying integrity...")
            
            # Verify the file in GCS using GDAL VSI
            vsi_path = f"/vsigs/{bucket_name}/{destination_blob_name}"
            
            if GDAL_AVAILABLE:
                try:
                    # Try to open with gdalinfo via VSI
                    ds = gdal.Open(vsi_path)
                    if ds is not None:
                        # File exists and is readable - verify it's valid
                        if ds.RasterCount >= 1 and ds.GetGeoTransform() is not None:
                            print(f"[{file_num}/{total_files}] ⚠ SKIPPED: {filename} (exists and verified as valid GeoTIFF)")
                            ds = None
                            result['status'] = 'skipped'
                            with stats_lock:
                                stats['skipped'] += 1
                            return result
                        else:
                            print(f"[{file_num}/{total_files}] ⚠ File exists but appears corrupted, re-downloading...")
                            ds = None
                            blob.delete()  # Delete corrupted file
                    else:
                        print(f"[{file_num}/{total_files}] ⚠ File exists but cannot be opened by GDAL, re-downloading...")
                        blob.delete()  # Delete corrupted file
                except Exception as e:
                    print(f"[{file_num}/{total_files}] ⚠ File exists but verification failed ({e}), re-downloading...")
                    try:
                        blob.delete()  # Delete corrupted file
                    except:
                        pass
            else:
                # GDAL not available, just skip if file exists
                print(f"[{file_num}/{total_files}] ⚠ SKIPPED: {filename} (exists, cannot verify without GDAL)")
                result['status'] = 'skipped'
                with stats_lock:
                    stats['skipped'] += 1
                return result
        
        print(f"[{file_num}/{total_files}] STARTING: {variable} - {depth} ({filename})")
        
        # Try downloading with retries
        temp_path = None
        download_successful = False
        
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                if attempt > 1:
                    print(f"[{file_num}/{total_files}] Retry attempt {attempt}/{MAX_RETRIES}")
                
                # Stream download with chunks for large files
                response = requests.get(url, stream=True, timeout=timeout)
                response.raise_for_status()
                
                total_size = int(response.headers.get('content-length', 0))
                total_size_mb = total_size / (1024 * 1024) if total_size > 0 else 0
                
                print(f"[{file_num}/{total_files}] Downloading {total_size_mb:.1f} MB...")
                
                # Use a temporary file for the download
                with tempfile.NamedTemporaryFile(delete=False, suffix='.tif') as temp_file:
                    temp_path = temp_file.name
                    downloaded = 0
                    last_print_time = 0
                    
                    # Download to temp file with progress
                    for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
                        if chunk:
                            temp_file.write(chunk)
                            downloaded += len(chunk)
                            
                            # Update progress every 2 seconds
                            current_time = time.time()
                            if total_size > 0 and (current_time - last_print_time) > 2.0:
                                progress = (downloaded / total_size) * 100
                                downloaded_mb = downloaded / (1024 * 1024)
                                print(f"[{file_num}/{total_files}] Progress: {progress:.1f}% ({downloaded_mb:.1f}/{total_size_mb:.1f} MB)")
                                last_print_time = current_time
                
                # Verify download completed
                actual_size = os.path.getsize(temp_path)
                if total_size > 0 and actual_size != total_size:
                    raise Exception(f"Incomplete download: got {actual_size} bytes, expected {total_size} bytes")
                
                print(f"[{file_num}/{total_files}] Download complete: {actual_size / (1024*1024):.2f} MB")
                download_successful = True
                break  # Success, exit retry loop
                
            except requests.exceptions.RequestException as e:
                print(f"[{file_num}/{total_files}] Download error on attempt {attempt}: {e}")
                if temp_path and os.path.exists(temp_path):
                    os.unlink(temp_path)
                    temp_path = None
                
                if attempt == MAX_RETRIES:
                    raise  # Re-raise on final attempt
                
                # Wait before retry
                time.sleep(2 ** attempt)  # Exponential backoff: 2, 4, 8 seconds
                
            except Exception as e:
                print(f"[{file_num}/{total_files}] Unexpected error on attempt {attempt}: {e}")
                if temp_path and os.path.exists(temp_path):
                    os.unlink(temp_path)
                    temp_path = None
                
                if attempt == MAX_RETRIES:
                    raise
                
                time.sleep(2 ** attempt)
        
        if not download_successful or not temp_path:
            raise Exception("Download failed after all retries")
        
        # Verify the file is a valid GeoTIFF
        print(f"[{file_num}/{total_files}] Verifying GeoTIFF integrity...")
        if not verify_geotiff(temp_path):
            print(f"[{file_num}/{total_files}] ✗ VERIFICATION FAILED: {filename} is not a valid GeoTIFF")
            os.unlink(temp_path)
            result['message'] = 'File verification failed'
            with stats_lock:
                stats['failed'] += 1
            return result
        
        print(f"[{file_num}/{total_files}] ✓ File verified successfully")
        
        # Upload to GCS
        print(f"[{file_num}/{total_files}] Uploading to GCS: gs://{BUCKET_NAME}/{destination_blob_name}")
        blob.upload_from_filename(temp_path, content_type='image/tiff')
        
        # Clean up temp file
        os.unlink(temp_path)
        
        print(f"[{file_num}/{total_files}] ✓ SUCCESS: {filename} ({total_size_mb:.2f} MB)")
        result['status'] = 'success'
        result['size_mb'] = total_size_mb
        with stats_lock:
            stats['successful'] += 1
        
    except requests.exceptions.RequestException as e:
        print(f"[{file_num}/{total_files}] ✗ DOWNLOAD FAILED: {filename} - {e}")
        result['message'] = str(e)
        with stats_lock:
            stats['failed'] += 1
    except Exception as e:
        print(f"[{file_num}/{total_files}] ✗ UPLOAD FAILED: {filename} - {e}")
        result['message'] = str(e)
        # Clean up temp file if it exists
        try:
            if temp_path and os.path.exists(temp_path):
                os.unlink(temp_path)
        except:
            pass
        with stats_lock:
            stats['failed'] += 1
    
    return result


def main():
    """Main execution function."""
    print("="*80)
    print("ISRIC SoilGrids to Google Cloud Storage Uploader (PARALLEL VERSION)")
    print("="*80)
    print(f"Parallel workers: {MAX_WORKERS}")
    
    # Configure GDAL for GCS access via VSI
    if GDAL_AVAILABLE:
        print("\nConfiguring GDAL for GCS access...")
        os.environ['CPL_VSIL_USE_TEMP_FILE_FOR_RANDOM_WRITE'] = 'YES'
        print("✓ GDAL configured to use VSI for GCS")
    else:
        print("\n⚠ Warning: GDAL not available - will skip file verification")
    
    # Validate configuration
    if BUCKET_NAME == "your-bucket-name":
        print("\n⚠ ERROR: Please update BUCKET_NAME in the script configuration!")
        sys.exit(1)
    
    # Initialize GCS client (for validation only)
    print("\nInitializing Google Cloud Storage client...")
    try:
        client = init_gcs_client()
        bucket = client.bucket(BUCKET_NAME)
        
        # Verify bucket exists
        if not bucket.exists():
            print(f"⚠ ERROR: Bucket '{BUCKET_NAME}' does not exist!")
            sys.exit(1)
        
        print(f"✓ Connected to bucket: gs://{BUCKET_NAME}")
    except Exception as e:
        print(f"⚠ ERROR: Failed to connect to GCS: {e}")
        print("\nMake sure you've authenticated with: gcloud auth application-default login")
        sys.exit(1)
    
    # Read CSV file
    print(f"\nReading CSV file: {CSV_FILE}")
    try:
        links = read_csv_links(CSV_FILE)
        print(f"✓ Found {len(links)} files to download")
    except FileNotFoundError:
        print(f"⚠ ERROR: CSV file '{CSV_FILE}' not found!")
        sys.exit(1)
    
    # Download and upload files in parallel
    print("\n" + "="*80)
    print(f"Starting parallel download and upload process with {MAX_WORKERS} workers...")
    print("="*80)
    print()
    
    # Create tasks
    tasks = []
    for i, link in enumerate(links, 1):
        tasks.append((link, i, len(links)))
    
    # Execute in parallel
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {
            executor.submit(
                download_to_gcs, 
                task[0],  # item
                BUCKET_NAME, 
                GCS_FOLDER, 
                task[1],  # file_num
                task[2]   # total_files
            ): task for task in tasks
        }
        
        # Wait for all to complete
        for future in as_completed(futures):
            try:
                result = future.result()
            except Exception as e:
                print(f"Task generated an exception: {e}")
    
    # Summary
    print("\n" + "="*80)
    print("Download Summary")
    print("="*80)
    print(f"Total files:      {len(links)}")
    print(f"✓ Successful:     {stats['successful']}")
    print(f"⚠ Skipped:        {stats['skipped']}")
    print(f"✗ Failed:         {stats['failed']}")
    print(f"\nFiles saved to:   gs://{BUCKET_NAME}/{GCS_FOLDER}")
    print("="*80)


if __name__ == "__main__":
    main()
