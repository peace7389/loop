"""--compact-record (the operator, 2026-12-31: rules 1-6 of 14:46, choices 1 and 3 of 17:07, C, D and F of ~19:50): tests on this tree's harness.
Records, runs and the stored requests' text only: no draft record is kept (each is dropped as it is read), of calls.jsonl only agent, turn,
step, system and user are kept (reasoning and answer dropped as each line is read); no model is called, nothing is simulated, no network.
Prints counts, ids and flags, never a text an agent wrote.
    python3 -I test_compact.py SCRATCH
P1  the program's row: harness/cards.py gives checks/rounds_plan/rows.py's row (all but its first column) for every new run of s214-s223
P2  nothing compacted: compact_render, before any answer has had a record in view, gives each stored researcher reply request's LEDGER part
    (s214-s220, prefixes.json of reproduce.py) byte for byte
R1  rule 1, choice 1: the last 3 new runs stand in full (a repeat of a run does not count); an older run the researcher has answered with in view
    is a card; so in every turn of s214-s223
C   nothing is shortened before an accepted answer has had it in view; after a lost answer the next request shows all the failed one showed (a
    run brought back included)
R2  rule 2: a card is the run id and its experiment, the program's row and the researcher's sentences (at most 400 characters); runs are due for
    sentences when no accepted answer has had them in view yet; the answer form asks for them (required, one text per run due) only then
R3  rule 3: the supervisor checks each card before it stands, with the card and the run in full (and the base run's line); yes and yes: the
    card as written; a no with a correction: the correction in its place, marked; a no without one: its reason beside; an answer that cannot be
    read: the card as written, marked; a repeat of a run is not checked; a card is checked once
R4  rule 4: detail(run_id) brings a card back in full for the rest of the turn or the next turn, until an accepted answer has had it in view,
    then it is a card again; a run that is not this session's is an error; detail is among the tools of the answer form
D   an older record neither rule names keeps compact_r2.outcome's line (the measurement's choice, refusal notes included) or leaves; ideas,
    hypotheses and drops stay in full
F   over the limit by the count, the oldest records still in full that the researcher has seen are shortened, oldest first, never the newest
    run, their cards checked first; a note says so and later requests keep it; under the limit nothing changes; one that cannot fit is sent
L   the loop (crash_replay.py --compact-record on, stand-in card checks): s216 and s217 (each with a retry), s220, s221, s223 run to
    their end; in each researcher request: the runs in full and the cards as rule 1 and C say, each card checked before it stands, the cards
    part and the form asking for exactly the runs due, one view per accepted answer, a retry's request the failed one's; F forced on s221
S   start: loop.py refuses --compact-record on without the arm supervised, --picture on or an RDMA brief, leaving no folder; control.py passes
    compact_record true as --compact-record on, nothing for false or left out, and refuses it without picture; the two briefs with 30"""
import importlib.util, json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parents[1]
REAL = Path("/home/chunguck.kim/project")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
SCR = Path(sys.argv[1]).resolve()
assert "scratch" in str(SCR), "a scratch folder, please"
shutil.rmtree(SCR, ignore_errors=True)
(SCR / "cr").mkdir(parents=True)
os.environ["COMPACT_SCRATCH"] = str(SCR / "cr")
sys.path.insert(0, str(HERE))
import common as ccr   # noqa: E402  (this tree's harness; the stored sessions read only)
from common import loop   # noqa: E402
import compact_r2   # noqa: E402
import rows   # noqa: E402  (checks/rounds_plan/rows.py, on the path through compact.py)
import cards   # noqa: E402
assert Path(loop.__file__).resolve().parent == TREE / "harness"
FAILED = []
ALL = [f"s{n}" for n in range(214, 224)]
AGAIN = "\n\nYOUR ANSWER TO THIS TURN COULD NOT BE USED"
ROOM = "\n\nYOUR ROOM: "
loop.LEDGER = SCR / "appended.jsonl"   # what append() writes in these tests


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:100])


def setup(sid):
    meta, brief, _tol = ccr.setup(sid)
    loop.CARD_ROWS.clear()
    return meta, brief, ccr.ledger(sid)


def view(P, upto, turn):
    return {"id": f"VW{sum(r['type'] == 'view' for r in P) + 1}", "turn": turn, "type": "view", "by": "harness", "parent": None, "body": {"upto": upto}, "ts": ""}


def turns(L):
    """(k, turn): the ledger prefix up to and with each turn record."""
    return [(i + 1, r["turn"]) for i, r in enumerate(L) if r["type"] == "turn"]


def new_sims(P):
    return [s for s in P if s["type"] == "simulation" and not s["body"].get("same_as")]


def card_re(run):
    return re.compile(rf"^\s*{run} X\d+\|(?!reused)", re.M)


def ledger_part(user):
    i = user.find("\n\nLEDGER:\n")
    return user[i + 10:] if i >= 0 else ""


