"""The length the pictures add (plans/2026-12-11-simulation-picture-plan.md, section 4), measured on the built code with a stored session's runs
(stored.py: its ledger with each fresh simulation's picture read from its run folder; a run without probe.csv reads "longest queue: not
recorded"). Counts characters; tokens by the harness's rule, a third of the characters. Nothing is sent, nothing is run.
  per simulation: the block as it stands in the researcher's ledger text (indented, with its line break); one of 1,000 ms (40 steps a line)
  the researcher: its ledger text at the end, on and off; every request of the session (calls.jsonl, without its drafts: replies and repairs,
    each with the ledger as it stood before its turn's experiment ran), the characters added
  the supervisor: each of its requests (calls.jsonl), the characters the simulations at hand add: a ruling (the simulations its rules name), a
    findings look (those it is about), a design review (the earlier ones the design reuses), a guess's ground review (those its cited records
    name), the batched first review (its guesses' and tests' together, each picture once); an objection's request does not change
Also: for every turn, the ledger text rendered with the switch on is the one rendered off with the blocks put in (stored.evidence_swap), the
way the replay builds its requests.
    python3 -I lengths.py HARNESS_DIR SESSION_COPY"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stored  # noqa: E402

loop = stored.load(sys.argv[1])
COPY = Path(sys.argv[2])
meta, L = stored.session(loop, COPY)
brief = meta["given"]
calls = [json.loads(l) for l in (COPY / "calls.jsonl").read_text().splitlines() if l.strip()]
P = loop.PICTURE
tok = lambda n: n // 3


def on_off(fn):
    P["on"] = True
    a = fn()
    P["on"] = False
    b = fn()
    return a, b


def upto(t, evidence_of_t=False):
    """the ledger as it stood in turn t before its experiment ran (evidence_of_t: after it ran)"""
    return [r for r in L if r["turn"] < t or (r["turn"] == t and (evidence_of_t or r["type"] not in ("evidence", "simulation", "check", "verdict")))]


fresh = [r for r in L if r["type"] == "simulation" and isinstance(r["body"].get("picture"), dict)]
P["on"] = True
blocks = {r["id"]: len("\n" + "\n".join(loop.picture_block(r, {}, set(), "      "))) for r in fresh}
r2 = fresh[1]
long_pic = {**r2["body"]["picture"], "ms": 1000.0, "goodput": {k: (v * 4)[:40] for k, v in r2["body"]["picture"]["goodput"].items()}}
long_len = len("\n" + "\n".join("      " + x for x in loop.picture.text(long_pic, f"{r2['id']} {r2['body']['label']} ({r2['body']['run_id']})")))
P["on"] = False
v = sorted(blocks.values())
print(f"{meta['id']}: {len(fresh)} fresh simulations, {sum(1 for r in L if r['type'] == 'simulation')} simulation records")
print(f"ONE SIMULATION, 300 ms: {v[0]:,} to {v[-1]:,} characters, mean {sum(v) / len(v):,.0f} (about {tok(sum(v) // len(v)):,} tokens); by run: "
      + ", ".join(f"{r['body']['run_id']} {blocks[r['id']]:,}" for r in fresh))
print(f"ONE SIMULATION AT 1,000 ms (40 steps a line; {r2['body']['run_id']}'s picture stretched): {long_len:,} characters")
print(f"12 SIMULATIONS: {sum(v[:12]) if len(v) >= 12 else 0:,} (the 12 shortest of the session), {round(12 * sum(v) / len(v)):,} (12 x the mean); all {len(v)} of the session: {sum(v):,}")

# the researcher
turns = sorted({r["turn"] for r in L})
same = []
for t in turns[1:]:
    pre = upto(t)
    a, b = on_off(lambda: loop.render(pre, readings=True, rethinks=False, supervised=True))
    same.append(stored.evidence_swap(loop, pre, b)[0] == a)
print(f"THE SWAP: for {sum(same)} of {len(same)} turns the ledger text rendered on is the one rendered off with the blocks put in")
a, b = on_off(lambda: loop.render(L, readings=True, rethinks=False, supervised=True))
print(f"THE RESEARCHER'S LAST LEDGER TEXT: {len(b):,} off, {len(a):,} on: +{len(a) - len(b):,} characters (+{100 * (len(a) - len(b)) / len(b):.0f} %, about +{tok(len(a) - len(b)):,} tokens)")
res_add, res_n, res_rec, by_kind = 0, 0, 0, {}
for c in calls:
    if c.get("agent") != "researcher":
        continue
    kind = (c.get("step") or {}).get("step") if isinstance(c.get("step"), dict) else c.get("step")
    pre = upto(c["turn"])
    if kind == "reply":
        a, b = on_off(lambda: loop.render(pre, readings=True, rethinks=False, supervised=True))
    elif kind == "repair":
        a, b = on_off(lambda: loop._measured(pre, pictures=True))
    else:
        a = b = ""
    res_add += len(a) - len(b)
    res_rec += len(c.get("user") or "")
    res_n += 1
    by_kind.setdefault(kind, [0, 0])
    by_kind[kind][0] += 1
    by_kind[kind][1] += len(a) - len(b)
print(f"THE RESEARCHER'S REQUESTS ({res_n}: " + ", ".join(f"{k} {n} (+{x:,})" for k, (n, x) in by_kind.items()) + f"): +{res_add:,} characters in all (about +{tok(res_add):,} tokens) on {res_rec:,} recorded (+{100 * res_add / res_rec:.0f} %)")


# the supervisor
def design_item(pre, ex, hid, seen=None):
    return loop.review_design("m", brief, pre, ex, hid, parts=True, seen=seen)["item"]


def exp_of(hid, t):
    return next((r for r in L if r["type"] == "experiment" and hid in (r["body"].get("tests") or []) and r["turn"] >= t), None)


sup = {}
for c in calls:
    if c.get("agent") != "supervisor":
        continue
    st = c.get("step") or {}
    kind, about, t = st.get("step"), st.get("about"), c["turn"]
    add = 0
    try:
        if kind == "ruling":
            v_ = next(r for r in L if r["type"] == "verdict" and r.get("by") == "supervisor" and r["body"].get("for") == about and r["turn"] == t and not r["body"].get("after"))
            i = L.index(v_)
            pre, xid = L[:i], v_["body"]["experiment"]
            named = sorted({l for r in pre if r["type"] == "check" and r["body"]["experiment"] == xid and r["body"]["for"] == about for l in __import__("re").findall(r"@([A-Za-z0-9_]+)", r["body"]["decision_rule"])})
            a, b = on_off(lambda: loop._measured(pre, xid, named, pictures=True))
        elif kind == "look":
            pre = [r for r in L if r["turn"] <= t]
            xids = about if isinstance(about, list) else [about]
            a, b = on_off(lambda: "\n".join(loop._measured(pre, x, pictures=True, seen=set()) for x in xids))
        elif kind == "design":
            x = exp_of(about, t)
            pre = L[:L.index(x)] if x and x["turn"] == t else upto(t)
            a, b = on_off(lambda: design_item(pre, x["body"], about)) if x else ("", "")
        elif kind == "ground":
            ws = [r for r in L if r["type"] == "why" and r["turn"] == t and r["body"].get("restated")]
            pre = upto(t)
            a, b = on_off(lambda: "".join(loop.ground_of("m", brief, pre, w["body"], parts=True)["cites"] for w in ws[:1]))
        elif kind == "review":
            ws = [r for r in L if r["type"] == "why" and r["turn"] == t]
            xs = [r for r in L if r["type"] == "experiment" and r["turn"] == t and r["body"].get("kind") == "test"]
            pre = upto(t)
            def both():
                seen = set()
                return "".join([loop.ground_of("m", brief, pre, w["body"], parts=True, seen=seen)["cites"] for w in ws]
                               + [design_item(pre, x["body"], h, seen) for x in xs for h in x["body"].get("tests") or []])
            a, b = on_off(both)
        else:
            a = b = ""
        add = len(a) - len(b)
    except Exception as e:
        print(f"  (n{c['n']} {kind} {about}: not measured, {type(e).__name__}: {e})")
    s = sup.setdefault(kind, [0, 0, 0])
    s[0] += 1
    s[1] += add
    s[2] += len(c.get("user") or "")
n = sum(x[0] for x in sup.values())
tot = sum(x[1] for x in sup.values())
rec = sum(x[2] for x in sup.values())
print(f"THE SUPERVISOR'S REQUESTS ({n}), the simulations at hand: +{tot:,} characters in all (about +{tok(tot):,} tokens; {tot / n:,.0f} a request; +{100 * tot / rec:.0f} % on {rec:,} recorded); by kind: "
      + ", ".join(f"{k} {x[0]} (+{x[1]:,}, {x[1] / x[0]:,.0f} each)" for k, x in sup.items()))
