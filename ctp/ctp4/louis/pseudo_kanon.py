"""CTP 4 - Exercise 3 (completed): pseudonymisation is not anonymisation.
Part A: an UNSALTED hash of an email can be reversed by anyone who has a list of emails; an HMAC with a secret key cannot.
Part B: k-anonymity of a 'harmless' export (postal code + birth year + tier), then generalisation and suppression.
Run from 04_CTP4:  python pseudo_kanon.py      (optional: set PSEUDO_SECRET in the environment)
"""
import hashlib
import hmac
import os
import re
import secrets
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "shopfast-kit" / "data"
K = 5  # minimum group size we accept for an export leaving ShopFast

c = pd.read_csv(DATA / "customers.csv", dtype=str).drop_duplicates()
c["email"] = c["email"].str.strip().str.lower()
c = c[c["email"].notna()]

# ---------- Part A ----------
c["email_sha256"] = c["email"].map(lambda e: hashlib.sha256(e.encode()).hexdigest())  # what a junior engineer ships

# TODO A1: HMAC-SHA256 with a secret key. The key lives OUTSIDE Git (env var / vault); for the exercise a random
# key is generated if none is set, which is exactly what the attacker does not have.
SECRET = os.environ.get("PSEUDO_SECRET", secrets.token_hex(32)).encode()
c["email_hmac"] = c["email"].map(lambda e: hmac.new(SECRET, e.encode(), hashlib.sha256).hexdigest())

leaked = pd.read_csv(DATA / "marketing_campaign_export.csv", dtype=str)  # attacker has a list of emails
lookup = {hashlib.sha256(e.strip().lower().encode()).hexdigest(): e for e in leaked["email"].dropna()}
reid_plain = c["email_sha256"].map(lookup).notna().sum()
print(f"Part A - re-identified with a list of {len(lookup)} emails: plain SHA-256 = {reid_plain} / {len(c)}")

# TODO A2: same dictionary attack on the HMAC column. The attacker can hash his list, but without SECRET he
# cannot compute HMAC(SECRET, email), so no value of his dictionary matches.
reid_hmac = c["email_hmac"].map(lookup).notna().sum()
print(f"Part A - same attack on HMAC-SHA256 (secret key)        = {reid_hmac} / {len(c)}")
print("         -> the HMAC is still PSEUDONYMISATION: whoever holds the key (ShopFast) can recompute it.\n")

# ---------- Part B ----------
c["birth_year"] = c["birth_date"].map(
    lambda v: int(re.search(r"(\d{4})", str(v)).group(1)) if re.search(r"(\d{4})", str(v)) else None)
c["loyalty_tier"] = c["loyalty_tier"].str.strip().str.lower().str.replace("platinium", "platinum")
c["postal_code"] = c["postal_code"].str.strip()
COUNTRY = {"FR": "FR", "FRANCE": "FR", "FRA": "FR", "DE": "DE", "GERMANY": "DE", "ALLEMAGNE": "DE", "DEU": "DE",
           "ES": "ES", "SPAIN": "ES", "ESPAGNE": "ES", "BE": "BE", "BELGIUM": "BE", "BELGIQUE": "BE", "BEL": "BE"}
c["country"] = c["country"].str.strip().str.upper().map(COUNTRY)


def k_report(df, qi, label):
    k = df.groupby(qi, dropna=False)["customer_id"].transform("count")
    uniq = int((k == 1).sum())
    small = int((k < K).sum())
    print(f"{label:<55} k=1: {uniq:>4} rows ({uniq / len(df):6.1%})   k<{K}: {small:>4} ({small / len(df):6.1%})"
          f"   groups: {df.groupby(qi, dropna=False).ngroups}")
    return k


qi = ["postal_code", "birth_year", "loyalty_tier"]  # quasi-identifiers of a 'harmless' export
k0 = k_report(c, qi, "B0 postal code + birth year + tier")

# TODO B1: postal code -> 2-digit department (prefixed by country: a Belgian 4-digit code is not a French
# department), birth year -> decade.
c["department"] = c["country"].fillna("??") + "-" + c["postal_code"].fillna("").str[:2]
c["birth_decade"] = (c["birth_year"] // 10 * 10).astype("Int64")
k_report(c, ["department", "birth_decade", "loyalty_tier"], "B1 department + decade + tier")

# TODO B2: generalise more: country instead of department.
qi2 = ["country", "birth_decade", "loyalty_tier"]
k2 = k_report(c, qi2, "B2 country + decade + tier")

# TODO B3: suppress the rows that are still in a group smaller than K.
export = c.loc[k2 >= K, qi2]
lost = len(c) - len(export)
print(f"\nB3 suppression of groups with k<{K}: kept {len(export)} rows, lost {lost} ({lost / len(c):.1%})")
kf = export.groupby(qi2, dropna=False).size()
print(f"   final export: {len(kf)} groups, smallest group k = {kf.min()}")
export.groupby(qi2, dropna=False).size().reset_index(name="customers").to_csv(
    Path(__file__).resolve().parent / "export_k5.csv", index=False)
print("   written export_k5.csv (aggregated: one row per group with its count)")
