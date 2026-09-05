variable "project" {
  description = "Name prefix shared with the AWS module"
  type        = string
  default     = "atlas-market"
}

variable "aws_account_id" {
  description = "AWS account that owns the S3 bucket and the Snowflake IAM role"
  type        = string
  default     = "879381285271"
}

variable "s3_bucket" {
  description = "Bucket the storage integration is allowed to read"
  type        = string
  default     = "atlas-market"
}

variable "environments" {
  description = "One database per environment; key is the suffix, value is the S3 prefix"
  type        = map(string)
  default = {
    DEV  = "dev/ingestion/"
    PROD = "prod/ingestion/"
  }
}

variable "admin_user" {
  description = "Existing human user that gets the ATLAS role"
  type        = string
  default     = "LUCASSWOLFF"
}

variable "airflow_rsa_public_key" {
  description = "Public key (PEM body without header/footer) for the AIRFLOW service user; leave null to skip creating it"
  type        = string
  default     = null
}

variable "dbt_rsa_public_key" {
  description = "Public key (PEM body without header/footer) for the DBT service user; leave null to skip creating it"
  type        = string
  default     = null
}