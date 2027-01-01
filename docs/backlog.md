# Project Backlog

Lightweight backlog for the Health Payer Claims Data Lake learning project.  
This replaces a formal issue tracker (e.g. Jira) for now. Items are deferred, optional, or future work that we have explicitly decided not to tackle yet.

Add new items here when we defer them. Date the entry and include a short rationale + pointer to the relevant design note or code.

---

## Configuration

- **[2026-12-31] Externalize NPI source URLs**  
  `CMS_NPI_INDEX` and `DEFAULT_MONTHLY_URL` are hardcoded in `src/python/download_npi.py`.  
  Deferred until we have a clearer overall configuration strategy (avoid proliferating small config files).  
  See `docs/npi_ingestion.md` → Configuration note.

- **[future] Shared configuration approach**  
  Decide on a single strategy for source metadata, bucket names, prefixes, etc. (JSON/YAML, environment variables, Databricks control table, or combination).  
  Revisit when more external sources are added.

## File arrival catalog & audit

- **[documented] Capture S3 `version_id`**  
  Bucket versioning is enabled. `bucket` + `key` alone is not unique over time if objects are overwritten.  
  Adding `version_id` would make a true natural key. Not implemented.  
  See `docs/file_arrival_audit.md` → Keys / Versioning caveat.

- **[documented] Enforce uniqueness / natural-key constraints**  
  Candidate natural keys (`bucket`+`key`, `bucket`+`key`+`etag`, etc.) are documented but no unique constraint exists.  
  Deferred for the learning implementation.

- **[documented] S3 object metadata / tags for arrival method**  
  Future approach: set tags (`arrival_method`, `source_identifier`) when the upstream process writes the object.  
  Auto Loader or an event consumer could read them. Not implemented.  
  See `docs/file_arrival_audit.md` → Capture approaches.

- **[documented] S3 event notifications for arrivals**  
  Optional later addition: `landing/` → SQS / EventBridge so arrivals can be registered even if the Databricks job is delayed.  
  Currently relying on explicit registration.

- **[documented] Governance gap — S3 lifecycle / retention events**  
  Archive lifecycle transitions and eventual expiration are **not** recorded in `control.file_arrivals`.  
  For real regulated use this should be closed (EventBridge lifecycle events or S3 Inventory reconciliation).  
  Treated as an ingestion/processing catalog only for now.  
  See `docs/file_arrival_audit.md` → Governance gap.

- **[documented] Schema-as-contract (DDL files / dbt / separate package)**  
  Schema is co-located in the Python helper (`FILE_ARRIVALS_SCHEMA`). Decision was to keep it there until more tables make co-location awkward.  
  Revisit when additional control or Bronze tables are added.

- **[next steps from design] Wire status updates into Auto Loader `foreachBatch`**  
  Helper exists; still needs to be called from the actual ingestion path so status advances and files move to archive/quarantine.

- **[next steps from design] Queries / dashboards over `file_arrivals`**  
  Simple visibility queries once the table has data.

## NPI / NPPES ingestion

- **[2026-12-31] Weekly incremental + monthly deactivation files**  
  Start with the monthly full replacement. Add weekly deltas and the deactivation file later if change tracking is needed.  
  See `docs/npi_ingestion.md` → Update strategy.

- **[2027-01-01] Optional imports in download_npi.py**  
  `boto3` and `file_catalog.register_file_arrival` are imported inside try/except so the module can be imported or dry-run without those dependencies. Failures are deferred until the functionality is used.  
  Acceptable for a learning project. For real work, prefer declaring them as required dependencies so a missing package fails at import time.  
  See comment in `src/python/download_npi.py`.

- **[next steps from design] Bronze notebook/job for NPI**  
  Read the landed ZIP / main CSV, light type casting + metadata, write `bronze.npi_providers`, call `update_file_status`, move to archive.

- **[optional] Reference files as separate Bronze tables**  
  Practice locations, other names, and endpoints can be extracted into their own Bronze tables later.

## Infrastructure (Terraform)

- **[planned] Databricks workspace resources**  
  MWS / account-level workspace resources are commented out until an account/workspace exists.

- **[planned] Unity Catalog metastore + storage credential**  
  Pointing at the S3 data-lake bucket.

- **[planned] Remote state (S3 + DynamoDB)**

- **[planned] Extract S3 bucket into a reusable module**

- **[optional] Refine lifecycle or add Intelligent-Tiering**

- **[future] Local Ubuntu application server**  
  Mentioned as a planned local-development target.

## Data model & medallion layers

- **[roadmap] Synthetic claims data generator**

- **[roadmap] Bronze ingestion pipelines** (beyond NPI)

- **[roadmap] Silver transformations** (cleaned, conformed, joined)

- **[roadmap] Gold analytics tables**

- **[roadmap] Data quality checks**

- **[future] Business-day / local-time rules in Silver & Gold**  
  UTC storage is decided; conversion guidance exists in `docs/timezone_and_business_days.md`.  
  Actual rules will be written when Silver/Gold logic is built.

- **[future] Provider dimension (Silver/Gold)**  
  Built from the NPI Bronze table + other sources.

## Other / general

- **[future] Path-based arrival-method derivation**  
  Optional complement to explicit registration (encode method in the S3 prefix).  
  Documented but not implemented.

- **[future] Docker Compose services beyond PostgreSQL**  
  Placeholder exists; additional local services as needed.

---

*Last updated: 2027-01-01*  
*Add new deferred items at the top of the relevant section with a date.*
