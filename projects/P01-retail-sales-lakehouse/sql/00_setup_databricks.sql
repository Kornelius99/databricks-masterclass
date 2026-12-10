-- Run once on Databricks (Free Edition works). Creates the schema and a volume for the landing files.
CREATE SCHEMA IF NOT EXISTS workspace.retail;
CREATE VOLUME IF NOT EXISTS workspace.retail.landing;
-- Upload the generated landing/ folder into /Volumes/workspace/retail/landing/
