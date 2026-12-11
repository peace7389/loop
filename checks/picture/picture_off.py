"""Each simulation's picture (plans/2026-12-11-simulation-picture-plan.md, section 5): the researcher's instructions and answer format of every
brief, in every arm, are the same, byte for byte, as sup-meanings' harness builds them, with --picture off; and, for the RDMA briefs, with it on
too (the instructions do not change: the block explains itself in its first line). Also the supervisor's system part for each brief. No model is
asked, nothing is run, no session is read. OLD is sup-meanings' harness unpacked (git archive sup-meanings harness); NEW the branch's harness/.
    python3 -I picture_off.py NEW_HARNESS_DIR OLD_HARNESS_DIR"""
import importlib.util, json, sys
from pathlib import Path

REAL = Path.home() / "project"
NEW, OLD = (Path(a).resolve() for a in sys.argv[1:3])
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


def load(name, d):
    sys.path.insert(0, str(d))
    for m in ("tools", "network", "rdma", "decision_rules", "session_figures", "picture", "thinking_cut"):   # each harness imports its own helpers
        sys.modules.pop(m, None)
    spec = importlib.util.spec_from_file_location(name, d / "loop.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    sys.path.pop(0)
    return m


new, old = load("loop_new", NEW), load("loop_old", OLD)
VARIANTS = [("hypotheses", False, False, True), ("hypotheses", False, True, True), ("plain", False, False, True), ("supervised", True, False, True),
            ("supervised", False, False, True), ("supervised", True, False, False)]   # the last: the no-rival mode


def texts(L, H, bid, arm, comp, short, rival, on=False):
    try:
        brief = {**L.tools.load_brief(bid), **L.tools.MANIFEST}
    except ValueError as e:   # a brief that cannot be started: the same in both harnesses
        return ("NOT LOADED", str(e)[:80])
    if on and not L.tools.is_rdma(brief):
        return None
    if on:   # as main() sets it for a new session
        L.PICTURE["on"] = True
    try:
        if L.tools.is_rdma(brief):
            brief["outputs"] = L.rdma.outputs(brief)
            brief["tools"] = L.rdma.tools_told(brief["tools"])
        elif brief.get("topology"):
            brief["outputs"] = L.network.outputs(brief["topology"])
            brief["tools"] = L.network.tools_told(brief["tools"])
        L.COMP["on"], L.COMP["rival"] = comp, rival
        schema = L.answer_format(json.loads((H / "schema.json").read_text()), brief)
        s, system = L.built_texts(schema, (H / "prompt.txt").read_text(), brief, arm, comp, short, rival=rival)
        return json.dumps(s), system, L._system_for_supervisor(brief)
    except Exception as e:
        return ("NOT BUILT", f"{type(e).__name__}: {str(e)[:80]}")
    finally:
        L.COMP["on"], L.COMP["rival"] = False, True
        if hasattr(L, "PICTURE"):
            L.PICTURE["on"] = False


print("TEXTS: every brief in every arm, old and new with the switch off; new with it on for the RDMA briefs")
briefs = sorted(p.stem for p in (REAL / "briefs").glob("*.json"))
same, differ, on_n, on_bad, lens = 0, [], 0, [], {}
for bid in briefs:
    for arm, comp, short, rival in VARIANTS:
        a, b = texts(old, OLD, bid, arm, comp, short, rival), texts(new, NEW, bid, arm, comp, short, rival)
        tag = f"{bid}/{arm}{'+comp' if comp else ''}{'+short' if short else ''}{'' if rival else '+norival'}"
        if a == b:
            same += 1
        else:
            differ.append(tag)
        if a[0] in ("NOT LOADED", "NOT BUILT"):
            continue
        c = texts(new, NEW, bid, arm, comp, short, rival, on=True)
        if c is None:
            continue
        on_n += 1
        if c != a:
            on_bad.append(tag)
        if arm == "supervised" and comp and rival:
            lens[bid] = len(a[1])
n = len(briefs) * len(VARIANTS)
say(same == n and not differ, f"switch off: the researcher's instructions, its answer format and the supervisor's system part the same, byte for byte, old and new: {same} of {n} "
    f"({len(briefs)} briefs x {len(VARIANTS)} arms and formats)" + (f": differ {', '.join(differ)}" if differ else ""))
say(on_n and not on_bad, f"switch on (RDMA briefs, every arm): the same three, byte for byte, as off: {on_n - len(on_bad)} of {on_n}" + (f": differ {', '.join(on_bad)}" if on_bad else ""))
rd = {b: v for b, v in lens.items() if new.tools.is_rdma({**new.tools.load_brief(b)})}
print(f"       the researcher's instructions (supervised, as deployed), RDMA briefs: {', '.join(f'{b} {v:,}' for b, v in sorted(rd.items()))}")
print("RESULT:", "PASS" if not FAILED else "FAIL " + " | ".join(FAILED))
sys.exit(1 if FAILED else 0)
