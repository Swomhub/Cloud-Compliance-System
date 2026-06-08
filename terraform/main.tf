terraform {
  required_version = ">= 1.0.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region
}

# ─── AWS S3 Bucket Creation ──────────────────────────────────────────────────
resource "aws_s3_bucket" "compliance_bucket" {
  bucket        = var.bucket_name
  force_destroy = true # Allows easy cleanup of logs during testing

  tags = {
    Name        = "CloudGuard AI Compliance Storage"
    Environment = "Production"
    Pipeline    = "Databricks-PySpark"
  }
}

# ─── Block S3 Public Access (Security Hardening) ─────────────────────────────
resource "aws_s3_bucket_public_access_block" "block_public" {
  bucket = aws_s3_bucket.compliance_bucket.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# ─── S3 Folder Prefix Keys (Input and Output) ────────────────────────────────
resource "aws_s3_object" "input_folder" {
  bucket = aws_s3_bucket.compliance_bucket.id
  key    = "input/"
  source = "/dev/null" # Creates an empty folder placeholder
}

resource "aws_s3_object" "output_folder" {
  bucket = aws_s3_bucket.compliance_bucket.id
  key    = "output/"
  source = "/dev/null" # Creates an empty folder placeholder
}

# ─── IAM Policy for Databricks PySpark Access ─────────────────────────────────
# Grants complete read/write access specifically limited to this S3 bucket
resource "aws_iam_policy" "databricks_s3_policy" {
  name        = "CloudGuardDatabricksS3Policy"
  description = "IAM Policy for Databricks Spark cluster to read and write compliance logs."

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:ListBucket",
          "s3:GetBucketLocation"
        ]
        Resource = [aws_s3_bucket.compliance_bucket.arn]
      },
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject",
          "s3:DeleteObject",
          "s3:PutObjectAcl"
        ]
        Resource = ["${aws_s3_bucket.compliance_bucket.arn}/*"]
      }
    ]
  })
}

# ─── IAM Role for Databricks Cluster Instance Profile ───────────────────────
resource "aws_iam_role" "databricks_role" {
  name = "CloudGuardDatabricksS3Role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Service = "ec2.amazonaws.com"
        }
        Action = "sts:AssumeRole"
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "databricks_attach" {
  role       = aws_iam_role.databricks_role.name
  policy_arn = aws_iam_policy.databricks_s3_policy.arn
}

# ─── IAM User for Dashboard Backend API (Least Privilege) ───────────────────
# Only grants read permissions for S3 output and write permission to input (to upload logs)
resource "aws_iam_user" "dashboard_user" {
  name = "cloudguard-dashboard-service-user"

  tags = {
    Role = "API-Dashboard-Connector"
  }
}

resource "aws_iam_policy" "dashboard_policy" {
  name        = "CloudGuardDashboardS3Policy"
  description = "Restricted IAM Policy for local dashboard server S3 integrations."

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:ListBucket"
        ]
        Resource = [aws_s3_bucket.compliance_bucket.arn]
      },
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject"
        ]
        Resource = ["${aws_s3_bucket.compliance_bucket.arn}/output/*"]
      },
      {
        Effect = "Allow"
        Action = [
          "s3:PutObject",
          "s3:PutObjectAcl"
        ]
        Resource = ["${aws_s3_bucket.compliance_bucket.arn}/input/*"]
      }
    ]
  })
}

resource "aws_iam_user_policy_attachment" "dashboard_attach" {
  user       = aws_iam_user.dashboard_user.name
  policy_arn = aws_iam_policy.dashboard_policy.arn
}

# ─── Output Variables ────────────────────────────────────────────────────────
output "s3_bucket_name" {
  value       = aws_s3_bucket.compliance_bucket.id
  description = "The globally unique name of the created S3 Bucket."
}

output "databricks_iam_role_arn" {
  value       = aws_iam_role.databricks_role.arn
  description = "The ARN of the IAM Role to attach to your Databricks Cluster Instance Profile."
}
