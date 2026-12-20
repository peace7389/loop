"""THIRD_TRY (2026-12-20, after s128; the operator: "Third try (option 1): yes, build it on a branch while s129 runs"). s128 ended without a
report: both attempts of its last turn's reply were cut off by the model (a blank run inside the JSON up to the token limit). With THIRD_TRY a
last turn (modes budget and report) whose second attempt was cut off sends the same request a third time; an ordinary turn keeps two attempts.
The checks run this tree's harness through checks/after_s116/crash_replay.py (stored answers only, no model, no simulator) with
--stored-finish on (each stored answer comes with its stored finish_reason, so a cut reply goes the harness's way for a cut answer, as in the
session) and, where named, --cut-twice on (a stored cut reply is given twice: two cut attempts). With BEFORE (a tree without the change, e.g.
the main checkout) each replay also runs on BEFORE's harness, to show what the change alters.
    python3 -I test_third_try.py SCRATCH [BEFORE]
T1  third_try: true only in a last turn (budget, report) whose second attempt was cut off
T2  the reply loop: three attempts at most, the third only through third_try, was_cut set only by a cut answer
T3  s128 as stored (its last turn: two cut replies): the third attempt is asked (cut again: the stored session has no third answer), and the
    session ends as it did, without a report; BEFORE asks two. The records are the stored ones but for the malformed record's parent (one
    more draft record before it)
T4  s110 with its last turn's cut reply given twice (cut, cut, then its stored good reply): the third attempt keeps the report, the very report
    the session gave; BEFORE ends without a report
T5  ordinary turns keep two attempts: s128 turn 2 (one cut, then a good reply) and s106 turn 9 with --cut-twice (two cut replies: no third)
T6  the four sessions of go-live condition 1 (s104, s111, s106, s112), every switch on (checks/autopilot/current_setup.json), stored finish
    not used (as on 12-18): the same table as BEFORE's (times apart)"""
import json, re, subprocess, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "after_s088"))
from common import say, setup, end, TREE  # noqa: E402

SCR = Path(sys.argv[1]).resolve()
BEFORE = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None
REPLAY = HERE.parent / "after_s116" / "crash_replay.py"
loop, tools, rdma = setup(str(SCR / "home"))


def replay(name, sids, *opts, tree=None):
    """crash_replay.py on this tree (or tree's harness): (summaries by session, the output)."""
    cmd = [sys.executable, "-I", str(REPLAY), str(SCR / name), sids, *opts] + (["--harness", str(tree)] if tree else [])
    out = subprocess.run(cmd, cwd=REPLAY.parent, capture_output=True, text=True, timeout=1800).stdout
    rows = {}
    for line in out.splitlines():
        if line.startswith("SUMMARY "):
            s = json.loads(line[8:])
            rows[s["sid"]] = s
    if not rows and "," in sids:   # several sessions: the table, one row each
        for line in out.splitlines():
            m = re.match(r"(s\d{3})\s+(PASS|FAIL)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", line)
            if m:
                rows[m.group(1)] = {"result": m.group(2), "row": " ".join(m.group(i) for i in range(2, 9))}
    return rows, out


print("T1  third_try")
cases = [("budget", True, True), ("report", True, True), ("budget", False, False), ("report", False, False), (None, True, False), ("free", True, False)]
say(all(loop.third_try(m, c) is want for m, c, want in cases), "true only for a last turn (budget, report) whose second attempt was cut off: "
    + ", ".join(f"{m}/{'cut' if c else 'not cut'} -> {loop.third_try(m, c)}" for m, c, _ in cases))

print("T2  THE REPLY LOOP")
src = (TREE / "harness/loop.py").read_text()
say(src.count("for _attempt in range(3):") == 1 and "for _attempt in range(2):" not in src, "the researcher's reply loop: at most three attempts (range(3)), no loop of two left")
say(src.count("if _attempt == 2 and not third_try(mode, was_cut):") == 1 and src.count("was_cut = True") == 0
    and src.count('err, refused, was_cut = f"empty content or finish_reason={finish_reason}", [], True') == 1,
    "the third attempt only through third_try; was_cut set only by an empty answer or one ended at the token limit")

