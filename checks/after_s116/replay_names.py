"""The replays of test_names.py (3d and 3e of the operator's decisions of 2026-12-18), for one harness. Records and answers only: drafts are never
read, no model is asked, nothing is simulated, built or run (the supervisor's review and the proof are stand-ins made from the stored records).
Imported by test_names.py (this tree, in its process), or run with HOME set to a scratch home that holds another harness (the bundle's):
    python3 -I replay_names.py OUT.json
reports(): each stored answer whose report has beyond_brief (sessions with --change-fixed on): its report alone through sort_out, on the ledger at
    the start of its turn, at the first and the second attempt (mode budget), as checks/after_s097/test_lost_report.py does for s097.
instruments(): each stored instrument request (sessions with --instruments on): instrument_step on the ledger before it, the runs as the session
    had them then; the review as the stored one said (else approved), the proof as the stored outcome (else nothing run)."""
import json, sys
from pathlib import Path

REAL = Path("/home/chunguck.kim/project/sessions")
SWITCH = {"ideas": "IDEAS", "look_for": "LOOK_FOR", "test_look": "TEST_LOOK", "shown_by_reading": "SHOWN", "close_by_idea": "CLOSE_BY_IDEA",
          "run_start": "RUN_START", "findings_all": "FINDINGS_ALL", "trim": "TRIM", "report_tree": "REPORT_TREE", "instruments": "INSTRUMENTS",
          "ground_restated": "GROUND_RESTATED", "findings_first": "FINDINGS_FIRST", "one_name": "ONE_NAME", "prediction_source": "PRED_SOURCE",
          "number_context": "NUMBER_CONTEXT", "untested_label": "UNTESTED_LABEL", "untested_list": "UNTESTED_LIST", "shown_same_answer": "SHOWN_SAME",
          "keep_open": "KEEP_OPEN", "picture": "PICTURE", "idle_note": "IDLE_NOTE"}


def stored(sid):
    """A session's ledger without its draft records."""
    return [r for r in (json.loads(l) for l in open(REAL / sid / "ledger.jsonl") if l.strip()) if r["type"] != "draft"]


def meta(sid):
    return json.loads((REAL / sid / "session.json").read_text())


LAST = 116   # the sessions these checks were written on (s117 on: a running session's ledger grows, and later ones would change the counts)


def sessions(flag):
    return [p.name for p in sorted(REAL.iterdir()) if (p / "session.json").is_file() and (p / "ledger.jsonl").is_file() and int(p.name[1:]) <= LAST
            and meta(p.name).get("flags", {}).get(flag)]


def open_as(loop, tools, records, sid, scr):
    """The switches as the session's flags say, its brief as it was given; the ledger and the tools' folder in scratch. Returns the brief."""
    m = meta(sid)
    fl = m.get("flags", {})
    for k, name in SWITCH.items():
        if hasattr(loop, name):
            getattr(loop, name)["on"] = bool(fl.get(k))
    loop.COMP["on"], loop.COMP["rival"] = bool(fl.get("competitors")), not fl.get("no_rival")
    loop.PRED_SOURCE["sent"] = False
    records.ON["on"] = bool(fl.get("records"))
    loop.FIXED.update(on=bool(fl.get("change_fixed")), open=dict(fl.get("fixed_open") or {}))
    tools.OPEN = tuple(loop.FIXED["open"])
    d = Path(scr) / sid
    (d / "runs").mkdir(parents=True, exist_ok=True)
    tools.SESSION, tools.BRIEF = d, m["given"]
    loop.LEDGER = d / "ledger.jsonl"
    return m["given"]


