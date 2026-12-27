# File Arrival Catalog and Audit Trail

## Purpose

Provide an immutable, queryable record of every file that lands in the Ore layer (`landing/` prefixes) so that:

- We know **what** arrived, **when**, and **how**.
- We can track processing status through success, failure, or quarantine.
- We retain lineage for audit, debugging, and (future) compliance needs.

This is intentionally lightweight for a learning project but structured so it can grow into a production control table.

## Schema management

The table schema is defined in two coordinated places so it is easy to discover:

- **Module-level constant** `FILE_ARRIVALS_SCHEMA` in `src/python/file_catalog.py`  
  (search the codebase for this name or for `StructType`).
- **`ensure_file_arrivals_table()`** helper that issues `CREATE TABLE IF NOT EXISTS`  
  (including column comments taken from the StructType metadata).  
  Calling it is idempotent and makes the table visible in the catalog before any data is written.

Writes continue to use `mergeSchema=true` so you can still experiment with additional columns without a manual `ALTER TABLE`. In a stricter production setting you would typically make the DDL the sole source of truth and turn mergeSchema off.

## Control table: `control.file_arrivals`

One row per file. Suggested Delta table (Unity Catalog `control` schema preferred; `hive_metastore` is fine for early work).

| Column | Type | Description |
|--------|------|-------------|
| `file_id` | string | Surrogate key (UUID) |
| `source_type` | string | Business domain (membership, claims_csv, claims_json, claims_edi, remittance_advice, npi_provider, etc.) |
| `arrival_method` | string | How the file arrived: `sftp`, `api_rest`, `api_soap`, `direct_s3`, `manual`, `unknown` |
| `source_identifier` | string | Logical name of the source (e.g. `eligibility-sftp`, `claims-api-v2`, `remit-soap-legacy`) |
| `source_endpoint` | string | Optional: SFTP host/path, API URL, etc. |
| `bucket` | string | S3 bucket name |
| `key` | string | Full S3 object key |
| `file_name` | string | Base file name |
| `size_bytes` | long | Object size |
| `etag` | string | S3 ETag (or other checksum if available) |
| `arrival_timestamp` | timestamp (UTC) | When the file was first observed / written to landing |
| `detected_by` | string | `auto_loader`, `s3_event`, `scheduled`, `manual` |
| `processing_status` | string | `arrived`, `processing`, `success`, `failed`, `quarantined` |
| `ingested_at` | timestamp (UTC) | When data was written to Ore/Bronze (nullable) |
| `rows_written` | long | Rows ingested (nullable) |
| `error_message` | string | Failure detail (nullable) |
| `batch_id` | string | Job / micro-batch identifier |
| `archive_key` | string | Final location after successful move to archive/ (nullable) |
| `transfer_metadata` | string | Optional JSON for method-specific details (request ID, HTTP status, SFTP session, etc.) |
| `created_at` | timestamp (UTC) | Row insertion time |
| `updated_at` | timestamp (UTC) | Last status change |

**Timezone:** All timestamp columns are stored in **UTC**. The Python helper (`src/python/file_catalog.py`) uses `datetime.now(timezone.utc)`. Conversion to a local time zone is deferred to presentation or to downstream rules that need it (see `docs/timezone_and_business_days.md`).

### Keys

| Role | Columns | Notes |
|------|---------|-------|
| **Surrogate primary key** | `file_id` | UUID generated at registration time. Always unique. Preferred for joins and updates because it never changes. |
| **Candidate natural key** | `bucket` + `key` | Identifies the S3 object. Unique at a point in time for a given key. |
| **Stronger candidate natural key** | `bucket` + `key` + `etag` | Distinguishes different content written to the same key (useful when objects are overwritten). |
| **Practical alternate** | `bucket` + `key` + `arrival_timestamp` | Works when the same key can be re-delivered and you want each arrival event recorded separately. |

**Versioning caveat:** The data-lake bucket has S3 versioning enabled. If an object is overwritten, the same `bucket` + `key` can represent multiple versions. In that case `bucket` + `key` alone is not strictly unique over time. Capturing the S3 `version_id` (not currently in the schema) would make `bucket` + `key` + `version_id` a true natural key.

**Current choice:** The table uses the surrogate `file_id` as its primary identifier. The natural-key candidates above are documented for future use (deduplication logic, late-arriving file matching, or if a unique constraint is added later). No unique constraint is enforced in the current learning implementation.

### Controlled vocabulary for `arrival_method`

