"""s090 stopped in its fourth turn (2026-12-15 12:22, KeyError: 'window' in trim). With --change-fixed on, the researcher's test had three designs;
the harness filled in the varied settings (lean_fill: ccMode, ecn, kminKb, window), then left out H10's test and with it the only design that
changed window (hpcc_winoff). still_varied kept window (it looked at params only, and a fixed setting is changed in a design's fixed list), and
trim's refusal for it read the value from params (clean), which have no window: KeyError, and the session stopped. Run on a copy of s090's records
and the researcher's stored answer of that turn (its answer only), through sort_out as the loop's dry run calls it (no call to anyone).
    python3 -I test_varied_fixed.py SCRATCH_DIR
V1  s090's answer: no stop; the experiment kept with the tests of H7 and H9, its two designs, varied ccMode, ecn, kminKb (window left out)
V2  trim of the stale list (window still in varied): refused with its value as compared ("auto"), no KeyError (the second fix, kept as a guard)
V3  still_varied as before: a setting in params with one value left out; a fixed setting a remaining design changes to another value kept;
    with --change-fixed off nothing about fixed settings changes"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "after_s088"))
from common import say, setup, session, end, REAL  # noqa: E402

loop, tools, rdma = setup(sys.argv[1])
meta, led, rep, brief = session(loop, tools, rdma, "s090")
led = led[:next(i for i, r in enumerate(led) if r["type"] == "turn" and r["turn"] == 4) + 1]   # the ledger as it stood at the stop (s090 was continued since)
loop.FIXED["open"] = meta["flags"]["fixed_open"]   # the fixed settings s090 may change, as main sets them
for k, name in (("prediction_source", "PRED_SOURCE"), ("number_context", "NUMBER_CONTEXT"), ("untested_label", "UNTESTED_LABEL"), ("idle_note", "IDLE_NOTE")):
    getattr(loop, name)["on"] = bool(meta["flags"].get(k))
calls = [json.loads(l) for l in open(REAL / "sessions/s090/calls.jsonl")]
# the reply of turn 4 (the stop): since s090 was continued (12:37) its last researcher call is a later turn's, so the reply is picked by its turn
parsed = json.loads([c for c in calls if c.get("agent") == "researcher" and c.get("turn") == 4 and (c.get("step") or {}).get("step") == "reply"][-1]["answer"])
quiet = lambda w: {"records_show": "", "nearest_earlier": "none", "defect": "none", "because": "", "refuse": False, "warning": False}
left = max(0, meta["flags"]["budget"] - sum(r["type"] == "simulation" for r in led))

print("V1  S090'S ANSWER")
filled = loop.lean_fill(json.loads(json.dumps(parsed)), brief)
say(sorted(filled["experiment"].get("varied")) == ["ccMode", "ecn", "kminKb", "window"], f"varied as the harness fills it in: {filled['experiment'].get('varied')}")
try:
    ok, no = loop.sort_out(filled, brief, led, left, None, insist=True, judge=None, supervised=True, ground=quiet, short=None, restate=None)
    e = ok.get("experiment") or {}
    say(e.get("tests") == ["H7", "H9"] and [r["label"] for r in e.get("runs") or []] == ["dctcp_kmin160", "dcqcn_ecnoff"] and sorted(e.get("varied") or []) == ["ccMode", "ecn", "kminKb"]
        and not [w for p, w in no if p == "experiment"], f"no stop; kept: tests {e.get('tests')}, designs {[r['label'] for r in e.get('runs') or []]}, varied {e.get('varied')}")
except Exception as x:
    say(False, f"sort_out raised {type(x).__name__}: {x}")

print("V2  TRIM OF THE STALE LIST")
ex = loop.lean_fill(json.loads(json.dumps(parsed)), brief)["experiment"]
stale = {**ex, "runs": [r for r in ex["runs"] if r["label"] != "hpcc_winoff"], "tests": ["H7", "H9"], "decision_rules": [d for d in ex["decision_rules"] if d["for"] != "H10"]}
try:
    left_ex, cuts = loop.trim(stale, brief, led)
    said = [w for p, w in cuts if p == "experiment"]
    say(left_ex is None and said == ["`window` is listed as varied but has the single value `auto` in every design"], f"refused: {said}")
except Exception as x:
    say(False, f"trim raised {type(x).__name__}: {x}")

print("V3  STILL_VARIED OTHERWISE")
P = {"crossSiteKm": 1000, "routing": "adaptive", "ccMode": "dctcp"}   # a design states every knob (as s090's did)
two = {"varied": ["ccMode", "kminKb"], "runs": [{"label": "a", "params": P, "fixed": [{"setting": "kminKb", "value": 1600, "why": "w"}]},
                                              {"label": "b", "params": P, "fixed": [{"setting": "kminKb", "value": 3200, "why": "w"}]}]}
say(loop.still_varied(two)["varied"] == ["kminKb"], f"one value in params left out, a fixed setting changed to two values kept: {loop.still_varied(two)['varied']}")
loop.FIXED["on"] = False
say(loop.still_varied({**two, "varied": ["ccMode", "window"]})["varied"] == ["window"], "with --change-fixed off: as before (a name in no design's params is kept)")
end()
