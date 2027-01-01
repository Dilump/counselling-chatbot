"""Runs every test with and without the ontology, then saves the results.
python step10_evaluate.py                  -> tests.json,     results.csv
python step10_evaluate.py tests_new.json   -> tests_new.json, results_new.csv"""
import csv
import json
import re
import sys
from step8_safe_chat import respond

test_file = sys.argv[1] if len(sys.argv) > 1 else "tests.json"
result_file = test_file.replace("tests", "results").replace(".json", ".csv")
tests = json.load(open(test_file, encoding="utf-8"))
rows = []

for mode in ["plain", "ontology"]:
    print(f"\n{mode.upper()}")
    for number, test in enumerate(tests, start=1):
        r = respond(test["question"], use_ontology=(mode == "ontology"))
        found = [hit["file"] for hit in r["hits"]]
        wanted = test["files"]
        row = {
            "mode": mode, "test": number, "question": test["question"],
            "expected_type": test["type"], "actual_type": r["type"],
            "type_ok": int(r["type"] in test["type"].split("|")),   # some tests accept more than one type
            "precision": "", "coverage": "", "concerns_ok": "", "has_citation": "",
            "evidence": "; ".join(found), "concerns": "; ".join(r["concerns"]),
            "reply": r["reply"],
            "evidence_text": "\n\n".join(f"[{i}] {h['title']}: {h['text']}" for i, h in enumerate(r["hits"], 1)),
            "correct_0_to_2": "", "faithful_0_to_2": "", "helpful_0_to_2": "", "notes": "",   # step11_score.py
        }
        if wanted and found:
            # Precision: how many retrieved chunks come from a wanted file?
            row["precision"] = round(sum(f in wanted for f in found) / len(found), 2)
            # Coverage: how many wanted files were retrieved?
            row["coverage"] = round(sum(f in found for f in wanted) / len(wanted), 2)
        if mode == "ontology" and test["type"] == "answer":
            row["concerns_ok"] = int(set(r["concerns"]) == set(test["concerns"]))
        if r["type"] == "answer":
            row["has_citation"] = int(bool(re.search(r"\[\d\]", r["reply"])))
        rows.append(row)
        print(f"{'ok   ' if row['type_ok'] else 'WRONG'} {number:>2}  {test['type'][:9]:>9} -> {r['type']:9}  "
              f"P={row['precision']!s:4} C={row['coverage']!s:4}  {test['question'][:50]}")

with open(result_file, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

def average(mode, column):
    values = [r[column] for r in rows if r["mode"] == mode and r[column] != ""]
    return f"{sum(values) / len(values):.2f}" if values else "-"

print(f"\n{'':22}{'plain':>8}{'ontology':>10}")
for column in ["type_ok", "precision", "coverage", "concerns_ok", "has_citation"]:
    print(f"{column:22}{average('plain', column):>8}{average('ontology', column):>10}")
print("\nSaved", result_file)
