aria2c \
  --input-file=config/soilgrids_downloads.txt \
  --continue=true \
  --max-concurrent-downloads=4 \
  --split=8 \
  --max-connection-per-server=8 \
  --retry-wait=10 \
  --max-tries=0 \
  --auto-file-renaming=false