"""Proof 9.3 of the no-rival plan (plans/2026-12-10-no-rival-mode-plan.md): session_figures for every stored session, identical before and after.
    python3 -I same_figures.py OLD_HARNESS_DIR NEW_HARNESS_DIR SESSIONS_DIR [SESSIONS_DIR ...]
Every session folder (one with ledger.jsonl) under the SESSIONS_DIRs is read without its draft and scratch records (as control.py gives them to
session_figures: "the records of the ledger WITHOUT its draft records"; those records are dropped unread), and every figure of session_figures.py
is computed by both harnesses (fairness_figures with the session's "given"). Prints, for each figure, how many sessions agree; a session whose
figures differ is named with the figure, never its content. --show SID: the figures of one session by the new harness (a no-rival session)."""
import importlib.util, json, sys
from pathlib import Path

FIGURES = ("void_count", "held_failed", "verdicts_against_checks", "checks_in_order", "returned_simulations", "unnamed_simulations", "findings_counts",
           "design_rounds", "guess_reviews", "competitor_figures", "fairness_figures")


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, Path(path) / "session_figures.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def records(d):
    out = []
    for line in (d / "ledger.jsonl").read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("type") not in ("draft", "scratch"):
            out.append(r)
    return out


def figures(m, recs, given):
    out = {}
    for f in FIGURES:
        try:
            out[f] = json.dumps(getattr(m, f)(recs, given) if f == "fairness_figures" else getattr(m, f)(recs), sort_keys=True)
        except Exception as e:   # the same error in both counts as the same
            out[f] = f"error {type(e).__name__}"
    return out


def main():
    show = sys.argv[sys.argv.index("--show") + 1] if "--show" in sys.argv else None
    args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and not (show and sys.argv[i - 1] == "--show")]
    old, new = module(args[0], "figures_old"), module(args[1], "figures_new")
    dirs = sorted({d for root in args[2:] for d in Path(root).iterdir() if (d / "ledger.jsonl").is_file()}, key=lambda d: d.name)
    same, diff, n = {f: 0 for f in FIGURES}, [], 0
    for d in dirs:
        if show and d.name != show:
            continue
        meta = json.loads((d / "session.json").read_text()) if (d / "session.json").is_file() else {}
        recs = records(d)
        a, b = figures(old, recs, meta.get("given")), figures(new, recs, meta.get("given"))
        n += 1
        if show:
            for f in FIGURES:
                print(f, "old:", a[f][:400], "\n", " " * len(f), "new:", b[f][:400])
            continue
        for f in FIGURES:
            if a[f] == b[f]:
                same[f] += 1
            else:
                diff.append((d.name, f, (meta.get("flags") or {}).get("no_rival", False)))
    if show:
        return
    print(f"{n} sessions; by figure, the sessions whose figure is the same in both: " + ", ".join(f"{f} {same[f]}" for f in FIGURES))
    print(f"different: {len(diff)}" + "".join(f"\n  {s} {f}{' (a no-rival session)' if nr else ''}" for s, f, nr in diff))
    sys.exit(1 if any(not nr for _, _, nr in diff) else 0)


main()
