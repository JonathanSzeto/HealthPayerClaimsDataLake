variable "aws_region" {
  description = "AWS region for the data lake resources"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "dev"
}

variable "project_name" {
  description = "Project name used for resource naming"
  type        = string
  default     = "health-payer-claims"
}

variable "databricks_account_id" {
  description = "Databricks account ID (E2). Leave empty until you have an account."
  type        = string
  default     = ""
  sensitive   = true
}

variable "databricks_host" {
  description = "Databricks workspace URL (e.g. https://dbc-xxxx.cloud.databricks.com). Populated after workspace creation."
  type        = string
  default     = ""
}

variable "tags" {
  description = "Additional tags to apply to all resources"
  type        = map(string)
  default     = {}
}
