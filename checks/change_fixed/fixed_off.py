"""The mode in which a simulation may change fixed settings (plans/2026-12-11-change-fixed-settings-plan.md, section 5, proof (a)): with
--change-fixed off every brief's instructions and answer format, in every arm, are the same, byte for byte, as main's harness (fe1e51e) builds
them; with it on (RDMA briefs only) the instructions are still the same, byte for byte, and the format differs only by the mode's parts (a design's
fixed, the report's beyond_brief, the opened settings among the names varied, a need's varies and no_difference may take); the part of each
request (FIXED SETTINGS YOU MAY CHANGE, WITH A REASON) is measured for each RDMA brief. No model is asked, nothing is run, no session is read.
OLD is main's harness unpacked (git archive fe1e51e harness); NEW the branch's harness/.
    python3 -I fixed_off.py NEW_HARNESS_DIR OLD_HARNESS_DIR"""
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
    for m in ("tools", "network", "rdma", "decision_rules", "session_figures"):   # each harness imports its own helpers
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
    if on:   # as main() sets the mode for a new session
        L.FIXED.update(on=True, open=L.fixed_open(brief))
        L.tools.OPEN = tuple(L.FIXED["open"])
    try:
        if L.tools.is_rdma(brief):
            brief["outputs"] = L.rdma.outputs(brief, L.tools.OPEN) if on else L.rdma.outputs(brief)
            brief["tools"] = L.rdma.tools_told(brief["tools"])
        elif brief.get("topology"):
            brief["outputs"] = L.network.outputs(brief["topology"])
            brief["tools"] = L.network.tools_told(brief["tools"])
        L.COMP["on"], L.COMP["rival"] = comp, rival
        schema = L.answer_format(json.loads((H / "schema.json").read_text()), brief)
        s, system = L.built_texts(schema, (H / "prompt.txt").read_text(), brief, arm, comp, short, rival=rival)
        return json.dumps(s), system, (L.fixed_part(brief) if on else None)
    except Exception as e:
        return ("NOT BUILT", f"{type(e).__name__}: {str(e)[:80]}")
    finally:
        L.COMP["on"], L.COMP["rival"] = False, True
        if hasattr(L, "FIXED"):
            L.FIXED.update(on=False, open={})
            L.tools.OPEN = ()


def without_mode(s_on, names):
    """The format with the mode's parts taken out: what must be left is the format with the switch off."""
    s = json.loads(s_on)
    ex = s["properties"]["experiment"]["anyOf"][0]["properties"]
    del ex["runs"]["items"]["properties"]["fixed"]
    for e in ([ex["varied"]["items"]] if isinstance(ex.get("varied"), dict) and "enum" in ex["varied"].get("items", {}) else []) + \
             ([ex["needs"]["items"]["properties"]["varies"]] if "enum" in (((ex.get("needs") or {}).get("items") or {}).get("properties", {}).get("varies") or {}) else []):
        assert e["enum"][-len(names):] == names
        e["enum"] = e["enum"][:-len(names)]
    rp = s["properties"]["report"]["anyOf"][0]["properties"]
    if "enum" in ((rp.get("no_difference") or {}).get("items") or {}):
        assert rp["no_difference"]["items"]["enum"][-len(names):] == names
        rp["no_difference"]["items"]["enum"] = rp["no_difference"]["items"]["enum"][:-len(names)]
    del rp["beyond_brief"]
    return json.dumps(s)


print("TEXTS: every brief in every arm, old and new with the switch off; new with it on for the RDMA briefs")
briefs = sorted(p.stem for p in (REAL / "briefs").glob("*.json"))
same, differ, built, on_n, on_bad, parts = 0, [], 0, 0, [], {}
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
        built += 1
        c = texts(new, NEW, bid, arm, comp, short, rival, on=True)
        if c is None:
            continue
        on_n += 1
        names = list(new.fixed_open({**new.tools.load_brief(bid)}))
        try:
            fmt_ok = without_mode(c[0], names) == a[0]
        except (AssertionError, KeyError) as e:
            fmt_ok = False
        if not (c[1] == a[1] and fmt_ok and c[0] != a[0]):
            on_bad.append(tag + (" instructions" if c[1] != a[1] else " format"))
        parts[bid] = (len(c[2]), len(new.FIXED_RULE), len(names), len(a[1]) if arm == "supervised" and comp and rival else parts.get(bid, (0, 0, 0, 0))[3])
n = sum(1 for bid in briefs for v in VARIANTS)
say(same == n and not differ, f"switch off: instructions and format the same, byte for byte, old and new: {same} of {n} ({len(briefs)} briefs x {len(VARIANTS)} arms and formats)"
    + (f": differ {', '.join(differ)}" if differ else ""))
say(on_n and not on_bad, f"switch on (RDMA briefs, every arm): the instructions the same, byte for byte, as off; the format is the off format plus the mode's parts only: {on_n - len(on_bad)} of {on_n}"
    + (f": differ {', '.join(on_bad)}" if on_bad else ""))
for bid, (n_part, n_rule, n_open, n_sys) in parts.items():
    print(f"       {bid}: the request's part {n_part:,} characters (rule {n_rule:,}, {n_open} opened settings), about {n_part // 4:,} tokens; the instructions (supervised, as deployed) {n_sys:,}, unchanged")
off_part = new.fixed_part({"system": {}})
say(off_part == "", "switch off: the request's part is empty")
print("RESULT:", "PASS" if not FAILED else "FAIL " + " | ".join(FAILED))
sys.exit(1 if FAILED else 0)
