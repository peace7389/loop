"""Queue item 2 of plans/autopilot.md (after s089, 2026-12-15): keep an idea open when its only failed tests decided only the prediction.
In every case on record the idea was closed by the researcher's own revision after such a test, and the revision kept only a part of it
(s089 Y14 -> Y16; s088 Y15 -> Y27, Y23 -> Y28, Y29 -> Y35; s090 Y3 -> Y15). --keep-open on (needs --test-look on): a guess that revises such
an idea is recorded beside it, the idea stays open, and a note tells the researcher why. Off by default. Records and answers only: no draft is read.
    python3 -I test_keep_open.py SCRATCH_DIR
K1  the decision (kept_open) at each stored revision of s088, s089, s090: the five cases above are kept open, each by its prediction-only failure;
    every other revision closes the idea, as before (an idea with no ruled test, a test that decided a part or the whole, or none failed)
K2  sort_out on s089's answer of turn 6 (answers.jsonl), on s089's records before it: off: the revisions as recorded (Y16 revises Y14, Y18 Y1 ...);
    on: Y16 is beside Y14 and Y18 beside Y1 (H4 failed, the look G24: only the prediction), with their failed tests; Y17, which names Y14 as the
    guess it competes with, is then accepted (off: sent back, "'Y14' is revised"); everything else as with off
K3  the records as --keep-open on writes them (the why with "beside", the note after it): Y14 and Y1 stay worth verifying, the researcher's
    ledger shows "beside Y14, which stays open" and the note; the final ideas list keeps Y14 and Y1 (not given up); as stored, both are replaced
K4  start: loop.py takes the switch; session.json's flags get it; a continued session keeps its own; on without --test-look is refused (no
    folder left); the recording writes the note right after the why. The server: test_keep_open_form.py; the page: form_keep_open.py"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "after_s088"))
from common import say, setup, session, end, start, REAL, TREE  # noqa: E402

SCR = Path(sys.argv[1]).resolve()
loop, tools, rdma = setup(sys.argv[1])
import records  # noqa: E402


def stored(sid):
    return [r for r in (json.loads(l) for l in open(REAL / "sessions" / sid / "ledger.jsonl") if l.strip()) if r["type"] != "draft"]


print("K1  THE DECISION AT EACH STORED REVISION")
WANT = {"s088": {"Y15": ["H10"], "Y23": ["H8"], "Y29": ["H12"]}, "s089": {"Y14": ["H10"], "Y1": ["H4"]}, "s090": {"Y3": ["H2"]}}
for sid, want in WANT.items():
    L = stored(sid)
    got, closes = {}, 0
    for i, r in enumerate(L):
        if r["type"] == "why" and r["body"].get("revises"):
            k = loop.kept_open(L[:i], r["body"]["revises"])
            if k:
                got[r["body"]["revises"]] = [x["hypothesis"] for x in k]
                lk = [loop.look_of(L[:i], x["ruling"]) for x in k]
                say(all(x and x.get("decides") == "prediction" for x in lk) and all(next(q for q in L if q["id"] == x["look"])["body"].get("decides") == "prediction" for x in k),
                    f"{sid} {r['body']['revises']} -> {r['id']}: kept open by {[(x['hypothesis'], x['ruling'], x['look']) for x in k]}, each look 'only the prediction'")
            else:
                closes += 1
    say(got == want, f"{sid}: kept open {got}, the rest ({closes}) close as before")

print("K2  SORT_OUT ON S089'S ANSWER OF TURN 6")
meta, L89, _, brief = session(loop, tools, rdma, "s089")
loop.COMP["on"], loop.COMP["rival"] = True, False
records.ON["on"] = True
brief["tools"] = rdma.records_told(rdma.tools_told(brief["tools"]))
tools.BRIEF = brief
cut = next(i for i, r in enumerate(L89) if r["id"] == "Y16")
base = [r for r in L89[:cut] if r["type"] != "draft"]
answer = [a["answer"] for a in (json.loads(l) for l in open(REAL / "sessions/s089/answers.jsonl") if l.strip()) if a["turn"] == 6 and a["answer"].get("whys")][-1]
REC = {r["id"]: r["body"] for r in L89 if r["type"] == "why"}


def run(on, name):
    loop.KEEP_OPEN["on"] = on
    loop.LEDGER = SCR / name
    loop.LEDGER.write_text("".join(json.dumps(r) + "\n" for r in base))
    ledger = json.loads(json.dumps(base))
    ground = lambda w: {"records_show": "as cited", "nearest_earlier": "none", "defect": "none", "because": "", "refuse": False, "warning": False}
    t = loop.lean_fill(json.loads(json.dumps(answer)), brief)
    t = loop.findings_first(loop.findings_fill(t), ledger, 6)
    t = loop.findings_in_whys(loop.findings_fill(t), ledger)
    return loop.sort_out(t, brief, ledger, 0, "free", insist=True, judge=None, supervised=True, ground=ground, short=False, restate=lambda w, why, by: w)


ok0, no0 = run(False, "off.jsonl")
n0 = sum(r["type"] == "why" for r in base)
ids = [f"Y{n0 + i + 1}" for i in range(len(ok0["whys"]))]
was = lambda y: (REC[y].get("restated") or {}).get("was", {}).get("guess") or REC[y]["guess"]   # a guess restated in s089 (Y18 by the supervisor, Y20 by the harness): as first given
say([w["guess"] for w in ok0["whys"]] == [was(y) for y in ids] and [w.get("revises") for w in ok0["whys"]] == [REC[y].get("revises") for y in ids],
    f"off: the guesses and their revisions as recorded: {[(y, w.get('revises')) for y, w in zip(ids, ok0['whys'])]}")
say(not any(w.get("beside") or w.get("kept_open") for w in ok0["whys"]), "off: nothing beside, nothing kept open")
ok1, no1 = run(True, "on.jsonl")
side = {y: (w.get("beside"), [x["hypothesis"] for x in w.get("kept_open") or []], w.get("revises")) for y, w in zip(ids, ok1["whys"]) if w.get("beside")}
say(side == {"Y16": ("Y14", ["H10"], None), "Y18": ("Y1", ["H4"], None)}, f"on: Y16 beside Y14 (H10), Y18 beside Y1 (H4), neither revises: {side}")
y17 = lambda ok: {k: ok["whys"][1].get(k) for k in ("competes_with", "restated", "contested")}
say("'Y14' is revised" in str(ok0["whys"][1].get("restated")) and ok0["whys"][1].get("contested") and ok1["whys"][1]["competes_with"] == "Y14"
    and not ok1["whys"][1].get("restated") and REC["Y17"].get("competes_with") is None,
    "Y17 names Y14 as the guess it competes with: off: sent back as 'Y14' is revised (s089 restated it without that); on: accepted, Y14 being open")
same = lambda ok: json.dumps({**ok, "whys": [{k: v for k, v in w.items() if k not in ("revises", "beside", "kept_open", "competes_with", "restated", "contested", "ground")}
                                             for w in ok["whys"]]}, sort_keys=True, default=str)
say(same(ok0) == same(ok1) and no0 == no1 and [w.get("competes_with") for w in ok0["whys"][2:]] == [w.get("competes_with") for w in ok1["whys"][2:]],
    f"on: everything else as with off (refusals {len(no1)}, the same)")
say([w.get("revises") for y, w in zip(ids, ok1["whys"]) if y not in side] == [REC[y].get("revises") for y in ids if y not in side], "on: the other revisions as recorded")

print("K3  THE RECORDS AS --KEEP-OPEN ON WRITES THEM")
upto = next(i for i, r in enumerate(L89) if r["id"] == "H11")   # the turn's guesses recorded, before its first hypothesis
off_led = [r for r in L89[:upto] if r["type"] != "draft"]
on_led, nn = [], 0
for r in off_led:
    r = json.loads(json.dumps(r))
    if r["id"] in side:
        b = side[r["id"]]
        r["body"].pop("revises", None)
        r["body"]["beside"] = b[0]
        on_led.append(r)
        kept = next(w["kept_open"] for y, w in zip(ids, ok1["whys"]) if y == r["id"])
        nn += 1
        on_led.append({"id": f"N9{nn}", "turn": r["turn"], "type": "note", "by": "harness", "parent": b[0],
                       "body": {"text": loop.kept_open_words(b[0], r["id"], kept), "kept_open": {"idea": b[0], "beside": r["id"], "tests": kept}}})
        continue
    on_led.append(r)
loop.KEEP_OPEN["on"] = True
s_off, s_on = loop.why_states(off_led), loop.why_states(on_led)
say(s_off["Y14"]["worth"] == "revised" and s_off["Y1"]["worth"] == "revised", f"as stored: Y14 and Y1 replaced ({s_off['Y14'].get('as')}, {s_off['Y1'].get('as')})")
say(s_on["Y14"]["worth"] == "verify" and s_on["Y1"]["worth"] == "verify" and all(s_on[y]["worth"] == s_off[y]["worth"] for y in s_off if y not in ("Y14", "Y1")),
    "on: Y14 and Y1 stay worth verifying; every other idea's standing as stored")
txt = loop.render(on_led, supervised=True)
line16 = next((l for l in txt.splitlines() if l.startswith("[Y16]")), "")
note = next((l for l in txt.splitlines() if "Y14 stays open" in l), "")
say("beside Y14, which stays open: about" in line16 and "revises" not in line16.split("about")[0], f"the researcher's ledger: {line16[:110]}")
say("only failed test, H10, decided only the prediction (the supervisor's look G38)" in note and "Y16 is recorded beside it" in note, f"the note: {note[:200]}")
y14 = next(l for l in txt.splitlines() if l.startswith("[Y14]"))
say(y14.startswith("[Y14] turn 5 why [worth verifying"), f"Y14's line: {y14[:90]}")
il_on = {i["id"]: i for i in loop.idea_list(on_led, final=True)}
il_off = {i["id"]: i for i in loop.idea_list(off_led, final=True)}
say(il_off["Y14"]["standing"] != il_on["Y14"]["standing"] and "given up" not in str(il_on["Y14"]["standing"]) and "given up" not in str(il_on["Y1"]["standing"]),
    f"the final ideas list: Y14 {il_off['Y14']['standing']!r} -> {il_on['Y14']['standing']!r}, Y1 -> {il_on['Y1']['standing']!r}")

print("K4  START AND RECORDING")
src = (TREE / "harness/loop.py").read_text()
flags_line = next(l for l in src.splitlines() if '"flags": {"budget": a.budget' in l)
say('**({"keep_open": True} if KEEP_OPEN["on"] else {})' in flags_line and '(KEEP_OPEN, "keep_open", "keep-open")' in src,
    "session.json's flags get keep_open; a continued session keeps its own")
code, err, left = start(["--brief", "long-cable-compare-3", "--arm", "supervised", "--no-rival", "on", "--ideas", "on", "--keep-open", "on", "--budget", "1"])
say(code != 0 and "--keep-open on needs --test-look on" in err and not left, f"on without --test-look refused, no folder left ({err.strip().splitlines()[-1][:90] if err.strip() else '-'})")
import subprocess  # noqa: E402
r = subprocess.run(["/home/chunguck.kim/miniforge3/bin/python3", str(TREE / "harness/loop.py"), "--help"], capture_output=True, text=True, timeout=120, cwd=TREE / "harness")
say("--keep-open" in r.stdout, "loop.py takes --keep-open")
why_at = src.index('last = append(ledger, turn, "why", last,')
note_at = src.index('if w.get("kept_open"):   # --keep-open on')
ground_at = src.index('if w.get("ground"):   # the supervisor\'s reading of the records this guess cites')
say(why_at < note_at < ground_at, "recording: the note right after its why")
end()
