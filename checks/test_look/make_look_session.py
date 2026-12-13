"""A session for the page check of the supervisor's look (ev_look_page.py): a copy of a stored session with no rival and ideas (s085 by
default) whose session.json says test_look true, with the supervisor's look after each of the harness's rulings, written by the harness's own
test_look (stand-in answers, each kind at least once: V3 the whole idea, so Y1 is confirmed; V7 the whole idea, so Y12 fails), each right
after its ruling; the final report's ideas computed again with the switch on, in the ledger and in report.json. Nothing of the source session is changed.
    python3 -I make_look_session.py SCRATCH_PROJECT NEW_ID [SOURCE_ID]   (run with HOME set to the scratch home)"""
import json, shutil, sys
from pathlib import Path

home = Path.home()
assert "scratch" in str(home), "run with HOME set to a scratch home"
P, NEW, SRC = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "s085"
sys.argv = sys.argv[:1]
sys.path.insert(0, str(P / "harness"))
import loop, tools  # noqa: E402

REAL = Path("/home/chunguck.kim/project/sessions") / SRC
D = P / "sessions" / NEW
assert not D.exists()
shutil.copytree(REAL, D, ignore=shutil.ignore_patterns("drafts.jsonl", "calls.jsonl", "live_call.json", "runs"))
(D / "runs").symlink_to(REAL / "runs")
meta = json.loads((D / "session.json").read_text())
assert meta["flags"].get("no_rival") and meta["flags"].get("ideas"), "the source must have run with no rival and ideas"
meta["flags"] = {**meta["flags"], "test_look": True}
meta["note"] = f"a copy of {SRC} for the page check of the supervisor's look (checks/test_look/make_look_session.py): its looks are a stand-in's, not a session's"
(D / "session.json").write_text(json.dumps(meta, indent=1))
tools.SESSION, loop.LEDGER = D, None
brief = {**tools.load_brief(meta["brief"]), **tools.MANIFEST}
loop.IDEAS["on"], loop.TEST_LOOK["on"] = True, True
loop.COMP["on"], loop.COMP["rival"] = True, False
ledger = [json.loads(l) for l in (D / "ledger.jsonl").open() if l.strip()]
FIXED = {"V3": ("the whole idea", ""), "V7": ("the whole idea", ""), "V1": ("only the prediction", ""), "V4": ("only a part of the idea", "the queue at the receivers' ports")}
CYCLE = [("only the prediction", ""), ("only a part of the idea", "how long the cut lasts"), ("the whole idea", "")]
k = [0]
def stand_in(model, user, schema, max_tokens=9000):
    vid = user.split("FROM ITS RULE: ", 1)[1].split(" ", 1)[0]
    a = FIXED.get(vid) or CYCLE[k[0] % 3]
    k[0] += vid not in FIXED
    return {"decides": a[0], "part": a[1], "because": f"(a stand-in's look for the page check) the result of {vid} speaks to {a[0]}."}
out, logged, n = [], [], max([int(r["id"][1:]) for r in ledger if r["id"].startswith("G") and r["id"][1:].isdigit()] or [0])
for r in ledger:
    out.append(r)
    if r["type"] == "verdict" and r.get("by") == "harness":
        got = loop.test_look("m", brief, out, r["id"], ask_fn=stand_in)
        if got:
            d, saw = got
            n += 1
            b = {"gate": "test_look", "for": r["body"]["for"], "verdict": r["id"], "idea": next(q["body"].get("from_why") for q in out if q["id"] == r["body"]["for"]), **d}
            out.append({"id": f"G{n}", "turn": r["turn"], "type": "review", "by": "supervisor", "parent": r["id"], "body": b, "ts": r.get("ts")})
            logged.append({"id": f"G{n}", "turn": r["turn"], "gate": "test_look", "shown": saw, "answer": d})
rep = next((q for q in reversed(out) if q["type"] == "report"), None)
if rep is not None:
    rep["body"] = loop.ideas_in_report(rep["body"], out)
(D / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in out))
if (D / "report.json").is_file():   # the page reads the report from report.json too
    (D / "report.json").write_text(json.dumps(loop.ideas_in_report(json.loads((D / "report.json").read_text()), out), indent=1))
with (D / loop.SUPERVISOR_FILE).open("a") as f:
    for x in logged:
        f.write(json.dumps(x) + "\n")
st = {i["id"]: i["standing"] for i in loop.idea_list(out)}
print(f"{NEW}: {len(logged)} looks; report {'with' if rep else 'without'} its ideas computed again; standings: " + ", ".join(f"{s} {sum(1 for v in st.values() if v == s)}" for s in sorted(set(st.values()))))
