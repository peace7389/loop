"""Stage 1 (2026-12-12, R2): measure and an experiment's measurements read `of` and the level statistics through one place (tools.of_tree,
of_names, LEVEL_STATS). What they answer must not change: the same inputs to the old and the new harness give the same text, refusals
included. On a copy of two stored runs (r001 with its probe at 1 ms, r002 at 10 us); no model, no simulation.
    python3 -I same_refusals.py OLD_HARNESS NEW_HARNESS SESSION_COPY BRIEF_JSON"""
import json, subprocess, sys
code = r'''
import json, sys; from pathlib import Path
H, sess, bj = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]); sys.path.insert(0, str(H))
import tools, loop
brief = json.loads(bj.read_text()); tools.SESSION, tools.BRIEF = sess, brief
cols = ["goodput_gbps", "max_queue_kb", "pfc_pauses"]
OFS = ["goodput_gbps", "goodput_gbps / 25", "abs(goodput_gbps - 3)", "max(goodput_gbps, 1)", "nosuch", "goodput_gbps +", "", None, 3, "__import__('os')",
       "goodput_gbps ** 2", "goodput_gbps[0]", "x.y", "lambda: 1", "goodput_gbps if 1 else 2", "probe:goodput_gbps", "min(nosuch, goodput_gbps)"]
STATS = list(tools.MEASURE_STATS) + ["crossings", "corr", "lag", "median", None]
LEVELS = [None, 1.0, 3, "1", True]
out = []
for run in ("r001", "r002", "r999"):
    for of in OFS:
        for st in STATS:
            for lv in (LEVELS if st in ("time_above", "first_time_below", "crossings", "mean") else [None]):
                for w in ((None, None), (0.15, 0.2), (0.2, 0.15), ("a", None)):
                    try:
                        r = tools.measure(run, of, st, w[0], w[1], lv) if st is not None else tools.measure(run, of)
                    except Exception as e:
                        r = "raised " + type(e).__name__ + ": " + str(e)[:200]
                    out.append(["measure", run, of, st, lv, w, json.dumps(r, sort_keys=True, default=str)])
ex_runs = [{"label": "a", "params": {}}]
MS = [None, [], "x", [1], [{}] * 9]
for of in OFS:
    for st in STATS:
        for lv in LEVELS:
            MS.append([{"name": "m_one", "of": of, "stat": st, "t_from": None, "t_to": None, "level": lv}])
MS += [[{"name": n, "of": "goodput_gbps", "stat": "mean"}] for n in ("A", "a", "goodput_frac", "ok_name", "x" * 40)]
MS += [[{"name": "m", "of": "goodput_gbps", "stat": "mean"}, {"name": "m", "of": "goodput_gbps", "stat": "mean"}]]
MS += [[{"name": "m_two", "of": "goodput_gbps", "stat": "corr", "with": "max_queue_kb"}], [{"name": "m_two", "of": "goodput_gbps", "stat": "mean", "with": "nosuch"}]]
for ms in MS:
    try:
        r = loop.measurement_problem({"runs": ex_runs, "measurements": ms}, brief)
    except Exception as e:
        r = "raised " + type(e).__name__ + ": " + str(e)[:200]
    out.append(["measurements", json.dumps(ms, default=str), r])
print(json.dumps(out))
'''
old, new = (json.loads(subprocess.run([sys.executable, "-I", "-c", code, h, sys.argv[3], sys.argv[4]], capture_output=True, text=True, check=True).stdout) for h in sys.argv[1:3])
# a measurement with `with`: the old loop checked the field (for corr and lag, and the columns it names); the format has no such field and allows
# none (schema.json: additionalProperties false), so the model cannot send it. The new loop no longer looks at it: expected to differ.
WITH = '[{"name": "m_two", "of": "goodput_gbps", "stat": "mean", "with": "nosuch"}]'
diff = [(a, b) for a, b in zip(old, new) if a != b and not (a[0] == "measurements" and a[1] == WITH)]
print("the one input the format cannot carry (a measurement with `with`):", "old refused it, new takes it" if any(a[1] == WITH and a[-1] and not b[-1] for a, b in zip(old, new)) else "UNEXPECTED")
kinds = {}
for a in old:
    kinds.setdefault(a[0], set()).add(a[-1] if a[0] == "measurements" else a[-1][:60])
print(f"inputs: {len(old)} / {len(new)}; answers that differ: {len(diff)}; distinct answers: measure {len(kinds['measure'])}, measurements {len(kinds['measurements'])}")
for a, b in diff[:8]:
    print("  OLD", a, "\n  NEW", b)
print("RESULT: " + ("PASS" if not diff and len(old) == len(new) and len(kinds["measure"]) > 10 and len(kinds["measurements"]) > 5 else "FAIL"))