def stand_in(answers):
    """An ask_fn for check_cards: answers by run (a dict, or an exception to raise); keeps each request."""
    seen = []
    def ask(model, user, schema, max_tokens):
        run = re.search(r"THE CARD \(.*?\):\n  (r\d+) ", user, re.S).group(1)
        seen.append((run, user, schema, max_tokens))
        a = answers.get(run, {"true_to_numbers": "yes", "nothing_left_out": "yes", "because": "stand-in", "corrected": ""})
        if isinstance(a, Exception):
            raise a
        return a
    ask.seen = seen
    return ask


print("P1 the program's row (harness/cards.py against checks/rounds_plan/rows.py)")
n = same = 0
for sid in ALL:
    L = ccr.ledger(sid)
    base = loop.compact_base(L)
    for s in new_sims(L):
        run = s["body"]["run_id"]
        a = rows.row(sid, base, run)[0]
        b = cards.row(REAL / "sessions" / sid / "runs" / base, REAL / "sessions" / sid / "runs" / run, base)
        n, same = n + 1, same + (a[a.index("|"):] == b)
say(n > 100 and same == n, f"{same} of {n} runs of s214-s223: the same row")

print("P2 nothing compacted: the stored LEDGER parts")
pre = json.loads((HERE / "prefixes.json").read_text())
n = same = 0
for sid in ccr.SIDS:
    meta, brief, L = setup(sid)
    users = {c["n"]: c["user"] for c in ccr.researcher_calls(sid)}
    for row in pre.get(sid, []):
        if not row.get("ledger_match"):
            continue
        t = loop.compact_render(L[:row["prefix"]], row["turn"])
        t = loop.named(t) if loop.ONE_NAME["on"] else t
        n, same = n + 1, same + (users[row["n"]][row["ledger_start"]:row["ledger_end"]] == t)
say(n >= 100 and same == n, f"{same} of {n} stored researcher reply requests (s214-s220): compact_render with nothing seen gives their LEDGER part byte for byte")

print("R1 rule 1: the last 3 new runs in full, older seen runs as cards")
n = good = 0
for sid in ALL:
    meta, brief, L = setup(sid)
    for k, t in turns(L):
        P = L[:k] + [view(L[:k], k, t)]
        new = new_sims(P)
        if len(new) <= 3:
            continue
        plan = loop.compact_plan(P, t)
        pos = {r["id"]: i for i, r in enumerate(P)}
        cut = min(pos[s["id"]] for s in new[-3:])
        want = {s["id"] for s in P if s["type"] == "simulation" and pos[s["id"]] >= cut}
        text = loop.compact_render(P, t)
        shown_cards = {s["body"]["run_id"] for s in new if card_re(s["body"]["run_id"]).search(text)}
        older = {s["body"]["run_id"] for s in new if pos[s["id"]] < cut}
        n += 1
        good += plan["kept"] == want and shown_cards == older and text.startswith(loop.CARD_LEGEND[:40])
say(n > 50 and good == n, f"{good} of {n} turns of s214-s223 with more than 3 new runs: exactly the simulations from the last 3 new runs on in full, every older new run a card, the legend on top")

print("C nothing shortened before an accepted answer has had it in view")
n = good = 0
for sid in ALL:
    meta, brief, L = setup(sid)
    tt = turns(L)
    for (j, tj), (k, t) in zip(tt, tt[2:]):   # the last accepted answer saw the records up to two turns before
        P = L[:k] + [view(L[:k], j, tj)]
        plan = loop.compact_plan(P, t)
        later = P[j:k]
        n += 1
        good += all(s["id"] in plan["kept"] for s in later if s["type"] == "simulation") and all(plan["cat"][r["id"]] not in ("old", "older") for r in later)
say(n > 50 and good == n, f"{good} of {n} turns: every record after the last accepted answer's view stands in full (no card, no outcome line), however old its run")
meta, brief, L = setup("s221")
k, t = turns(L)[-2]
j = turns(L)[-4][0]
P0 = L[:k] + [view(L[:k], j, t - 2)]
old_run = new_sims(P0)[1]["body"]["run_id"]
P0 += [{"id": "Q900", "turn": t, "type": "request", "by": "model", "parent": None, "body": {"tool": "detail", "args": {"run_id": old_run}}, "ts": ""},
       {"id": "T900", "turn": t, "type": "result", "by": "harness", "parent": "Q900", "body": {"tool": "detail", "result": "x", "run": old_run}, "ts": ""}]
text_t = loop.compact_render(P0, t)
P1 = P0 + [{"id": "M900", "turn": t, "type": "malformed", "by": "harness", "parent": None, "body": {"error": "stand-in"}, "ts": ""}]
text_n = loop.compact_render(P1, t + 1)
heads = lambda x: set(re.findall(r"^\[([A-Z]+\d+)\] turn \d+ ", x, re.M))
fulls = lambda x, P: {s["body"]["run_id"] for s in new_sims(P) if not card_re(s["body"]["run_id"]).search(x)}
say(heads(text_t) <= heads(text_n) and fulls(text_t, P0) <= fulls(text_n, P1) and old_run in fulls(text_n, P1),
    f"a lost answer (s221 turn {t}): the next request shows every record and run the failed one showed in full ({len(heads(text_t))} records, {len(fulls(text_t, P0))} runs), the run brought back by detail included")

