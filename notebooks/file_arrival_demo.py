# Databricks notebook source
# MAGIC %md
# MAGIC # File Arrival Catalog — Demo
# MAGIC
# MAGIC Demonstrates registering files that arrive by different methods
# MAGIC (SFTP, REST API, SOAP) into `control.file_arrivals`.
# MAGIC
# MAGIC Requires the helper in `src/python/file_catalog.py` (or paste the functions).

# COMMAND ----------

# MAGIC %md
# MAGIC ## Setup

# COMMAND ----------

# If running in Databricks, the repo can be added as a library or the path adjusted.
# For a pure notebook demo you can also %run or paste the helper.

import sys
sys.path.append("/Workspace/Repos/<your-user>/HealthPayerClaimsDataLake/src/python")  # adjust as needed

from file_catalog import (
    register_file_arrival,
    update_file_status,
    get_arrival_methods,
    ensure_file_arrivals_table,
)

print("Supported arrival methods:", sorted(get_arrival_methods()))

# Ensure the catalog table exists (idempotent)
ensure_file_arrivals_table()

# COMMAND ----------

# MAGIC %md
# MAGIC ## Register simulated arrivals

# COMMAND ----------

bucket = "health-payer-claims-dev-data-lake"  # replace with real bucket from Terraform output

# 1. SFTP-sourced membership file
sftp_id = register_file_arrival(
    source_type="membership",
    arrival_method="sftp",
    source_identifier="eligibility-sftp",
    source_endpoint="sftp.payer.example:/outbound/eligibility/",
    bucket=bucket,
    key="landing/sftp/membership/elig_20261223.csv",
    size_bytes=1_245_678,
    transfer_metadata={"protocol": "sftp", "remote_file": "elig_20261223.csv"},
)
print("SFTP file_id:", sftp_id)

# 2. REST API claims response
rest_id = register_file_arrival(
    source_type="claims_json",
    arrival_method="api_rest",
    source_identifier="claims-api-v2",
    source_endpoint="https://api.payer.example/v2/claims",
    bucket=bucket,
    key="landing/api_rest/claims/claims_batch_20261223.json",
    size_bytes=8_901_234,
    transfer_metadata={"http_status": 200, "request_id": "req-abc-123"},
)
print("REST file_id:", rest_id)

# 3. SOAP remittance advice
soap_id = register_file_arrival(
    source_type="remittance_advice",
    arrival_method="api_soap",
    source_identifier="remit-soap-legacy",
    source_endpoint="https://soap.payer.example/RemitService",
    bucket=bucket,
    key="landing/api_soap/remittance_advice/remit_20261223.xml",
    size_bytes=456_789,
    transfer_metadata={"soap_action": "GetRemittance", "message_id": "msg-xyz-789"},
)
print("SOAP file_id:", soap_id)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Simulate successful processing of one file

# COMMAND ----------

update_file_status(
    sftp_id,
    "success",
    rows_written=42_150,
    archive_key="archive/membership/elig_20261223.csv",
    batch_id="batch-20261223-001",
)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Query the catalog

# COMMAND ----------

display(spark.table("control.file_arrivals").orderBy("created_at", ascending=False))

# COMMAND ----------

# MAGIC %sql
# MAGIC SELECT
# MAGIC   arrival_method,
# MAGIC   source_type,
# MAGIC   processing_status,
# MAGIC   COUNT(*) AS file_count,
# MAGIC   SUM(size_bytes) AS total_bytes
# MAGIC FROM control.file_arrivals
# MAGIC GROUP BY arrival_method, source_type, processing_status
# MAGIC ORDER BY arrival_method, source_type
