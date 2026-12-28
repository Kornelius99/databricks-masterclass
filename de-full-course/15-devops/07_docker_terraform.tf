# DevOps for Data Engineering · Module 7: Containers and infrastructure as code: Docker and Terraform for data platforms
# The code from the video, in the order it is shown.

# ---- Terraform: the ShopFlow data lake
# (shown, not run) Shown in the video, not run.
# resource "azurerm_resource_group" "data" {
#   name     = "rg-shopflow-${var.env}"
#   location = var.location
# }
# 
# resource "azurerm_storage_account" "lake" {
#   name                          = "stshopflow${var.env}"
#   resource_group_name           = azurerm_resource_group.data.name
#   location                      = azurerm_resource_group.data.location
#   account_tier                  = "Standard"
#   account_replication_type      = var.env == "prod" ? "ZRS" : "LRS"
#   is_hns_enabled                = true          # ADLS Gen2
#   public_network_access_enabled = false
#   min_tls_version               = "TLS1_2"
# }
# 
# resource "azurerm_storage_container" "zones" {
#   for_each           = toset(["landing", "bronze", "silver", "gold"])
#   name               = each.key
#   storage_account_id = azurerm_storage_account.lake.id
# }

# ---- Variables and remote state
# (shown, not run) Shown in the video, not run.
# # variables.tf
# variable "env"      { type = string }                 # dev | test | prod
# variable "location" {
#   type    = string
#   default = "uksouth"
# }
# 
# # envs/prod.tfvars
# env = "prod"
# 
# # backend.tf: state lives in a locked, versioned remote store, never in Git
# terraform {
#   backend "azurerm" {
#     resource_group_name  = "rg-tfstate"
#     storage_account_name = "sttfstateshopflow"
#     container_name       = "tfstate"
#     key                  = "shopflow.prod.tfstate"
#   }
# }

