"""harness_checks/scripted.py with a supervisor that answers by the kind of request, for sessions in the no-rival mode (2026-12-10).
Run as scripted.py is run (HOME set to a scratch home whose project/ holds the harness, the briefs and a link to ns-3.49):
    HOME=<scratch>/home python3 -I scripted_nr.py ANSWERS.json --brief ID --session ID --arm supervised --no-rival on [any loop.py flag]
ANSWERS.json: {"answers": [the researcher's answers, in order: replies, repairs, restatements],
               "supervisor": {"review": {"H1": [round 1, round 2, ...], ...}, "ground": [...], "findings": [...], "extras": [...], "looks": [...]}}
The supervisor's answers are taken by kind: a review of a test from the list of its hypothesis (named in the request), a reading of a new guess
and a look for findings from their own lists, each in order; when a list is used up: a review that passes every box, a sound guess, no finding.
The batched first review is answered item by item from the same lists. Any other request (a ruling, a follow-up question on Correct, a request
that asks for Correct or for a competing cause) is not one the no-rival mode sends: it is written to the file NR_UNEXPECTED names, and the
model server "fails" (the session ends with "model server error").
NR_RULINGS_ASKED=1: a ruling request is answered as the checks say (a harness without the mechanical ruling: stage 3 of the build).
SCRIPTED_PY: the path of harness_checks/scripted.py (default ~/research/tools/harness_checks/scripted.py of the real home)."""
import json, os, re
from pathlib import Path

SCRIPTED = Path(os.environ.get("SCRIPTED_PY") or "/home/chunguck.kim/research/tools/harness_checks/scripted.py")
ROUTER = r'''
NR = sup_answers if isinstance(sup_answers, dict) else {}
NR_PASS = {"reads": "what the script reads", "follows_why": "the guess would give it", "follows": "pass", "follows_part": "none", "honest_why": "it names a result not known yet",
           "honest": "pass", "consistent_why": "its simulations differ in the part only, and the measure sees it", "consistent": "pass", "feedback": ""}
NR_SOUND = {"records_show": "what the script reads in them", "nearest_earlier": "none", "defect": "none", "because": "the script's supervisor finds no defect"}
def nr_unexpected(what):
    with open(os.environ.get("NR_UNEXPECTED") or "/dev/null", "a") as f:
        f.write(json.dumps(what) + "\n")
    raise loop.ModelServerError("the scripted supervisor got a request the no-rival mode does not send: " + str(what)[:200])
def nr_review(hid, need):
    if any(k in need for k in ("correct", "if_tested", "if_competitor", "missing")):
        nr_unexpected({"review asks about a competing guess": need})
    q = (NR.get("review") or {}).get(hid) or []
    return dict(q.pop(0)) if q else dict(NR_PASS)
def supervisor(user, schema):
    need = schema.get("required") or []
    if need == ["findings"]:
        q = NR.get("findings") or []
        return q.pop(0) if q else {"findings": []}
    if need[:1] == ["findings"] and len(need) > 1:   # its look with the researcher's claims (readings, --shown-by-reading) and parks (--run-start), 2026-12-13: the next of "extras", else yes to each
        q = NR.get("extras") or []
        if q:
            return q.pop(0)
        return {"findings": [], **({"readings": [{"claim": c, "answer": "yes", "because": "the script's supervisor: the reading's numbers show it"} for c in re.findall(r"^== (L\d+) \(turn", user, flags=re.M)]} if "readings" in need else {}),
                **({"parks": [{"park": a, "answer": "yes", "because": "the script's supervisor: the reason is not the start of the run"} for a in re.findall(r"^== (A\d+) \(turn \d+\): THE PARK OF", user, flags=re.M)]} if "parks" in need else {})}
    if need == ["decides", "part", "because"]:   # its look after a test (--test-look, 2026-12-13): the next of "looks", else the whole idea
        q = NR.get("looks") or []
        return q.pop(0) if q else {"decides": "the whole idea", "part": "", "because": "the script's supervisor: the result decides the whole idea"}
    if need == ["never_tested_claims", "tested_decided", "same", "because"]:
        return {"never_tested_claims": "the script's reading", "tested_decided": "the script's reading", "same": True, "because": "the script's supervisor confirms the pair"}
    if "records_show" in need:
        q = NR.get("ground") or []
        return q.pop(0) if q else dict(NR_SOUND)
    if need == ["guesses", "tests"]:
        t_need = schema["properties"]["tests"]["items"]["required"]
        gs = re.findall(r"^== NEW GUESS (NEW\d+) ==$", user, flags=re.M)
        ts = re.findall(r"^== TEST OF (\S+) ==$", user, flags=re.M)
        return {"guesses": [{"guess": g, **((NR.get("ground") or [NR_SOUND]).pop(0) if NR.get("ground") else NR_SOUND)} for g in gs],
                "tests": [{"for": h, **nr_review(h, t_need)} for h in ts]}
    if "honest" in need and "reads" in need:
        m = re.search(r"^THE HYPOTHESIS (H\d+):", user, flags=re.M)
        return nr_review(m.group(1) if m else "?", need)
    if "fits_tested" in need and os.environ.get("NR_RULINGS_ASKED"):   # a harness before its mechanical ruling (stage 3 of the build): answered as the checks say
        held = ":  FAILED" not in user.split("THE HARNESS'S CHECKS (facts):", 1)[1].split("\n\n", 1)[0]
        return {"shows": "what the checks say", **{k: v for q in ("honest", "consistent", "correct") for k, v in ((f"{q}_why", "it holds"), (q, "pass"))},
                "because": "the script's supervisor rules as the checks say", "result": "supported" if held else "refuted", "fits_tested": "fits" if held else "does not fit",
                "fits_competitor": "cannot tell", "retest": "", "findings": []}
    nr_unexpected({"a request with the fields": need})
'''


def main():
    src = SCRIPTED.read_text()
    cut = 'sys.argv = ["loop.py", "--draft", "off"] + sys.argv[2:]'
    assert src.count(cut) == 1, "scripted.py has changed: the router cannot be put in"
    head, tail = src.split(cut)
    code = compile(head + ROUTER + cut + tail, str(SCRIPTED), "exec")
    exec(code, {"__name__": "__main__", "__file__": str(SCRIPTED)})


main()
