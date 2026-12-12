"""The researcher's answer format as the harness a session ran with built it (for replay_picture.py: "the answer format as recorded"). HARNESS_DIR is
that harness unpacked (git archive <commit> harness); the instructions it builds are compared with the ones recorded in the session's reply calls.
    python3 -I built_format.py HARNESS_DIR SESSION_COPY OUT.json"""
import json, sys
from pathlib import Path

H, COPY, OUT = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
sys.argv = sys.argv[:1]
sys.path.insert(0, str(H))
import loop  # noqa: E402

meta = json.loads((COPY / "session.json").read_text())
brief = meta["given"]
f = meta.get("flags") or {}
loop.COMP["on"] = f.get("arm") == "supervised" and bool(f.get("competitors"))
schema = loop.answer_format(json.loads((H / "schema.json").read_text()), brief)
schema, system = loop.built_texts(schema, (H / "prompt.txt").read_text(), brief, "supervised", True, False)
rec = {c["system"] for c in map(json.loads, (COPY / "calls.jsonl").read_text().splitlines()) if c.get("agent") == "researcher" and (c.get("step") or {}).get("step") == "reply"}
same = rec == {system}
print(f"the instructions this harness builds are {'the ones' if same else 'NOT the ones'} recorded in the session's reply calls ({len(rec)} distinct recorded)")
OUT.write_text(json.dumps({"schema": schema, "system_same": same, "ruling": loop.RULING3_SCHEMA}))   # and the supervisor's ruling format
sys.exit(0 if same else 1)
