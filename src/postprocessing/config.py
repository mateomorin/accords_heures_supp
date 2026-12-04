"""Configuration for the overtime premium post-processing."""

import s3fs

# S3 filesystem (MinIO)
fs = s3fs.S3FileSystem(
    endpoint_url="https://minio.lab.sspcloud.fr",
    client_kwargs={"region_name": "us-east-1"},
)

# Input / output locations
RAW_DIR = "s3://mateomorin/legifrance/extraction/majoration"
TREATED_DIR = "s3://mateomorin/legifrance/extraction/majoration-treated"

# Years ready for the deterministic post-processing
DEFAULT_YEARS = (2018,)
