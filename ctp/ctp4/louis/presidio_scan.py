"""CTP 4 - Exercise 1b: find PII hidden in free text with Microsoft Presidio (completed version).
Run from 04_CTP4:  python presidio_scan.py
Outputs:
  pii_findings.csv              baseline scan (same entities for both columns)  -> TODO 1
  precision_sample.csv          20 DATE_TIME + 20 PERSON baseline findings to check by hand -> TODO 3
  pii_findings_tuned.csv        scan with entities tuned per column            -> TODO 4
  support_tickets_redacted.csv  tickets with every tuned finding replaced      -> TODO 5
Optional:  python presidio_scan.py --input some.csv --tickets 30421,30422   (re-scan after an erasure)
"""
import argparse
import re
from pathlib import Path

import pandas as pd
from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_analyzer.predefined_recognizers import PhoneRecognizer
from presidio_anonymizer import AnonymizerEngine
from presidio_anonymizer.entities import OperatorConfig

HERE = Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--input", default=str(HERE.parent / "shopfast-kit" / "data" / "support_tickets.csv"))
ap.add_argument("--tickets", default="", help="comma-separated ticket ids: only scan these, print findings, write nothing")
args = ap.parse_args()

# 1. Small English model (fits 8 GB laptops).
nlp = NlpEngineProvider(nlp_configuration={"nlp_engine_name": "spacy",
                                           "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}]}).create_engine()
base_analyzer = AnalyzerEngine(nlp_engine=nlp, supported_languages=["en"])   # starter + TODO 2 (baseline, precision)
analyzer = AnalyzerEngine(nlp_engine=nlp, supported_languages=["en"])        # + custom recognizers (tuned run)

# TODO 2: default PhoneRecognizer regions are US, UK, DE, FE, IL, IN, CA, BR -> add Belgium and Spain (and France).
print("default phone regions:", PhoneRecognizer().supported_regions)
for a in (base_analyzer, analyzer):
    a.registry.add_recognizer(PhoneRecognizer(supported_regions=["FR", "BE", "ES"]))

# Extra custom recognizer (TODO 4): agents write "Customer born 1991-03-08" - an ISO date preceded by 'born'
# is a birth date (quasi-identifier), much more precise than the generic DATE_TIME entity.
analyzer.registry.add_recognizer(PatternRecognizer(
    supported_entity="DATE_OF_BIRTH",
    patterns=[Pattern("born + ISO date", r"(?<=born )\d{4}-\d{2}-\d{2}", 0.85)]))

# Found while checking the redacted file: (a) Belgian/odd numbers like +32681447443 are rejected by the
# phonenumbers validation, (b) the small spaCy model misses first names used as a signature ("Thanks, Victoire"),
# (c) street addresses are not an entity at all ("14 rue Paul Bert, 69003 Lyon").
analyzer.registry.add_recognizer(PatternRecognizer(
    supported_entity="PHONE_NUMBER", name="IntlPhonePattern",
    patterns=[Pattern("+CC phone", r"\+\d{2}[\d .]{8,15}\d", 0.6),
              Pattern("0X XX XX XX XX", r"\b0\d([ .]?\d{2}){4}\b", 0.6)]))
analyzer.registry.add_recognizer(PatternRecognizer(
    supported_entity="PERSON", name="SignatureName",
    patterns=[Pattern("Thanks, <Name>", r"(?<=Thanks, )[A-ZÀ-Ý][\wÀ-ſ-]+", 0.6)]))
analyzer.registry.add_recognizer(PatternRecognizer(
    supported_entity="ADDRESS", name="StreetAddress",
    patterns=[Pattern("street", r"\b\d{1,4},? (?:rue|avenue|av\.|boulevard|bd|chemin|place|impasse|allée|calle|straße|strasse)"
                                r" [^,.\n]+(?:, ?\d{4,5} [A-ZÀ-Ý][\wÀ-ſ' -]+)?", 0.7),
              Pattern("postcode + city", r"\b\d{5} [A-ZÀ-Ý][a-zà-ÿ]+(?:[ -][A-ZÀ-Ý]?[a-zà-ÿ]+)*", 0.5)]))

BASELINE = ["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "IBAN_CODE", "CREDIT_CARD", "DATE_TIME", "LOCATION"]
# TODO 4: tune entities per column.
#  - message (written by customers): DATE_TIME only fires on order numbers / 'tomorrow' -> removed.
#  - agent_notes (written by agents): the only dates are birth dates -> DATE_OF_BIRTH instead of DATE_TIME;
#    LOCATION is never real there.
TUNED = {
    "message":     ["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "IBAN_CODE", "CREDIT_CARD", "LOCATION", "ADDRESS"],
    "agent_notes": ["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "IBAN_CODE", "CREDIT_CARD", "DATE_OF_BIRTH"],
}
ORDER_NO = re.compile(r"^\d{6}$")  # ShopFast order numbers (700043) are never personal data


def scan(text, entities, threshold=0.4):
    if not text:
        return []
    if entities is BASELINE:  # untuned run, exactly like the starter
        return base_analyzer.analyze(text=text, language="en", entities=entities, score_threshold=threshold)
    res = analyzer.analyze(text=text, language="en", entities=entities, score_threshold=threshold)
    return [r for r in res if not ORDER_NO.match(text[r.start:r.end].strip())]


df = pd.read_csv(args.input, dtype=str).fillna("")
if args.tickets:
    df = df[df["ticket_id"].isin(args.tickets.split(","))]


def run(entity_map):
    hits = []
    for _, row in df.iterrows():
        for col in ["message", "agent_notes"]:
            for r in scan(row[col], entity_map[col]):
                hits.append({"ticket_id": row["ticket_id"], "column": col, "entity": r.entity_type,
                             "text": row[col][r.start:r.end], "score": round(r.score, 2)})
    return pd.DataFrame(hits, columns=["ticket_id", "column", "entity", "text", "score"])


if args.tickets:  # verification mode (Ex 4): only print
    found = run(TUNED)
    print(found.to_string(index=False) if len(found) else "No PII found in tickets " + args.tickets)
    raise SystemExit

# TODO 1 - baseline
base = run({"message": BASELINE, "agent_notes": BASELINE})
base.to_csv(HERE / "pii_findings.csv", index=False)
print("\nBASELINE findings per column/entity:\n" + base.groupby(["column", "entity"]).size().to_string())

# TODO 3 - sample for the precision check (first 20 of each type, deterministic)
sample = pd.concat([base[base.entity == "DATE_TIME"].head(20), base[base.entity == "PERSON"].head(20)])
sample.to_csv(HERE / "precision_sample.csv", index=False)

# TODO 4 - tuned
tuned = run(TUNED)
tuned.to_csv(HERE / "pii_findings_tuned.csv", index=False)
print("\nTUNED findings per column/entity:\n" + tuned.groupby(["column", "entity"]).size().to_string())
print(f"\nTotal findings: baseline {len(base)} -> tuned {len(tuned)}")

# TODO 5 - redact with the Anonymizer (replace each finding by its type, e.g. <PHONE_NUMBER>)
anonymizer = AnonymizerEngine()
ops = {"DEFAULT": OperatorConfig("replace"),
       "DATE_OF_BIRTH": OperatorConfig("replace", {"new_value": "<DATE_OF_BIRTH>"})}
red = df.copy()
for col in ["message", "agent_notes"]:
    red[col] = [anonymizer.anonymize(text=t, analyzer_results=scan(t, TUNED[col]), operators=ops).text if t else t
                for t in df[col]]
red.to_csv(HERE / "support_tickets_redacted.csv", index=False)
print("written: support_tickets_redacted.csv", len(red), "tickets")
