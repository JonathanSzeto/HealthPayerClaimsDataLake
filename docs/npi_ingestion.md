# NPI Registry Ingestion (CMS NPPES)

## Purpose

Land the CMS National Plan and Provider Enumeration System (NPPES) NPI registry into the data lake for:

- Provider validation on claims and eligibility files
- State-specific business rules (practice location state, license state)
- Building a provider dimension later in Silver/Gold

The source is public, free, and updated on a regular cadence. This is the first real external source for the project.

## Source

Official page: https://download.cms.gov/nppes/NPI_Files.html

### Current files (Version 2)

As of December 2026, Version 1 is no longer supported. Use **Version 2 (V.2)**.

| File type | Example name | Approx size | Notes |
|-----------|--------------|-------------|-------|
| Monthly full replacement | `NPPES_Data_Dissemination_December_2026_V2.zip` | ~1.08 GB | Full registry. Primary file for this project. |
| Monthly deactivation | `NPPES_Deactivated_NPI_Report_121426_V2.zip` | ~2.7 MB | Deactivated NPIs only. |
| Weekly incremental | `NPPES_Data_Dissemination_122126_122726_Weekly_V2.zip` | ~5 MB | Changes since prior week. Optional later. |

Direct URL pattern for the monthly file:  
`https://download.cms.gov/nppes/NPPES_Data_Dissemination_<Month>_<Year>_V2.zip`

### Contents of the monthly ZIP

- `npidata_pfile_YYYYMMDD-YYYYMMDD.csv` — main registry (~9.9M rows, ~330 columns, ~11–12 GB uncompressed)
- `pl_pfile_...csv` — secondary practice locations
- `othername_pfile_...csv` — additional organization names
- `endpoint_pfile_...csv` — electronic endpoints
- Readme PDF, code-values PDF, and header CSV

Key columns in the main file for early use:

- `NPI`, `Entity Type Code` (1 = individual, 2 = organization)
- Name fields (individual vs. organization)
- Practice location address (including **state**)
- Up to 15 taxonomy codes + primary taxonomy switch
- Enumeration date, last update date, deactivation date
- License number + state

## Ore landing pattern

| Item | Value |
|------|-------|
| Prefix | `landing/npi_provider/` (already created in Terraform) |
| Suggested key | `landing/npi_provider/YYYY/MM/NPPES_Data_Dissemination_<Month>_<Year>_V2.zip` |
| `source_type` | `npi_provider` |
| `arrival_method` | `api_rest` (or `direct_s3` if uploaded manually) |
| `source_identifier` | `cms-nppes` |
| `source_endpoint` | `https://download.cms.gov/nppes/NPI_Files.html` |

After successful Bronze processing the original ZIP (or extracted CSVs) moves to `archive/npi_provider/...`.

## Bronze expectations

Light processing only:

- Type casting (NPI as string, dates, etc.)
- Optional basic validation (NPI length / Luhn check)
- Flag or filter deactivated records
- Add file metadata (`_file_name`, `_load_timestamp_utc`, source file version)
- Write to a Delta table such as `bronze.npi_providers` (and optionally separate tables for practice locations and other names)

Row-level cleaning, taxonomy normalization, and state-specific rules belong in Silver.

## Update strategy

1. **Start simple**: Download the current monthly full file, land it, and load the full snapshot into Bronze. Overwrite or version the Bronze table by load date.
2. **Later**: Add weekly incrementals and the deactivation file if change tracking or more frequent updates become useful.
3. The public NPI Registry API (https://npiregistry.cms.hhs.gov/) is available for single lookups but is not suitable for bulk ingestion.

## Configuration note (deferred)

The downloader currently hardcodes the CMS index URL and the default monthly file URL (`CMS_NPI_INDEX` and `DEFAULT_MONTHLY_URL` in `src/python/download_npi.py`).

**Decision (2026-12-31):** Leave the values hardcoded for now. Externalizing them into a configuration file (JSON, YAML, environment variables, or a control table) is a reasonable production practice because CMS could change the URL or file-naming pattern. However, creating a dedicated config file at this stage risks proliferating multiple small configuration files as the project grows, which can become as much of a maintenance burden as embedded constants.

**Revisit later** once the project has more sources and a clearer overall configuration strategy (e.g., a single shared config, environment-variable overrides, or a Databricks control table for source metadata). Until then, a code change is acceptable if the CMS URL moves.

## Related artifacts

- Python downloader + registration helper: `src/python/download_npi.py`
- File arrival catalog: `docs/file_arrival_audit.md` and `src/python/file_catalog.py`
- Existing prefix: `landing/npi_provider/` in Terraform

## Next steps

1. Run the downloader to land the current monthly file and register the arrival.
2. Create a Bronze notebook/job that reads the main CSV from the landed ZIP (or extracted file), performs light processing, writes the Delta table, and calls `update_file_status`.
3. Optionally extract and land the reference files as additional Bronze tables.
