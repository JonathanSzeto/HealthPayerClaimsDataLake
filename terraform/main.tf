# -------------------------------------------------------
# S3 bucket for the data lake (Ore landing + Bronze + Archive)
# -------------------------------------------------------

resource "aws_s3_bucket" "data_lake" {
  bucket = "${var.project_name}-${var.environment}-data-lake"

  tags = merge(
    var.tags,
    {
      Name        = "${var.project_name}-${var.environment}-data-lake"
      Layer       = "data-lake"
      Description = "Health payer claims data lake — Ore landing, Bronze, Archive"
    }
  )
}

resource "aws_s3_bucket_versioning" "data_lake" {
  bucket = aws_s3_bucket.data_lake.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "data_lake" {
  bucket = aws_s3_bucket.data_lake.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_public_access_block" "data_lake" {
  bucket = aws_s3_bucket.data_lake.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "data_lake" {
  bucket = aws_s3_bucket.data_lake.id

  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

# -------------------------------------------------------
# Folder structure (virtual prefixes)
# landing/  — Auto Loader source (Ore)
# archive/  — long-term original files (lifecycle managed)
# quarantine/ — problem files
# plus source-type folders under landing/ or flat as needed
# -------------------------------------------------------

locals {
  data_lake_folders = [
    "landing/",
    "landing/membership/",
    "landing/remittance_advice/",
    "landing/claims/csv/",
    "landing/claims/json/",
    "landing/claims/edi/",
    "landing/npi_provider/",
    "landing/icd_diagnosis/",
    "landing/hcpcs_procedure/",
    "archive/",
    "quarantine/",
  ]
}

resource "aws_s3_object" "data_lake_folders" {
  for_each = toset(local.data_lake_folders)

  bucket  = aws_s3_bucket.data_lake.id
  key     = each.value
  content = ""

  tags = {
    Layer = "data-lake"
  }
}

# -------------------------------------------------------
# Lifecycle policy for multi-year retention on archive/
# Transitions to cheaper storage, expires after ~7 years
# -------------------------------------------------------

resource "aws_s3_bucket_lifecycle_configuration" "data_lake" {
  bucket = aws_s3_bucket.data_lake.id

  rule {
    id     = "archive-retention"
    status = "Enabled"

    filter {
      prefix = "archive/"
    }

    transition {
      days          = 90
      storage_class = "STANDARD_IA"
    }

    transition {
      days          = 180
      storage_class = "GLACIER_IR"
    }

    transition {
      days          = 365
      storage_class = "GLACIER"
    }

    expiration {
      days = 2555 # ~7 years
    }
  }

  # Optional: clean up incomplete multipart uploads
  rule {
    id     = "abort-incomplete-uploads"
    status = "Enabled"

    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
}

# -------------------------------------------------------
# Databricks workspace (high-level placeholder)
# See: https://registry.terraform.io/providers/databricks/databricks/latest/docs/resources/mws_workspaces
# -------------------------------------------------------

# resource "databricks_mws_workspaces" "this" {
#   account_id     = var.databricks_account_id
#   aws_region     = var.aws_region
#   workspace_name = "${var.project_name}-${var.environment}"
#   # credentials_id, storage_configuration_id, network_id, etc. will be added later
# }

# -------------------------------------------------------
# Future modules (create under modules/ when ready)
# - modules/databricks_workspace
# - modules/unity_catalog
# - modules/s3_data_lake
# - modules/iam
# -------------------------------------------------------
