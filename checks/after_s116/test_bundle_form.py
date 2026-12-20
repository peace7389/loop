"""The server's fields for the bundle's six switches (the operator's decisions 3a-3f of 2026-12-18), modelled on after_s089/test_keep_open_form.py:
report_lines (needs report_tree and an RDMA brief), not_yet_run and gap_limit (an RDMA brief), evidence_checks (needs change_fixed), run_labels (needs
instruments), close_part (needs test_look). Each is sent as --x on for a new session when true with its need; refused without it or as a non-boolean;
left out or false: not sent; a continued session gets none. The bundle's body (checks/autopilot/body_bundle.json, and the same with the hold-out's
brief) passes the runner's check and gives all eight bundle flags. Nothing is started (control.start_session with Popen replaced); loop.py runs only
to --help with the model server's list a stand-in.
    python3 -I test_bundle_form.py SCRATCH_DIR"""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "after_s088"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "autopilot"))
from common import say, setup, session, server, start, end, TREE  # noqa: E402

loop, tools, rdma = setup(sys.argv[1])
session(loop, tools, rdma, "s089")   # a stored session to continue (its copy, no drafts)
SIX = {"report_lines": "--report-lines", "not_yet_run": "--not-yet-run", "gap_limit": "--gap-limit", "evidence_checks": "--evidence-checks",
       "run_labels": "--run-labels", "close_part": "--close-part"}
EIGHT = {**SIX, "keep_open": "--keep-open", "shown_same_answer": "--shown-same-answer"}
# the kept setup: current_setup.json with the eight bundle switches off (every need of the six is in it). Since the bundle went live (12-18 20:59,
# 32a3e297) current_setup.json IS the bundle, all eight on, and taken as it is the kept setup's checks failed (10, found 12-20)
SETUP = {**json.loads((TREE / "checks/autopilot/current_setup.json").read_text()), **{k: False for k in EIGHT}}
NEED = {"report_lines": "report_tree", "evidence_checks": "change_fixed", "run_labels": "instruments", "close_part": "test_look"}
nordma = next((p.stem for p in sorted((Path(os.environ["HOME"]) / "project/briefs").glob("*.json")) if not tools.is_rdma(json.loads(p.read_text()))), None)
on_all = {**SETUP, **{k: True for k in EIGHT}}
bodies = {"all on": on_all, "all on, hold-out": {**on_all, "brief": "long-cable-length"}, "kept setup": SETUP,
          "continued": {**on_all, "session": "s089", "picture": False}}   # picture is refused for a continued session (its own rule)
for k in SIX:
    bodies[f"{k} alone"] = {**SETUP, k: True}
    bodies[f"{k} not a boolean"] = {**SETUP, k: "on"}
    bodies[f"{k} false"] = {**SETUP, k: False}
for k, need in NEED.items():
    bodies[f"{k} without {need}"] = {**{x: v for x, v in SETUP.items() if x != need}, k: True,
                                     **({"prediction_source": False, "number_context": False, "untested_label": False} if need == "report_tree" else {}),
                                     **({"keep_open": False} if need == "test_look" else {})}
for k in ("report_lines", "not_yet_run", "gap_limit"):
    bodies[f"{k} with a brief of no RDMA network"] = {**SETUP, "brief": nordma, "change_fixed": False, "picture": False, "idle_note": False,
                                                       "records": False, "instruments": False, "number_context": False, k: True}
o = server(bodies)
cmd = lambda k: (o.get(k) or {}).get("cmd") or []
ref = lambda k: (o.get(k) or {}).get("refused") or [None, ""]
after = lambda c, f: c[c.index(f) + 1] if f in c else None

for name in ("all on", "all on, hold-out"):
    c = cmd(name)
    say(bool(c) and all(after(c, f) == "on" for f in EIGHT.values()), f"{name}: the eight bundle flags sent as on ({[f for f in EIGHT.values() if after(c, f) != 'on'] or 'all'})")
c = cmd("kept setup")
say(bool(c) and not any(f in c for f in EIGHT.values()), "the kept setup (current_setup.json): none of the eight sent")
for k, f in SIX.items():
    say(after(cmd(f"{k} alone"), f) == "on" and sum(x in cmd(f"{k} alone") for x in SIX.values()) == 1, f"{k} true with its needs: {f} on, and no other of the six")
    r = ref(f"{k} not a boolean")
    say(r[0] == 400 and k in str(r[1]), f"{k} \"on\" (not a boolean): refused ({str(r[1])[:70]})")
    say(bool(cmd(f"{k} false")) and f not in cmd(f"{k} false"), f"{k} false: not sent")
for k, need in NEED.items():
    r = ref(f"{k} without {need}")
    say(r[0] == 400 and k in str(r[1]) and need in str(r[1]), f"{k} without {need}: refused ({str(r[1])[:90]})")
for k in ("report_lines", "not_yet_run", "gap_limit"):
    r = ref(f"{k} with a brief of no RDMA network")
    say(nordma and r[0] == 400 and k in str(r[1]) and "RDMA" in str(r[1]), f"{k} with {nordma} (no RDMA network): refused ({str(r[1])[:80]})")
cc = cmd("continued")
say(bool(cc) and after(cc, "--session") == "s089" and not any(f in cc for f in EIGHT.values()), f"a continued session (s089), every field true with its needs: started without any of the eight ({' '.join(cc[cc.index('--session'):][:2]) if '--session' in cc else o.get('continued')})")

import runner  # noqa: E402  (this tree's runner: its check of a start file)
bb = json.loads((TREE / "checks/autopilot/body_bundle.json").read_text())
say(bb == on_all, "checks/autopilot/body_bundle.json is the kept setup with the eight bundle switches on, nothing else changed")
say(runner.check_body(bb) is None and runner.check_body({**bb, "brief": "long-cable-length"}) is None, f"the runner accepts it, and its hold-out ({runner.check_body(bb)})")
say(all(k in runner.SWITCHES for k in EIGHT) and runner.check_body({**bb, "close_part": "on"}) is not None, "the runner knows the eight switches; a non-boolean is refused")
code, err, left = start(["--close-part", "maybe"])   # argparse's refusal prints the usage, every flag with its choices
say(code == 2 and all(f"[{f} {{on,off}}]" in " ".join(err.split()) for f in EIGHT.values()) and not left, "loop.py takes the eight flags, each on or off (its usage)")
end()
