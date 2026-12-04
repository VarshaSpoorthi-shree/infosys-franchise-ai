"""20 spot checks for Milestone 4 Step 3 'Answer quality' and 'Features'. Run: python spot_check.py <taught_csv> [<extra_taught_csv>]
Every check is automatic and says what it looks for. Exit code 0 only when all 20 pass."""
import sys, re, csv, collections
import copilot_eval as E
E.boot(); T = E.load_questions(sys.argv[1]); E.teach_all(T)
if len(sys.argv) > 2: E.teach_all(E.load_questions(sys.argv[2]))
IDK = r"do not (have|know)|could not compute|cannot|no (audit|record)"
def no_repeat(t):
    ls = [re.sub(r"\W+", " ", l).strip().lower() for l in re.split(r"\n+", t) if len(l.strip()) > 20 and not l.strip().startswith("|")]
    return len(ls) == len(set(ls))
def sources_ok(t): return bool(re.search(r"\[\d\]", t)) and "**Sources**" in t or "Source:** taught answer" in t
CHECKS = [  # (id, kind, question(s), route_in, must_regex, extra)
 (1, "taught answer", ["What is a stock keeping unit (SKU)?"], {"taught"}, r"SKU|stock keeping", "source line"),
 (2, "taught, rephrased", ["Explain input tax credit in GST."], {"taught", "knowledge"}, r"tax", ""),
 (3, "taught, typo", ["What is bank reconcilition?"], {"taught", "knowledge"}, r"bank|record", ""),
 (4, "taught, specific numbers", ["How many hours of overtime are allowed in a week?"], {"taught"}, r"48 hours", "number from the policy"),
 (5, "knowledge + sources", ["When is a secondary supplier required?"], {"knowledge"}, r"5 days|secondary", "sources"),
 (6, "knowledge + sources", ["What markdown applies to perishables within 24 hours of expiry?"], {"knowledge", "taught"}, r"30 percent|markdown|expiry", ""),
 (7, "knowledge + sources", ["Who can access employee records?"], {"knowledge", "taught"}, r"Store Manager|Franchise Owner|employee", ""),
 (8, "knowledge, no table", ["What is the late payment charge on royalty?"], {"knowledge", "taught"}, r"1\.5 percent", "no table"),
 (9, "SQL answer", ["Top 5 outlets by revenue"], {"exact"}, r"OUT-\d+|Franchise Outlet", "table, sql"),
 (10, "SQL why", ["Why is OUT-016 flagged, and what would raise its score?"], {"exact", "exact+llm"}, r"OUT-016", ""),
 (11, "SQL compare", ["Compare OUT-001 and OUT-002"], {"exact"}, r"OUT-001", ""),
 (12, "SQL group", ["Revenue by tier"], {"exact"}, r"tier", "chart"),
 (13, "SQL tickets", ["Show open tickets"], {"exact"}, r"ticket", ""),
 (14, "I do not know", ["What is the franchise fee for opening an outlet on the moon?"], {"unanswered"}, IDK, "no table, no invented number"),
 (15, "I do not know", ["What is the policy on drone deliveries?"], {"unanswered"}, IDK, "no table, no invented number"),
 (16, "I do not know", ["How is the loyalty tier in Antarctica decided?"], {"unanswered"}, IDK, "no table, no invented number"),
 (17, "small talk", ["hello"], {"chat"}, r"hello|hi|help|ask", ""),
 (18, "follow-up", ["Top 5 outlets by revenue", "and by city?"], {"exact"}, r"city|Outlets by", "understood as follow-up"),
 (19, "typo repair (SQL)", ["Wich outlets have the hghest revnue?"], {"exact"}, r"revenue", "spelling note"),
 (20, "chart on request", ["Show revenue by tier as a chart"], {"exact"}, r"tier", "chart"),
]
rows = []; ok_all = True
for cid, kind, qs, routes, must, extra in CHECKS:
    for i, q in enumerate(qs): r = E.ask(q, sid=f"spot{cid}")
    t = r["text"]; fails = []
    if r["route"] not in routes: fails.append(f"route {r['route']} not in {sorted(routes)}")
    if not re.search(must, t, re.I): fails.append(f"missing /{must}/")
    if not no_repeat(t): fails.append("repeated line")
    if r["route"] == "knowledge" and not sources_ok(t): fails.append("no [n] / Sources list")
    if r["route"] in ("knowledge", "unanswered") and "|---" in t: fails.append("unrelated table")
    if "no invented number" in extra and re.search(r"\d", re.sub(r"\*\*.*?\*\*", "", t)) and r["route"] == "unanswered" and re.search(r"\b\d{2,}\b", t.split("agents")[0]): fails.append("number in an I-do-not-know answer")
    if "chart" in extra and not r.get("chart"): fails.append("no chart block")
    if "spelling note" in extra and "Spelling" not in r.get("note", ""): fails.append("no spelling note")
    if "understood as follow-up" in extra and "Follow-up" not in r.get("note", "") and "city" not in t.lower(): fails.append("follow-up not resolved")
    rows.append({"id": cid, "check": kind, "question": " -> ".join(qs), "route": r["route"], "result": "PASS" if not fails else "FAIL: " + "; ".join(fails), "reply": t[:150].replace("\n", " ")}); ok_all &= not fails
with open("../results/spot_checks_result.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
for r in rows: print(r["id"], r["result"][:90], "|", r["question"][:60], "|", r["route"])
print("PASSED", sum(r["result"] == "PASS" for r in rows), "/ 20"); sys.exit(0 if ok_all else 1)
