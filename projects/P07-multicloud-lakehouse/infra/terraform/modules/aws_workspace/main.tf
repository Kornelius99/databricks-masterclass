terraform {
  required_providers {
    aws        = { source = "hashicorp/aws", version = "~> 5.70" }
    databricks = { source = "databricks/databricks", version = "~> 1.60", configuration_aliases = [databricks.account] }
  }
}

locals {
  buckets = { landing = "${var.prefix}-landing-${var.region}", lakehouse = "${var.prefix}-lakehouse-${var.region}" }
}

resource "aws_s3_bucket" "this" {
  for_each = local.buckets
  bucket   = each.value
  tags     = var.tags
}

resource "aws_s3_bucket_public_access_block" "this" {
  for_each                = aws_s3_bucket.this
  bucket                  = each.value.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "this" {
  for_each = aws_s3_bucket.this
  bucket   = each.value.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
    }
  }
}

resource "aws_s3_bucket_versioning" "this" {
  for_each = aws_s3_bucket.this
  bucket   = each.value.id
  versioning_configuration {
    status = "Enabled"
  }
}

# Role Unity Catalog assumes. Trust: the Databricks UC master role, limited by the account's external id.
data "aws_iam_policy_document" "uc_trust" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "AWS"
      identifiers = ["arn:aws:iam::414351767826:role/unity-catalog-prod-UCMasterRole-14S5ZJVKOTYTL"]
    }
    condition {
      test     = "StringEquals"
      variable = "sts:ExternalId"
      values   = [var.databricks_account_id]
    }
  }
}

resource "aws_iam_role" "uc" {
  name               = "${var.prefix}-uc-access"
  assume_role_policy = data.aws_iam_policy_document.uc_trust.json
  tags               = var.tags
}

data "aws_iam_policy_document" "uc_s3" {
  statement {
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket", "s3:GetBucketLocation"]
    resources = flatten([for b in aws_s3_bucket.this : [b.arn, "${b.arn}/*"]])
  }
}

resource "aws_iam_role_policy" "uc_s3" {
  name   = "s3-lakehouse"
  role   = aws_iam_role.uc.id
  policy = data.aws_iam_policy_document.uc_s3.json
}

# Workspace (account-level API). Network and credentials are kept minimal here; production adds customer-managed VPC and PrivateLink.
resource "databricks_mws_credentials" "this" {
  provider         = databricks.account
  credentials_name = "${var.prefix}-creds"
  role_arn         = var.cross_account_role_arn
}

resource "databricks_mws_storage_configurations" "this" {
  provider                   = databricks.account
  account_id                 = var.databricks_account_id
  storage_configuration_name = "${var.prefix}-root"
  bucket_name                = var.root_bucket_name
}

resource "databricks_mws_workspaces" "this" {
  provider                 = databricks.account
  account_id               = var.databricks_account_id
  workspace_name           = var.prefix
  aws_region               = var.region
  credentials_id           = databricks_mws_credentials.this.credentials_id
  storage_configuration_id = databricks_mws_storage_configurations.this.storage_configuration_id
}
