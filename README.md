# Health Payer Claims Data Lake

A learning-focused data lake project for health payer claims data. The goal is to gain hands-on experience with modern data engineering tools while building a realistic claims processing and analytics platform.

**Potential future use:** This project may later serve as a consulting portfolio piece or demo.

## Tech Stack

- **Databricks** — Core lakehouse platform (Unity Catalog, Delta Lake, workflows, notebooks)
- **Terraform** — Infrastructure as Code for Databricks and supporting cloud resources
- **Docker** — Local development environment (PostgreSQL, supporting services)
- **Python** — Data generation, ETL logic, utilities
- **PostgreSQL** — Local relational store / staging or reference data

Additional tools will be added as needed.

## Architecture

The project follows a **medallion architecture**:

| Layer   | Purpose                                      | Format     |
|---------|----------------------------------------------|------------|
| Bronze  | Raw / landed claims data (as-received)       | Delta      |
| Silver  | Cleaned, conformed, and joined data          | Delta      |
| Gold    | Business-level aggregates and analytics-ready tables | Delta / tables |

### Core Domain Entities (planned)

- Members / Eligibility
- Medical Claims
- Pharmacy Claims
- Providers
- Reference data (diagnosis codes, procedure codes, etc.)

## Project Structure

```
.
├── terraform/          # Infrastructure as Code
├── docker/             # Docker Compose and related configs
├── src/python/         # Python modules (data generation, utilities, jobs)
├── notebooks/          # Databricks notebooks
├── data/sample/        # Synthetic / sample claims data
└── docs/               # Architecture diagrams, data models, notes
    ├── backlog.md                      # Deferred / future items (project backlog)
    ├── file_arrival_audit.md          # File catalog / audit trail design
    ├── timezone_and_business_days.md  # UTC storage + local-time business-day notes
    └── npi_ingestion.md               # CMS NPI / NPPES design note
```

## File Arrival Catalog

See [docs/file_arrival_audit.md](docs/file_arrival_audit.md) for the `control.file_arrivals` schema (including `arrival_method`: sftp, api_rest, api_soap, etc.).

Python helper: `src/python/file_catalog.py`  
Demo notebook: `notebooks/file_arrival_demo.py`

## NPI Registry (CMS NPPES)

See [docs/npi_ingestion.md](docs/npi_ingestion.md) for the design of landing the public CMS NPI registry into Ore and Bronze.

Downloader + registration script: `src/python/download_npi.py`

## Backlog

Deferred and future items are tracked in [docs/backlog.md](docs/backlog.md).

## Getting Started

### Prerequisites

- Docker & Docker Compose
- Terraform
- Databricks account / workspace (for cloud portions)
- Python 3.10+

### Local Setup

```bash
# Start local PostgreSQL
cd docker
docker compose up -d

# (Additional steps will be added as the project grows)
```

## Roadmap (high-level)

1. Define data model and medallion architecture
2. Scaffold Terraform for Databricks
3. Create synthetic claims data generator
4. Build bronze ingestion pipeline
5. Implement silver transformations
6. Create gold analytics tables
7. Add data quality checks and documentation

## License

This project is for educational and portfolio purposes.

---

*This is a work in progress. Contributions and suggestions are welcome.*
