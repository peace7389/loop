"""The researcher's instructions, answer format and tools' lines as a harness builds them for a new session on every brief (checks/records/texts.py
with one more switch), written to OUT.json for test_instruments.py; with --instruments 0 and 1 where the harness has the switch (an RDMA brief,
--records on, the arm supervised). Keys: "<brief>|<arm>|rival <0/1>|ideas <0/1>|look-for <0/1>|records <0/1>|instruments <0/1>" (a harness
without the switch: instruments 0 only). Run with HOME set to a scratch home.
    python3 -I texts.py OUT.json"""
import hashlib, json, sys
from pathlib import Path

home = Path.home()
assert "scratch" in str(home), "run with HOME set to a scratch home"
sys.path.insert(0, str(home / "project/harness"))
sys.argv = sys.argv[:2]
import loop, network, rdma, tools  # noqa: E402
try:
    import records
except ImportError:
    records = None

H = tools.HARNESS
h = lambda x: hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()
out = {}
for bid in sorted(p.stem for p in (home / "project/briefs").glob("*.json")):
    for arm, comp, rival in (("supervised", True, True), ("supervised", True, False), ("hypotheses", False, True), ("plain", False, True)):
        for ideas in ((0, 1) if arm == "supervised" else (0,)):
            for lf in ((0, 1) if arm == "supervised" else (0,)):
                for rc, ins in [(r, i) for r in ((0, 1) if records else (0,)) for i in ((0, 1) if r and arm == "supervised" and hasattr(loop, "INSTRUMENTS") else (0,))]:
                    loop.COMP["on"], loop.COMP["rival"] = comp, rival
                    loop.IDEAS["on"], loop.LOOK_FOR["on"] = bool(ideas), bool(lf)
                    if records:
                        records.ON["on"] = False
                    short = loop.SHORT_FORMAT and arm == "hypotheses"
                    key = f"{bid}|{arm}|rival {int(rival)}|ideas {ideas}|look-for {lf}|records {rc}|instruments {ins}"
                    if hasattr(loop, "INSTRUMENTS"):
                        loop.INSTRUMENTS["on"] = False
                    try:
                        brief = {**tools.load_brief(bid), **tools.MANIFEST}
                        if rc and not tools.is_rdma(brief):
                            continue   # the loop refuses --records on for another kind of brief (R4)
                        if tools.is_rdma(brief):
                            brief["outputs"] = rdma.outputs(brief); brief["tools"] = rdma.tools_told(brief["tools"])
                        elif brief.get("topology"):
                            brief["outputs"] = network.outputs(brief["topology"]); brief["tools"] = network.tools_told(brief["tools"])
                        schema = loop.answer_format(json.loads((H / "schema.json").read_text()), brief)
                        if rc:   # as loop.main: the switch is read after the answer format is fitted; the tools' lines get the records' part
                            records.ON["on"] = True
                            brief["tools"] = rdma.records_told(brief["tools"])
                        if ins:   # as loop.main: the instrument's line among the tools' lines, after the records' part
                            if not tools.is_rdma(brief):
                                continue
                            loop.INSTRUMENTS["on"] = True
                            brief["tools"] = {**brief["tools"], "instrument": loop.instruments.told()}
                        schema, system = loop.built_texts(schema, (H / "prompt.txt").read_text(), brief, arm, comp, short, rival=rival)
                        out[key] = {"system": system, "schema": h(schema), "tools": h(brief["tools"]), "tools_len": sum(len(str(v)) for v in brief["tools"].values()),
                                    "rdma": tools.is_rdma(brief), **({"schema_full": schema, "tools_full": brief["tools"]} if rc or (bid == "long-cable-compare-3" and arm == "supervised") else {})}
                    except Exception as e:
                        out[key] = {"not_built": f"{type(e).__name__}: {e}"}
                    finally:
                        if records:
                            records.ON["on"] = False
                        if hasattr(loop, "INSTRUMENTS"):
                            loop.INSTRUMENTS["on"] = False
Path(sys.argv[1]).write_text(json.dumps(out))
print(f"{len(out)} texts written ({'with' if records else 'without'} --records)")
