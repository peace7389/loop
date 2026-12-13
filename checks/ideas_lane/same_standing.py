"""The ideas lane (viewer/evidence_ideas.js), step 2 of same_standing.sh: the page's ideas (page_ideas.py's OUT.json) against the harness's own list
(harness/loop.py idea_list) on the same records: at the end of every session, and at the last step of every turn of the replay (the harness is
given the records the page shows at that step, in the ledger's order; draft and scratch records are skipped unread, as the page skips them).
For each idea: its standing, whether it was given up (dropped or replaced), each hypothesis from it with its standing ruling and outcome (or given
up before its test, or not tested yet), the ruling in which it failed as the rival, and the notes that joined a repeat to it. Each session's own
switches set the harness's (2026-12-13): --test-look (confirmed or failed by a whole-idea look; each ruling with the look's answer) and
--shown-by-reading (shown or contradicted by a reading; each reading named, with the supervisor's answer: at the end of an ended session, a claim
never answered is "claimed, not checked").
    python3 -I same_standing.py PAGE.json SESSIONS_DIR HARNESS_DIR"""
import json, sys
from pathlib import Path

PAGE, SESS, H = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]), Path(sys.argv[3]).resolve()
sys.argv = sys.argv[:1]
sys.path.insert(0, str(H))
import loop  # noqa: E402

FAILED, n_cmp, n_ideas = [], 0, 0


def ledger(sid):
    out = []
    for line in (SESS / sid / "ledger.jsonl").read_text().splitlines():
        if not line.strip() or '"type": "draft"' in line[:200] or '"type": "scratch"' in line[:200]:
            continue
        r = json.loads(line)
        if r.get("type") not in ("draft", "scratch"):
            out.append(r)
    return out


def harness(L, visible, final=False):
    vis = set(visible)
    out = []
    for i in loop.idea_list([r for r in L if r["id"] in vis], final=final):
        own = [t for t in i["tests"] if t.get("as") != "the competing guess"]
        riv = [t for t in i["tests"] if t.get("as") == "the competing guess"]
        out.append({"id": i["id"], "turn": i["turn"], "standing": i["standing"],
                    "gone": "dropped" if i["says"].startswith("given up in turn") else "revised" if i["says"].startswith("given up: replaced by") else None,
                    "tests": [[t["hypothesis"], t["ruling"], t["outcome"]] + ([t["decides"]] if "decides" in t else []) for t in own],
                    "rival": [riv[0]["hypothesis"], riv[0]["ruling"]] if riv else None, "joins": [j["note"] for j in i["joined"]],
                    "readings": [[c["claim"], c["reading"], c["shows"], c["status"]] for c in i.get("readings") or []]})
    return out


SKIPPED = [sid for sid, d in PAGE.items() if not d.get("supervised")]   # the page draws the ideas lane only for the arm "supervised"
for sid, d in PAGE.items():
    if sid in SKIPPED:
        continue
    if d.get("errors"):
        FAILED.append(f"{sid}: script errors {d['errors'][:2]}")
    L = ledger(sid)
    fl = (json.loads((SESS / sid / "session.json").read_text()).get("flags") or {}) if (SESS / sid / "session.json").is_file() else {}   # the oldest sessions have none
    loop.TEST_LOOK["on"], loop.SHOWN["on"] = bool(fl.get("test_look")), bool(fl.get("shown_by_reading"))
    for pt in d["at"] + [d["end"]]:
        want, got = harness(L, pt["visible"], final=pt is d["end"] and bool(d.get("ended"))), pt["ideas"]
        n_cmp += 1
        if pt is d["end"]:
            n_ideas += len(want)
        if want != got:
            bad = [(w.get("id"), {k: (w.get(k), g.get(k)) for k in w if w.get(k) != g.get(k)}) for w, g in zip(want, got) if w != g][:3]
            FAILED.append(f"{sid} at turn {pt['turn']}: {len(want)} ideas by the harness, {len(got)} on the page; first differences {bad}")
    st = {}
    for i in d["end"]["ideas"]:
        st[i["standing"]] = st.get(i["standing"], 0) + 1
    print(f"  {sid}: {len(d['end']['ideas'])} ideas ({', '.join(f'{v} {k}' for k, v in st.items())}), {len(d['at'])} turns of the replay compared", flush=True)

print(f"\n{len(PAGE) - len(SKIPPED)} sessions, {n_ideas} ideas at the end, {n_cmp} points compared (each turn of the replay and the end); "
      f"{len(SKIPPED)} sessions without the supervisor skipped (no ideas lane on the page)")
for f in FAILED[:20]:
    print("  FAIL", f)
print("PASS" if not FAILED else f"FAIL: {len(FAILED)}")
sys.exit(1 if FAILED else 0)