print("R2 rule 2: the cards, the runs due, the answer form")
meta, brief, L = setup("s220")
k, t = turns(L)[-1]
P = list(L[:k])
new = new_sims(P)
for s in new:
    P.append({"id": f"CD{len(P)}", "turn": t, "type": "card", "by": "model", "parent": s["id"], "body": {"run": s["body"]["run_id"], "sim": s["id"], "says": f"stand-in sentences on {s['body']['run_id']}."}, "ts": ""})
P.append(view(P, len(P), t))
text = loop.compact_render(P, t)
base = loop.compact_base(P)
pos = {r["id"]: i for i, r in enumerate(P)}
cut = min(pos[s["id"]] for s in new[-3:])
want = [f"{s['body']['run_id']} {s['parent']}" + cards.row(REAL / "sessions/s220/runs" / base, REAL / "sessions/s220/runs" / s["body"]["run_id"], base)
        + f"|stand-in sentences on {s['body']['run_id']}." for s in new if pos[s["id"]] < cut]
lines = set(x.strip() for x in text.splitlines())
say(len(want) >= 8 and all(w in lines for w in want), f"s220 last turn: {sum(w in lines for w in want)} of {len(want)} cards are the run id, its experiment, the program's row and the sentences, as written")
reused = [s for s in P if s["type"] == "simulation" and s["body"].get("same_as") and pos[s["id"]] < cut]
say(reused and all(re.search(rf"^\s*{s['body']['run_id']} {s['parent']}\|reused$", text, re.M) for s in reused), f"{len(reused)} repeats of a run before the cut: \"rNNN XN|reused\"")
tt = turns(L)
j, tj, k2 = next((j, tj, k2) for (j, tj), (k2, _t2) in zip(tt[3:], tt[4:]) if new_sims(L[j:k2]))   # a later turn whose request shows new runs
Q = list(L[:k2])
Q.append(view(Q, j, tj))
due = loop.cards_due(Q, len(Q), None)
want_due = [s["body"]["run_id"] for s in new_sims(L[j:k2])]
say(due == want_due and len(due) > 0 and loop.cards_due(Q, len(Q), "budget") == [] and loop.cards_due(Q, len(Q), "report") == [],
    f"runs due: the {len(due)} new runs after the last view, none in a last turn")
schema0 = loop.compact_format(json.loads((TREE / "harness/schema.json").read_text()))
f2 = loop.cards_format(schema0, due)
part = f2["properties"].get("cards") or {}
props = list(f2["properties"])
say("cards" in f2["required"] and part.get("required") == due and all(part["properties"][r].get("maxLength") == 400 for r in due) and part.get("additionalProperties") is False
    and (props.index("cards") == props.index("observations") + 1 if "observations" in props else props[0] == "cards")
    and loop.cards_format(schema0, []) is schema0 and "cards" not in schema0["properties"],
    "the form: cards required, one text (at most 400 characters) for each run due, after observations; no runs due: the form unchanged")
ask_txt = loop.CARDS_ASK.format(runs=", ".join(due), chars=loop.CARD_CHARS, keep=loop.COMPACT_KEEP)
say(all(r in ask_txt for r in due) and "at most two sentences" in ask_txt, "the CARDS part names the runs due and asks at most two sentences each")
Q2 = list(Q)
loop.take_cards(Q2, t, due[:2], {due[0]: "  a  " + "x" * 500, "other": "y"})
cd = [r for r in Q2 if r["type"] == "card"]
say(len(cd) == 2 and cd[0]["body"]["says"] == ("a " + "x" * 500)[:400] and cd[1]["body"]["says"] == "" and cd[0]["by"] == "model" and cd[0]["id"] == "CD1",
    "take_cards: a card record per run due, its text with spaces made single and cut at 400 characters, empty when none was written")

print("R3 rule 3: the supervisor's check before a card stands")
meta, brief, L = setup("s220")
k, t = turns(L)[-1]
P = list(L[:k])
new = new_sims(P)
for s in new:
    P.append({"id": f"CD{len(P)}", "turn": t, "type": "card", "by": "model", "parent": s["id"], "body": {"run": s["body"]["run_id"], "sim": s["id"], "says": f"stand-in {s['body']['run_id']}."}, "ts": ""})
P.append(view(P, len(P), t))
leaving = loop.cards_leaving(P, t)
pos = {r["id"]: i for i, r in enumerate(P)}
cut = min(pos[s["id"]] for s in new[-3:])
say([s["id"] for s in leaving] == [s["id"] for s in new if pos[s["id"]] < cut], f"cards_leaving: the {len(leaving)} new runs that stand as cards, none checked yet")
r_yes, r_fix, r_no, r_bad = [s["body"]["run_id"] for s in leaving[1:5]]
ask = stand_in({r_fix: {"true_to_numbers": "no", "nothing_left_out": "yes", "because": "stand-in reason", "corrected": "stand-in corrected."},
                r_no: {"true_to_numbers": "yes", "nothing_left_out": "no", "because": "stand-in missing", "corrected": ""},
                r_bad: {"true_to_numbers": "maybe", "nothing_left_out": "yes", "because": "", "corrected": ""}})
