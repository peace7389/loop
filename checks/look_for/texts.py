"""The researcher's instructions and answer format as a harness builds them for a new session on every brief (loop.built_texts, as text_audit.py
prepares each brief), written to OUT.json for test_look_for.py. Run with HOME set to a scratch home that holds project/harness and project/briefs.
Keys: "<brief>|<arm>|rival <0/1>|ideas <0/1>|look-for <0/1>"; the arm supervised with competitors, as a session starts. A harness without the
switch (main before 2026-12-13) gets look-for 0 only.
    python3 -I texts.py OUT.json"""
import hashlib, json, sys
from pathlib import Path

home = Path.home()
assert "scratch" in str(home), "run with HOME set to a scratch home"
sys.path.insert(0, str(home / "project/harness"))
sys.argv = sys.argv[:2]
import loop, network, rdma, tools  # noqa: E402

H = tools.HARNESS
has_lf = hasattr(loop, "LOOK_FOR")
out = {}
for bid in sorted(p.stem for p in (home / "project/briefs").glob("*.json")):
    for arm, comp, rival in (("supervised", True, True), ("supervised", True, False), ("hypotheses", False, True), ("plain", False, True)):
        for ideas in ((0, 1) if arm == "supervised" else (0,)):
            for lf in ((0, 1) if has_lf and arm == "supervised" else (0,)):
                loop.COMP["on"], loop.COMP["rival"] = comp, rival
                loop.IDEAS["on"] = bool(ideas)
                if has_lf:
                    loop.LOOK_FOR["on"] = bool(lf)
                short = loop.SHORT_FORMAT and arm == "hypotheses"
                key = f"{bid}|{arm}|rival {int(rival)}|ideas {ideas}|look-for {lf}"
                try:   # a brief that cannot be loaded (tools.check_brief refuses it) is not built, either way
                    brief = {**tools.load_brief(bid), **tools.MANIFEST}
                    if tools.is_rdma(brief):
                        brief["outputs"] = rdma.outputs(brief); brief["tools"] = rdma.tools_told(brief["tools"])
                    elif brief.get("topology"):
                        brief["outputs"] = network.outputs(brief["topology"]); brief["tools"] = network.tools_told(brief["tools"])
                    schema = loop.answer_format(json.loads((H / "schema.json").read_text()), brief)
                    schema, system = loop.built_texts(schema, (H / "prompt.txt").read_text(), brief, arm, comp, short, rival=rival)
                    out[key] = {"system": system, "schema": hashlib.sha256(json.dumps(schema, sort_keys=True).encode()).hexdigest(), "rdma": tools.is_rdma(brief)}
                except Exception as e:   # an arm this brief cannot run in: the loop stops at its start with the same words
                    out[key] = {"not_built": f"{type(e).__name__}: {e}"}
Path(sys.argv[1]).write_text(json.dumps(out))
print(f"{len(out)} texts written ({'with' if has_lf else 'without'} --look-for)")
