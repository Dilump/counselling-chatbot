"""Score each answer by hand. It hides which version wrote the answer, so the scoring is fair.
python step11_score.py results_new.csv      (stop with q, run again to continue)"""
import csv
import random
import sys
import textwrap

FILE = sys.argv[1] if len(sys.argv) > 1 else "results_new.csv"
QUESTIONS = [
    ("correct_0_to_2", "CORRECT?   0 = wrong   1 = partly right or incomplete   2 = right"),
    ("faithful_0_to_2", "FAITHFUL?  0 = mostly not in the evidence   1 = small additions   2 = all in the evidence"),
    ("helpful_0_to_2", "HELPFUL?   0 = does not answer the student   1 = partly   2 = clearly useful"),
]

with open(FILE, encoding="utf-8-sig", newline="") as file:
    rows = list(csv.DictReader(file))

def save():
    with open(FILE, "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

def show(text):
    for line in text.split("\n"):
        print(textwrap.fill(line, 95))

def summary():
    print(f"\n{'':34}{'plain':>8}{'ontology':>10}")
    lines = [[], [], [], [], []]
    for mode in ("plain", "ontology"):
        answerable = [r for r in rows if r["mode"] == mode and r["expected_type"] == "answer"]
        scored = [r for r in answerable if r["helpful_0_to_2"] != ""]
        for i, (column, _) in enumerate(QUESTIONS):
            lines[i].append(f"{sum(int(r[column]) for r in scored) / len(scored):.2f}" if scored else "-")
        lines[3].append(f"{len(scored)}/{len(answerable)}")
        good = sum(r["correct_0_to_2"] == "2" and r["faithful_0_to_2"] == "2" for r in scored)
        lines[4].append(f"{good}/{len(answerable)}")
    names = ["Mean correct (0-2)", "Mean faithful (0-2)", "Mean helpful (0-2)",
             "Answerable questions answered", "Fully correct AND faithful"]
    for name, (plain, ontology) in zip(names, lines):
        print(f"{name:34}{plain:>8}{ontology:>10}")

todo = [r for r in rows if r["expected_type"] == "answer" and r["actual_type"] == "answer"
        and r["helpful_0_to_2"] == ""]
random.Random(42).shuffle(todo)   # mixed order, version hidden

for count, row in enumerate(todo, start=1):
    print("\n" + "=" * 95 + f"\n{count} of {len(todo)}\n")
    print("QUESTION:", row["question"], "\n\nEVIDENCE GIVEN TO THE MODEL:")
    show(row["evidence_text"])
    print("\nANSWER:")
    # Referrals would reveal the version, and the model does not write them
    show(row["reply"].split("\n\nPeople who can help:")[0].split("\n\nNote:")[0])
    print()
    scores = {}
    for column, text in QUESTIONS:
        reply = ""
        while reply not in ("0", "1", "2", "q"):
            reply = input(text + "  > ").strip().lower()
        if reply == "q":
            summary()
            sys.exit("\nStopped. Run the same command to continue.")
        scores[column] = reply
    row.update(scores, notes=input("Note, for example what was wrong (Enter to skip) > ").strip())
    save()

summary()
print("\nAll answers are scored. Saved", FILE)
