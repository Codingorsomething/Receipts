"""One run, two verdicts: BEFORE = raw model, AFTER = same output through the proof gate."""
import csv, sys, core

def grade(ans, expected):
    refused = core.REFUSE.lower() in ans.lower() or not ans.strip()
    if expected.strip().upper() == "NONE":
        return ("correct" if refused else "made_up")
    if refused: return "missed"
    # ; separates required facts, | separates accepted spellings
    good = all(any(a.strip().lower() in ans.lower() for a in f.split("|")) for f in expected.split(";"))
    return "correct" if good else "made_up"

rows = list(csv.DictReader(open("questions.csv", encoding="utf-8-sig")))
todo = [r for r in rows if "WRITE" in r["question"]]
if todo: sys.exit(f"Fill {len(todo)} questions in questions.csv first")
index, results, peak = core.Index("doc.pdf"), [], 0
for i, row in enumerate(rows, 1):
    r = core.ask(index, row["question"]); peak = max(peak, core.memory_mb())
    results.append({**row, "before_answer": r["answer"], "before": grade(r["answer"], row["expected"]),
                    "after_answer": r["final"], "after": grade(r["final"], row["expected"]),
                    "gate_reason": r["reason"], "page": r["page_used"], "quote": r["quote"],
                    "seconds": r["seconds"]})
    print(i, results[-1]["before"], "->", results[-1]["after"])

with open("results.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, results[0].keys()); w.writeheader(); w.writerows(results)
n = len(results)
table = "| Metric | Before (raw) | After (proof gate) |\n|---|---|---|\n"
for label, key in (("Accuracy", "correct"), ("Made up or wrong", "made_up"), ("Wrongly refused", "missed")):
    table += f"| {label} | " + " | ".join(f"{sum(r[m]==key for r in results)}/{n}" for m in ("before", "after")) + " |\n"
for level in ("easy", "hard", "unanswerable"):
    sub = [r for r in results if r["level"] == level]
    table += f"| {level} correct | " + " | ".join(f"{sum(r[m]=='correct' for r in sub)}/{len(sub)}" for m in ("before", "after")) + " |\n"
table += f"\nModel {core.MODEL}. Chunk {core.CHUNK} words. Average {sum(r['seconds'] for r in results)/n:.1f} s. Peak memory {peak} MB (process RSS).\n"
open("RESULTS.md", "w", encoding="utf-8").write(table); print(table)
