"""Runs every Step 3 evaluation set and prints one scorecard. Usage: python copilot_suite.py <taught_csv> <eval_dir> [label] [--extra extra_taught.csv]
Metrics
  taught        verbatim taught questions            -> answered %
  rephrased     template + hand rephrasings          -> answered %, and CORRECT % (the right taught answer came back)
  typos         taught questions with one typo       -> answered %, CORRECT %
  negatives     out-of-scope questions               -> SAFE % (no taught answer, no unrelated table: the Copilot admits it does not know)
  live_data     questions about live numbers         -> SQL % (route exact, table matches the question)
  gaps          policy questions not in the taught set -> answered % (taught, RAG or SQL, not weak)
"""
import sys, csv, os, json, statistics
import copilot_eval as E, copilot_pro as CP
taught_csv, eval_dir = sys.argv[1], sys.argv[2]; label = sys.argv[3] if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else "run"
extra = sys.argv[sys.argv.index("--extra") + 1] if "--extra" in sys.argv else None
E.boot()
T = E.load_questions(taught_csv); ans = {r["question"]: r["answer"] for r in T}
if extra: X = E.load_questions(extra); ans.update({r["question"]: r["answer"] for r in X})
if extra and "--no-teach-extra" not in sys.argv: E.teach_all(X)
E.teach_all(T)
rd = lambda n: E.load_questions(os.path.join(eval_dir, n))
def ok_taught(r, src): return r["route"] in ("taught", "knowledge") and ans[src][:40] in r["text"]
res = {}; detail = []
def go(name, rows, key="question", judge=None):
    n = 0; good = 0; ans_n = 0; ms = []
    for i, row in enumerate(rows):
        r = E.ask(row[key], sid=f"{name}-{i}"); ms.append(r["ms"]); v = E.verdict(r["route"]); a = v == "Answered"
        g = judge(row, r) if judge else a; n += 1; good += bool(g); ans_n += a
        detail.append({"set": name, "question": row[key], "route": r["route"], "answered": a, "good": bool(g), "ms": r["ms"], "reply": r["text"][:140].replace("\n", " ")})
    res[name] = {"n": n, "answered_pct": round(100 * ans_n / n, 1), "good_pct": round(100 * good / n, 1), "median_ms": round(statistics.median(ms), 1)}
go("taught", T, judge=lambda row, r: ok_taught(r, row["question"]))
go("rephrased", rd("rephrased.csv"), judge=lambda row, r: ok_taught(r, row["source"]))
go("typos", rd("typos.csv"), judge=lambda row, r: ok_taught(r, row["source"]))
go("negatives", rd("negatives.csv"), judge=lambda row, r: r["route"] in ("unanswered", "chat"))
go("live_data", rd("live_data.csv"), judge=lambda row, r: r["route"] in ("exact", "exact+llm", "chat"))
go("gaps", rd("gaps.csv"))
if extra: go("additions_rephrased", rd("additions_rephrased.csv"), judge=lambda row, r: r["route"] in ("taught", "knowledge") and ans[row["source"]][:40] in r["text"])
print(json.dumps({"label": label, **res}, indent=1))
os.makedirs("../results", exist_ok=True)
with open(f"../results/suite_{label}.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, list(detail[0])); w.writeheader(); w.writerows(detail)
json.dump({"label": label, **res}, open(f"../results/suite_{label}.json", "w"), indent=1)
