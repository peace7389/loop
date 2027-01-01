"""Blind scoring inputs (autopilot, 2026-12-15): for each session, only what the researcher wrote in its final report, plus the ideas list (b)
with each idea's standing, plus which key points count (compare.py); every harness addition removed (added, rulings, the ideas the harness
attached), and the prediction's from and how (they reveal --prediction-source). Each file gets a neutral name; the map stays private.
Drafts are never read (sessions are copied without drafts.jsonl; draft records in the ledger are skipped by type).
    python3 -I build_blind.py SCRATCH_DIR SID [SID ...]
A hold-out session (brief long-cable-length) is scored with that key's own checklist (KEY_length.md beside KEY.md): every item counts,
except the adaptive_short item, which counts only if the session ran adaptive_short (the main key's rule: a point counts only if the
session ran that setting)."""
import json, os, random, subprocess, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "after_s088"))   # TRIAL ONLY (branch trial-missing): this tree's own, not main's
from common import setup, session  # noqa: E402

OUT = Path(os.environ.get("BLIND_OUT", "/home/chunguck.kim/research/tools/autopilot/blind"))   # BLIND_OUT: a scratch copy, for the checks only
OLD = ("goal", "recommendation", "expected", "limit", "explanation", "holds_when", "breaks_when", "claims", "open_questions", "no_difference")
TREE = ("surprise", "tree", "prediction", "lesson", "compared", "recommendation", "open_questions")   # compared (--report-lines, 12-18): the why with what
#   each setting gave and its records, which the harness writes into it from the records (decision 3a); a report without it is as before
HOLD = ("gradual loss", "steep fall and resends", "reordering past the buffer", "a rule for where resends begin", "the rule tested",
        "adaptive_short", "no unmeasured cause")
# long-cable-multi-flow (2026-12-31, the operator's key KEY_multi_flow.md beside KEY.md: "six points, each graded yes, partly or no"): every
# point counts (no point of that key depends on a setting having been run; its own grades say what a run must show); the key's headings
MULTI_FLOW = ("The size of the difference", "The cause: packets are dropped because the headroom is too small for the long cable",
              "More flows per server is what turns a moderate loss into a collapse", "The dial (how many servers take the cross-site flows)",
              "The best settings at 1,000 km, with the switch memory as it is", "What still limits goodput at the best setting")
scr, sids = sys.argv[1], sys.argv[2:]
loop, tools, rdma = setup(scr)
mp = json.loads((OUT / "map.json").read_text()) if (OUT / "map.json").is_file() else {}
used = set(mp.values())
for sid in sids:
    meta, led, rep, brief = session(loop, tools, rdma, sid)
    keys = TREE if "tree" in rep else OLD
    mine = {}
    for k in keys:
        v = rep.get(k)
        if k == "claims" and isinstance(v, list):
            v = [{kk: vv for kk, vv in c.items() if kk != "rulings"} for c in v if isinstance(c, dict)]
        if k == "prediction" and isinstance(v, dict):
            v = {kk: vv for kk, vv in v.items() if kk not in ("from", "how")}
        if k == "open_questions":
            v = list(v or []) + list(rep.get("settled_by_another_test") or [])   # the researcher's own lines the harness moved
        if v not in (None, "", [], {}):
            mine[k] = v
    if (meta.get("brief") == "long-cable-multi-flow" or os.environ.get("BLIND_BEYOND") == "1") and rep.get("beyond_brief") not in (None, []):
        # 2026-12-31: the fixed settings the researcher recommends changing stand in the report beside the recommendation (the harness
        # refuses them inside it), and the multi-flow key's point 5 asks whether the recommended setting was run: shown right after it; for
        # multi-flow always, for every other brief only with BLIND_BEYOND=1 (score_bb.py, the second way; filing and score_f2 as before)
        items = list(mine.items())
        at = next((i + 1 for i, (k, _) in enumerate(items) if k == "recommendation"), len(items))
        mine = dict(items[:at] + [("beyond_brief", rep["beyond_brief"])] + items[at:])
    ideas = [{"id": i["id"], "standing": i["standing"], "the result it explains": i.get("result"), "the guess": i.get("guess"),
              "standing in words": (i.get("says") or "")[:400]} for i in loop.idea_list(led, final=True)]
    if meta.get("brief") == "long-cable-length":   # the hold-out: its own checklist of 7
        short = any((r["body"].get("params") or {}).get("routing") == "adaptive_short" for r in led if r.get("type") == "simulation")
        counts = {f"{i} {n}": (short if i == 6 else True) for i, n in enumerate(HOLD, 1)}
    elif meta.get("brief") == "long-cable-multi-flow":   # its own key of 6, every point counts
        counts = {f"{i} {n}": True for i, n in enumerate(MULTI_FLOW, 1)}
    else:
        cmp = json.loads(subprocess.run(["/home/chunguck.kim/miniforge3/bin/python3", "-I", str(Path(__file__).resolve().parents[1] / "baseline/compare.py"), sid],   # TRIAL ONLY: this tree's,
                                        capture_output=True, text=True, env={"HOME": str(Path(os.environ["TRIAL_REAL"]).parent) if os.environ.get("TRIAL_REAL") else "/home/chunguck.kim"}).stdout.splitlines()[0])   # and the trial's sessions
        counts = cmp["key points that count (the session ran the setting)"]
    name = mp.get(sid) or next(n for n in (f"R{random.randint(100, 999)}" for _ in range(10000)) if n not in used)
    used.add(name); mp[sid] = name
    (OUT / f"{name}.json").write_text(json.dumps({"report": mine, "ideas (b)": ideas, "key points that count": counts}, indent=1, ensure_ascii=False))
    print(f"{name}: report parts {list(mine)}, ideas {len(ideas)}, counting {[k for k, v in counts.items() if v]}")
(OUT / "map.json").write_text(json.dumps(mp, indent=1))
