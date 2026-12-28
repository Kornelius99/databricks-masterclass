-- Databricks Data Engineer Associate Exam Prep · Section 7: governance and security: Unity Catalog privileges, row filters, column masks, lineage, sharing
-- The code from the video, in the order it is shown.

-- ---- Grants, row filters, column masks
-- (shown, not run) Shown, not run: Unity Catalog needs a Databricks workspace.
-- GRANT USE CATALOG ON CATALOG prod TO `analysts`;
-- GRANT USE SCHEMA  ON SCHEMA prod.sales TO `analysts`;
-- GRANT SELECT      ON TABLE prod.sales.orders TO `analysts`;
-- 
-- CREATE FUNCTION prod.sales.region_filter(region STRING)
--   RETURN is_account_group_member('admins') OR region = 'EU';
-- ALTER TABLE prod.sales.orders SET ROW FILTER prod.sales.region_filter ON (region);
-- 
-- CREATE FUNCTION prod.sales.mask_email(email STRING)
--   RETURN CASE WHEN is_account_group_member('pii_readers') THEN email ELSE '***' END;
-- ALTER TABLE prod.sales.customers ALTER COLUMN email SET MASK prod.sales.mask_email;

