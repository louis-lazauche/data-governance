# CTP 4 - Privacy, security & access control (Louis)

Database: `shopfast-db` (PostgreSQL 16, Docker) after `00_setup_analytics.sql`. Python 3.12 venv of the shopfast-kit (Presidio 2.2.366, spaCy `en_core_web_sm`).

| # | Deliverable | File(s) |
|---|---|---|
| 1 | Classification matrix (16 columns) | `classification_matrix.csv` |
| 2 | Presidio scan + redaction + precision note (20 DATE_TIME + 20 PERSON checked) | `presidio_scan.py`, `support_tickets_redacted.csv`, `precision_note.md` |
| 3 | Access policy + test output - **ALL TESTS PASS (9/9)** | `rbac.sql`, `test_access_output.txt` |
| 4 | Pseudonymisation / k-anonymity + "anonymous enough" note | `pseudo_kanon.py`, `pseudo_kanon_output.txt`, `export_k5.csv`, `anonymous_enough.md` |
| 5 | Erasure of customer 10423 (2 accounts: 10423 + 11233) + runbook + 2 RoPA lines | `erase_10423.sql`, `erase_10423_output.txt`, `erase_10423_presidio_rescan.txt`, `erasure_runbook.md`, `ropa.csv` |
| 6 | Retention policy | `retention_policy.md` |

`pii_findings.csv` and `precision_sample.csv` (raw findings, they contain the PII itself) are kept locally and **not pushed**, on purpose.

## test_access.py

```
PASS  ana     Analyst reads masked customers                          -> (1233,)
PASS  ana     Analyst cannot read real emails                         -> permission denied for table customers
PASS  ana     Analyst cannot read raw data                            -> permission denied for schema raw
PASS  mkt     Marketing reads its audience                            -> (838,)
PASS  mkt     Marketing cannot read orders                            -> permission denied for table orders
PASS  ds      Data science reads pseudonymised features               -> (1233,)
PASS  ds      Data science has no customer view                       -> permission denied for view v_customers_masked
PASS  sup_fr  Support FR query runs... ...but sees 0 non-French customers (RLS) -> (0,)
PASS  sup_fr  Support FR cannot read emails                           -> permission denied for table customers

ACCESS POLICY: ALL TESTS PASS
```

## Choices

- **Access policy:** grants go to 4 job roles only (`analyst`, `marketing`, `data_science`, `support_fr`); people get a membership. `raw` is closed to `PUBLIC`. Analysts: masked view (initial, `c***@orange.fr`, birth decade) + orders. Marketing: consented customers, 5 columns, no orders. Data science: salted-hash id + order features. Support FR: column-level GRANT (5 columns, no email) + row-level security `country_code = 'FR'`. The views run with the owner's rights, so RLS does not cut the other roles' views.
- **What an analyst still learns about Camille (10423)** through the masked view: `C.`, `c***@orange.fr`, FR, gold tier, born in the 1990s, consented to marketing, and through `analytics.orders` her 7 orders (1 785,47 EUR) with dates. The email domain + country + decade + tier + order history is a strong quasi-identifier: masking is pseudonymisation, not anonymisation — analysts still handle personal data.
- **Presidio:** DATE_TIME precision 25 %, PERSON 85 %; tuned per column with custom recognizers (birth date, BE/ES phones, signature names, street addresses): 1011 -> 578 findings, no PII left in a manual check of the redacted file.
- **k-anonymity:** postal code + birth year + tier = 91 % unique rows. Country + decade + tier and suppression of groups k < 5 -> 1042 rows kept (12 % lost), min k = 5.
- **Erasure:** two accounts found (same email/phone/birth date, `camille ROUSSEAU` written differently). One transaction, 9 log lines in `governance.erasure_log` with request id / table / action / rows only - verified: 0 PII in the log. Orders and payment amounts kept 10 years (accounting), card digits removed, customer rows anonymised, tickets and marketing row deleted, email hash put on a suppression list. Copies outside the database (source CSVs, dbt DuckDB, OpenRefine, `customers_clean.csv` of CTP 2 in this repo) are listed as open actions A1-A5 in the runbook.
