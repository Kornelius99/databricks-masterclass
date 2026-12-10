# P08 in an interview

## Two-minute story

"An insurer had five groups reading claims data, and the rules lived in people's heads and in hand-run `GRANT` statements. Analysts could see national IDs, and nobody could answer the auditor's question *who looked at this customer's data?*

I put the whole access model in one YAML policy: groups, four classifications, masks, row filters and retention. The policy is validated, then compiled into Unity Catalog SQL: tags, grants, column masks and a region row filter driven by a user-attribute table. The same mask SQL is used by a local reader, so I could test the semantics on a laptop: an adjuster sees 637 north claims and a masked ID, an analyst sees initials and rounded amounts, the auditor gets aggregates only, and a user without groups is denied.

Then I added the controls auditors ask for: an access log with anomaly detection (it flagged an analyst's 40 night-time exports), an access review that recommends revoking unused grants, a PII scanner that found 38 emails and 46 national IDs pasted into a free-text notes field we had classed as internal, and retention that deletes 7-year-old claims and vacuums them. Nineteen tests cover it, including one that fails if anybody hand-edits the compiled SQL."

## CV bullets

- Designed **policy-as-code governance** for an insurance claims platform: one YAML policy compiled to Unity Catalog tags, grants, column masks and attribute-based row filters (51 statements, 0 hand-written grants).
- Built a **PII scanner** that found 84 personal identifiers in a free-text field classified as internal; reclassified it and made the scan a failing step of the nightly job.
- Implemented **audit analytics** (off-hours access, denials, 5× volume spikes) and a **least-privilege access review** on the access log and `system.access.audit`.
- Automated **retention** (DELETE + VACUUM, logged) for 7-year and 10-year rules; 651 expired claims removed in the first run.

## Questions and answers

**1. Column mask vs. a view: which do you use?**
A mask is attached to the table, so every query path (SQL, notebooks, BI, Spark) gets it and nobody can query around it. A view only protects people who are forced to use the view and you end up with one view per audience. I use masks and row filters on the governed table, and views only for convenience shapes.

**2. How does the row filter know a user's region?**
`is_account_group_member` handles the exempt groups; for the rest the function does `EXISTS (SELECT 1 FROM user_attributes WHERE user_name = current_user() AND value = region)`. The attribute table is fed from the identity provider and only the platform can write it: if readers could write it they could give themselves a region.

**3. What happens if someone has no region?**
They are denied. The dangerous bug is the opposite: a filter written as `region = coalesce(attr, region)` shows everything. I have a test for exactly that case.

**4. Why classifications instead of per-column rules?**
Reviewability. Four classes × five groups is a table a compliance officer can sign. Per-column rules multiply and drift. Columns pick a class; the class decides who sees what.

**5. How do you stop people changing grants by hand?**
Prod runs as a service principal that owns the grants; humans don't have `MANAGE`. The compiled SQL is in the repo, a test fails if it differs from the policy, and an audit query lists permission changes by anyone other than the CI principal.

**6. How do you find PII you don't know about?**
Sample each string column and run patterns (email, ID, phone). Flag hits in public/internal columns and any column without a classification. Free text always gets flagged eventually: people paste anything into it, which is why notes is restricted.

**7. Right to erasure / retention in Delta?**
`DELETE` only writes new files; the old ones remain for time travel. You need `VACUUM` after the retention window (default 7 days) for the data to be physically gone, and you log what you deleted. Also consider downstream copies: lineage tells you where the column went.

**8. Where do you get the audit trail on Databricks?**
`system.access.audit` for reads, denials and permission changes; `system.access.column_lineage` for where data flows; `information_schema.column_tags` and `column_masks` to check every sensitive column is masked. `sql/03_audit_queries.sql` has the queries.

**9. How would you detect data exfiltration?**
Baseline per user (reads per day), flag days far above it, flag sensitive reads outside business hours, and flag repeated denials. Real systems add rows returned and destinations; the point is a reviewed list every morning, not a perfect model.

**10. What's least privilege in practice?**
Grant to groups, never users; SELECT not ALL PRIVILEGES; review grants against usage and revoke what hasn't been used in 90 days. Here `data_engineers` on `silver_customers` was unused and flagged.

**11. Masks and performance?**
Masks run per row, so keep them simple SQL (no Python UDFs) and don't filter on masked columns. Row filters push down like a predicate; keep the attribute table small.

**12. ABAC vs RBAC?**
RBAC: groups get grants. ABAC: rules on tags and user attributes (e.g. any column tagged `restricted` is masked unless the user is in fraud). This project is RBAC for grants plus attribute-based rows; Unity Catalog's tag-based ABAC policies are the natural next step, and the classification tags are already in place for it.