The allowed values are no longer hard-coded only. The helper resolves them with a hybrid approach (see `src/python/file_catalog.py`):

1. **Preferred:** active rows from the control table `control.arrival_methods`  
   (columns: `method` string, `is_active` boolean, optional `description`).  
   Adding a new method is an `INSERT` — no library change required.
2. **Fallback:** `src/python/arrival_methods.json` (used when the table does not exist or is empty).
3. **Final fallback:** a small hard-coded default set inside the module.

Current default values:

- `sftp` — file downloaded from an SFTP site and placed in landing
- `api_rest` — response body from a REST API call
- `api_soap` — response body from a SOAP API call
- `direct_s3` — uploaded directly to the bucket (CLI, console, another process)
- `manual` — human-placed file for testing
- `unknown` — not specified

The resolved set is cached for the process lifetime. Call `get_arrival_methods.cache_clear()` if you need an immediate refresh after updating the table or JSON.

## Capture approaches

### 1. Explicit registration (recommended starting point for this project)

A small Python helper (see `src/python/file_catalog.py`) is called by whatever process simulates or performs the landing step. It writes a row with the known `arrival_method` and `source_identifier`.

This is ideal while sources are simulated.

### 2. Path convention (optional complement)

Encode method in the prefix for easy discovery:

```
landing/sftp/membership/
landing/api_rest/claims/
landing/api_soap/remittance_advice/
```

Catalog logic can derive `arrival_method` from the path if it was not supplied explicitly.

### 3. S3 object metadata / tags (future)

When a real upstream process writes the object, set user metadata or tags:

- `arrival_method=sftp`
- `source_identifier=eligibility-sftp`

Auto Loader or an S3-event consumer reads the tags and populates the table. No code changes required in the catalog layer once this is in place.

### 4. Auto Loader side-effect (during ingestion)

When streaming with `cloudFiles`, capture `_metadata` columns and, inside `foreachBatch`, upsert the file-level record (or update status from `arrived` → `success`/`failed`). This ties the audit row to the actual data load.

## Status lifecycle

```
arrived → processing → success
                    ↘ failed
                    ↘ quarantined
```

- `arrived` — file is in landing and cataloged.
- `processing` — Auto Loader / job has picked it up.
- `success` — data written to Ore/Bronze; file moved to archive/.
- `failed` / `quarantined` — problem; file moved to quarantine/ (or left for inspection).

## Relationship to existing Terraform

The S3 bucket, prefixes, versioning, encryption, and archive lifecycle already exist. This catalog sits on top of that storage. No immediate Terraform changes are required for the table itself (it will live in Databricks / Delta).

Optional later addition: S3 event notification on `landing/` → SQS so an external consumer can register arrivals even if the Databricks job is delayed.

## Governance gap: S3 lifecycle / retention events

The Terraform lifecycle configuration on `archive/` (transitions to STANDARD_IA, GLACIER_IR, GLACIER, and eventual expiration after ~7 years) is **not** reflected in `control.file_arrivals`.

- The table records that a file was moved to the archive prefix (`archive_key`) after successful ingestion.
- It does **not** record subsequent storage-class transitions or the final deletion of the object.
- Those actions are performed asynchronously by S3 and currently leave no trace in the control table.

**Why this matters for real use**  
In a production health-payer (or any regulated) environment this is a governance gap. Retention policies, legal holds, and audit requests often require evidence of:
- when a file became colder (e.g., moved to Glacier), and
- when it was finally deleted.

Without that linkage, the only sources of truth are S3 Inventory reports, CloudTrail, or the lifecycle rule itself—none of which are joined to the file-level processing audit trail.

**If the project is adapted for real work**, this should be closed by one of:
- S3 Event Notifications / EventBridge for lifecycle events (`LifecycleTransition`, `LifecycleExpiration`, `ObjectRemoved`) → SQS → a consumer that writes to `file_arrivals` or a dedicated `control.file_retention_events` table, or
- Periodic reconciliation against S3 Inventory reports.

Until then, treat `file_arrivals` as an **ingestion and processing** catalog only; do not rely on it for storage-retention evidence.

## Next implementation steps

1. Create the Delta table (notebook or SQL).
2. Use the Python helper (or notebook cells) to register simulated arrivals with different methods.
3. Wire the helper (or equivalent logic) into the future Auto Loader `foreachBatch` so status is updated on success/failure.
4. Add simple queries / dashboards over `file_arrivals` for visibility.
