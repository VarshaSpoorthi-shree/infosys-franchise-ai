"""OFF-mode speed without the web server: start-up time, memory and seconds per answer for the 20 benchmark questions (same list as benchmark_modes.py)."""
import time, resource, statistics, json, sys, re
t0 = time.time()
import copilot_eval as E
src = open("benchmark_modes.py").read(); Q20 = eval(re.search(r"Q20 = (\[.*?\])\n", src, re.S).group(1))
E.boot(); E.teach_all(E.load_questions(sys.argv[1])); E.teach_all(E.load_questions(sys.argv[2])); boot = round(time.time() - t0, 2)
for q in Q20[:3]: E.ask(q)                                         # warm caches like the first users do
rows = []
for rep in range(5):
    for q in Q20:
        r = E.ask(q, sid=f"b{rep}"); rows.append((q, r["ms"], r["route"]))
ms = [x[1] for x in rows]; rss = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)
out = {"start_and_load_s": boot, "peak_memory_mb": rss, "answers_timed": len(ms), "median_ms": statistics.median(ms), "mean_ms": round(statistics.mean(ms), 1), "p95_ms": sorted(ms)[int(.95 * len(ms))], "slowest_ms": max(ms),
       "slowest_questions": sorted({(q, m) for q, m, _ in rows}, key=lambda x: -x[1])[:3]}
print(json.dumps(out, indent=1)); json.dump(out, open("../results/bench_OFF_offline.json", "w"), indent=1)
