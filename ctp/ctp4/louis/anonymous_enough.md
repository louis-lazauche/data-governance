# When is an export anonymous enough to leave ShopFast? (Ex 3)

Results (`pseudo_kanon_output.txt`): a plain SHA-256 of the email is reversed for **604 / 1185** customers with the 600 leaked marketing emails; with an HMAC and a secret key the same attack finds **0**, yet it is still pseudonymisation (ShopFast holds the key). The "harmless" export postal code + birth year + tier has **91 % unique rows (k = 1)**; department + decade still 73.5 %; country + decade + tier 1.7 %, and after suppressing groups with k < 5 we keep **1042 rows (lost 143 = 12 %)**, smallest group k = 5.

1. An export is anonymous enough only when **no direct identifier or pseudonym** (id, hashed email, HMAC) is left — those are still personal data — **and** every combination of quasi-identifiers covers **at least 5–10 people** (k ≥ 5 after generalisation and suppression).
2. It must also resist **linkage with other data the receiver may hold** (leaked lists, public registers): we check k on every column an attacker could know, prefer aggregates (counts per country/decade/tier) to row-level data, and suppress or merge small groups (rare tiers, small countries).
3. Finally it must still be **useful** (losing 12 % of rows is acceptable here) and the decision is **documented and re-checked** by the DPO for each new export — otherwise it stays personal data and GDPR applies to the recipient.
