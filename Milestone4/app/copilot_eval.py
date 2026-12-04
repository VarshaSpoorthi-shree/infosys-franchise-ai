"""Offline evaluation harness for the Copilot (Milestone 4, Step 3).

Runs the SAME layers as POST /api/copilot (server.py) without the web server and without any AI model:
    taught answers -> small talk -> exact SQL (copilot_pro.intent / analyst / qa) -> RAG knowledge base -> "I do not know"
That is exactly what Docker mode OFF does, and it is the part of the answer that FULL and LITE also start from.
It uses the same route names and the same "Weak match" rule as Admin -> Teach Copilot -> "Test them now",
so the answer rate it prints is the answer rate Admin -> Copilot insights shows.

Usage (from the app folder, with the app's python packages installed):
    python copilot_eval.py --csv taught_questions.csv --label after            # answer rate on the taught questions
    python copilot_eval.py --csv questions.csv --no-taught --label before      # same questions with nothing taught = the "before"
    python copilot_eval.py --bench 20                                          # seconds per answer on 20 mixed questions
Every run writes eval_<label>.csv (question, result, route, ms, reply) next to it.
"""
import os, sys, re, time, csv, json, argparse, importlib, tempfile, statistics, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ.setdefault("APP_KIND", "Franchise"); os.environ.setdefault("NO_WORKER", "1")
if "APP_DATA_DIR" not in os.environ: os.environ["APP_DATA_DIR"] = tempfile.mkdtemp(prefix="fo_eval_")

import config
from config import KIND
import qa as QA, analyst as AN, live_engine as LE, rag, copilot_pro as CP, entities as EN
import views_core as VC
dom = importlib.import_module("domain_franchise" if KIND == "Franchise" else "domain_freight")
EXAMPLES = ["Which outlets are at highest risk?", "Why is OUT-007 flagged?", "How is inventory holding up?", "Top 5 outlets by revenue"]

def boot():
    from db import init_db; from seed_data import seed_all
    init_db(); seed_all(); LE.init_live_tables(); rag._seed()
    try: dom.bootstrap()                               # the live app does this at start: creates sales / attendance / purchase_orders and the 90-day history
    except Exception as e: print("bootstrap skipped:", repr(e), file=sys.stderr)
    try: LE.run_cycle(dom, "eval", "warm up")          # one agent cycle so VC.decision() has findings, like the background worker gives the live app
    except Exception as e: print("agent cycle skipped:", repr(e), file=sys.stderr)

