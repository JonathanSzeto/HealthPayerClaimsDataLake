terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    databricks = {
      source  = "databricks/databricks"
      version = "~> 1.0"
    }
  }

  # Uncomment and configure once you have a remote backend (S3 + DynamoDB recommended)
  # backend "s3" {
  #   bucket         = "your-terraform-state-bucket"
  #   key            = "health-payer-claims-datalake/terraform.tfstate"
  #   region         = "us-east-1"
  #   dynamodb_table = "terraform-locks"
  #   encrypt        = true
  # }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "HealthPayerClaimsDataLake"
      Environment = var.environment
      ManagedBy   = "Terraform"
    }
  }
}

# Databricks provider will be configured once a workspace exists.
# For now this is a placeholder — it will be updated after the workspace is created.
provider "databricks" {
  # host  = var.databricks_host
  # token = var.databricks_token   # or use Databricks CLI auth / AWS IAM
}
