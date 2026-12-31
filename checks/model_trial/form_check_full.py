"""The full check of a replay's answers against their answer forms (jsonschema Draft 2020-12), as made by hand for the look again (12-31):
run with the vLLM 0.36.0 environment's Python, which has jsonschema (the harness's Python has not). Reads OUT/answers.jsonl and
OUT/forms.json, writes OUT/form_check_full.json and prints one line per call and "valid N of M" (valid: JSON and the full check holds).
    /research/silbmark/chunguck.kim/venvs/vllm-0.36.0/bin/python -I form_check_full.py OUT
"""
import json, sys
from pathlib import Path

import jsonschema

out = Path(sys.argv[1])
forms = json.loads((out / "forms.json").read_text())
calls, valid = {}, 0
for line in (out / "answers.jsonl").read_text().splitlines():
    if not line.strip():
        continue
    row = json.loads(line)
    try:
        answer = json.loads(row.get("answer") or "")
    except ValueError:
        calls[row["call"]] = "not JSON"
        continue
    errs = sorted(jsonschema.Draft202012Validator(forms[row["call"]]["schema"]).iter_errors(answer), key=lambda e: list(e.path))
    calls[row["call"]] = "holds" if not errs else f"{len(errs)} fault(s): " + "; ".join(
        f"{'/'.join(map(str, e.path)) or 'the top'}: {e.message[:120]}" for e in errs)
    valid += not errs
(out / "form_check_full.json").write_text(json.dumps({"checked_by": "jsonschema Draft202012 (vLLM 0.36.0 venv), form_check_full.py",
                                                       "calls": calls}, indent=1) + "\n")
for k, v in calls.items():
    print(f"{k}: {v[:300]}")
print(f"valid {valid} of {len(calls)}")