def reports(loop, tools, rdma, records, scr):
    """{case: {attempt: [ok, refused]}} for each stored answer with beyond_brief."""
    out = {}
    for sid in sessions("change_fixed"):
        if not (REAL / sid / "answers.jsonl").is_file():
            continue
        L = None
        for line in (REAL / sid / "answers.jsonl").read_text().splitlines():
            a = json.loads(line) if line.strip() else {}
            rep = (a.get("answer") or {}).get("report")
            if not (isinstance(rep, dict) and rep.get("beyond_brief")):
                continue
            L = L or stored(sid)
            brief = open_as(loop, tools, records, sid, scr)
            cut = next(i for i, r in enumerate(L) if r["type"] == "turn" and r["turn"] == a["turn"]) + 1   # the ledger at the start of its turn
            got = {}
            for second in (False, True):
                t = loop.lean_fill({"report": json.loads(json.dumps(rep)), "done": True}, brief)
                ok, no = loop.sort_out(t, brief, json.loads(json.dumps(L[:cut])), 0, mode="budget", insist=False, supervised=True, second=second)
                got["second" if second else "first"] = json.loads(json.dumps([ok, no], sort_keys=True, default=str))
            out[f"{sid} turn {a['turn']}"] = got
    return out


def instruments(loop, tools, rdma, records, scr, only=None, runs_as=None):
    """{case: {"records": the records it wrote (without their time), "reviewed": the runs the supervisor was shown, "proved": the runs the proof
    was asked for}} for each stored instrument request (only: those ids, "s101 I1"; runs_as: {case: the names to send instead})."""
    out, list_runs = {}, tools.list_runs
    try:
        for sid in sessions("instruments"):
            L = stored(sid)
            for i, r in enumerate(L):
                case = f"{sid} {r['id']}"
                if r["type"] != "instrument" or (only and case not in only):
                    continue
                brief = open_as(loop, tools, records, sid, scr)
                loop.INSTRUMENTS["on"] = True
                before = L[:i]
                known = list(dict.fromkeys(q["body"]["run_id"] for q in before if q["type"] == "simulation" and q["body"].get("run_id")))
                tools.list_runs = lambda known=known: [{"id": x} for x in known]   # the runs the session had at that point
                q = next((x for x in L[i:] if x["type"] == "request" and x["parent"] == r["id"]), None)
                g = next((x for x in L[i:] if x["type"] == "review" and x["body"].get("gate") == "instrument" and x["body"].get("for") == r["id"]), None)
                res = next((x for x in L[i:] if x["type"] == "result" and q and x["parent"] == q["id"]), None)
                was = ((res or {}).get("body") or {}).get("outcome") or {}
                seen, asked = [], []

                def ask(m, user, schema, g=g):
                    seen.append(next((l.split(": ", 1)[1] for l in user.splitlines() if l.startswith("THE STORED SIMULATIONS IT IS TO RUN ON: ")), None))
                    return ({k: g["body"][k] for k in ("only_reads", "measures_what_it_says", "because")} if g else
                            {"only_reads": True, "measures_what_it_says": True, "because": "a stand-in: no model was asked"})

                def prove(n, code, every, rp, dirs, same, was=was):
                    asked.append([d.name for d in dirs])
                    return ({"build": was["build"], "runs": was.get("runs") or []} if "build" in was else
                            {"build": "ok", "runs": [{"run": d.name, "kept": False, "why": "a stand-in: nothing was run"} for d in dirs]})

                ins = dict(r["body"])
                if runs_as and case in runs_as:
                    ins["runs"] = runs_as[case]
                ledger = json.loads(json.dumps(before))
                loop.instrument_step("stand-in", brief, ledger, r["turn"], r["parent"], ins, lambda *a: None, ask_fn=ask, prove=prove)
                out[case] = {"records": [{k: v for k, v in x.items() if k != "ts"} for x in ledger[len(before):]], "reviewed": seen, "proved": asked}
    finally:
        tools.list_runs = list_runs
    return out


if __name__ == "__main__":
    home = Path.home()
    assert "scratch" in str(home) or "scr_" in str(home), "run with HOME set to a scratch home"
    sys.path.insert(0, str(home / "project/harness"))
    OUT = Path(sys.argv[1]).resolve()
    sys.argv = sys.argv[:1]
    import loop, rdma, records, tools  # noqa: E402
    scr = OUT.parent / (OUT.stem + "_work")
    OUT.write_text(json.dumps({"reports": reports(loop, tools, rdma, records, scr), "instruments": instruments(loop, tools, rdma, records, scr)}, sort_keys=True))
