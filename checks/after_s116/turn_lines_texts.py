"""Helper of test_turn_lines.py: the texts the agents are shown from the stored ledgers of s101-s116, as one harness (its folder on the command
line) builds them, each kept as sha256 and length by key: at the start of every turn the researcher's ledger text (render), what the supervisor
is shown as measured (with and without the pictures) and its readings; at the end each record's line (evidence, simulation, reading, check) and
each experiment's simulations with their pictures; with --new, the turn's not_run_part too. Switches as each session had them; the two new ones
off unless --gap-limit (GAP_LIMIT on). Run with HOME set to a scratch home. Draft records are skipped by their type, unread; nothing is written
but OUT.
    python3 -I turn_lines_texts.py HARNESS_DIR OUT.json [--new] [--gap-limit]"""
import hashlib, json, sys
from pathlib import Path

HARNESS, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
NEW, GAP = "--new" in sys.argv, "--gap-limit" in sys.argv
REAL = Path("/home/chunguck.kim/project")
SIDS = [f"s{i}" for i in range(101, 117)]
sys.argv = sys.argv[:1]
sys.path.insert(0, str(HARNESS))
import loop, records, tools  # noqa: E402

# a session's flags -> loop's switch of that name
SW = {"ideas": "IDEAS", "look_for": "LOOK_FOR", "test_look": "TEST_LOOK", "shown_by_reading": "SHOWN", "close_by_idea": "CLOSE_BY_IDEA", "run_start": "RUN_START",
      "findings_all": "FINDINGS_ALL", "trim": "TRIM", "report_tree": "REPORT_TREE", "instruments": "INSTRUMENTS", "change_fixed": "FIXED", "ground_restated": "GROUND_RESTATED",
      "findings_first": "FINDINGS_FIRST", "picture": "PICTURE", "idle_note": "IDLE_NOTE", "one_name": "ONE_NAME", "number_context": "NUMBER_CONTEXT",
      "untested_label": "UNTESTED_LABEL", "untested_list": "UNTESTED_LIST", "keep_open": "KEEP_OPEN", "shown_same_answer": "SHOWN_SAME", "prediction_source": "PRED_SOURCE"}


def stored(sid):
    """(meta, ledger without its draft and scratch records: skipped by their type, unread) of a stored session, read only."""
    meta = json.loads((REAL / "sessions" / sid / "session.json").read_text())
    led = [json.loads(l) for l in (REAL / "sessions" / sid / "ledger.jsonl").read_text().splitlines()
           if l.strip() and '"type": "draft"' not in l[:200] and '"type": "scratch"' not in l[:200]]
    return meta, [r for r in led if r.get("type") not in ("draft", "scratch")]


def flags(fl):
    """The switches as the session had them (and the two new ones as asked)."""
    for k, name in SW.items():
        if hasattr(loop, name):
            getattr(loop, name)["on"] = bool(fl.get(k))
    loop.NOTEBOOK["on"] = fl.get("notebook") == "on"
    loop.COMP["on"], loop.COMP["rival"] = bool(fl.get("competitors")), not fl.get("no_rival")
    loop.FIXED["open"] = dict(fl.get("fixed_open") or {})
    records.ON["on"] = bool(fl.get("records"))
    if NEW:
        loop.NOT_RUN["on"], loop.GAP_LIMIT["on"] = False, GAP


def main():
    out = {}
    put = lambda k, t: out.__setitem__(k, [hashlib.sha256(t.encode()).hexdigest(), len(t)])
    for sid in SIDS:
        meta, led = stored(sid)
        flags(meta.get("flags") or {})
        tools.BRIEF = meta["given"]
        before = json.dumps(led, sort_keys=True)
        for i, r in enumerate(led):
            if r["type"] != "turn":
                continue
            pre, t = led[:i + 1], r["turn"]
            put(f"render|{sid}|{t}", loop.render(pre, readings=True, rethinks=False, supervised=True))
            put(f"measured|{sid}|{t}", loop._measured(pre))
            put(f"measured_pic|{sid}|{t}", loop._measured(pre, pictures=True))
            put(f"looked|{sid}|{t}", loop._looked(pre))
            if NEW:
                put(f"notrun|{sid}|{t}", loop.not_run_part(pre, meta["given"], r["body"].get("last_turn")))
        for r in led:
            if r["type"] in ("evidence", "simulation", "result", "check"):
                put(f"line|{sid}|{r['id']}", loop.record_line(r, led))
            if r["type"] == "experiment":
                put(f"exp|{sid}|{r['id']}", loop._measured(led, r["id"], pictures=True))
        put(f"unchanged|{sid}", "same" if json.dumps(led, sort_keys=True) == before else "CHANGED")   # nothing above writes into the records
    OUT.write_text(json.dumps(out, sort_keys=True))
    print(f"{len(out)} texts")


main()
