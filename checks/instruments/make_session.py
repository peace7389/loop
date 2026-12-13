"""A session for the page check of the instrument (ev_in_page.py): a copy of a stored RDMA session (s085 by default) whose session.json says
records and instruments true, with four instruments of its last turn written into its ledger by the harness's own instrument_step (stand-in supervisor
answers; one real build and sandboxed run on r001, the others refused at each step). Nothing of the source session is changed.
    python3 -I make_session.py SCRATCH_PROJECT NEW_ID [SOURCE_ID]   (run with HOME set to the scratch home; INSTR_BIN, INSTR_LIB: the simulator)"""
import json, os, shutil, sys
from pathlib import Path

home = Path.home()
assert "scratch" in str(home), "run with HOME set to a scratch home"
P, NEW, SRC = Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "s085"
sys.argv = sys.argv[:1]
sys.path.insert(0, str(P / "harness"))
import instruments, loop, tools  # noqa: E402

REAL = Path("/home/chunguck.kim/project/sessions") / SRC
D = P / "sessions" / NEW
assert not D.exists()
shutil.copytree(REAL, D, ignore=shutil.ignore_patterns("drafts.jsonl", "calls.jsonl", "live_call.json"))
for run in sorted((D / "runs").glob("r[0-9]*")):   # each run as if it had run here (summary.json and run_info.txt name their folder)
    for f in ("summary.json", "run_info.txt"):
        if (run / f).is_file():
            (run / f).write_text((run / f).read_text().replace(str((REAL / "runs" / run.name).resolve()), str(run.resolve())))
meta = json.loads((D / "session.json").read_text())
meta["flags"] = {**meta.get("flags", {}), "records": True, "instruments": True}
meta["note"] = f"a copy of {SRC} for the page check of the instrument (checks/instruments/make_session.py): its instruments are not a session's"
(D / "session.json").write_text(json.dumps(meta, indent=1))
tools.SESSION, loop.LEDGER = D, D / "ledger.jsonl"
tools.BRIEF = {**tools.load_brief(meta["brief"]), **tools.MANIFEST}
ledger = [json.loads(l) for l in (D / "ledger.jsonl").open() if l.strip()]
BIN, LIB = os.environ["INSTR_BIN"], os.environ["INSTR_LIB"]
HERE = Path(__file__).resolve().parent
GOOD = (HERE / "program_proof.py").read_text().split('PORTS = """', 1)[1].split('"""', 1)[0]
rep = {"of": "pauses", "stat": "sum", "where": None, "equals": {"record": "ports", "of": "pauses", "stat": "sum", "where": None}}
yes = {"only_reads": True, "measures_what_it_says": True, "because": "it only counts the events it is given per port and writes one row per port"}
real = lambda n, code, every, rp, dirs, same: instruments.prove(n, code, every, rp, dirs, same, bin_path=BIN, lib_dir=LIB)
cases = [({"says": "the longest queue of each uplink", "code": "#include <cstdio>\nvoid start() { columns(\"port,qmax\"); }", "every": None, "runs": ["r001"], "reproduces": None, "none_because": "no run records it"}, yes),
         ({"says": "each port's pauses", "code": GOOD, "every": None, "runs": ["r001"], "reproduces": rep, "none_because": None},
          {"only_reads": True, "measures_what_it_says": False, "because": "its sentence says pauses only, but its record also has drops, marks and queues"}),
         ({"says": "each port's data out", "code": "void start() { columns(\"port,a\"); row({1, 2}) }", "every": None, "runs": ["r001"], "reproduces": None, "none_because": "none"}, yes),
         ({"says": "each port's pauses, drops, marks, the most it queued and its data out", "code": GOOD, "every": None, "runs": ["r001"], "reproduces": rep, "none_because": None}, yes)]
turn = max(r["turn"] for r in ledger)   # written in the session's last turn, after its records
for ins, answer in cases:
    loop.instrument_step("m", tools.BRIEF, ledger, turn, ledger[-1]["id"], ins, lambda *a: None, ask_fn=lambda m, u, s, a=answer: a, prove=real)
print(f"{NEW}: {sum(r['type'] == 'instrument' for r in ledger)} instruments; kept on r001: {sorted(p.name for p in (D / 'runs/r001').glob('I*.csv'))}")
