"""Stage 1 (2026-12-12): the answer formats the harness sends with every request (response_format) are the same, byte for byte, as before.
The statistics a measurement may take left schema.json and are put in by answer_format from tools.MEASURE_STATS: the format built for every
brief, from each tree's own schema.json, must be the same as the one built from the old tree. No model, no simulation.
    python3 -I built_formats.py OLD_HARNESS NEW_HARNESS"""
import json, subprocess, sys
from pathlib import Path
code = ("import json, sys; from pathlib import Path; H = Path(sys.argv[1]); sys.path.insert(0, str(H)); import loop\n"
        "out = {}\n"
        "for b in sorted((H.parent / 'briefs').glob('*.json')):\n"
        "    brief = json.loads(b.read_text())\n"
        "    try:\n"
        "        out[b.stem] = json.dumps(loop.answer_format(json.loads((H / 'schema.json').read_text()), brief))\n"
        "    except Exception as e:\n"
        "        out[b.stem] = 'error: ' + repr(e)[:200]\n"
        "print(json.dumps(out))\n")
built = [json.loads(subprocess.run([sys.executable, "-I", "-c", code, h], capture_output=True, text=True, check=True).stdout) for h in sys.argv[1:3]]
old, new = built
same = [b for b in old if old[b] == new.get(b)]
err = [b for b in old if old[b].startswith("error")]
print(f"briefs: {len(old)} (old) / {len(new)} (new); formats the same byte for byte: {len(same)}; built with an error in the old tree: {len(err)} {err[:5]}")
for b in old:
    if old[b] != new.get(b):
        a, c = old[b], new.get(b, "")
        i = next((k for k in range(min(len(a), len(c))) if a[k] != c[k]), min(len(a), len(c)))
        print(f"  DIFFERS {b} at {i}: old ...{a[max(0, i - 60):i + 60]!r}\n                    new ...{c[max(0, i - 60):i + 60]!r}")
print("RESULT: " + ("PASS" if len(same) == len(old) == len(new) and len(err) < len(old) else "FAIL"))
