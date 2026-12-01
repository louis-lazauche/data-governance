# ShopFast — Data Retention Policy (draft)

**Version:** 0.1 · **Owner:** Head of Data (data governance lead) · **Approved by DPO on:** pending (submitted 1 Dec 2026) · **Review:** every 12 months, or when a new system or legal rule appears

## 1. Purpose and scope
GDPR art. 5.1.e (*storage limitation*) says personal data is kept "no longer than necessary for the purposes" it was collected for. This policy fixes, for every category of ShopFast data, **how long** it is kept, **from which event** the clock starts, **why**, and **what happens at the end**. Keeping data "just in case" is not a reason.

It covers every place personal data of customers lives: the PostgreSQL database (`raw`, `analytics`, `governance` schemas), the dbt/DuckDB analytics file, CSV exports and OpenRefine projects, the helpdesk and email tools, backups and logs. Copies follow the rule of their source: an export may never live longer than the table it comes from.

## 2. Retention schedule
| Data category | Example tables | Retention period | Starts from | Legal or business reason | Action at the end (delete / anonymise / archive) |
|---|---|---|---|---|---|
| Customer account | raw.customers, analytics.customers | 3 years | Last activity of the customer (last order, login or contact) — or immediately on an erasure request | Contract (art. 6.1.b) while the customer is active; CNIL recommendation: 3 years after the end of the commercial relationship for prospecting | **Anonymise** (empty all personal columns, keep the id because orders reference it) — job `purge_inactive_customers` |
| Orders & invoices | raw.orders, raw.order_items, raw.payments | 10 years | End of the financial year of the order (31 Dec) | Legal obligation: accounting records (Code de commerce L123-22); tax audits (LPF L102 B, 6 years, covered). `card_last4`: 13 months (chargeback window), then removed | **Archive** after 3 years in a restricted schema (finance only), **delete** after 10 years. Card digits nulled after 13 months |
| Support tickets | raw.support_tickets | 3 years | Ticket closed | Contract + defence of legal claims (consumer complaints); free text contains bank details and birth dates, so not longer | **Delete**; a Presidio-redacted copy may be kept for analytics (no PII left, checked by re-scan) |
| Marketing lists | raw.marketing_campaign_export, v_marketing_audience | 3 years, or until consent is withdrawn | Last contact from the person (click, order, reply) | Consent (art. 6.1.a); CNIL: 3 years after the last contact | **Delete** the contact; the salted hash of the email stays in `governance.marketing_suppression` while the objection applies |
| Analytics aggregates | marts (fct_orders, dim_customers), exports | Aggregates with groups of k ≥ 5: no limit. Row-level marts: same as their source | Build date | Anonymous aggregates are no longer personal data (Ex 3); row-level marts inherit the source purpose | Rebuild from the sources (dbt build) so purged rows disappear; aggregates kept |
| Logs & backups | Postgres logs, application logs, nightly backups, `governance.erasure_log` | Backups 35 days (rotation); technical logs 6 months; access/audit logs 1 year; erasure log 10 years (no PII in it) | Creation of the backup / log line | Security (art. 32) and accountability (art. 5.2); CNIL recommends 6 months – 1 year for logs | Automatic **delete** by rotation; a restored backup must re-apply all erasures logged after its date |

## 3. Legal hold
A deletion is **suspended** for the data concerned (and only that data) when:
- a dispute or litigation with the customer is open or reasonably expected (chargeback, complaint to a consumer body, court case);
- a tax or accounting audit, or a CNIL inspection, is announced;
- a police or judicial request has been received.

**Who decides:** the DPO, on a request from Legal or Finance. Nobody else can stop a purge.
**How it is recorded:** a row in `governance.legal_hold` (hold id, scope = table + filter, reason, requested by, approved by DPO, start date, review date — **no personal data**, only ids). Purge jobs read this table and skip held rows, and every skip is logged. The hold is reviewed every 6 months and lifted by the DPO when the reason ends; the normal retention then applies immediately.

## 4. Roles (RACI)
| Activity | Head of Data (policy owner) | DPO | Data owners (Sales, Finance, Customer Service, Marketing) | Data engineer (custodian) | Data steward |
|---|---|---|---|---|---|
| Define retention periods | **A** | C | **R** (one line per category they own) | C | C |
| Approve the policy | I | **A/R** | C | I | I |
| Run the purge jobs (monthly) | I | I | I | **R** | C |
| Check the purge worked (queries, Presidio re-scan, sample) | I | **A** | I | C | **R** |
| Decide a legal hold | I | **A/R** | C | I | I |
| Review the policy yearly | **A/R** | C | C | I | C |

R = responsible (does it), A = accountable (signs off), C = consulted, I = informed.

## 5. Evidence
- `governance.purge_log` / `governance.erasure_log`: one line per job run and per table — date, job, table, action, rows affected, executed by. **Never** the content of the deleted rows.
- Verification queries saved with each run (count of rows older than the limit = 0) and the Presidio re-scan output for free-text tables.
- `governance.legal_hold` history (who held what, why, until when).
- Backup rotation report from the infrastructure team (oldest backup date ≤ 35 days).
- Yearly review minutes signed by the DPO; the RoPA retention column matches this schedule.
