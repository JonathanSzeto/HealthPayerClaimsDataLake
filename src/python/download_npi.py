"""
Download the latest CMS NPPES NPI registry (monthly full file) and register
its arrival in the Ore layer control table.

Intended for the Health Payer Claims Data Lake learning project.

Usage (once AWS credentials and Spark are available):

    python download_npi.py --bucket your-data-lake-bucket

Or import and call the functions from a Databricks notebook.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.request import urlopen, Request

# Optional imports so the module can be imported / dry-run without every
# dependency present. Failures are raised only when the corresponding
# functionality is actually used.
# Re-examine for real work: prefer explicit required dependencies
# (requirements.txt / cluster libraries) so missing packages fail at import.
try:
    import boto3
except ImportError:
    boto3 = None  # type: ignore

try:
    from file_catalog import register_file_arrival
except ImportError:
    register_file_arrival = None  # type: ignore


CMS_NPI_INDEX = "https://download.cms.gov/nppes/NPI_Files.html"
# Current known monthly file pattern; update or scrape if the name changes
DEFAULT_MONTHLY_URL = (
    "https://download.cms.gov/nppes/NPPES_Data_Dissemination_December_2026_V2.zip"
)
SOURCE_TYPE = "npi_provider"
SOURCE_IDENTIFIER = "cms-nppes"
ARRIVAL_METHOD = "api_rest"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def download_file(url: str, dest: Path, chunk_size: int = 8 * 1024 * 1024) -> int:
    """Download a URL to a local path. Returns size in bytes."""
    req = Request(url, headers={"User-Agent": "HealthPayerClaimsDataLake/1.0"})
    size = 0
    with urlopen(req) as resp, open(dest, "wb") as f:
        while True:
            chunk = resp.read(chunk_size)
            if not chunk:
                break
            f.write(chunk)
            size += len(chunk)
    return size


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def upload_to_s3(
    local_path: Path,
    bucket: str,
    key: str,
    *,
    s3_client=None,
) -> str:
    """Upload a local file to S3. Returns the ETag."""
    if boto3 is None:
        raise RuntimeError("boto3 is required for S3 upload")
    client = s3_client or boto3.client("s3")
    client.upload_file(str(local_path), bucket, key)
    # Retrieve ETag
    head = client.head_object(Bucket=bucket, Key=key)
    return head.get("ETag", "").strip('"')


def build_s3_key(file_name: str, when: Optional[datetime] = None) -> str:
    when = when or _now()
    return f"landing/npi_provider/{when.year:04d}/{when.month:02d}/{file_name}"


def download_and_register(
    bucket: str,
    *,
    url: str = DEFAULT_MONTHLY_URL,
    spark=None,
    dry_run: bool = False,
) -> dict:
    """
    Download the NPI ZIP, upload to the landing prefix, and register the arrival.

    Returns a dict with file_id (if registered), s3_key, size, etag, and sha256.
    """
    file_name = url.rstrip("/").split("/")[-1]
    when = _now()
    s3_key = build_s3_key(file_name, when)

    result = {
        "url": url,
        "file_name": file_name,
        "bucket": bucket,
        "s3_key": s3_key,
        "dry_run": dry_run,
    }

    with tempfile.TemporaryDirectory() as tmp:
        local = Path(tmp) / file_name
        print(f"Downloading {url} ...")
        size = download_file(url, local)
        sha = sha256_file(local)
        result["size_bytes"] = size
        result["sha256"] = sha
        print(f"Downloaded {size:,} bytes, sha256={sha}")

        if dry_run:
            print("Dry run — skipping S3 upload and registration")
            return result

        print(f"Uploading to s3://{bucket}/{s3_key}")
        etag = upload_to_s3(local, bucket, s3_key)
        result["etag"] = etag

        if register_file_arrival is None:
            print("file_catalog not available — skipping registration")
            return result

        file_id = register_file_arrival(
            source_type=SOURCE_TYPE,
            arrival_method=ARRIVAL_METHOD,
            source_identifier=SOURCE_IDENTIFIER,
            source_endpoint=CMS_NPI_INDEX,
            bucket=bucket,
            key=s3_key,
            file_name=file_name,
            size_bytes=size,
            etag=etag,
            arrival_timestamp=when,
            detected_by="scheduled",
            transfer_metadata={
                "source_url": url,
                "sha256": sha,
                "cms_file_type": "monthly_full_v2",
            },
            spark=spark,
        )
        result["file_id"] = file_id
        print(f"Registered file_id={file_id}")

    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Download and register CMS NPI registry")
    parser.add_argument("--bucket", required=True, help="S3 data lake bucket name")
    parser.add_argument("--url", default=DEFAULT_MONTHLY_URL, help="Override download URL")
    parser.add_argument("--dry-run", action="store_true", help="Download only; do not upload or register")
    args = parser.parse_args()

    info = download_and_register(
        bucket=args.bucket,
        url=args.url,
        dry_run=args.dry_run,
    )
    print(json.dumps(info, default=str, indent=2))


if __name__ == "__main__":
    main()
