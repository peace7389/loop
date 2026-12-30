"""Part C of the operator's message of 2026-12-30 ~20:10 ("KEEP EXPLORING: plan only, build nothing"): for the sessions since s131, what the stored
files allow to count for the four candidate conditions of the professor's rule, how each session ended, and how full the model's window was.
Reads only: sessions/<id>/session.json, ledger.jsonl (never a draft record: those lines are skipped unread), report.json, runs/index.json,
calls.jsonl (sizes only: usage, agent, step, turn; never the part before the answer). Writes checks/explore_counts/counts.json and prints a
summary. s213 (stopped by the operator) and s139 (lost) are left out ("stopped from outside").
    python3 -I count_conditions.py"""
import glob, json, os, statistics as st, sys
from collections import Counter
from pathlib import Path

P = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(P / "harness"))
import rdma  # noqa: E402  (the settings table and the change-fixed ranges; nothing is run)

W = 131072


def ledger(d):
    out = []
    for l in open(d / "ledger.jsonl"):
        if '"type": "draft"' in l or not l.strip():
            continue
        r = json.loads(l)
        if r.get("type") != "draft":
            out.append(r)
    return out


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def allowed(name, brief, run):
    """(kind, lo, hi, choices, from): the range a session may use: a knob's from the brief, a fixed setting's from rdma.SAFE (change-fixed)"""
    k = brief["knobs"].get(name)
    if k:
        return ("choice", None, None, tuple(k["choices"]), "knob") if "choices" in k else ("number", k["min"], k["max"], None, "knob")
    if name in rdma.SAFE:
        s = rdma.SAFE[name]
        if s is None:
            return "choice", None, None, tuple(rdma.SETTINGS[name][6]), "fixed (change-fixed)"
        b = [rdma.SAFE_BOUND[x](run) if isinstance(x, str) else x for x in s]
        return "number", b[0], b[1], None, "fixed (change-fixed)"
    return "other", None, None, None, "not changeable"


def same(a, b):
    return (num(a) and num(b) and abs(float(a) - float(b)) <= 1e-9 * max(1.0, abs(float(b)))) or a == b


def session(d):
    m = json.loads((d / "session.json").read_text())
    if m.get("how") == "stopped from outside":
        return None
    brief = json.loads((P / "briefs" / f"{m['brief']}.json").read_text())
    L = ledger(d)
    turns = [r for r in L if r["type"] == "turn"]
    last = max(turns, key=lambda r: r["turn"]) if turns else None
    how = m.get("how")
    ended = ("budget" if how.startswith("all simulations used") else
             "model's done, budget left" if how == "done by the model" and (last and last["body"].get("last_turn") is None) else
             "model's done in a free turn (budget used)" if how == "done by the model" else how)
    # 1. findings and their end (findings_end: closed / same_as = closed by an idea; parked; working / unresolved = open at the end)
    fe = [r for r in L if r["type"] == "findings_end"]
    rows = fe[-1]["body"]["findings"] if fe else []
    fst = Counter(x["status"] for x in rows)
    # 2. ideas and their standing in the final report (the harness's ideas list), and the explanation's untested share
    rep = json.loads((d / "report.json").read_text()) if (d / "report.json").is_file() else {}
    ideas = Counter(str(i.get("standing")) for i in rep.get("ideas") or [] if isinstance(i, dict))
    ex = (rep.get("added") or {}).get("explanation") or {}
    reasons = (rep.get("added") or {}).get("reasons") or []
    rs = Counter(str(x.get("standing")) for x in reasons if isinstance(x, dict))
    # 3. readings of one part's own record: the probe, the series of the probe, model-written instruments, readings shown
    req = Counter()
    for r in L:
        if r["type"] == "request":
            t = r["body"].get("tool")
            req[t] += 1
            if t == "series" and '"probe": true' in json.dumps(r["body"].get("args")):
                req["series_probe"] += 1
    built = sum(1 for r in L if r["type"] == "result" and r["body"].get("tool") == "instrument" and '"error"' not in json.dumps(r["body"].get("result"))[:400])
    sbr = sum(1 for r in L if r["type"] == "shown_by_reading")
    # 4. settings changed and the values run (against the session's first run, the default made before turn 1)
    runs = [json.loads(l) for l in open(d / "runs/index.json") if l.strip()]
    base = runs[0]["params"]
    ch = {}
    for name in base:
        vals = []
        for r in runs:
            v = r["params"].get(name)
            if not any(same(v, x) for x in vals):
                vals.append(v)
        if len(vals) < 2:
            continue
        kind, lo, hi, choices, frm = allowed(name, brief, base)
        row = {"values": len(vals), "from": frm, "kind": kind}
        if kind == "number":
            ends = [allowed(name, brief, r["params"])[1:3] for r in runs]   # a bound worked out from a run's own values (kminKb up to its kmaxKb)
            row.update(lo=lo, hi=hi, low_end=any(same(r["params"][name], e[0]) for r, e in zip(runs, ends)),
                       high_end=any(same(r["params"][name], e[1]) for r, e in zip(runs, ends)), run=sorted(v for v in vals if num(v)))
        elif kind == "choice":
            row.update(choices=len(choices), all_choices=all(any(same(c, v) for v in vals) for c in choices), run=[str(v) for v in vals])
        ch[name] = row
    # the window: the researcher's and the supervisor's largest request (input tokens), as the calls record them
    big = {"researcher": 0, "supervisor": 0}
    at_window = {"researcher": 0, "supervisor": 0}   # calls whose request and answer together reached the window (the answer cut there)
    for l in open(d / "calls.jsonl"):
        c = json.loads(l)
        u = c.get("usage") or {}
        p = u.get("prompt_tokens")
        if p is not None:
            a = "researcher" if c.get("agent") == "researcher" else "supervisor"
            big[a] = max(big[a], p)
            if c.get("finish_reason") == "length" and p + (u.get("completion_tokens") or 0) >= W - 64:
                at_window[a] += 1
    return {"sid": d.name, "brief": m["brief"], "how": how, "ended": ended, "turns": m.get("turns"), "simulations": m.get("simulations"),
            "findings": len(rows), "findings_status": dict(fst), "findings_by": dict(Counter(x["by"] for x in rows)),
            "ideas": dict(ideas), "untested_share": ex.get("untested_share"), "reasons_standing": dict(rs),
            "requests": dict(req), "instruments_built": built, "shown_by_reading": sbr,
            "changed": ch, "runs": len(runs), "largest_request": big, "calls_cut_at_window": at_window, "ledger_limit_stopped": how == "ledger too large"}


