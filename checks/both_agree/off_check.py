"""--both-agree off changes nothing (the operator, 2026-12-30 ~23:15: "With it off, every text the agents read stays byte for byte, for all
briefs"). For each stored session, checks/after_s116/crash_replay.py (its stored answers; no model, nothing simulated, no network) runs:
  base   the harness of BASE (the commit this branch started from, by git archive), the switch unknown there
  new    this tree's harness, the switch left out
  off    this tree's harness, --both-agree off
  on     (the control, the first session only) this tree's harness, --both-agree on: it must differ in requests, records and session.json
with the session's own flags; and, for a session of today's RDMA briefs, base and new again with the runner's start body
(checks/autopilot/current_setup.json, turned into flags by each tree's own control.py, the session's brief in it). Compared byte for byte with
base: every request each agent was sent (calls.jsonl: agent, turn, step, instructions, request, temperature, most tokens, draft and the rest,
but not its time and seconds), every answer form handed to the model (crash_replay --forms), every record (ledger.jsonl, but not its time),
supervisor.jsonl, answers.jsonl, report.json, session.json (but not its times and the loop's command line). Reads only answers, records and runs
of the stored sessions (crash_replay.py never opens drafts.jsonl and keeps only the answer of calls.jsonl).
    python3 -I off_check.py SCRATCH [SID,SID,...]"""
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parent.parent
REAL = Path("/home/chunguck.kim/project")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
BASE = "8b47e2c6"   # origin/main when both-agree was branched (2026-12-30 23:2x)
TODAY = ["s212", "s211", "s210", "s209", "s208", "s207", "s206", "s205", "s199"]          # long-cable-compare-3 and long-cable-length, today's setup
OLDER = ["s131", "s116", "s101", "s088", "s076", "s075", "s074", "s069"]                   # RDMA, older switch sets and briefs (compare, compare-2, adaptive-short, long-cable)
OTHER = ["s050", "s055", "s056", "s059", "s061", "s062", "s063", "s065", "s067", "s068"]  # two hosts, three hosts, four hosts (networks of ns-3), the arm supervised
TIMES = {"ts", "at", "seconds"}
META_TIMES = {"started", "ended", "command", "pid", "log"}

scr = Path(sys.argv[1]).resolve()
assert "scratch" in str(scr)
sids = sys.argv[2].split(",") if len(sys.argv) > 2 else TODAY + OLDER + OTHER
base_tree = scr / "base_tree"
if not (base_tree / "harness/loop.py").is_file():
    base_tree.mkdir(parents=True, exist_ok=True)
    subprocess.run(f"git -C {TREE} archive {BASE} harness | tar -x -C {base_tree}", shell=True, check=True)
BODY = REAL / "checks/autopilot/current_setup.json"


def run(kind, sid):
    out = scr / kind / sid
    forms = scr / "forms" / f"{kind}_{sid}.jsonl"
    forms.parent.mkdir(parents=True, exist_ok=True)
    forms.unlink(missing_ok=True)
    args = [PY, "-I", str(TREE / "checks/after_s116/crash_replay.py"), str(out), sid, "--forms", str(forms)]
    if kind.startswith("base"):
        args += ["--harness", str(base_tree)]
    if kind.endswith("body"):
        args += ["--body", str(BODY)]
    if kind == "off":
        args += ["--both-agree", "off"]
    if kind == "on":   # the control: the switch on must show in the comparison
        args += ["--both-agree", "on"]
    p = subprocess.run(["nice", "-n", "19"] + args, capture_output=True, text=True, timeout=1800, cwd=TREE / "checks/after_s116")
    res = next((x for x in p.stdout.splitlines() if x.startswith("RESULT")), "RESULT none")
    return kind, sid, res, out / "home/project/sessions" / sid, forms


def lines(path, drop=()):
    if not path.is_file():
        return None
    out = []
    for x in path.read_text().splitlines():
        if x.strip():
            d = json.loads(x)
            out.append({k: v for k, v in d.items() if k not in drop} if isinstance(d, dict) else d)
    return out


def meta(path):
    if not path.is_file():
        return None
    m = json.loads(path.read_text())
    return {k: v for k, v in m.items() if k not in META_TIMES}


