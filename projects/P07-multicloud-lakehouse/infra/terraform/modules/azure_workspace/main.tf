terraform {
  required_providers {
    azurerm = { source = "hashicorp/azurerm", version = "~> 4.10" }
  }
}

resource "azurerm_resource_group" "this" {
  name     = "rg-${var.prefix}"
  location = var.region
  tags     = var.tags
}

resource "azurerm_storage_account" "lake" {
  name                            = var.storage_account_name
  resource_group_name             = azurerm_resource_group.this.name
  location                        = var.region
  account_tier                    = "Standard"
  account_replication_type        = "ZRS"
  account_kind                    = "StorageV2"
  is_hns_enabled                  = true # ADLS Gen2
  min_tls_version                 = "TLS1_2"
  https_traffic_only_enabled      = true
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false # identities only, no account keys
  tags                            = var.tags
}

resource "azurerm_storage_container" "this" {
  for_each              = toset(["landing", "lakehouse"])
  name                  = each.key
  storage_account_id    = azurerm_storage_account.lake.id
  container_access_type = "private"
}

resource "azurerm_databricks_access_connector" "uc" {
  name                = "ac-${var.prefix}"
  resource_group_name = azurerm_resource_group.this.name
  location            = var.region
  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_role_assignment" "uc_storage" {
  scope                = azurerm_storage_account.lake.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_databricks_access_connector.uc.identity[0].principal_id
}

resource "azurerm_databricks_workspace" "this" {
  name                        = "dbw-${var.prefix}"
  resource_group_name         = azurerm_resource_group.this.name
  location                    = var.region
  sku                         = "premium" # Unity Catalog needs premium
  managed_resource_group_name = "rg-${var.prefix}-managed"
  tags                        = var.tags
}