print("T3  S128 AS STORED")
new, _ = replay("t3", "s128", "--stored-finish", "on")
n = new.get("s128") or {}
say(n.get("replies", {}).get("14") == 3 and n.get("cut_replies", {}).get("14") == 3 and not n.get("report") and n.get("how") == "all simulations used, no usable report",
    f"its last turn asks three times (cut: {n.get('cut_replies', {}).get('14')}), and the session ends as it did: {n.get('how')!r}, no report")
say(n.get("same") == [518, 519] and n.get("result") == "PASS", f"records: {n.get('same')} the same (the malformed record's parent: one more draft before it), {n.get('result')}")
if BEFORE:
    old, _ = replay("t3_before", "s128", "--stored-finish", "on", tree=BEFORE)
    o = old.get("s128") or {}
    say(o.get("replies", {}).get("14") == 2 and o.get("same") == [519, 519], f"BEFORE: two attempts in turn 14, records {o.get('same')} (the stored session exactly)")

print("T4  S110, ITS LAST TURN'S CUT REPLY GIVEN TWICE")
new, _ = replay("t4", "s110", "--stored-finish", "on", "--cut-twice", "on")
n = new.get("s110") or {}
say(n.get("replies", {}).get("11") == 3 and n.get("cut_replies", {}).get("11") == 2 and n.get("report") and n.get("how") == "all simulations used, report given in the last turn",
    f"cut, cut, then the good reply: the third attempt keeps the report ({n.get('how')!r})")
say(n.get("same") == [478, 479], f"records {n.get('same')}: the report is the session's own (only its parent differs: one more draft before it)")
if BEFORE:
    old, _ = replay("t4_before", "s110", "--stored-finish", "on", "--cut-twice", "on", tree=BEFORE)
    o = old.get("s110") or {}
    say(o.get("replies", {}).get("11") == 2 and not o.get("report") and o.get("how") == "all simulations used, no usable report",
        f"BEFORE: two cut attempts, then {o.get('how')!r}")

print("T5  ORDINARY TURNS KEEP TWO ATTEMPTS")
new, _ = replay("t5", "s128", "--stored-finish", "on")
n = new.get("s128") or {}
say(n.get("replies", {}).get("2") == 2 and n.get("cut_replies", {}).get("2") == 1, f"s128 turn 2: a cut reply, then the good one ({n.get('replies', {}).get('2')} attempts)")
new, _ = replay("t5b", "s106", "--stored-finish", "on", "--cut-twice", "on")
n = new.get("s106") or {}
say(n.get("replies", {}).get("9") == 2 and n.get("cut_replies", {}).get("9") == 2 and n.get("result") == "PASS",
    f"s106 turn 9 (ordinary), its cut reply given twice: two cut attempts and no third ({n.get('replies', {}).get('9')} attempts); the session goes on: {n.get('how')!r}")

print("T6  THE FOUR SESSIONS OF GO-LIVE CONDITION 1, EVERY SWITCH ON")
body = str(TREE / "checks/autopilot/current_setup.json")
new, _ = replay("t6", "s104,s111,s106,s112", "--body", body)
say(len(new) == 4 and all(r["result"] == "PASS" for r in new.values()), "s104, s111, s106, s112: PASS (" + "; ".join(f"{k} {v.get('row')}" for k, v in new.items()) + ")")
if BEFORE:
    old, _ = replay("t6_before", "s104,s111,s106,s112", "--body", body, tree=BEFORE)
    strip = lambda r: " ".join((r.get("row") or "").split()[:-1])   # the row without its seconds
    say(len(old) == 4 and all(strip(old[k]) == strip(new.get(k, {})) for k in old), "the same table as BEFORE's (turns, simulations, calls, report, records, caught)")
end()
