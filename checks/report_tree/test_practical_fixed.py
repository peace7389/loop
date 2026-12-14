"""The new report's practical answer on s087's records (2026-12-14): "measured at the recommendation" is a run on the brief's fixed settings, and
a best case that changed fixed settings says which (s087: S20 had changed kmaxKb to 2400 and was shown as "the recommended settings").
    python3 -I test_practical_fixed.py"""
import json, sys
from pathlib import Path
TREE = Path(__file__).resolve().parents[2]
REAL = Path("/home/chunguck.kim/project")
sys.argv = sys.argv[:1]
sys.path.insert(0, str(TREE / "harness"))
import loop, tools, rdma  # noqa: E402
bad = []
def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}"); bad.append(text) if not ok else None
brief = {**tools.load_brief("long-cable-compare-3"), **tools.MANIFEST}
brief["outputs"] = rdma.outputs(brief)
tools.BRIEF = brief
L = [json.loads(l) for l in open(REAL / "sessions/s087/ledger.jsonl") if l.strip()]
L = [r for r in L if r["type"] != "draft"]
rep = {k: v for k, v in json.loads((REAL / "sessions/s087/report.json").read_text()).items() if k not in ("added", "ideas", "claims")}
sims = {r["id"]: r for r in L if r["type"] == "simulation"}
P = loop.tree_in_report(rep, L, brief)["added"]["practical"]
at = P["at_recommendation"]
say(at and not sims[at["simulation"]]["body"].get("fixed_changed"), f"measured at the recommendation: {at}, a run on the brief's fixed settings")
fx = {b["simulation"]: b.get("fixed_changed") for b in P["best"]}
say(all(bool(fx[s]) == bool(sims[s]["body"].get("fixed_changed")) for s in fx), f"each best case names the fixed settings it changed: {fx}")
say(fx.get("S20") == {"kmaxKb": 2400}, "S20 says kmaxKb 2400")
print("RESULT: " + ("PASS" if not bad else "FAIL " + bad[0][:70]))
