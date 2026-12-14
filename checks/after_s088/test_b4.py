"""B4 of s088's review (--untested-list on; the operator, 2026-12-14): each turn's message lists the open findings whose ideas have no test, before
the budget; the ideas list shows each joined guess's own words. On s088's stored ledger, turn by turn; no model is called.
    python3 -I test_b4.py SCRATCH_DIR
B4.1  off: no list, the ideas list as before, the instructions as before
B4.2  (a) the message at the start of each turn: Y12 is listed from the first message after turn 3 (it was written in turn 3) until tested or
      dropped; Y17 is listed; nothing in a last turn; the characters it adds per message
B4.3  (b) Y34 shows the words of the guess joined to it in turn 11 (N41; the review's "Y36": it never had an id of its own); the characters added
B4.4  start and server: --untested-list on without --ideas refused, no folder left; the server sends it for the arm supervised with ideas only"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import say, setup, session, texts, server, start, end  # noqa: E402

loop, tools, rdma = setup(sys.argv[1])
meta, led, rep, brief = session(loop, tools, rdma, "s088")
last = max(r["turn"] for r in led)

print("B4.1  OFF")
loop.UNTESTED_LIST["on"] = False
say(all(loop.untested_part([r for r in led if r["turn"] < n], None) == "" for n in range(1, last + 1)), "off: no list in any turn")
off_block = loop.ideas_block(led)
say("Also stated as" not in off_block and "Said again and joined to it in turn 11" in off_block, "off: the ideas list as before")
_, sys0, _ = texts(loop, tools, rdma, "s088")
_, sys1, _ = texts(loop, tools, rdma, "s088", extra=("UNTESTED_LIST",))
say(sys0 == sys1, f"the instructions: unchanged with it on ({len(sys1):,} characters; +0): the list and the words are in each turn's message")

print("B4.2  (A) THE LIST, TURN BY TURN")
loop.UNTESTED_LIST["on"] = True
added, listed = {}, {}
for n in range(2, last + 1):
    before = [r for r in led if r["turn"] < n]
    part = loop.untested_part(before, None)
    added[n] = len(part)
    listed[n] = sorted({y for _, _, ys in loop.untested_behind(before) for y in ys}, key=lambda y: int(y[1:]))
for n in range(2, last + 1):
    print(f"       turn {n:>2}: {added[n]:>4} characters  {', '.join(listed[n]) or '-'}")
first12 = min((n for n in listed if "Y12" in listed[n]), default=None)
say(first12 == 4, f"Y12 (written in turn 3) is listed from turn {first12}'s message, the first after it")
say(any("Y17" in v for v in listed.values()), f"Y17 is listed (turns {[n for n in listed if 'Y17' in listed[n]]})")
p4 = loop.untested_part([r for r in led if r["turn"] < 4], None)
say("F8" in p4 and "Y12" in p4 and p4.startswith("UNTESTED IDEAS BEHIND OPEN FINDINGS"), f"turn 4's line: {p4.strip()[:260]}")
say(all(loop.untested_part([r for r in led if r["turn"] < n], m) == "" for n in range(2, last + 1) for m in ("budget", "report")), "a last turn (budget, report): no list")
vals = [v for v in added.values() if v]
say(True, f"characters added to a message by (a): at most {max(vals)}, {sum(vals) / len(vals):.0f} on average over the {len(vals)} messages that have it")

print("B4.3  (B) A JOINED GUESS'S OWN WORDS")
on_block = loop.ideas_block(led)
y34 = next(l for l in on_block.splitlines() if l.startswith("[Y34]"))
n41 = next(r for r in led if r["id"] == "N41")["body"]["joined"]["guess"]
say(n41[:60] in y34 and "(turn 11, joined to it)" in y34, f"Y34 shows N41's words: …{y34[y34.index('Also stated as'):][:200]}…")
say(on_block.count("Also stated as") == len({j for j in (r["body"]["joined"]["to"] for r in led if r["type"] == "note" and isinstance(r["body"].get("joined"), dict))}),
    f"every idea with a joined guess shows its words ({on_block.count('Also stated as')})")
say(True, f"characters added to the ideas list by (b) at the end of s088: {len(on_block) - len(off_block):+,} ({len(off_block):,} -> {len(on_block):,})")
loop.UNTESTED_LIST["on"] = False

print("B4.4  START AND SERVER")
code, err, left = start(["--brief", "long-cable-compare-3", "--arm", "supervised", "--ideas", "off", "--untested-list", "on", "--budget", "1"])
say(code != 0 and "--untested-list on is for the arm supervised with --ideas on" in err and not left, "--untested-list on without --ideas: refused, no folder left")
base = {"brief": "long-cable-compare-3", "arm": "supervised", "no_rival": True, "ideas": True}
o = server({"on": {**base, "untested_list": True}, "without ideas": {**base, "ideas": False, "untested_list": True},
            "not a boolean": {**base, "untested_list": "on"}, "left out": base})
cmd = lambda k: " ".join((o.get(k) or {}).get("cmd") or [])
ref = lambda k: (o.get(k) or {}).get("refused", [None])[0]
say("--untested-list on" in cmd("on") and ref("without ideas") == 400 and ref("not a boolean") == 400 and "--untested-list" not in cmd("left out"),
    "the server: sent for the arm supervised with ideas; refused without ideas or as a non-boolean; left out: not sent")
end()
