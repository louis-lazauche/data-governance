# ShopFast — Data Quality Policy (1 page)

**Version** 1.0 · **Owner** Chief Data Officer · **Approved by the Data Council on** 2 Dec 2026 (draft for approval) · **Review** every 12 months

## 1. Purpose
In November 2026 the payment team started sending amounts in cents instead of euros. Revenue was ×100 in three reports, and nothing stopped it before the Finance team saw it. This policy makes data quality a shared, measured duty, so that bad data is **blocked at the source** and not found by its users.

## 2. Scope
Year 1: **gold data**, i.e. the datasets behind a dashboard, a financial or legal report or an ML model: `payments`, `orders`, `order_items`, `customers`, `products` and their dbt models (`stg_*`, `fct_orders`, `dim_customers`). Silver/raw sandboxes and one-off analyses are out of scope (best effort), and will be added in year 2.

## 3. Principles (WHAT, not HOW)
- **Every gold dataset has a named owner and steward.** No owner, no gold.
- **The producer guarantees the data it sends** through a published data contract; consumers do not repair it downstream.
- **Data is tested before it is used**, and a failed critical test blocks the load (quarantine), not the dashboard.
- **Quality is measured and published**: a scorecard every month, with a trend and owners.
- **Changes are announced, not discovered**: a breaking change needs a new major version, a migration plan and the consumers' approval.

## 4. Standards (measurable rules that apply everywhere)
| Dimension | Standard | Threshold |
|---|---|---|
| Completeness | Mandatory fields (keys, dates, amounts, status) are filled | ≥ 99 % non-null per field and per load; 100 % for keys |
| Uniqueness | Primary keys (payment_id, order_id, customer_id) are unique; no duplicate customer for the same email | 100 % unique keys; duplicate customers < 1 % |
| Validity | Values match the contract: allowed lists (method, status, currency = EUR), ISO dates, amounts in **euros** 0 < x ≤ 2,000 and average 50–500 | 100 % of rows for allowed values and units; 0 critical rule failed |
| Timeliness | Gold loads are delivered before the SLA | Daily before 06:00 Europe/Paris on ≥ 95 % of days; latency ≤ 24 h |

## 5. Roles (RACI)
| Activity | Owner | Steward | Custodian | Data Council |
|---|---|---|---|---|
| Define rules and thresholds for a dataset | A | R | C | I |
| Write and run the tests / contract in CI | I | C | A/R | — |
| Fix a quality incident at the source | A/R | C | R | I (Sev 1) |
| Approve a breaking change (major version) | A (consumer owner) | C | I | I |
| Publish and review the monthly scorecard | I | R | C | A |

## 6. Incident handling
We use the severity table from CTP 2:
- **Sev 1:** wrong figures in a financial or legal report, or personal data exposed. Owner and CDO alerted **within 1 h**, load stopped, fixed or rolled back **within 24 h**, post-mortem within 5 days.
- **Sev 2:** a gold dashboard is wrong or late. Owner and steward alerted **within 4 h**, fixed **within 3 working days**.
- **Sev 3:** a minor or silver issue. Ticket in the backlog, fixed **within 2 weeks**.

Every incident is logged with its time-to-detect and time-to-fix, and these feed the KPIs.

## 7. Procedures (HOW — links)
- Data contracts and CI: `ctp/ctp5/<firstname>/payments.yaml`, workflow `data-contracts.yml` (lint → test → breaking), CODEOWNERS
- Quality suites: `ctp/ctp2/<firstname>/gx_orders.py`, `gx_payments.py`, `quality_scorecard.csv`; dbt tests in `_staging.yml` / `_marts.yml` (CTP 3)
- Catalog, owners, lineage: `ctp/ctp3/<firstname>/` · Access and retention: `ctp/ctp4/<firstname>/rbac.sql`, `retention_policy.md`
- KPIs: `ctp/ctp5/<firstname>/governance_kpis.csv` (computed by `compute_kpis.py`)

## 8. Exceptions and review
Only the **dataset owner together with the CDO** can grant an exception (for example a threshold relaxed during a migration). It is written in the contract or the scorecard with a reason and an end date, for **90 days maximum**, renewable once by the Data Council. The policy is reviewed every year and after any Sev 1 incident.