logged = []
before = loop.compact_render(P, t)
cards_before = all(card_re(s["body"]["run_id"]).search(before) for s in leaving)
loop.check_cards("stand-in", brief, P, t, leaving, lambda rid, gate, saw, ans: logged.append((rid, gate)), ask_fn=ask)
ck = {r["body"]["run"]: r for r in P if r["type"] == "card_check"}
say(len(ask.seen) == len(leaving) and set(ck) == {s["body"]["run_id"] for s in leaving} and ck[r_bad]["by"] == "harness" and ck[r_bad]["body"].get("unread")
    and all(ck[r]["by"] == "supervisor" for r in ck if r != r_bad) and len(logged) == len(leaving) - 1 and all(g == "card" for _, g in logged),
    f"one check per card ({len(ask.seen)}), by the supervisor (logged with the gate card); the unreadable one by the harness, marked unread")
u = {r: x for r, x, _s, _m in ask.seen}[r_yes]
card_line = next(x.strip() for x in before.splitlines() if card_re(r_yes).search(x))
say("A CARD TO CHECK" in u and card_line in u and "THE RUN IN FULL" in u and f"THE BASE RUN {loop.compact_base(P)}" in u and u.startswith(loop._system_for_supervisor(brief))
    and ask.seen[0][2] is loop.CARD_SCHEMA and ask.seen[0][3] == loop.CARD_TOKENS and re.search(r"^ {6}\S", loop.run_full(P, r_yes), re.M) is not None,
    "the request: the supervisor's part of the brief, the card as the researcher's ledger shows it, the run in full (line and picture), the base run's line")
after = loop.compact_render(P, t)
line = lambda r: next((x.strip() for x in after.splitlines() if card_re(r).search(x)), "")
say(line(r_yes).endswith(f"|stand-in {r_yes}.") and line(r_fix).endswith("|stand-in corrected. (corrected by the supervisor)")
    and line(r_no).endswith(f"|stand-in {r_no}. (the supervisor: stand-in missing)") and line(r_bad).endswith(f"|stand-in {r_bad}. (not checked: the supervisor's answer could not be read)"),
    "the cards after the check: as written (yes, yes); the correction in place of the sentences (a no with one); the reason beside (a no without one); marked (unreadable)")
say(loop.cards_leaving(P, t) == [] and cards_before, "checked once: nothing is left unchecked afterwards")
a1 = loop.card_answer({"true_to_numbers": "yes", "nothing_left_out": "yes", "because": "b", "corrected": "dropped"})
try:
    loop.card_answer({"true_to_numbers": "yes"})
    ok2 = False
except ValueError:
    ok2 = True
say(a1["corrected"] == "" and ok2, "card_answer: a correction is kept only with a no; an answer with neither yes nor no cannot be used")
reuse = [s for s in P if s["type"] == "simulation" and s["body"].get("same_as")]
ask2 = stand_in({})
loop.check_cards("stand-in", brief, P, t, reuse, lambda *a: None, ask_fn=ask2)
say(reuse and ask2.seen == [], f"{len(reuse)} repeats of a run: not checked")

print("R4 rule 4: detail(run_id)")
meta, brief, L = setup("s220")
k, t = turns(L)[-2]
P = L[:k] + [view(L[:k], k, t)]
run = new_sims(P)[2]["body"]["run_id"]
txt, got = loop.detail_answer(P, {"tool": "detail", "args": {"run_id": run}})
bad_txt, bad = loop.detail_answer(P, {"tool": "detail", "args": {"run_id": "r999"}})
say(got == run and bad is None and bad_txt.startswith("error: no run r999"), "a run of the session: brought back; another: an error")
in_full = lambda P, turn: card_re(run).search(loop.compact_render(P, turn)) is None
was_card = not in_full(P, t)
P += [{"id": "Q901", "turn": t, "type": "request", "by": "model", "parent": None, "body": {"tool": "detail", "args": {"run_id": run}}, "ts": ""},
      {"id": "T901", "turn": t, "type": "result", "by": "harness", "parent": "Q901", "body": {"tool": "detail", "result": txt, "run": run}, "ts": ""}]
same_turn, next_turn = in_full(P, t), in_full(P, t + 1)
P_same = P + [view(P, len(P), t)]   # the same turn goes on: its next reply accepted
P_next = P + [view(P, len(P), t + 1)]   # or the next turn's answer accepted
say(was_card and same_turn and next_turn and in_full(P_same, t) and not in_full(P_same, t + 1) and in_full(P_next, t + 1) and not in_full(P_next, t + 2),
    "a card, back in full in the rest of the turn and in the next one until an accepted answer has had it in view, then for the rest of that turn only, then a card again")
