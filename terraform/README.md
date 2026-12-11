# Terraform — Health Payer Claims Data Lake

Infrastructure-as-code for **AWS + Databricks**.

## Current State

- S3 bucket for the data lake is defined with:
  - Versioning enabled
  - Server-side encryption (AES256)
  - Public access fully blocked
  - Bucket owner enforced
- Virtual folder prefixes for landing (Ore source), archive, and quarantine.
- S3 lifecycle configuration on `archive/` for multi-year retention (~7 years) with storage class transitions.
- Databricks resources remain commented out until an account/workspace exists.

## Planned Targets

- **Local development**: Ubuntu application server (you will provision this later)
- **Cloud**: AWS account + Databricks workspace (E2)

## Directory Layout

```
terraform/
├── providers.tf          # AWS + Databricks providers
├── variables.tf          # Input variables
├── main.tf               # S3 data lake bucket + folders + lifecycle
├── outputs.tf            # Outputs
├── terraform.tfvars.example
└── modules/              # Future reusable modules
```

## Folder Structure

The following prefixes are created in the data lake bucket:

- `landing/` (and sub-prefixes for source types) — Auto Loader Ore ingestion source
- `archive/` — original files after successful ingestion (lifecycle managed)
- `quarantine/` — files with issues

Source-type sub-prefixes under `landing/` (examples):
- `landing/membership/`
- `landing/remittance_advice/`
- `landing/claims/csv/`
- `landing/claims/json/`
- `landing/claims/edi/`
- etc.

## Lifecycle (archive/)

- Transition to STANDARD_IA after 90 days
- Transition to GLACIER_IR after 180 days
- Transition to GLACIER after 365 days
- Expiration (delete) after 2555 days (~7 years)

## Usage (once you have AWS credentials)

```bash
cd terraform

# Copy and edit variables
cp terraform.tfvars.example terraform.tfvars

# Initialize (downloads providers)
terraform init

# Validate configuration
terraform validate

# Plan
terraform plan

# Apply when ready
terraform apply
```

## Next Steps for This Folder

1. Add Databricks MWS (account-level) resources for a workspace.
2. Add Unity Catalog metastore + storage credential pointing at the S3 bucket.
3. Introduce modules for reusability (extract the S3 bucket into a module).
4. Configure remote state (S3 + DynamoDB).
5. Refine lifecycle days or add Intelligent-Tiering if desired.

## Notes

- Databricks Terraform provider docs: https://registry.terraform.io/providers/databricks/databricks/latest/docs
- Prefer Databricks CLI authentication or instance profiles over long-lived tokens when possible.
- Keep `terraform.tfvars` out of Git (already ignored).
- S3 “folders” are just zero-byte objects with trailing slashes; they make the prefixes visible in the console.
- Auto Loader `cleanSource = MOVE` works within the same bucket (landing → archive).
