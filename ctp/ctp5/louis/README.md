# CTP 5 - Data contracts, policies & metrics (Louis)

Tools: datacontract-cli 1.2.10 (ODCS v3.2.0, DuckDB engine) and pandas, from the shopfast-kit venv (Python 3.12). Commands are run from the `05_CTP5` folder, next to `shopfast-kit/` (the `history` server reads `../shopfast-kit/data/payments.csv`).

| # | Deliverable | File(s) |
|---|---|---|
| 1 | Payments contract - **lint valid, `history` passes (22 checks), `batch_2` fails** | `payments.yaml`, `lint_output.txt`, `test_history_output.txt`, `test_batch_2_output.txt` |
| 2 | Reply to the payments team + migration plan with versions and dates | `reply_to_payments_team.md`, `payments_v1_1_0.yaml`, `payments_v2_0_0.yaml`, `breaking_output.txt`, `migration_tests_output.txt` |
| 3 | Data quality policy (1 page) | `data_quality_policy.md` |
| 4 | 7 governance KPIs computed from the 6 snapshots | `governance_kpis.csv`, `compute_kpis.py` |
| 5 | Maturity assessment 18 Nov vs 2 Dec, with evidence | `maturity_assessment.csv` |

## Ex 1 - the contract catches the cents batch

```
$ datacontract lint payments.yaml                     -> Data contract is valid
$ datacontract test --server history payments.yaml    -> Data contract is valid. Ran 22 checks   (exit 0)
$ datacontract test --server batch_2 payments.yaml    -> Data contract is invalid               (exit 1)
1) amount No single payment above 2,000 EUR or <= 0: Actual 587, expected = 0
2) amount Average payment stays in the historical range 50-500 EUR: Actual 18922.69
```

- **Why the starter "passes" on the cents file:** it describes only payment_id, order_id and payment_date. Nothing says what `amount` is, so `7879` is a perfectly valid number. A schema without semantics and quality rules cannot catch a change of unit.
- Added: the 5 fields with descriptions (EUROS, not cents), allowed values for method / currency / status, 2 SQL rules on amount (max 2,000 and > 0; average 50-500, history = 236 EUR, cents batch = 18,923), `card_last4` tagged `pii` / restricted, `status: active`.
- **Tool issue found:** in datacontract-cli 1.2.10, `unique: true` and `primaryKey: true` generate invalid SQL on DuckDB (`... IS (NOT NULL)` -> parser error), so every test failed. Uniqueness is checked instead by a table-level SQL rule `COUNT(*) - COUNT(DISTINCT payment_id) = 0`.

## Ex 2 - breaking changes

| Comparison | Result | Exit |
|---|---|---|
| `payments.yaml` -> `payments_contract_v2_PROPOSED.yaml` | ERROR removed property `amount` (+ removed uniqueness rule) | **1** - blocked |
| `payments.yaml` -> `payments_contract_v1_1_nonbreaking.yaml` | ERROR only because that file lacks our extra uniqueness rule (removing a rule = loosening) | 1 |
| `payments_contract_v1_1_nonbreaking.yaml` -> `..._v2_PROPOSED.yaml` (both from the starter) | removes `amount` and `payment_channel` | 1 |
| `payments.yaml` (1.0.0) -> `payments_v1_1_0.yaml` (adds optional `amount_cents`) | 4 Info | **0** - non-breaking |
| `payments_v1_1_0.yaml` -> `payments_v2_0_0.yaml` (removes `amount`) | ERROR removed `amount` | 1 - expected for a major version, approved by CODEOWNERS |

- The PROPOSED file is also still numbered **1.1.0** for a breaking change, and its rules under `amount_cents` still query `amount`.
- The CI workflow runs **lint -> test (history) -> breaking vs main**. CODEOWNERS: a change to `/contracts/payments.yaml` needs `@shopfast/payments-team` (producer) **and** `@shopfast/finance-data` (main consumer).
- Each version accepts its own delivery: the v1.1.0 sample (amount + amount_cents) passes 24 checks, the cents batch with `amount_cents` passes v2.0.0, and the old euro data fails v2.0.0.

## Ex 4 - KPIs (W43 -> W48)

| KPI | Target | W43 | W48 | RAG |
|---|---|---|---|---|
| Ownership coverage | 95% | 28.6% | 100% | GREEN |
| Documentation coverage | 90% | 12.9% | 87.1% | AMBER |
| PII protection | 100% | 0% | 100% | GREEN |
| Quality test pass rate | 95% | 75% | 86.4% | AMBER |
| Timeliness | 95% | 60% | 80% | RED - freshness alert on the 06:00 SLA, 11 Dec |
| Access review | 100% | 14.3% | 75% | RED - review the 2 open grants, 15 Dec |
| DSAR on time (cumulative) | 100% | 0% | 60% (3/5) | RED - DSAR register + CTP 4 runbook, 9 Dec |

DSAR is measured cumulatively: the weekly ratio jumps between 0 % and 100 %, and W48 alone (1/1) would hide that 2 of the 5 requests were late.

## Ex 5 - maturity
From level 1 everywhere on 18 Nov to **3 to 4 on 2 Dec**. Privacy and contracts reach 4 (automated access tests, CI blocks breaking changes); the other dimensions stay at 3 (written and defined, but not yet automated or routine).