raw = json.loads((TREE / "harness/schema.json").read_text())
f = loop.compact_format(raw)
say("detail" in f["properties"]["requests"]["items"]["properties"]["tool"]["enum"] and "detail" not in raw["properties"]["requests"]["items"]["properties"]["tool"]["enum"],
    "the form: detail among the tools a request names (only with the switch on)")

print("D older records neither rule names: one line with the outcome, or nothing; rule 5")
n = same = lines_n = refused = fixed = 0
missing5 = []
for sid in ALL:
    meta, brief, L = setup(sid)
    k, t = len(L), L[-1]["turn"]
    P = L + [view(L, k, t)]
    plan = loop.compact_plan(P, t)
    for r in P:
        if plan["cat"].get(r["id"]) == "older":
            a, b = loop.outcome_line(r), compact_r2.outcome(r)[1]
            if a != b and r["type"] == "result" and r["body"].get("tool") != "instrument" and a is None:
                fixed += 1   # compact_r2 took every reading naming no single run for an instrument's (true of s214-s220's)
                continue
            n, same, lines_n = n + 1, same + (a == b), lines_n + (a is not None)
            refused += bool(a and "] refused: " in a)
    text = loop.compact_render(P, t)
    missing5 += [f"{sid} {r['id']}" for r in P if r["type"] in ("why", "hypothesis", "drop") and f"[{r['id']}] turn {r['turn']} {r['type']} " not in text]
say(n > 200 and same == n, f"{same} of {n} older records of s214-s223 at their end: loop.outcome_line is compact_r2.outcome ({lines_n} keep a line, {refused} of them refusal notes; "
    f"the rest leave); {fixed} readings over several runs (not an instrument's) leave where compact_r2 gave them an instrument's line")
say(not missing5, f"ideas, hypotheses and drops: every one in full at each session's end ({len(missing5)} not)")

print("F the size limit")
meta, brief, L = setup("s221")
k, t = len(L), L[-1]["turn"]
P = L + [view(L, k, t)]
text = loop.compact_render(P, t)
user = "HEAD" + "\n\nLEDGER:\n" + text + "\n\nTAIL"
count_calls = []


def count(u):
    count_calls.append(len(u))
    return len(u) // 3


loop.check_cards("stand-in", brief, P, t, loop.cards_leaving(P, t), lambda *a: None, ask_fn=stand_in({}))   # as the turn loop does before the request is built
n0 = count(user)
units0 = loop.compact_units(P, t)
newest = new_sims(P)[-1]
keep_limit = loop.COMPACT_LIMIT
try:
    loop.COMPACT_LIMIT = n0 + 10
    u1, t1, n1 = loop.compact_fit("stand-in", brief, P, t, user, text, count, lambda *a: None, ask_fn=stand_in({}))
    say(u1 == user and n1 == n0 and not any(r["type"] == "note" and "compact" in r["body"] for r in P), "under the limit: the request unchanged, no note")
    loop.COMPACT_LIMIT = n0 - 6000
    count_calls.clear()
    n_before = len(P)
    ask = stand_in({})
    u2, t2, n2 = loop.compact_fit("stand-in", brief, P, t, user, text, count, lambda *a: None, ask_fn=ask)
    notes = [r for r in P[n_before:] if r["type"] == "note" and isinstance(r["body"].get("compact"), dict)]
    chosen = [i for nt in notes for i in nt["body"]["compact"]["shortened"] + nt["body"]["compact"]["observations"]]
    order = [i for _k, i in units0]
    pos = {r["id"]: i for i, r in enumerate(P)}
    by = {r["id"]: r for r in P}
    checked = {r["body"]["run"]: pos[r["id"]] for r in P[n_before:] if r["type"] == "card_check"}
    short_sims = [i for i in chosen if by[i]["type"] == "simulation"]
    short_new = [i for i in short_sims if not by[i]["body"].get("same_as")]   # a repeat of a run becomes "rNNN XN|reused": nothing to check
    say(n2 <= loop.COMPACT_LIMIT and count_calls and count_calls[0] == len(user) and u2.startswith("HEAD\n\nLEDGER:\n") and u2.endswith("\n\nTAIL") and ledger_part(u2)[:-6] == t2,
        f"over the limit ({n0:,} by the count, limit {loop.COMPACT_LIMIT:,}): the whole request counted, shortened to {n2:,}; head and tail kept")
    say(notes and all(i in order for i in chosen) and sorted(chosen, key=order.index) == order[:len(chosen)] and newest["id"] not in chosen and all(pos[i] < k for i in chosen),
        f"{len(chosen)} units shortened, the oldest first ({len(short_sims)} runs, {len(chosen) - len(short_sims)} other records or observations), all seen, never the newest run")
    before_note = sum(by[i]["body"]["run_id"] in checked and checked[by[i]["body"]["run_id"]] < pos[notes[0]["id"]] for i in short_new)
    say(short_new and before_note == len(short_new) and len(ask.seen) == len(short_new),
        f"each shortened new run's card checked by the supervisor before the note ({before_note} of {len(short_new)}; {len(ask.seen)} checks asked; "
        f"{len(short_sims) - len(short_new)} repeats of a run, not checked)")
    say(all(nt["by"] == "harness" and nt["parent"] is None and f"over the limit of {loop.COMPACT_LIMIT:,}" in nt["body"]["text"] and f"[{nt['id']}] turn {t} note " in t2 for nt in notes)
        and all(card_re(by[i]["body"]["run_id"]).search(t2) for i in short_new)
        and all(re.search(rf"^\s*{by[i]['body']['run_id']} {by[i]['parent']}\|reused$", t2, re.M) for i in short_sims if i not in short_new),
        f"{len(notes)} note(s) by the harness, in the request itself; the shortened runs stand as cards")
    later = loop.compact_render(P + [view(P, len(P), t)], t + 1)
    say(all(card_re(by[i]["body"]["run_id"]).search(later) for i in short_new) and all(f"[{r['id']}] turn {r['turn']} {r['type']} " in later for r in P if r["type"] in ("why", "hypothesis", "drop")),
        "a later request keeps them shortened; ideas, hypotheses and drops stay in full")
    loop.COMPACT_LIMIT = 10
    n_before = len(P)
    u3, t3, n3 = loop.compact_fit("stand-in", brief, P, t, u2, t2, count, lambda *a: None, ask_fn=stand_in({}))
    notes3 = [r for r in P[n_before:] if r["type"] == "note" and isinstance(r["body"].get("compact"), dict)]
    say(n3 > loop.COMPACT_LIMIT and 1 <= len(notes3) <= 3 and card_re(newest["body"]["run_id"]).search(t3) is None and loop.compact_units(P, t) == [],
        f"a request that cannot fit: {len(notes3)} round(s) until nothing is left to shorten, then sent as it is ({n3:,} by the count); the newest run still in full")
