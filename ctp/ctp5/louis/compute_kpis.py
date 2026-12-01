"""CTP 5 - Exercise 4: governance scorecard computed from governance_metrics_snapshots.csv.
Run from 05_CTP5:  python compute_kpis.py   -> governance_kpis.csv (+ governance_kpis_trend.png if matplotlib is installed)
RAG rule: GREEN >= target, AMBER within 10 points below target, RED more than 10 points below.
"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
s = pd.read_csv(HERE / "governance_metrics_snapshots.csv").set_index("week")

# DSAR: one or two requests a week, so a weekly ratio jumps 0% <-> 100%. We measure the CUMULATIVE ratio since the
# start of the programme (W43): every request received so far, how many were closed within 30 days.
cum = s[["dsar_received", "dsar_closed_within_30d"]].cumsum()

KPIS = [  # name, plain words, formula, series, target, owner, action if RED
    ("Ownership coverage", "% of models (dbt) with a named business owner",
     "models_with_owner / models_total", s.models_with_owner / s.models_total, 95,
     "Chief Data Officer", ""),
    ("Documentation coverage", "% of columns of the models with a description in the catalog",
     "columns_documented / columns_total", s.columns_documented / s.columns_total, 90,
     "Data steward (Karim Benali)", ""),
    ("PII protection", "% of personal-data columns masked or hidden in the analysts' views",
     "pii_columns_masked_for_analysts / pii_columns_total", s.pii_columns_masked_for_analysts / s.pii_columns_total, 100,
     "DPO", ""),
    ("Quality test pass rate", "% of automated data quality tests (GX, dbt, contracts) that pass on the last run",
     "quality_tests_passing / quality_tests_total", s.quality_tests_passing / s.quality_tests_total, 95,
     "Data owners (Sales, Finance)", ""),
    ("Timeliness", "% of gold loads delivered before the SLA (06:00)",
     "gold_loads_on_time / gold_loads_total", s.gold_loads_on_time / s.gold_loads_total, 95,
     "Data platform lead (custodian)",
     "Add a freshness check + alert on the 06:00 SLA in the contracts and find the root cause of the late W48 load; "
     "owner: data platform lead; due 11 Dec 2026"),
    ("Access review", "% of open access grants reviewed in the last 90 days",
     "access_grants_reviewed_last_90d / open_access_grants", s.access_grants_reviewed_last_90d / s.open_access_grants, 100,
     "Security officer (CISO)",
     "Run the quarterly access review on the 2 unreviewed grants and revoke unused ones; automate the review reminder; "
     "owner: CISO with each data owner; due 15 Dec 2026"),
    ("DSAR on time", "% of data subject requests (GDPR art. 15-21) closed within 30 days, cumulative since W43",
     "cumsum(dsar_closed_within_30d) / cumsum(dsar_received)", cum.dsar_closed_within_30d / cum.dsar_received, 100,
     "DPO",
     "Use the erasure runbook + SQL template (CTP 4) for every DSAR, track each request with its deadline in a register "
     "reviewed weekly; owner: DPO; due 9 Dec 2026"),
]


def rag(value, target):
    if value >= target:
        return "GREEN"
    return "AMBER" if value >= target - 10 else "RED"


rows, trends = [], {}
for name, words, formula, series, target, owner, action in KPIS:
    pct = (series * 100).round(1)
    trends[name] = pct
    status = rag(pct.iloc[-1], target)
    rows.append({
        "kpi": name, "definition_plain_words": words, "formula_from_snapshots": formula,
        "target": f"{target}%", "owner_who_acts_when_red": owner,
        "value_W43": f"{pct.loc['2026-W43']}%", "value_W48": f"{pct.loc['2026-W48']}%",
        "status_RAG": status,
        "trend_W43_to_W48": " > ".join(f"{v:g}%" for v in pct),
        "action_if_red": action if status == "RED" else "",
    })
out = pd.DataFrame(rows)
assert (out.status_RAG != "RED").sum() + (out.action_if_red != "").sum() == len(out), "every RED KPI needs an action"
out.to_csv(HERE / "governance_kpis.csv", index=False)
print(out[["kpi", "target", "value_W43", "value_W48", "status_RAG"]].to_string(index=False))

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 4, figsize=(14, 6), sharey=True)
    for ax, (name, *_rest) in zip(axes.flat, KPIS):
        target = _rest[3]
        pct = trends[name]
        ax.plot([w[-3:] for w in pct.index], pct.values, marker="o", color="#2a6fdb")
        ax.axhline(target, color="#888", linestyle="--", linewidth=1)
        ax.set_title(f"{name}\n{rag(pct.iloc[-1], target)} - {pct.iloc[-1]:g}% (target {target}%)", fontsize=9)
        ax.set_ylim(0, 105)
    axes.flat[-1].axis("off")
    fig.suptitle("ShopFast governance KPIs - 6-week trend (W43-W48)")
    fig.tight_layout()
    fig.savefig(HERE / "governance_kpis_trend.png", dpi=120)
    print("written governance_kpis_trend.png")
except ImportError:
    print("matplotlib not installed - no chart")
