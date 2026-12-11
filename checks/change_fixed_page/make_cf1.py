"""The fixture of the change-fixed page check (2026-12-11): a copy of the stored RDMA session s078 (brief long-cable-compare-3) as session cf1, in a
SCRATCH sessions folder, with the fields the change-fixed mode records added by hand (the record format the harness writes):
    python3 -I make_cf1.py <scratch>/home/project/sessions
  session.json   flags.change_fixed true, flags.fixed_open (the 28 settings opened in the first version, each with the values it may take)
  S13            (X6, label hpcc_km1) a simulation beyond the brief: fixed_changed reorderPkts [262144, 8192] and simTimeMs [300, 600], why for
                 both, its params with the values used
  X6             runs[hpcc_km1].fixed: the same two changes as the design stated them
  the report     beyond_brief: reorderPkts 8192 with its sentence, evidence S13; claim 10 cites S13 as well (no field: the page works it out);
                 claim 2 has beyond_brief ["S13"], the field the harness writes for a claim resting on such a simulation
The copy leaves out drafts.jsonl, flowmon.xml and every ledger record of type draft (they are not read here). The path must contain "scratch"."""
import json, shutil, sys
from pathlib import Path

DST = Path(sys.argv[1])
assert "scratch" in str(DST), "a scratch copy only"
SRC, OUT = DST / "s078", DST / "cf1"
OPEN = {"traffic": "all_to_all, permutation", "avoidSameLeaf": "no, yes", "startSpreadUs": "0 to measureFromMs x 1000", "trafficSeed": "1 to 1000000",
        "feedbackRouting": "data, hash, short", "rtxMode": "go_back_n, selective_repeat", "reorderPkts": "0 to 262144", "lossRecovery": "as_received, ours",
        "holdSender": "no, yes", "ownNotice": "no, yes", "window": "auto, bdp, off", "pfc": "off, off_long, on", "headroom": "fixed, per_cable, per_cable_capped",
        "ecn": "auto, off, on", "kminKb": "5 to kmaxKb", "kmaxKb": "kminKb to bufferMb", "pmax": "0 to 1", "minRateMbps": "1 to the link speed",
        "ewmaGain": "0.0039 to 0.5", "clampTargetRate": "no, yes", "rateOnFirstCnp": "0.01 to 1", "targetUtil": "0.5 to 1", "fastReact": "no, yes",
        "multiRate": "no, yes", "sampleFeedback": "no, yes", "simTimeMs": "100 to 1000", "measureFromMs": "10 to simTimeMs - 100", "seed": "1 to 1000000"}
WHY = {"reorderPkts": "A real network card holds about 8,192 packets out of order, so hpcc at 1 km should be measured with that buffer.",
       "simTimeMs": "A longer run shows whether the goodput of hpcc at 1 km is steady after the start-up."}
CHANGED = {"reorderPkts": [262144, 8192], "simTimeMs": [300, 600]}

if OUT.exists():
    shutil.rmtree(OUT)
shutil.copytree(SRC, OUT, ignore=shutil.ignore_patterns("drafts.jsonl", "flowmon.xml"))
m = json.loads((OUT / "session.json").read_text())
m["id"] = "cf1"
m["flags"]["change_fixed"] = True
m["flags"]["fixed_open"] = OPEN
(OUT / "session.json").write_text(json.dumps(m, indent=1))
lines, done = [], set()
for line in (OUT / "ledger.jsonl").read_text().splitlines():
    if not line.strip():
        continue
    r = json.loads(line)
    t, b = r.get("type"), r.get("body") or {}
    if t == "draft":
        continue
    if t == "simulation" and r.get("id") == "S13":
        b["params"].update({k: v[1] for k, v in CHANGED.items()})
        b["fixed_changed"], b["why"] = CHANGED, WHY
        done.add("sim")
    elif t == "experiment" and r.get("id") == "X6":
        for q in b.get("runs") or []:
            if q.get("label") == "hpcc_km1":
                q["fixed"] = [{"setting": k, "value": v[1], "why": WHY[k]} for k, v in CHANGED.items()]
                done.add("run")
    elif t == "report":
        b["beyond_brief"] = [{"setting": "reorderPkts", "value": 8192, "why": "Real cards hold about 8,192 packets out of order; hpcc at 1 km kept its goodput with that buffer.", "evidence": ["S13"]}]
        b["claims"][9]["evidence"] = list(b["claims"][9]["evidence"]) + ["S13"]   # claim 10: marked from its evidence (the claim has no beyond_brief)
        b["claims"][1]["beyond_brief"] = ["S13"]   # claim 2: marked from the field the harness writes (its evidence names no such simulation)
        done.add("report")
    lines.append(json.dumps(r))
(OUT / "ledger.jsonl").write_text("\n".join(lines) + "\n")
rep = OUT / "report.json"
if rep.exists():
    j = json.loads(rep.read_text())
    if isinstance(j, dict):
        j["beyond_brief"] = [{"setting": "reorderPkts", "value": 8192, "why": "Real cards hold about 8,192 packets out of order; hpcc at 1 km kept its goodput with that buffer.", "evidence": ["S13"]}]
        rep.write_text(json.dumps(j, indent=1))
assert done == {"sim", "run", "report"}, done
print(f"cf1 written in {OUT}: {len(lines)} records, S13 beyond the brief, X6's design, the report's beyond_brief")