def files(folder, forms):
    return {"calls.jsonl": lines(folder / "calls.jsonl", TIMES), "forms": lines(forms), "ledger.jsonl": lines(folder / "ledger.jsonl", TIMES),
            "supervisor.jsonl": lines(folder / "supervisor.jsonl"), "answers.jsonl": lines(folder / "answers.jsonl"),
            "report.json": json.loads((folder / "report.json").read_text()) if (folder / "report.json").is_file() else None,
            "session.json": meta(folder / "session.json")}


# the code itself: which of loop.py's top-level functions and assignments differ from BASE's (every text an agent reads is built by one of them)
import ast


def tops(src):
    out = {}
    for n in ast.parse(src).body:
        if isinstance(n, (ast.FunctionDef, ast.ClassDef)):
            out[n.name] = ast.get_source_segment(src, n)
        elif isinstance(n, ast.Assign):
            for tg in n.targets:
                if isinstance(tg, ast.Name):
                    out[tg.id] = ast.get_source_segment(src, n)
    return out


for name in ("loop.py", "control.py", "tools.py", "rdma.py", "prompt.txt", "schema.json", "records.py", "instruments.py", "picture.py"):
    old_src, new_src = (base_tree / "harness" / name).read_text(), (TREE / "harness" / name).read_text()
    if not name.endswith(".py"):
        print(f"harness/{name}: {'the same' if old_src == new_src else 'CHANGED'}")
        continue
    a, b = tops(old_src), tops(new_src)
    changed, added = sorted(k for k in a if k in b and a[k] != b[k]), sorted(k for k in b if k not in a)
    print(f"harness/{name}: changed {changed or 'nothing'}; added {added or 'nothing'}; removed {sorted(k for k in a if k not in b) or 'nothing'}")

jobs = [(k, s) for s in sids for k in ("base", "new", "off")] + [(k, s) for s in sids if s in TODAY for k in ("base_body", "new_body")] + [("on", sids[0])]
with ThreadPoolExecutor(16) as ex:
    done = list(ex.map(lambda j: run(*j), jobs))
got = {(k, s): (res, folder, forms) for k, s, res, folder, forms in done}
bad, rows = [], []
for s in sids:
    for k, ref in (("new", "base"), ("off", "base"), ("new_body", "base_body")):
        if (k, s) not in got:
            continue
        (r1, f1, m1), (r0, f0, m0) = got[(k, s)], got[(ref, s)]
        a, b = files(f1, m1), files(f0, m0)
        diff = [n for n in a if a[n] != b[n]]
        calls = len(b["calls.jsonl"] or [])
        recs = len(b["ledger.jsonl"] or [])
        same = not diff and r1 == r0
        rows.append((s, k, ref, same, calls, recs, r0, r1, diff))
        if not same:
            bad.append(f"{s} {k}: {', '.join(diff) or r1}")
print(f"{'session':8} {'replay':9} {'against':9} {'byte for byte':14} {'requests':8} {'records':7}  replays")
for s, k, ref, same, calls, recs, r0, r1, diff in rows:
    print(f"{s:8} {k:9} {ref:9} {'yes' if same else 'NO: ' + ', '.join(diff):14} {calls:8} {recs:7}  {r0[7:]} / {r1[7:]}")
(r1, f1, m1), (r0, f0, m0) = got[("on", sids[0])], got[("base", sids[0])]
a, b = files(f1, m1), files(f0, m0)
seen = [n for n in a if a[n] != b[n]]
print(f"{sids[0]:8} {'on':9} {'base':9} {'differs in ' + ', '.join(seen) if seen else 'NO DIFFERENCE'}  (the control: the switch on shows)")
if not {"calls.jsonl", "ledger.jsonl", "session.json"} <= set(seen):
    bad.append(f"the control: --both-agree on is not seen in {sids[0]}'s requests, records and session.json")
n_calls = sum(r[4] for r in rows)
print(f"\n{len(rows)} comparisons of {len(sids)} sessions, {n_calls:,} requests to the agents compared with their answer forms, {sum(r[5] for r in rows):,} records")
print("RESULT", "PASS" if not bad else "FAIL: " + " | ".join(bad))
sys.exit(1 if bad else 0)
