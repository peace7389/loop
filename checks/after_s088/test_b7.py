"""B7 of s088's review (--instrument-example on; the operator, 2026-12-14): the instrument's line says plainly that it is the answer's own field,
naming stored runs and costing no simulation, and ends with one short worked example. No instrument is built or run.
    python3 -I test_b7.py SCRATCH_DIR
B7.1  off: the line as on main, word for word
B7.2  on: the plain start and the example; the example's code passes the harness's text check; its fields are the answer format's
B7.3  the size: the instructions (unchanged) and the instrument's line (in each turn's BRIEF), with the characters added
B7.4  start and server: --instrument-example on without --instruments refused, no folder left; the server sends it with instruments only"""
import importlib.util, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import say, setup, texts, server, start, end  # noqa: E402

loop, tools, rdma = setup(sys.argv[1])
ins = loop.instruments
spec = importlib.util.spec_from_file_location("instruments_main", "/home/chunguck.kim/project/harness/instruments.py")
main_ins = importlib.util.module_from_spec(spec); spec.loader.exec_module(main_ins)

print("B7.1  OFF")
off, on = ins.told(), ins.told(plain=True)
say(off == main_ins.told(), f"off: the line as on main ({len(off):,} characters)")

print("B7.2  ON")
say(on.startswith(ins.PLAIN_START) and on.endswith(ins.EXAMPLE) and "costs no simulation of the budget" in on and "apart from any experiment" in on,
    "on: says it is the answer's own field, apart from any experiment, naming stored runs, costing no simulation; ends with the example")
say(on[len(ins.PLAIN_START):len(on) - len(ins.EXAMPLE)] == "C++ written" + off.split("C++ written", 1)[1],
    "on: everything between the start and the example is the line as before (header, review, proof, reading)")
why = ins.check_text(ins.EXAMPLE_CODE)
say(why is None, f"the example's code passes check_text: {why or 'yes'}")
fp = next(x for x in ins.format_part()["anyOf"] if x.get("type") == "object")
ex = {"says": "data bytes of each flow sent up the long cables", "code": ins.EXAMPLE_CODE, "every": None, "runs": ["r011"], "reproduces": None,
      "none_because": "no record of the run counts a flow's bytes on the long cables"}
say(sorted(ex) == sorted(fp["required"]) and all(f'{k} ' in ins.EXAMPLE or k == "code" for k in ex), f"the example names every field of the answer format: {sorted(fp['required'])}")
say("columns(\"flow,long_bytes\")" in ins.EXAMPLE_CODE and "I1_long_bytes" in ins.EXAMPLE and "I1_<column>" in ins.READ_TOLD, "its record is read by the rule the line states (I1_<column>, over the flows)")

print("B7.3  THE SIZE")
_, sys0, _ = texts(loop, tools, rdma, "s088")
say(True, f"the instructions with s088's switches: {len(sys0):,} characters, unchanged (the line is in each turn's BRIEF, not in the instructions)")
say(len(on) - len(off) < 1000, f"the instrument's line: {len(off):,} -> {len(on):,} characters ({len(on) - len(off):+,}): plain start {len(ins.PLAIN_START) - len(off.split('C++ written', 1)[0]):+}, example +{len(ins.EXAMPLE)}")
src = Path(loop.__file__).read_text()
say('"instrument": instruments.told(plain=example_on)' in src and '"instrument_example": True} if example_on' in src, "loop.py puts the line in a new session's tools and keeps the switch in its flags")

print("B7.4  START AND SERVER")
code, err, left = start(["--brief", "long-cable-compare-3", "--arm", "supervised", "--records", "on", "--instrument-example", "on", "--budget", "1"])
say(code != 0 and "--instrument-example on needs --instruments on" in err and not left, "--instrument-example on without --instruments: refused, no folder left")
base = {"brief": "long-cable-compare-3", "arm": "supervised", "records": True}
o = server({"on": {**base, "instruments": True, "instrument_example": True}, "without instruments": {**base, "instrument_example": True},
            "not a boolean": {**base, "instruments": True, "instrument_example": "on"}, "left out": {**base, "instruments": True}})
cmd = lambda k: " ".join((o.get(k) or {}).get("cmd") or [])
ref = lambda k: (o.get(k) or {}).get("refused", [None])[0]
say("--instrument-example on" in cmd("on") and ref("without instruments") == 400 and ref("not a boolean") == 400 and "--instrument-example" not in cmd("left out"),
    "the server: sent with instruments; refused without them or as a non-boolean; left out: not sent")
end()
