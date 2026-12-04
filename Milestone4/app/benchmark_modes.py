"""Milestone 4 Step 3: measure ONE Docker mode over the same 20 questions. Run it once per mode, against the running container.

    docker compose up -d --build                      # AI_MODE=full | lite | off | auto  in .env
    python benchmark_modes.py --base http://localhost:8000 --container franchiseops --label FULL

It logs in with the demo admin, waits until the models finished loading, reads the mode / model / device / load seconds from /api/health,
asks the 20 questions, records seconds per answer and tokens per second (the answer trace), and reads the container memory with `docker stats`.
Output: benchmark_<label>.csv (one row per question) and a one-line summary you paste into the README tuning table.
"""
import argparse, csv, json, os, statistics, subprocess, sys, time
import requests
Q20 = ["What is a stock keeping unit (SKU)?", "Explain input tax credit in GST.", "What is bank reconcilition?", "How many hours of overtime are allowed in a week?",
       "When is a secondary supplier required?", "What markdown applies to perishables within 24 hours of expiry?", "Who can access employee records?", "What is the late payment charge on royalty?",
       "Top 5 outlets by revenue", "Why is OUT-016 flagged, and what would raise its score?", "Compare OUT-001 and OUT-002", "Revenue by tier", "Show open tickets",
       "What is the franchise fee for opening an outlet on the moon?", "What is the policy on drone deliveries?", "How is the loyalty tier in Antarctica decided?", "hello",
       "Which outlets are at highest risk and what should we do?", "Wich outlets have the hghest revnue?", "Show revenue by tier as a chart"]
ap = argparse.ArgumentParser(); ap.add_argument("--base", default="http://localhost:8000"); ap.add_argument("--label", required=True); ap.add_argument("--container", default="")
ap.add_argument("--email", default=os.environ.get("BENCH_EMAIL", "admin@infosys.com")); ap.add_argument("--password", default=os.environ.get("BENCH_PASSWORD", "Admin@123")); ap.add_argument("--wait", type=int, default=900)
a = ap.parse_args(); s = requests.Session(); t_start = time.time()
while True:                                                        # wait for the web server, then for the models
    try:
        h = s.get(a.base + "/api/health", timeout=5).json()["gpu"]; m = h["models"]
        if all(m[k]["state"] in ("ready", "failed", "disabled") for k in ("llm", "nllb", "embed", "rerank")): break
    except Exception: pass
    if time.time() - t_start > a.wait: sys.exit("models did not finish loading in time")
    time.sleep(3)
r = s.post(a.base + "/api/login", json={"login": a.email, "password": a.password}); assert r.ok, r.text
def mem():
    if not a.container: return None
    try: return subprocess.check_output(["docker", "stats", "--no-stream", "--format", "{{.MemUsage}}", a.container], text=True, timeout=30).strip()
    except Exception: return None
mem_idle = mem(); rows = []
for i, q in enumerate(Q20, 1):
    t0 = time.time(); final = {}; route = ""
    with s.post(a.base + "/api/copilot", json={"q": q, "sid": f"bench-{a.label}-{i}"}, stream=True, timeout=300) as resp:
        for ln in resp.iter_lines():
            if ln.startswith(b"data: "):
                try: ev = json.loads(ln[6:])
                except Exception: continue
                if ev.get("ev") == "final": final = ev
    sec = round(time.time() - t0, 2); rows.append({"n": i, "question": q, "seconds": sec, "tok_s": final.get("tok_s"), "chars": len(final.get("text", "")), "reply": final.get("text", "")[:100].replace("\n", " ")})
    print(f"{i:2d}  {sec:6.2f}s  tok/s {final.get('tok_s')}  {q[:55]}")
mem_after = mem()
with open(f"benchmark_{a.label}.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
secs = [r["seconds"] for r in rows]; toks = [r["tok_s"] for r in rows if r["tok_s"]]
load = max([x.get("sec") or 0 for x in m.values()] or [0])
print("\nSUMMARY (paste into the README):")
print(f"| {a.label} | mode {h['mode'].upper()} | LLM {m['llm']['state']} {m['llm'].get('name') or ''} {m['llm'].get('quant') or ''} on {m['llm'].get('device') or '-'} | NLLB {m['nllb']['state']} | load {load}s | memory idle {mem_idle} / after 20 questions {mem_after} | median {statistics.median(secs):.2f}s, mean {statistics.mean(secs):.2f}s, slowest {max(secs):.2f}s per answer | {round(statistics.median(toks), 1) if toks else '-'} tokens/s |")
