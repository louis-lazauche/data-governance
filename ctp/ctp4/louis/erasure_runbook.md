# Erasure runbook — request DSAR-2026-014 (Camille Rousseau)

**Received:** Tue 1 Dec 2026, 08:12 (email to privacy@shopfast.example)
**Deadline:** one month from receipt (GDPR art. 12.3) → **Fri 1 Jan 2027** (we answer the same week)
**Owner of the decision:** Sara Martin (Head of Sales, owner of the customer data)   **DPO informed on:** 1 Dec 2026   **Executed by (custodian):** Louis (data engineer, `shopfast_admin`)
**Steward (inventory):** Karim Benali (Analytics Engineer)

**Identity check:** the request comes from the email address registered on both accounts and gives the postal address held on file → identity reasonably verified (art. 12.6); no ID document needed.

## 1. Identify the person (all accounts!)
| System / table | How we searched | IDs found |
|---|---|---|
| raw.customers | `lower(trim(email)) = 'camille.rousseau@orange.fr'`, then `lower(first_name)='camille' AND lower(last_name)='rousseau'`, then phone normalised to digits (`612489327`) and birth date + postal code | **10423** (signup 2022-05-17) and **11233** (signup 2025-06-20, written `camille ROUSSEAU`) — same email, phone, birth date and address → same person, duplicate account |
| raw.support_tickets | by `customer_id` + full-text search on name, email, phone, street | 30421, 30422 (customer 10423). 30008 and 30268 also match "Camille" but belong to other customers (Camille Fouquet, Camille Pascal) → **not touched** |
| raw.marketing_campaign_export | by customer_id and by email | 1 row (10423, campaign spring_2026) |
| Files on the team's laptops | `grep -ri "camille.rousseau\|12 48 93 27"` over the project folders | see section 2 (CSV, dbt DuckDB, OpenRefine) |