def main():
    ds = sorted((Path(p) for p in glob.glob(str(P / "sessions/s*"))), key=lambda p: int(p.name[1:]) if p.name[1:].isdigit() else 0)
    out = [s for s in (session(d) for d in ds if d.name[1:].isdigit() and 131 <= int(d.name[1:]) <= 212) if s]
    (Path(__file__).parent / "counts.json").write_text(json.dumps(out, indent=1) + "\n")
    n = len(out)
    print(f"sessions s131-s212 with an end of their own: {n} (left out: stopped from outside)")
    print("how they ended:", dict(Counter(s["ended"] for s in out)))
    print("by brief:", dict(Counter((s["brief"], s["ended"]) for s in out)))
    # 1
    tot = Counter()
    for s in out:
        tot.update(s["findings_status"])
    f_open = [s["findings_status"].get("working", 0) + s["findings_status"].get("unresolved", 0) for s in out]
    f_all = [s["findings"] for s in out]
    print(f"\n1. findings: {sum(f_all)} in all, per session median {st.median(f_all)} (min {min(f_all)}, max {max(f_all)}); end states {dict(tot)}")
    print(f"   open (unexplained) at the end, per session: median {st.median(f_open)}, min {min(f_open)}, max {max(f_open)}; sessions with none open: {sum(1 for x in f_open if x == 0)} of {n}")
    print(f"   raised by: {dict(sum((Counter(s['findings_by']) for s in out), Counter()))}")
    # 2
    it = sum((Counter(s["ideas"]) for s in out), Counter())
    nt = [s["ideas"].get("not tested", 0) for s in out]
    us = [s["untested_share"] for s in out if num(s["untested_share"])]
    print(f"\n2. ideas in the final reports: {dict(it)}; not tested per session: median {st.median(nt)}, min {min(nt)}, max {max(nt)}; sessions with none untested: {sum(1 for x in nt if x == 0)} of {n}")
    if us:
        print(f"   the explanation's untested share (the harness's sum over the report's reasons): {len(us)} reports, median {st.median(us)}, mean {st.mean(us):.3f}, "
              f"0 in {sum(1 for x in us if x == 0)}, 1 in {sum(1 for x in us if x >= 0.999)}")
    rs = sum((Counter(s["reasons_standing"]) for s in out), Counter())
    print(f"   the reasons of the reports' explanation, by standing: {dict(rs)}")
    # 3
    for k in ("probe", "series_probe", "instrument", "measure", "series"):
        v = [s["requests"].get(k, 0) for s in out]
        print(f"3. requests '{k}': sessions with any {sum(1 for x in v if x)} of {n}; per session median {st.median(v)}, max {max(v)}")
    v = [s["instruments_built"] for s in out]
    print(f"   instruments answered without an error: sessions with any {sum(1 for x in v if x)} of {n}, in all {sum(v)}")
    v = [s["shown_by_reading"] for s in out]
    print(f"   readings shown (shown_by_reading): sessions with any {sum(1 for x in v if x)} of {n}, in all {sum(v)}")
    # 4
    rows = [(s["sid"], s["brief"], k, r) for s in out for k, r in s["changed"].items()]
    print(f"\n4. settings changed (against the session's first run): {len(rows)} in all, per session median {st.median(len(s['changed']) for s in out)}, "
          f"min {min(len(s['changed']) for s in out)}, max {max(len(s['changed']) for s in out)}")
    nums = [r for *_, r in rows if r["kind"] == "number"]
    chs = [r for *_, r in rows if r["kind"] == "choice"]
    print(f"   numbers: {len(nums)}; values run: {dict(sorted(Counter(r['values'] for r in nums).items()))}; both ends of the allowed range run: "
          f"{sum(1 for r in nums if r['low_end'] and r['high_end'])}, only the low end {sum(1 for r in nums if r['low_end'] and not r['high_end'])}, "
          f"only the high end {sum(1 for r in nums if r['high_end'] and not r['low_end'])}, neither {sum(1 for r in nums if not r['low_end'] and not r['high_end'])}")
    print(f"   choices: {len(chs)}; every choice run: {sum(1 for r in chs if r['all_choices'])}")
    by = Counter()
    for _, b, k, r in rows:
        by[(b, k)] += 1
    print("   most changed:", [(f"{b[10:]}:{k}", c) for (b, k), c in by.most_common(14)])
    for b, k in [("long-cable-compare-3", "crossSiteKm"), ("long-cable-length", "crossSiteKm"), ("long-cable-length", "reorderPkts")]:
        rr = [r for _, bb, kk, r in rows if bb == b and kk == k]
        if rr:
            print(f"   {b} {k}: changed in {len(rr)} sessions; values run median {st.median(r['values'] for r in rr)}; both ends {sum(1 for r in rr if r['low_end'] and r['high_end'])}")
    per = [sum(1 for r in s["changed"].values() if r["kind"] == "number" and r["low_end"] and r["high_end"]) for s in out]
    print(f"   per session, numeric settings with both ends run: median {st.median(per)}, sessions with at least one {sum(1 for x in per if x)} of {n}")
    one_other = [sum(1 for r in s["changed"].values() if r["values"] == 2) for s in out]
    print(f"   per session, changed settings run at only one value besides the first run's: median {st.median(one_other)}, max {max(one_other)}")
    # the window
    r = [s["largest_request"]["researcher"] for s in out]
    sp = [s["largest_request"]["supervisor"] for s in out]
    print(f"\nwindow: the researcher's largest request median {st.median(r):,.0f} ({st.median(r) / W:.1%}), max {max(r):,} ({max(r) / W:.1%}); "
          f"the supervisor's median {st.median(sp):,.0f} ({st.median(sp) / W:.1%}), max {max(sp):,} ({max(sp) / W:.1%})")


