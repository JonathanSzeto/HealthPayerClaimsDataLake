"""
File arrival catalog helper for the Health Payer Claims Data Lake.

Registers files that land in the Ore layer (S3 landing/ prefixes) into a
control.file_arrivals Delta table, capturing arrival method and other
audit metadata.

Arrival methods are resolved with a hybrid approach:
  1. Prefer control.arrival_methods Delta table (if it exists and has active rows)
  2. Fall back to arrival_methods.json next to this module
  3. Final fallback to a small hard-coded default set

Schema management:
  - FILE_ARRIVALS_SCHEMA is the module-level source of truth for the DataFrame.
  - ensure_file_arrivals_table() issues CREATE TABLE IF NOT EXISTS so the
    catalog entry (with comments) exists even before the first write.
  - Writes still use mergeSchema=true so experimental column additions remain easy.

Intended for learning / simulation. In a real pipeline this would be
called by the process that writes the object to S3, or by an Auto Loader
foreachBatch / S3-event consumer.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    LongType,
    StringType,
    StructField,
    StructType,
    TimestampType,
)

# ---------------------------------------------------------------------------
# Schema (module-level so it is easy to find by searching the codebase)
# ---------------------------------------------------------------------------
FILE_ARRIVALS_SCHEMA = StructType(
    [
        StructField("file_id", StringType(), False, metadata={"comment": "Surrogate key (UUID)"}),
        StructField("source_type", StringType(), False, metadata={"comment": "Business domain (membership, claims_csv, etc.)"}),
        StructField("arrival_method", StringType(), False, metadata={"comment": "How the file arrived (sftp, api_rest, api_soap, ...)"}),
        StructField("source_identifier", StringType(), True, metadata={"comment": "Logical source name"}),
        StructField("source_endpoint", StringType(), True, metadata={"comment": "SFTP path, API URL, etc."}),
        StructField("bucket", StringType(), False, metadata={"comment": "S3 bucket"}),
        StructField("key", StringType(), False, metadata={"comment": "Full S3 object key"}),
        StructField("file_name", StringType(), False, metadata={"comment": "Base file name"}),
        StructField("size_bytes", LongType(), True, metadata={"comment": "Object size in bytes"}),
        StructField("etag", StringType(), True, metadata={"comment": "S3 ETag or other checksum"}),
        StructField("arrival_timestamp", TimestampType(), False, metadata={"comment": "When first observed (UTC)"}),
        StructField("detected_by", StringType(), False, metadata={"comment": "auto_loader | s3_event | scheduled | manual"}),
        StructField("processing_status", StringType(), False, metadata={"comment": "arrived | processing | success | failed | quarantined"}),
        StructField("ingested_at", TimestampType(), True, metadata={"comment": "When data was written to Ore/Bronze (UTC)"}),
        StructField("rows_written", LongType(), True, metadata={"comment": "Rows ingested"}),
        StructField("error_message", StringType(), True, metadata={"comment": "Failure detail"}),
        StructField("batch_id", StringType(), True, metadata={"comment": "Job / micro-batch identifier"}),
        StructField("archive_key", StringType(), True, metadata={"comment": "Final location after move to archive/"}),
        StructField("transfer_metadata", StringType(), True, metadata={"comment": "JSON for method-specific details"}),
        StructField("created_at", TimestampType(), False, metadata={"comment": "Row insertion time (UTC)"}),
        StructField("updated_at", TimestampType(), False, metadata={"comment": "Last status change (UTC)"}),
    ]
)

# Final fallback if neither table nor JSON is available
_DEFAULT_ARRIVAL_METHODS = {
    "sftp",
    "api_rest",
    "api_soap",
    "direct_s3",
    "manual",
    "unknown",
}

DEFAULT_TABLE = "control.file_arrivals"
ARRIVAL_METHODS_TABLE = "control.arrival_methods"
_JSON_CONFIG = Path(__file__).parent / "arrival_methods.json"


def get_spark() -> SparkSession:
    """Return the active Spark session (Databricks or local)."""
    return SparkSession.builder.getOrCreate()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_file_arrivals_table(
    table: str = DEFAULT_TABLE,
    spark: Optional[SparkSession] = None,
) -> None:
    """
    Create the file_arrivals table if it does not already exist.

    Uses CREATE TABLE IF NOT EXISTS so the catalog entry (with column
    comments) is present even before the first data write. Safe to call
    repeatedly.
    """
    spark = spark or get_spark()

    # Build a simple CREATE TABLE statement from the StructType.
    # Comments are taken from field metadata when present.
    col_defs = []
    for field in FILE_ARRIVALS_SCHEMA.fields:
        nullability = "" if field.nullable else " NOT NULL"
        comment = ""
        if field.metadata and "comment" in field.metadata:
            # Escape single quotes for SQL
            safe_comment = field.metadata["comment"].replace("'", "''")
            comment = f" COMMENT '{safe_comment}'"
        col_defs.append(f"{field.name} {field.dataType.simpleString().upper()}{nullability}{comment}")

    ddl = f"""
        CREATE TABLE IF NOT EXISTS {table} (
            {", ".join(col_defs)}
        )
        USING DELTA
        COMMENT 'Catalog of files that have arrived in the Ore landing zone'
    """
    spark.sql(ddl)


def _load_from_json() -> set[str]:
    """Load arrival methods from the sibling JSON config file."""
    if not _JSON_CONFIG.exists():
        return set()
    try:
        with open(_JSON_CONFIG, encoding="utf-8") as f:
            data = json.load(f)
        methods = data.get("arrival_methods", [])
        return {m for m in methods if isinstance(m, str) and m.strip()}
    except (json.JSONDecodeError, OSError):
        return set()


@lru_cache(maxsize=1)
def get_arrival_methods(spark: Optional[SparkSession] = None) -> set[str]:
    """
    Return the current set of allowed arrival methods.

    Resolution order:
      1. Active rows from control.arrival_methods (if the table exists)
      2. arrival_methods.json next to this module
      3. Hard-coded default set

    The result is cached for the lifetime of the process. Call
    get_arrival_methods.cache_clear() if you need a fresh read.
    """
    spark = spark or get_spark()

    # 1. Prefer control table
    try:
        if spark.catalog.tableExists(ARRIVAL_METHODS_TABLE):
            rows = (
                spark.table(ARRIVAL_METHODS_TABLE)
                .filter("is_active = true")
                .select("method")
                .collect()
            )
            methods = {r.method for r in rows if r.method}
            if methods:
                return methods
    except Exception:
        # Table missing, permission issue, or Spark not fully ready — fall through
        pass

    # 2. JSON config
    json_methods = _load_from_json()
    if json_methods:
        return json_methods

    # 3. Hard-coded default
    return set(_DEFAULT_ARRIVAL_METHODS)


def register_file_arrival(
    *,
    source_type: str,
    arrival_method: str,
    bucket: str,
    key: str,
    file_name: Optional[str] = None,
    source_identifier: Optional[str] = None,
    source_endpoint: Optional[str] = None,
    size_bytes: Optional[int] = None,
    etag: Optional[str] = None,
    arrival_timestamp: Optional[datetime] = None,
    detected_by: str = "manual",
    transfer_metadata: Optional[dict[str, Any]] = None,
    table: str = DEFAULT_TABLE,
    spark: Optional[SparkSession] = None,
) -> str:
    """
    Insert a single file-arrival record into the control table.

    Ensures the table exists first, then appends the row.
    Returns the generated file_id.
    """
    spark = spark or get_spark()
    ensure_file_arrivals_table(table, spark)

    allowed = get_arrival_methods(spark)
    if arrival_method not in allowed:
        raise ValueError(
            f"arrival_method must be one of {sorted(allowed)}, got {arrival_method!r}"
        )

    file_id = str(uuid.uuid4())
    now = _now()
    arrival_ts = arrival_timestamp or now

    if file_name is None:
        file_name = key.rstrip("/").split("/")[-1]

    row = {
        "file_id": file_id,
        "source_type": source_type,
        "arrival_method": arrival_method,
        "source_identifier": source_identifier,
        "source_endpoint": source_endpoint,
        "bucket": bucket,
        "key": key,
        "file_name": file_name,
        "size_bytes": size_bytes,
        "etag": etag,
        "arrival_timestamp": arrival_ts,
        "detected_by": detected_by,
        "processing_status": "arrived",
        "ingested_at": None,
        "rows_written": None,
        "error_message": None,
        "batch_id": None,
        "archive_key": None,
        "transfer_metadata": json.dumps(transfer_metadata) if transfer_metadata else None,
        "created_at": now,
        "updated_at": now,
    }

    df = spark.createDataFrame([row], schema=FILE_ARRIVALS_SCHEMA)

    # Append; mergeSchema remains enabled for easy experimentation
    (
        df.write.format("delta")
        .mode("append")
        .option("mergeSchema", "true")
        .saveAsTable(table)
    )

    return file_id


def update_file_status(
    file_id: str,
    status: str,
    *,
    rows_written: Optional[int] = None,
    error_message: Optional[str] = None,
    archive_key: Optional[str] = None,
    batch_id: Optional[str] = None,
    table: str = DEFAULT_TABLE,
    spark: Optional[SparkSession] = None,
) -> None:
    """
    Update processing status (and optional outcome fields) for an existing file.
    """
    spark = spark or get_spark()
    now = _now()

    # Simple Delta update via SQL for clarity in a learning project
    set_clauses = [
        f"processing_status = '{status}'",
        f"updated_at = timestamp '{now.isoformat()}'",
    ]
    if status in ("success", "failed", "quarantined"):
        set_clauses.append(f"ingested_at = timestamp '{now.isoformat()}'")
    if rows_written is not None:
        set_clauses.append(f"rows_written = {rows_written}")
    if error_message is not None:
        # Basic escaping for the demo
        escaped = error_message.replace("'", "''")
        set_clauses.append(f"error_message = '{escaped}'")
    if archive_key is not None:
        set_clauses.append(f"archive_key = '{archive_key}'")
    if batch_id is not None:
        set_clauses.append(f"batch_id = '{batch_id}'")

    sql = f"""
        UPDATE {table}
        SET {', '.join(set_clauses)}
        WHERE file_id = '{file_id}'
    """
    spark.sql(sql)


# ---------------------------------------------------------------------------
# Example usage (run inside a Databricks notebook or with an active Spark session)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("file_catalog helper loaded.")
    print("Allowed methods (current resolution):", sorted(get_arrival_methods()))
    print("Schema fields:", [f.name for f in FILE_ARRIVALS_SCHEMA.fields])
    print(
        """
    from file_catalog import (
        register_file_arrival,
        update_file_status,
        get_arrival_methods,
        ensure_file_arrivals_table,
        FILE_ARRIVALS_SCHEMA,
    )

    ensure_file_arrivals_table()

    # Simulate an SFTP arrival
    fid = register_file_arrival(
        source_type="membership",
        arrival_method="sftp",
        source_identifier="eligibility-sftp",
        source_endpoint="sftp.example.com:/outbound/eligibility/",
        bucket="health-payer-claims-dev-data-lake",
        key="landing/sftp/membership/elig_20261223.csv",
        size_bytes=1_245_678,
        transfer_metadata={"remote_path": "/outbound/eligibility/elig_20261223.csv"},
    )
    print("Registered", fid)

    # Later, after successful ingest
    update_file_status(fid, "success", rows_written=42_000, archive_key="archive/membership/elig_20261223.csv")
    """
    )
