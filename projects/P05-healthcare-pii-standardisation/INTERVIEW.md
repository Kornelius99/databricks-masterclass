# P05 interview kit: healthcare PII and standardisation

## The two-minute story
> "After a hospital merger I built the pipeline that brings two hospitals into one model. They disagreed on every format: names,
> dates, gender codes, phone formats, department codes, diagnosis codes. I standardised all of it in silver and quarantined anything
> I couldn't map, like an unknown ward code, instead of guessing. Then I matched patients across hospitals: first on national id, and
> where it was missing, on name plus date of birth, but only when there was exactly one candidate, because a wrong merge in healthcare
> is worse than a missed one. That matching mattered: half of the 30-day readmissions happened at the other hospital and were invisible before.
> For privacy, the patient key is a hash with a secret pepper from a secret scope, gold has no personal data and a test scans every value,
> published numbers suppress groups under five, Unity Catalog masks and row filters protect the restricted tables, and an erasure request
> deletes the patient everywhere including bronze, then vacuums so time travel can't bring them back."

## CV bullets
- Unified patient and encounter data from two hospitals (different ids, formats and code sets) into one standard model on Databricks; quarantined unmappable records with reasons.
- Built deterministic patient matching (national id, then unique name + date of birth) that revealed 50% of 30-day readmissions happened at the other hospital.
- Designed privacy controls: peppered keys from a secret scope, de-identified gold verified by an automated PII scan, small-cell suppression, Unity Catalog column masks and row filters, and right-to-erasure with VACUUM.

## Questions you'll get

**Hashing vs encryption vs tokenisation for PII?**
Hashing is one-way: good for a join key nobody needs to reverse. A plain hash of a national id can be rebuilt by anyone who knows
the id, so I add a secret pepper. Encryption is reversible with a key: use it when the value must be read back. Tokenisation swaps
the value for a random token stored in a vault table: reversible through a controlled process and nothing to brute-force. I'd use tokenisation if clinicians need to re-identify from analytics.

**Where does the pepper live, and what if it leaks or changes?**
In a Databricks secret scope, read with `dbutils.secrets.get`; locally from an environment variable, and the code refuses to run without
it. If it changes, every patient gets a new key, so it's treated like a long-lived key: rotation is a planned migration with an old-to-new key map.

**How does the matching avoid merging two different people?**
Rule one is exact national id. Rule two (no national id) requires first name, last name and date of birth, and exactly one candidate.
I planted two people with the same name but a different birth date; they stay separate and a test checks it. Fuzzy matches would go to a human review queue, never straight into the golden record.

**Delete a patient from a Delta table. Are they really gone?**
Not after DELETE alone: the old Parquet files are still there and time travel can read them. You have to VACUUM past the retention
period. And you must delete from bronze too, because raw copies are personal data. My erase function deletes by key in silver, by
source id in bronze, rebuilds gold, vacuums every table, and logs the request without storing any personal data. The test then reads the old version and shows it's gone.

**What's small-cell suppression?**
If a department had two readmissions in a month, publishing that can identify people. Any cell under a threshold (5 here) is set to
NULL with a `suppressed` flag in the published table. Internal analysts with the right grant see the full table.

**Column mask vs row filter vs a view?**
A mask is a SQL function attached to a column: everyone queries the same table and sees what their group allows. A row filter does the
same for rows, here per hospital. Views work too, but people end up with access to the base table, and masks travel with the table into every query, notebook and dashboard.

**How do you prove gold has no PII?**
Two checks: no column with a PII name, and a scan of every string value for national id, email and phone patterns. The first version
of my scan flagged a SHA-256 hash because it contained "0560387516"; I fixed it by requiring the match not to sit inside a hex string. Good story about testing your tests.
