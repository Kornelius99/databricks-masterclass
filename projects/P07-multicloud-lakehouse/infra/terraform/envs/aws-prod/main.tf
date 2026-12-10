# AWS, Middle East (UAE), prod. Auth: an IAM role assumed via OIDC in CI; Databricks account via OAuth (service principal).
terraform {
  required_version = ">= 1.6"
  required_providers {
    aws        = { source = "hashicorp/aws", version = "~> 5.70" }
    databricks = { source = "databricks/databricks", version = "~> 1.60" }
  }
  backend "s3" {} # bucket, key, region, dynamodb_table in backend.hcl
}

provider "aws" {
  region = "me-central-1"
  default_tags {
    tags = { owner = "data-platform", env = "prod", data_class = "confidential" }
  }
}

provider "databricks" {
  alias      = "account"
  host       = "https://accounts.cloud.databricks.com"
  account_id = var.databricks_account_id
}

module "workspace" {
  source                 = "../../modules/aws_workspace"
  providers              = { databricks.account = databricks.account }
  prefix                 = "fleet-prod"
  region                 = "me-central-1"
  databricks_account_id  = var.databricks_account_id
  cross_account_role_arn = var.cross_account_role_arn
  root_bucket_name       = "fleet-prod-root-mec1"
}

provider "databricks" {
  host = module.workspace.workspace_url
}

module "unity_catalog" {
  source       = "../../modules/unity_catalog"
  cloud        = "aws"
  region       = "me-central-1"
  prefix       = "fleet-prod"
  catalog_name = "fleet_prod"
  storage_root = module.workspace.storage_root
  landing_root = module.workspace.landing_root
  aws_role_arn = module.workspace.uc_role_arn
}

output "workspace_url" {
  description = "Put this in deploy/databricks.yml (aws_prod target)"
  value       = module.workspace.workspace_url
}
