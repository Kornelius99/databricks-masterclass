-- Run once. Then create the secret (CLI, never in a notebook cell you might share):
--   databricks secrets create-scope healthcare
--   databricks secrets put-secret healthcare pii_pepper        <- paste a long random value, keep it forever:
--                                                                 a new pepper gives every patient a new key
CREATE SCHEMA IF NOT EXISTS workspace.health;
CREATE VOLUME IF NOT EXISTS workspace.health.landing;
