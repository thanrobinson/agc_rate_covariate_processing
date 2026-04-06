import csv

csv_file = "soilgrids_download_links.csv"
aria2_input = "soilgrids_downloads.txt"

with open(csv_file, newline="") as f_in, open(aria2_input, "w") as f_out:
    reader = csv.DictReader(f_in)
    for row in reader:
        url = row["Download_URL"]
        filename = row["Filename"]
        variable = row["Variable"]

        # Optional: organize by variable into subfolders
        f_out.write(f"{url}\n")
        f_out.write(f"  dir=downloads/{variable}\n")
        f_out.write(f"  out={filename}\n")