## 2. Inventory of her data (use lineage from CTP 3 + your inventory from the CM 2 lab)
| Where | What | Action: DELETE / ANONYMISE / KEEP | Legal reason if kept | Rows |
|---|---|---|---|---|
| raw.customers | Name, email, phone, birth date, address, city, postal code, signup, consent, tier (2 accounts) | **ANONYMISE** — all personal columns set to NULL, consent = false; the empty row stays because kept orders reference the id | — (nothing personal left) | 2 |
| raw.orders | 9 orders 2025-02-15 → 2026-10-20 (date, status, channel, shipping country, amount) | **KEEP** | Accounting records, 10 years from the end of the financial year (Code de commerce L123-22) → until 31 Dec 2036 | 9 |
| raw.order_items | 15 order lines | **KEEP** | Same as orders | 15 |
| raw.payments | 9 payments (amount, date, method, status) + `card_last4` | **ANONYMISE** — `card_last4` removed, amounts kept | Amounts: accounting, 10 years. Card digits not needed (disputes go through the payment provider's reference) | 9 |
| raw.support_tickets | 2 tickets: erasure request + delivery address change (name, email, phone, street, birth date in agent notes) | **DELETE** | — (the request itself is archived in the DPO's DSAR file as proof of compliance, art. 5.2) | 2 |
| raw.marketing_campaign_export | email, first name, tier, campaign | **DELETE** + salted hash of the email added to `governance.marketing_suppression` so she is never re-imported (art. 21 objection) | Suppression list: legitimate interest / proof that the objection is respected | 1 (+1 hash) |
| analytics.* (Postgres) | `analytics.customers` 2 rows, `analytics.orders` 9 rows | customers **ANONYMISE** (same columns as raw), orders **KEEP** | Orders: accounting | 2 + 9 |
| analytics.* / dbt DuckDB file | `03_CTP3/shopfast_dbt/shopfast.duckdb`: `dim_customers` 2 rows, `fct_orders` 9 rows. dbt reads the source CSV files directly | **DELETE (rebuild)** — open action A2: after the source CSVs are fixed, `dbt build` | — | 2 + 9 |
| CSV files, exports, OpenRefine projects | `shopfast-kit/data/customers.csv`, `support_tickets.csv`, `marketing_campaign_export.csv` (load files of the database); `customers_clean.csv` (CTP 2 output) in 3 folders **including the group Git repo `ctp/ctp2/<firstname>/`**; OpenRefine project `2590527517481` | **DELETE** her rows — open actions A1, A3, A4 (see section 3) | — | ~10 copies |
| Backups and logs | Database volume `shopfast_pgdata` (no separate backup in the training setup); in production: nightly backups kept 35 days, Postgres logs 6 months | **KEEP until expiry, not restored** — backups cannot be edited; they expire by rotation within 35 days. If a backup is restored before that, `erase_10423.sql` is re-run immediately (it is idempotent) | Technical impossibility to edit a backup; documented expiry (CNIL guidance) | — |

## 3. Execution (SQL file name, date, who)
- **File:** `erase_10423.sql` — one transaction (`BEGIN … COMMIT`): suppression list → marketing delete → tickets delete → payments anonymise → orders/items keep (logged) → customers anonymise → analytics.
- **Run:** 1 Dec 2026 13:15 by `shopfast_admin` (Louis): `Get-Content erase_10423.sql | docker exec -i shopfast-db psql -U shopfast_admin -d shopfast -v ON_ERROR_STOP=1`
- **Log:** `governance.erasure_log` — 9 lines, each with request id, table, action, row count, legal reason, user and timestamp. **No name, email, phone or customer id is written in the log**; the link request → accounts exists only in this runbook (DPO file, restricted).

| table_name | action | rows |
|---|---|---|
| governance.marketing_suppression | SUPPRESS | 1 |
| raw.marketing_campaign_export | DELETE | 1 |
| raw.support_tickets | DELETE | 2 |
| raw.payments | ANONYMISE | 9 |
| raw.orders | KEEP | 9 |
| raw.order_items | KEEP | 15 |
| raw.customers | ANONYMISE | 2 |
| analytics.customers | ANONYMISE | 2 |
| analytics.orders | KEEP | 9 |

**Open actions outside the database** (files are not covered by the SQL transaction):
| # | Action | Owner | Due |
|---|---|---|---|
| A1 | Remove accounts 10423/11233 from the source CSV files (`customers.csv`, `support_tickets.csv`, `marketing_campaign_export.csv`) — otherwise a database reset (`docker compose down -v`) brings her back. Until done: re-run `erase_10423.sql` after every reset | Custodian | 4 Dec 2026 |
| A2 | Rebuild the dbt DuckDB file (`dbt build`) once A1 is done; check `dim_customers` has no row for her | Analytics Engineer | 4 Dec 2026 |
| A3 | Remove her 2 rows from `customers_clean.csv` (CTP 2) in every folder **and from the Git history** of the group repo (a new commit is not enough: `git filter-repo`/BFG, then force-push and ask everyone to re-clone) | Custodian + repo owner | 8 Dec 2026 |
| A4 | Delete OpenRefine project `2590527517481` (it holds a copy of the customers file) or re-import from the cleaned CSV | Steward | 4 Dec 2026 |
| A5 | Tell the email tool / marketing platform to delete the contact and add her to its own unsubscribe list | Marketing owner | 2 Dec 2026 |

## 4. Verification (queries proving nothing is left, Presidio re-scan)
Output of the verification block at the end of `erase_10423.sql` (`erase_10423_output.txt`):

| check | count |
|---|---|
| customers still identifiable (email, name, phone digits, birth date + postal code) | 0 |
| analytics.customers identifiable | 0 |
| marketing export rows | 0 |
| support tickets (by id or by her name/email/phone/street in the text) | 0 |
| card numbers left on her payments | 0 |
| PII in erasure_log (name, email, ids, phone searched in every column) | 0 |

**Presidio re-scan** (`erase_10423_presidio_rescan.txt`): `raw.support_tickets` exported from the database after the erasure (420 tickets = 422 − 2), scanned with the tuned analyzer → *No PII found in tickets 30421,30422*; `grep` for her email/phone/street in the export → 0.
**Access tests** re-run after the erasure: ALL TESTS PASS.

## 5. Answer to the customer (5 lines: what was deleted, what is kept and why, until when)
> Dear Ms Rousseau, we have handled your request of 1 December 2026 (ref. DSAR-2026-014). We found two customer accounts in your name and closed both: your name, email, phone number, address, date of birth, your two messages to customer service and your entry in our marketing list have been deleted, and you will no longer receive any promotional email.
> We must keep the accounting records of your 9 orders (date, amount, payment method — no card number) for 10 years under French commercial law (Code de commerce art. L123-22), until 31 December 2036; they are no longer linked to your name and are deleted after that date. We also keep a coded (hashed) version of your email solely so that it is never added to a marketing list again.
> Copies of our database in technical backups cannot be edited; they are overwritten automatically within 35 days and will not be restored with your data. A few working copies in internal files are being cleaned this week — we will confirm by email once this is complete.
> You can contact our DPO at privacy@shopfast.example, and you have the right to lodge a complaint with the CNIL (www.cnil.fr).
