# Cloud-neutral Unity Catalog setup. The only cloud-specific part is the storage credential's identity.
terraform {
  required_providers {
    databricks = { source = "databricks/databricks", version = "~> 1.60" }
  }
}

resource "databricks_storage_credential" "this" {
  name    = "${var.prefix}-lake-cred"
  comment = "Managed by Terraform"

  dynamic "azure_managed_identity" {
    for_each = var.cloud == "azure" ? [1] : []
    content {
      access_connector_id = var.azure_access_connector_id
    }
  }
  dynamic "aws_iam_role" {
    for_each = var.cloud == "aws" ? [1] : []
    content {
      role_arn = var.aws_role_arn
    }
  }
  dynamic "databricks_gcp_service_account" {
    for_each = var.cloud == "gcp" ? [1] : []
    content {}
  }
}

resource "databricks_external_location" "lake" {
  name            = "${var.prefix}-lake"
  url             = var.storage_root
  credential_name = databricks_storage_credential.this.id
  comment         = "Managed tables for ${var.catalog_name}"
}

resource "databricks_external_location" "landing" {
  name            = "${var.prefix}-landing"
  url             = var.landing_root
  credential_name = databricks_storage_credential.this.id
  read_only       = true
  comment         = "Raw files from devices; the platform only reads them"
}

resource "databricks_catalog" "this" {
  name         = var.catalog_name
  storage_root = var.storage_root
  comment      = "Fleet telemetry (${var.cloud}, ${var.region})"
  depends_on   = [databricks_external_location.lake]
}

resource "databricks_schema" "telemetry" {
  catalog_name = databricks_catalog.this.name
  name         = "telemetry"
}

resource "databricks_volume" "landing" {
  name             = "landing"
  catalog_name     = databricks_catalog.this.name
  schema_name      = databricks_schema.telemetry.name
  volume_type      = "EXTERNAL"
  storage_location = var.landing_root
}

resource "databricks_service_principal" "jobs" {
  display_name = "${var.prefix}-jobs"
}

resource "databricks_grants" "catalog" {
  catalog = databricks_catalog.this.name
  grant {
    principal  = var.engineers_group
    privileges = ["USE_CATALOG", "CREATE_SCHEMA"]
  }
  grant {
    principal  = var.analysts_group
    privileges = ["USE_CATALOG"]
  }
  grant {
    principal  = databricks_service_principal.jobs.application_id
    privileges = ["USE_CATALOG"]
  }
}

resource "databricks_grants" "schema" {
  schema = "${databricks_catalog.this.name}.${databricks_schema.telemetry.name}"
  grant {
    principal  = var.engineers_group
    privileges = ["USE_SCHEMA", "SELECT", "MODIFY", "CREATE_TABLE"]
  }
  grant {
    principal  = var.analysts_group
    privileges = ["USE_SCHEMA", "SELECT"]
  }
  grant {
    principal  = databricks_service_principal.jobs.application_id
    privileges = ["USE_SCHEMA", "SELECT", "MODIFY", "CREATE_TABLE"]
  }
}