def one(sid):
    """the per-session row of the exploratory sessions (the operator, 2026-12-30 ~20:39, part F): the four counts, how it ended, the largest
    request, and whether the window or the ledger limit cut it short"""
    s = session(P / "sessions" / sid)
    if s is None:
        return print(f"{sid}: stopped from outside")
    f, i = s["findings_status"], s["ideas"]
    nums = [r for r in s["changed"].values() if r["kind"] == "number"]
    print(f"{sid} ({s['brief']}): ended: {s['how']} ({s['turns']} turns, {s['simulations']} simulations)")
    print(f"  1 findings {s['findings']}: closed by an idea {f.get('closed', 0)}, same as another {f.get('same_as', 0)}, parked {f.get('parked', 0)}, "
          f"open at the end {f.get('working', 0) + f.get('unresolved', 0)}")
    print(f"  2 ideas in the report: tested {i.get('tested', 0)}, not tested {i.get('not tested', 0)}, given up {i.get('given up', 0)}, shown by a reading "
          f"{i.get('shown by a reading', 0)}; the explanation's untested share {s['untested_share']}")
    print(f"  3 probe requests {s['requests'].get('probe', 0)}, probe series {s['requests'].get('series_probe', 0)}, instruments {s['instruments_built']}, "
          f"readings shown {s['shown_by_reading']}")
    print(f"  4 settings changed {len(s['changed'])}; numbers {len(nums)}: at 3 or more values {sum(1 for r in nums if r['values'] >= 3)}, both ends "
          f"{sum(1 for r in nums if r['low_end'] and r['high_end'])}, both ends and a value between {sum(1 for r in nums if r['low_end'] and r['high_end'] and r['values'] >= 3)}")
    print(f"  largest request: researcher {s['largest_request']['researcher']:,} ({s['largest_request']['researcher'] / W:.1%}), supervisor "
          f"{s['largest_request']['supervisor']:,} ({s['largest_request']['supervisor'] / W:.1%}); calls cut at the window: {s['calls_cut_at_window']}; "
          f"stopped by the ledger limit: {'yes' if s['ledger_limit_stopped'] else 'no'}")
    return s


if __name__ == "__main__":
    if sys.argv[1:]:
        for sid in sys.argv[1:]:
            one(sid)
    else:
        main()