finally:
    loop.COMPACT_LIMIT = keep_limit

print("L the loop on stored answers (crash_replay.py --compact-record on)")
GIVEN = SCR / "given.json"
GIVEN.write_text(json.dumps({"card": [{"true_to_numbers": "yes", "nothing_left_out": "yes", "because": "stand-in", "corrected": ""},
                                      {"true_to_numbers": "no", "nothing_left_out": "yes", "because": "stand-in", "corrected": "stand-in corrected."},
                                      {"true_to_numbers": "yes", "nothing_left_out": "yes", "because": "stand-in", "corrected": ""}]}))


def replay(name, sid, extra=(), limit=None):
    args = [PY, "-I", str(TREE / "checks/after_s116/crash_replay.py"), str(SCR / "r" / name), sid, "--compact-record", "on", "--given", str(GIVEN),
            "--forms", str(SCR / f"forms_{name}.jsonl"), *extra]
    if limit:   # F forced: the same replay with a lower limit (crash_replay imported; loop.COMPACT_LIMIT set once the harness is loaded)
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import crash_replay as C; o, lim = C.common.setup, int(sys.argv[2])\n"
                "def s(scr):\n    l, t, r = o(scr); l.COMPACT_LIMIT = lim; return l, t, r\n"
                "C.common.setup = s; sys.argv = ['crash_replay.py'] + sys.argv[3:]; C.main()")
        args = [PY, "-I", "-c", code, str(TREE / "checks/after_s116"), str(limit)] + args[3:]
    out = subprocess.run(["nice", "-n", "19"] + args, capture_output=True, text=True, timeout=1800, cwd=TREE / "checks/after_s116").stdout
    res = next((x for x in out.splitlines() if x.startswith("RESULT")), "RESULT none")
    return res, SCR / "r" / name / "home/project/sessions" / sid


def calls(folder):
    out = []
    with open(folder / "calls.jsonl") as f:
        for x in f:
            if x.strip():
                c = json.loads(x)
                st = c.get("step") if isinstance(c.get("step"), dict) else {"step": c.get("step")}
                out.append({"agent": c.get("agent"), "turn": c.get("turn"), "step": st.get("step"), "about": st.get("about"), "system": c.get("system") or "", "user": c.get("user") or ""})
                c = None
    return out


def replay_ledger(folder):
    """The replay's records, a draft record kept only as its id, type and turn (its place counts in a view's upto)."""
    out = []
    for x in open(folder / "ledger.jsonl"):
        if x.strip():
            r = json.loads(x)
            out.append({"id": r["id"], "type": "draft", "turn": r["turn"], "body": {}} if r.get("type") == "draft" else r)
            r = None
    return out


