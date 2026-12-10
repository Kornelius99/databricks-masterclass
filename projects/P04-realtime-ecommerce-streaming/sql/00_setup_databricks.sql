-- Run once (Databricks Free Edition works).
CREATE SCHEMA IF NOT EXISTS workspace.shop;
CREATE VOLUME IF NOT EXISTS workspace.shop.landing;       -- files arrive in /Volumes/workspace/shop/landing/events/
CREATE VOLUME IF NOT EXISTS workspace.shop.checkpoints;   -- one folder per streaming query; never share or delete while running
-- Simulate arrival: run `python -m orders_rt.generate --deliver 3` locally and upload the new files, or copy from a notebook:
--   dbutils.fs.cp("/Volumes/workspace/shop/landing/outbox/events_20261127T1010.json", "/Volumes/workspace/shop/landing/events/")
