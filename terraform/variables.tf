variable "aws_region" {
  type        = string
  description = "The target AWS Region for provisioning the compliance resources."
  default     = "us-east-1"
}

variable "bucket_name" {
  type        = string
  description = "The name of the AWS S3 Bucket that stores the raw log inputs and processed metrics."
  default     = "cloudguard-compliance-logs-dataset"
}