def check_loop(name, folder, limit=None):
    L = replay_ledger(folder)
    C = calls(folder)
    forms = [json.loads(x) for x in open(SCR / f"forms_{name}.jsonl") if x.strip()]
    views = [(i, r) for i, r in enumerate(L) if r["type"] == "view"]
    answers = sum(1 for x in open(folder / "answers.jsonl") if x.strip())
    pos = {r["id"]: i for i, r in enumerate(L)}
    replies = [(i, c) for i, c in enumerate(C) if c["agent"] == "researcher" and c["step"] == "reply"]
    first, bad, last_first, n_retry, n_same = [], [], None, 0, 0
    for i, c in replies:   # a retry: the failed request again (its room line, at the end, aside), with why it failed after it, or without (a cut answer)
        if AGAIN in c["user"]:
            n_retry += 1
            if last_first is None or c["user"].split(AGAIN)[0] != last_first:
                bad.append(f"retry at call {i}: not the failed request")
        elif c["user"].split(ROOM)[0] == last_first and first and first[-1][1]["turn"] == c["turn"]:
            n_retry, n_same = n_retry + 1, n_same + 1
        else:
            first.append((i, c))
            last_first = c["user"].split(ROOM)[0]
    if len(forms) != len(C):
        bad.append(f"forms {len(forms)} for {len(C)} calls")
    prev_upto, matched, carded, full_bad, chk_bad, due_bad, fit_bad, over = 0, set(), 0, 0, 0, 0, 0, 0
    for vpos, v in views:
        upto = v["body"]["upto"]
        P = L[:upto]
        req = next(((i, c) for i, c in first if c["turn"] == v["turn"] and i not in matched), None)   # the request this view's answer had in view
        if req is None:
            bad.append(f"view {v['id']}: no request")
            continue
        i, c = req
        matched.add(i)
        lp = ledger_part(c["user"])
        new = new_sims(P)
        short = set()
        for r in P:
            cb = (r.get("body") or {}).get("compact") if r["type"] == "note" else None
            if isinstance(cb, dict):
                short.update(cb.get("shortened") or ())
        cut = min((pos[s["id"]] for s in new[-3:]), default=0)
        want_cards = {s["body"]["run_id"] for s in new if pos[s["id"]] < prev_upto and s["id"] != new[-1]["id"] and (pos[s["id"]] < cut or s["id"] in short)}
        got_cards = {s["body"]["run_id"] for s in new if card_re(s["body"]["run_id"]).search(lp)}
        full_bad += want_cards != got_cards
        carded += len(got_cards)
        checked = {r["body"]["run"] for r in P if r["type"] == "card_check"}
        sup_card = {cc["about"] for cc in C[:i] if cc["agent"] == "supervisor" and cc["step"] == "card"}
        chk_bad += not (got_cards <= checked and got_cards <= sup_card)
        have = {r["body"]["run"] for r in P if r["type"] == "card"}
        mode = next((r["body"].get("last_turn") for r in reversed(P) if r["type"] == "turn"), None)
        due = [s["body"]["run_id"] for s in new if pos[s["id"]] >= prev_upto and s["body"]["run_id"] not in have] if mode in (None, "free") else []
        form_cards = (forms[i].get("schema") or {}).get("properties", {}).get("cards") if i < len(forms) else None
        asked = re.search(r"\n\nCARDS: in cards, for each run whose results you read here for the first time \(([^)]*)\)", c["user"])
        due_bad += bool((asked.group(1).split(", ") if asked else []) != due or bool(due) != bool(form_cards) or (due and form_cards.get("required") != due))
        if limit and (len(c["system"]) + len(c["user"])) * 2 // 5 > limit + 1000:
            over += 1
            fit_bad += bool(loop.compact_units(P, c["turn"]))   # over the limit only when nothing was left to shorten
        prev_upto = upto
    notes = [(i, r) for i, r in enumerate(L) if r["type"] == "note" and isinstance(r["body"].get("compact"), dict)]
    newest_hit = sum(new_sims(L[:i])[-1]["id"] in r["body"]["compact"]["shortened"] for i, r in notes)
    return {"views": len(views), "answers": answers, "requests": len(replies), "retries": n_retry, "cards_shown": carded, "full_bad": full_bad, "check_bad": chk_bad,
            "due_bad": due_bad, "fit_bad": fit_bad, "over": over, "notes": len(notes), "newest_hit": newest_hit, "bad": bad,
            "card_records": sum(r["type"] == "card" for r in L), "checks": sum(r["type"] == "card_check" for r in L),
            "most": max(((len(c["system"]) + len(c["user"])) * 2 // 5 for _i, c in replies), default=0)}


ccr.setup("s221")   # the switches compact_units reads below (F forced)
sizes = {}
retries = 0
for name, sid, extra, limit in (("s216", "s216", (), None), ("s217", "s217", (), None), ("s220", "s220", (), None), ("s223", "s223", (), None),
                                ("s221", "s221", (), None), ("s221_F", "s221", (), "auto")):
    if limit == "auto":   # a limit that the larger half of s221's compacted requests pass
        limit = int(sizes["s221"] * 0.8)
    res, folder = replay(name, sid, extra, limit)
    if res != "RESULT PASS":
        say(False, f"{name}: {res}")
        continue
    g = check_loop(name, folder, limit)
    sizes[name] = g["most"]
    say(g["views"] == g["answers"] and not g["bad"] and g["full_bad"] == 0 and g["check_bad"] == 0 and g["due_bad"] == 0 and g["fit_bad"] == 0 and g["newest_hit"] == 0
        and (limit is None or g["notes"] > 0),
        f"{name}: RESULT PASS; {g['requests']} researcher requests ({g['retries']} retries, each the failed request again), {g['views']} views for {g['answers']} accepted answers, "
        f"{g['cards_shown']} cards shown, all as rule 1 and C say ({g['full_bad']} not), each checked before ({g['check_bad']} not), cards asked for exactly the runs due "
        f"({g['due_bad']} not); {g['card_records']} card records, {g['checks']} checks; the largest request {g['most']:,} tokens by two fifths of its characters (the count without the model server)"
        + (f"; F at {limit:,}: {g['notes']} notes, {g['over']} requests still over (nothing left to shorten in all but {g['fit_bad']}), the newest run shortened {g['newest_hit']} times" if limit else "")
        + (f"; {'; '.join(g['bad'][:3])}" if g["bad"] else ""))
    retries += g["retries"] if name in ("s216", "s217") else 0
say(retries > 0, f"s216 and s217 replayed with their stored failed answers: {retries} retries, each checked above")

print("S start")
H = SCR / "home"
(H / "project/sessions").mkdir(parents=True)
(H / "project/checks/sessions").mkdir(parents=True)
shutil.copytree(TREE / "harness", H / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
shutil.copytree(REAL / "briefs", H / "project/briefs")
for b in TREE.glob("briefs/*-30.json"):
    shutil.copy(b, H / "project/briefs" / b.name)
os.symlink(REAL / "ns-3.49", H / "project/ns-3.49")
spec = importlib.util.spec_from_file_location("c88", TREE / "checks/after_s088/common.py")
c88 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c88)
home = os.environ.get("HOME")
os.environ["HOME"] = str(H)
try:
    for args, why in ((["--brief", "long-cable-multi-flow-30", "--arm", "hypotheses", "--picture", "on", "--compact-record", "on", "--session", "cr_t1"], "another arm"),
                      (["--brief", "long-cable-multi-flow-30", "--arm", "supervised", "--compact-record", "on", "--session", "cr_t2"], "a session without --picture on"),
                      (["--brief", "two-hosts-open", "--arm", "supervised", "--picture", "on", "--compact-record", "on", "--session", "cr_t3"], "a brief of two hosts")):
        rc, err, left = c88.start(args)
        said = [x for x in err.strip().splitlines() if x.strip()][-1:] or [""]
        say(rc != 0 and ("--compact-record on is for the arm supervised with --picture on and an RDMA brief" in err or (why == "a brief of two hosts" and "picture" in said[0])) and not left,
            f"loop.py: on in {why}: refused, no folder left" + (" (by the picture's own check first: a picture is for an RDMA brief only)" if "--compact-record on is for" not in err else "")
            + ("" if rc != 0 and not left else f" (exit {rc}, left {left})"))
    body = json.loads((REAL / "checks/autopilot/current_setup.json").read_text())
    bare = {"brief": "long-cable-multi-flow-30", "draft": "on", "policy": "share", "baseline": True, "arm": "supervised", "supervisor_model": "local"}
    got = c88.server({"on": {**body, "compact_record": True}, "off": {**body, "compact_record": False}, "none": body, "no_picture": {**bare, "compact_record": True},
                      "thirty": {**body, "brief": "long-cable-explore-30", "compact_record": True}})
    cmd = lambda k: (got.get(k) or {}).get("cmd") or []
    say("--compact-record" in cmd("on") and cmd("on")[cmd("on").index("--compact-record") + 1] == "on", "control.py: compact_record true: --compact-record on")
    say(cmd("off") and "--compact-record" not in cmd("off") and cmd("off") == cmd("none"), "control.py: false or left out: nothing passed, the same command")
    say((got.get("no_picture") or {}).get("refused", [None])[0] == 400 and "compact_record is true or false, and true only with the arm supervised and picture" in str(got["no_picture"]["refused"]),
        "control.py: without picture refused by its own check")
    say("--brief" in cmd("thirty") and cmd("thirty")[cmd("thirty").index("--brief") + 1] == "long-cable-explore-30" and "--compact-record" in cmd("thirty"),
        "control.py: a brief copy with 30 simulations starts with the switch")
finally:
    os.environ["HOME"] = home
for b in ("long-cable-multi-flow", "long-cable-explore"):
    a, c = json.loads((TREE / f"briefs/{b}.json").read_text()), json.loads((TREE / f"briefs/{b}-30.json").read_text())
    say(c["id"] == f"{b}-30" and c["limits"]["simulations"] == 30 and {k: v for k, v in a.items() if k not in ("id", "limits")} == {k: v for k, v in c.items() if k not in ("id", "limits")}
        and {k: v for k, v in a["limits"].items() if k != "simulations"} == {k: v for k, v in c["limits"].items() if k != "simulations"}, f"briefs/{b}-30.json: the brief with 30 simulations, all else the same")

print("\nRESULT:", "PASS" if not FAILED else f"FAIL ({len(FAILED)}): " + " | ".join(FAILED))
sys.exit(1 if FAILED else 0)
