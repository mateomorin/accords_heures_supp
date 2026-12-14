"""Configuration for the overtime premium post-processing."""

import os

import s3fs

# S3 filesystem (MinIO)
fs = s3fs.S3FileSystem(
    endpoint_url="https://minio.lab.sspcloud.fr",
    client_kwargs={"region_name": "us-east-1"},
)

# Input / output locations
RAW_DIR = "s3://mateomorin/legifrance/extraction/majoration"
TREATED_DIR = "s3://mateomorin/legifrance/extraction/majoration-treated"

# LLM decision cache: read on every run, written only on export (--write)
LLM_CACHE_DIR = "s3://mateomorin/legifrance/extraction/majoration/post_processing/llm_cache"

# LLM used by the RCC in natura / pecuniary decision (see rcc_decision.py)
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen4-35b-moe")
LLM_TEMPERATURE = 0.0
LLM_TIMEOUT = 120

# Years ready for the post-processing
DEFAULT_YEARS = (2018,)