def ask(q, sid="eval", owner="admin@infosys.com"):
    """Offline copy of server.copilot() for English questions with no language model. Returns dict(route, text, ms, sql)."""
    t0 = time.time(); ms = lambda: round((time.time() - t0) * 1000)
    en = q; dec = VC.decision()
    direct, en, pres, notes, pids = CP.prepare(KIND, en, sid, dom, VC.decision, EXAMPLES, None, False)
    if direct: return {"route": direct.get("route", "chat"), "text": direct["text"], "ms": ms(), "sql": direct.get("sql", ""), "chart": False, "note": direct.get("note", "")}
    analytic = bool(re.search(r"\b(why|explain|reason|recommend|should|suggest|advise|what to do|how can|how do|improve|summar)", en, re.I))
    exact = None
    try: exact = pres or AN.answer(KIND, en, None, dec, dom) or QA.answer(KIND, en, None, False)
    except Exception as e: print("qa failed:", repr(e), file=sys.stderr)
    try:
        kf = CP.knowledge_first(en, pids, exact, rag.search(en, owner, 8, "hybrid", False)) if exact and exact.get("answer") else None
        if kf and kf[0] == "taught": return {"route": "taught", "text": kf[1]["answer"] + "\n\n**Source:** taught answer, added by " + str(kf[1]["by"]), "ms": ms(), "sql": ""}
        if kf: exact = None; pres = None                                                                                        # Step 3: policy wording / table dump -> documents first
    except Exception: pass
    try:
        if exact and exact.get("answer") and CP.is_knowledge_q(en) and CP.weak_match(en, exact): exact = None; pres = None
    except Exception: pass
    fast = bool(exact and exact.get("answer") and (not analytic or exact.get("complete")))
    kno = bool(not (exact and exact.get("answer")) and not pids and (CP.is_knowledge_q(en) or CP.is_term_q(en)))
    trace = []
    if not (fast or kno):
        try: dd = LE.run_cycle(dom, "copilot", en) if not dec else {"narrative": dec["narrative"], "actions": [], "agents": dec["ev"].get("agents", {})}
        except Exception: dd = {"narrative": "", "actions": [], "agents": {}}
        planned = dom.plan(en); trace = [{"agent": k, "risk": v["risk"], "finding": v["summary"][:160]} for k, v in dd.get("agents", {}).items() if k in planned]
    kb = CP.relevant(en, rag.search(en, owner, 3, "hybrid", False)) if fast else rag.search(en, owner, 8, "hybrid", False)
    ans = ""; kba = None; kgap = False
    if not (exact and exact.get("answer")):
        kba = CP.kb_answer(en, [h for h in kb if h.get("via") != "live"])
        if kba: ans = kba
        elif (CP.is_knowledge_q(en) or CP.is_term_q(en)) and not pids:
            ans = "I do not have a document on that topic in the knowledge base yet, and the database has no numbers for it."; kgap = True
        else:
            ans = "I could not compute an exact answer to that from the tables. What the agents responsible for this question found:\n" + "\n".join(f"- **{t['agent']}** ({t['risk']}): {t['finding']}" for t in trace)
    lead = exact["answer"] if exact and exact.get("answer") else ""
    df = exact.get("df") if exact else None
    tbl = QA.md(df) if df is not None else ""
    text = (lead + ("\n\n" + ans if ans else "")) + (("\n\n" + tbl) if tbl else "")
    if exact and exact.get("answer"): route = "exact" if fast or not analytic else "exact+llm"
    elif kba: route = "knowledge"
    elif kgap or ans.startswith("I could not compute"): route = "unanswered"
    else: route = "agents+llm"
    if route in ("exact", "agents+llm", "exact+llm") and CP.weak_match(q, {"answer": text, "sql": (exact or {}).get("sql", "")}): route = "weak"
    chart = False
    if exact and exact.get("answer"):
        try: cb, _sg, _has = CP.decorate(KIND, sid, en, exact, pids); chart = bool(cb)
        except Exception: pass
    return {"route": route, "text": text, "ms": ms(), "sql": (exact or {}).get("sql", ""), "weak": route == "weak", "chart": chart, "note": "; ".join(notes or [])}

def verdict(route): return "UNANSWERED" if route == "unanswered" else ("Weak match" if route == "weak" else "Answered")

def load_questions(path):
    with open(path, newline="", encoding="utf-8-sig") as f: rows = list(csv.DictReader(f))
    return rows

def teach_all(rows, by="admin@infosys.com"):
    n = 0
    for r in rows:
        if CP.teach(r.get("question", ""), r.get("answer", ""), r.get("keywords", ""), by): n += 1
    return n

def run(questions, label, out_dir="."):
    out = []; t0 = time.time()
    for i, q in enumerate(questions, 1):
        r = ask(q, sid=f"{label}-{i}"); out.append({"question": q, "result": verdict(r["route"]), "route": r["route"], "ms": r["ms"], "reply": r["text"][:160].replace("\n", " ")})
    n = len(out); c = collections.Counter(o["result"] for o in out)
    summ = {"label": label, "questions": n, "answered": c["Answered"], "weak": c["Weak match"], "unanswered": c["UNANSWERED"],
            "answer_rate_pct": round(100 * c["Answered"] / max(n, 1), 1), "median_ms": round(statistics.median([o["ms"] for o in out]), 1) if out else 0,
            "routes": dict(collections.Counter(o["route"] for o in out)), "seconds": round(time.time() - t0, 1)}
    p = os.path.join(out_dir, f"eval_{label}.csv")
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["question", "result", "route", "ms", "reply"]); w.writeheader(); w.writerows(out)
    return summ, out

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", help="CSV with a 'question' column (taught_questions.csv or questions.csv)")
    ap.add_argument("--no-taught", action="store_true", help="do NOT teach the CSV answers first (this is the 'before' run)")
    ap.add_argument("--label", default="run"); ap.add_argument("--out", default=".")
    a = ap.parse_args(); boot()
    rows = load_questions(a.csv)
    if not a.no_taught and "answer" in rows[0]: print("taught:", teach_all(rows))
    summ, _ = run([r["question"] for r in rows], a.label, a.out); print(json.dumps(summ, indent=1))
