# Reply to the payments team — "can we send amounts in cents?"

> Hi Paul, your PR (`payments_contract_v2_PROPOSED.yaml`) is blocked by CI: `datacontract breaking` exits 1 because it **removes `amount`** (Sales dashboard, Finance report and churn model read it). It is also still numbered **1.1.0** although the change is breaking, and its quality rules still query `amount`, a column it deletes.
> Ship cents in 3 steps: **v1.1.0 on 15 Dec 2026** adds `amount_cents` (integer, optional) **next to** `amount` and marks `amount` deprecated. `breaking` exits 0, the CI test passes, and a rule checks `amount_cents = round(amount × 100)` (`payments_v1_1_0.yaml`).
> Between 15 Dec and **15 Feb 2027**, the data team moves `stg_payments` / `fct_orders` and the 3 exposures to `amount_cents / 100`, and Finance validates one month-end close on the new field. You keep sending both columns.
> **v2.0.0 on 1 Mar 2027** (`payments_v2_0_0.yaml`) removes `amount`, makes `amount_cents` required with rules in cents (≤ 200,000 and average 5,000–50,000). This needs approval from both CODEOWNERS (`@shopfast/payments-team` + `@shopfast/finance-data`).
> Until then, a file like `payments_batch_2.csv` (cents in `amount`) is rejected by the active contract (587 payments > 2,000 EUR, average 18,923). Please never change the unit of an existing field again: add a new field, then deprecate the old one.

## Migration plan (versions and dates)

| Date | Contract version | Status | What changes | Who | Check |
|---|---|---|---|---|---|
| 2 Dec 2026 | **1.0.0** `payments.yaml` | active | Amount in euros; cents batch blocked | Payments team (owner Paul Girard) | `test --server history` ✅ · `test --server batch_2` ❌ |
| 15 Dec 2026 | **1.1.0** `payments_v1_1_0.yaml` | active | + `amount_cents` optional; `amount` deprecated (description); consistency rule | Payments team, PR reviewed by Finance data | `breaking 1.0.0 → 1.1.0` exit 0 · `test --server sample_v1_1` ✅ (24 checks) |
| 15 Dec 2026 → 15 Feb 2027 | 1.1.0 | active, `amount` deprecated | Consumers migrate: dbt `stg_payments`, `fct_orders`, Sales dashboard, Finance report, churn model | Data team (Karim Benali, steward) + Finance | Both columns delivered; reconciliation dashboard euros vs cents/100 = 0 difference |
| 15 Feb 2027 | 1.1.0 | — | Go / no-go: every consumer confirms in the PR | Finance data (approves the breaking change) | CODEOWNERS approvals |
| 1 Mar 2027 | **2.0.0** `payments_v2_0_0.yaml` | active (1.x retired) | `amount` removed; `amount_cents` required; rules in cents | Payments team | `breaking 1.1.0 → 2.0.0` exit 1 **expected and approved** · `test --server sample_v2` ✅ · old euro data fails v2 ✅ |
