output "aws_region" {
  description = "AWS region being used"
  value       = var.aws_region
}

output "environment" {
  description = "Current environment"
  value       = var.environment
}

output "data_lake_bucket_name" {
  description = "Name of the S3 data lake bucket"
  value       = aws_s3_bucket.data_lake.bucket
}

output "data_lake_bucket_arn" {
  description = "ARN of the S3 data lake bucket"
  value       = aws_s3_bucket.data_lake.arn
}

output "data_lake_folder_prefixes" {
  description = "Data lake folder prefixes created in the bucket"
  value       = keys(aws_s3_object.data_lake_folders)
}

# output "databricks_workspace_url" {
#   description = "Databricks workspace URL"
#   value       = databricks_mws_workspaces.this.workspace_url
# }
