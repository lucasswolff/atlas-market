variable "aws_region" {
  description = "AWS region for all resources"
  type        = string
  default     = "us-east-1"
}

variable "aws_profile" {
  description = "Local AWS CLI profile used to authenticate"
  type        = string
  default     = "atlas-admin"
}

variable "project" {
  description = "Name prefix for resources"
  type        = string
  default     = "atlas-market"
}

variable "s3_bucket" {
  description = "Bucket the ingestion pipelines read and write"
  type        = string
  default     = "atlas-market"
}

variable "task_subnet_azs" {
  description = "AZs whose default subnets can run Fargate tasks"
  type        = list(string)
  default     = ["us-east-1a", "us-east-1b"]
}
