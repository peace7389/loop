"""The researcher's notebook, part B of the notebook sheet (the operator, 2026-12-10: "Part B: yes, on the branch notebook"): with --notebook off
every request to both AIs is as before, byte for byte; with it on, the notebook is kept, shown to the researcher and never to the supervisor.
OLD is the harness of main 10db5fd (git archive, unpacked into a folder of its own); NEW is the branch's harness/.
  TEXTS     the instructions and the answer format of every brief in every arm as main() builds them (built_texts): hypotheses, hypotheses in the
            short format, plain, supervised with competitors (as deployed) and without (sessions before stage 5). Off: old and new the same, byte
            for byte. On: the new ones are the old ones with the part notebook last in the format and its instruction last in the instructions,
            and nothing else; the instructions' length with the switch on, against the limit of 10,500 characters.
  LEDGERS   every stored session in ~/project/sessions (read only): the LEDGER part rendered by old and new render() with the session's arm, at
            every length its ledger had (each record appended); and the part the restatement and the repair add (notebook_part): "" for each.
  SCRIPTED  one script (turn 1: a guess the supervisor does not accept, restated; a test it sends back, repaired; the test run and ruled;
            turn 2: an answer that does nothing, then a second attempt that looks; turn 3: the script has no answer left) run by scripted.py
            (a scratch home, real ns-3 runs of 2 s): with OLD and with NEW, switch off: every request to the researcher (the turns, the
            restatement, the repair, the second attempt) and to the supervisor, the format, the instructions, the systems and requests of
            calls.jsonl, and the ledger (without its times) the same, byte for byte. Then NEW with --notebook on: the notebooks kept (B1, B2,
            B3, one cut to 1,200 characters), each later request to the researcher shows the latest (the LEDGER part of a turn, its second
            attempt, the restatement, the repair), no request to the supervisor holds any of it, answers.jsonl keeps it, session.json says on.
Draft records are skipped as a ledger is read and nothing of them is printed; of calls.jsonl only "agent", "system" and "user" are read.
python3 -I notebook_off.py SCRATCH_DIR NEW_HARNESS_DIR OLD_HARNESS_DIR [--only texts,ledgers,scripted]
SCRATCH_DIR is made new (its path must hold "scratch")."""
import importlib.util, json, os, shutil, subprocess, sys, time
from pathlib import Path

REAL = Path.home() / "project"
SCRIPTED = Path.home() / "research/tools/harness_checks/scripted.py"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
SCR, NEW, OLD = (Path(a).resolve() for a in args[:3])
ONLY = next((sys.argv[i + 1].split(",") for i, a in enumerate(sys.argv) if a == "--only" and i + 1 < len(sys.argv)), ["texts", "ledgers", "scripted"])
assert "scratch" in str(SCR), "SCRATCH_DIR must be a scratch folder"
shutil.rmtree(SCR, ignore_errors=True)
SCR.mkdir(parents=True)
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


def load(name, d):
    sys.path.insert(0, str(d))
    for m in ("tools", "network", "rdma", "decision_rules", "session_figures"):   # each harness imports its own helpers
        sys.modules.pop(m, None)
    spec = importlib.util.spec_from_file_location(name, d / "loop.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    sys.path.pop(0)
    return m


def ledger_of(path):
    """A ledger without its draft (and scratch) records: they are skipped as the file is read, and nothing of them is kept."""
    out = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        if r.get("type") in ("draft", "scratch"):
            continue
        out.append(r)
    return out


new, old = load("loop_new", NEW), load("loop_old", OLD)

if "texts" in ONLY:
    print("TEXTS: every brief in every arm, old and new (switch off), and new with the switch on")
    VARIANTS = [("hypotheses", False, False), ("hypotheses", False, True), ("plain", False, False), ("supervised", True, False), ("supervised", False, False)]

    def texts(L, H, bid, arm, comp, short, nb=False):
        try:
            brief = {**L.tools.load_brief(bid), **L.tools.MANIFEST}
        except ValueError as e:   # a brief that cannot be started: the same in both harnesses
            return ("NOT LOADED", str(e)[:80])
        if L.tools.is_rdma(brief):
            brief["outputs"] = L.rdma.outputs(brief)
            brief["tools"] = L.rdma.tools_told(brief["tools"])
        elif brief.get("topology"):
            brief["outputs"] = L.network.outputs(brief["topology"])
            brief["tools"] = L.network.tools_told(brief["tools"])
        L.COMP["on"] = comp
        if hasattr(L, "NOTEBOOK"):
            L.NOTEBOOK["on"] = nb
        try:
            schema = L.answer_format(json.loads((H / "schema.json").read_text()), brief)
            s, system = L.built_texts(schema, (H / "prompt.txt").read_text(), brief, arm, comp, short)
            return json.dumps(s), system
        except Exception as e:
            return ("NOT BUILT", f"{type(e).__name__}: {str(e)[:80]}")
        finally:
            L.COMP["on"] = False
            if hasattr(L, "NOTEBOOK"):
                L.NOTEBOOK["on"] = False

    briefs = sorted(p.stem for p in (REAL / "briefs").glob("*.json"))
    same, differ, built, on_ok, on_bad, lengths = 0, [], 0, 0, [], {}
    for bid in briefs:
        for arm, comp, short in VARIANTS:
            a, b = texts(old, OLD, bid, arm, comp, short), texts(new, NEW, bid, arm, comp, short)
            if a == b:
                same += 1
            else:
                differ.append(f"{bid}/{arm}{'+comp' if comp else ''}{'+short' if short else ''}")
            if a[0] in ("NOT LOADED", "NOT BUILT"):
                continue
            built += 1
            c = texts(new, NEW, bid, arm, comp, short, nb=True)
            want_s = json.loads(a[0])
            want_s["properties"]["notebook"] = new.NOTEBOOK_FIELD
            want_s["required"] = want_s["required"] + ["notebook"]
            if c == (json.dumps(want_s), a[1] + new.NOTEBOOK_TEXT[arm]):
                on_ok += 1
            else:
                on_bad.append(f"{bid}/{arm}{'+comp' if comp else ''}{'+short' if short else ''}")
            if arm == "supervised" and comp:
                lengths[bid] = (len(a[1]), len(c[1]))
    n = len(briefs) * len(VARIANTS)
    say(same == n and not differ, f"switch off: instructions and format the same, byte for byte, old and new: {same} of {n} ({len(briefs)} briefs x {len(VARIANTS)} arms and formats; {n - built} of them cannot be built by either harness, the same refusal in both){': differ ' + ', '.join(differ) if differ else ''}")
    say(on_ok == built and not on_bad, f"switch on: the old texts with the notebook's part last in the format and its instruction last in the instructions, nothing else: {on_ok} of {built}{': differ ' + ', '.join(on_bad) if on_bad else ''}")
    for arm in ("supervised", "hypotheses", "plain"):
        print(f"       the instruction, arm {arm} ({len(new.NOTEBOOK_TEXT[arm])} characters): {new.NOTEBOOK_TEXT[arm].strip()!r}")
    if lengths:
        offs, ons = [v[0] for v in lengths.values()], [v[1] for v in lengths.values()]
        two = lengths.get("two-hosts-open") or lengths.get("two-hosts-open-2")
        print(f"       the arm supervised (with competitors, as deployed), the whole instructions: off {min(offs):,} to {max(offs):,} characters, on {min(ons):,} to {max(ons):,} "
              f"({len(lengths)} briefs); two-hosts-open: {two[0]:,} off, {two[1]:,} on; the limit is 10,500")
        (SCR / "lengths.json").write_text(json.dumps(lengths, indent=1) + "\n")

if "ledgers" in ONLY:
    print("LEDGERS: every stored session, its LEDGER part at every length the ledger had, old and new render() (switch off)")
    t0, n_sessions, n_renders, n_same, bad, raised, nb_parts = time.time(), 0, 0, 0, [], 0, 0
    for sd in sorted((REAL / "sessions").iterdir()):
        lp, mp = sd / "ledger.jsonl", sd / "session.json"
        if not lp.is_file():
            continue
        led = ledger_of(lp)
        arm = json.loads(mp.read_text()).get("flags", {}).get("arm", "hypotheses") if mp.is_file() else "hypotheses"
        n_sessions += 1
        for k in range(len(led) + 1):
            pre = led[:k]
            outs = []
            for L in (old, new):
                try:
                    outs.append(("ok", L.render(pre, readings=arm == "supervised", rethinks=arm == "hypotheses", supervised=arm == "supervised"),
                                 L.render(pre, readings=True, rethinks=False, supervised=True) if arm == "supervised" else ""))
                except Exception as e:   # an old ledger the current render cannot read: the same in both, or it counts as a difference
                    outs.append(("raised", type(e).__name__, str(e)[:120]))
            n_renders += 1
            if outs[0] == outs[1]:
                n_same += 1
                raised += outs[0][0] == "raised"
            else:
                bad.append(f"{sd.name}@{k}")
            nb_parts += new.notebook_part(pre) == "" and new.notebook_block(pre) == ""
    say(n_same == n_renders and not bad, f"{n_sessions} stored sessions, {n_renders:,} lengths of their ledgers: the LEDGER part the same, byte for byte, old and new: {n_same:,} of {n_renders:,}"
        f"{f' (at {raised:,} lengths both raise the same error)' if raised else ''}{': differ ' + ', '.join(bad[:8]) if bad else ''} [{time.time() - t0:.0f} s]")
    say(nb_parts == n_renders, f"the part the restatement and the repair add (notebook_part, notebook_block) is empty at each of them: {nb_parts:,} of {n_renders:,}")

if "scripted" in ONLY:
    print("SCRIPTED: one script, old and new harness with the switch off; new with it on")
    KN = dict(udpRate="2Gbps", queuePkts=100, tcpVariant="TcpCubic", duration=2, seed=1)
    d = lambda label, w: {"label": label, "params": {"weightUdp": w, **KN}}
    WHY = {"about": ["E0"], "result": "UDP gets about half of the link", "guess": "the scheduler gives each flow its part", "revises": None}
    NB1 = "NBMARK-1 an idea not tested yet: weightUdp 0.5 may balance the two flows.\n- a doubt: the queue may limit TCP, not the scheduler."
    NB2 = "NBMARK-2 written in an answer that does nothing: it is kept all the same."
    NB3 = "NBMARK-3 " + "a long notebook, cut at its limit. " * 40
    def ans(nb, **k):
        a = {"observations": "OBS read", "findings": [], "requests": [], "whys": [], "hypotheses": [], "drop": [], "experiment": None, "objections": [], "decisions": [], "report": None, **k}
        return {**a, "notebook": nb} if nb is not None else a
    def script(on):
        t1 = ans(NB1 if on else None, whys=[WHY], hypotheses=[{"from_why": "Y1", "text": "UDP goodput rises with its part"}],
                 experiment={"kind": "test", "tests": ["H1"], "question": "", "runs": [d("a", 0.3), d("b", 0.7)], "measurements": [],
                             "decision_rules": [{"for": "H1", "decision_rule": "udp_goodput_bps@b > udp_goodput_bps@a", "rival": "UDP's own sending rate limits it", "rival_predicts": "failed"}]})
        restated = {"about": ["E0"], "result": "UDP gets about half of the link", "guess": "the scheduler gives each flow the part it is set to", "revises": None}
        repair = {"decision_rule": "udp_goodput_bps@b > 1.1 * udp_goodput_bps@a", "rival": "the queue's length limits TCP", "rival_predicts": "failed", "runs": []}
        t2a = ans(NB2 if on else None)
        t2b = ans(NB3 if on else None, requests=[{"tool": "metrics", "args": {}}])
        G = lambda defect: {"records_show": "what the cited records show", "nearest_earlier": "none", "defect": defect, "because": "the supervisor's reading"}
        REV = lambda defect="none", feedback="": {"reads": "what the rule compares", "stronger_rival": "none stronger", "rival_is_weak": False, "under_rival": "reasoned", "rival_outcome": "failed",
                                                  "doubt_if": "UDP equal in both", "because": "reasoned to the decision", "defect": defect, "feedback": feedback}
        return {"answers": [t1, restated, repair, t2a, t2b], "supervisor": [G("not_in_the_records"), G("not_in_the_records"), REV("confounded", "Another setting limits the effect."), REV()]}

    HOME = SCR / "home"
    P = HOME / "project"
    def run(harness, on, out):
        shutil.rmtree(HOME, ignore_errors=True)
        (P / "sessions").mkdir(parents=True)
        (P / "checks").mkdir()
        shutil.copytree(harness, P / "harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
        shutil.copytree(REAL / "briefs", P / "briefs")
        os.symlink(REAL / "ns-3.49", P / "ns-3.49")
        f = SCR / "answers.json"
        f.write_text(json.dumps(script(on)))
        t0 = time.time()
        r = subprocess.run([sys.executable, "-I", str(SCRIPTED), str(f), "--brief", "two-hosts-open-2", "--session", "nb1", "--arm", "supervised", "--budget", "8"] + (["--notebook", "on"] if on else []),
                           env={**os.environ, "HOME": str(HOME)}, capture_output=True, text=True, timeout=1500)
        S = P / "sessions" / "nb1"
        shutil.copytree(S, out)
        (out / "run.log").write_text(r.stdout[-3000:] + "\n---\n" + r.stderr[-3000:])
        print(f"       {harness.name if harness.name != 'harness' else harness.parent.name}/{'on' if on else 'off'}: {time.time() - t0:.0f} s, exit {r.returncode}", flush=True)
        return out
    def got(S):
        rd = lambda n: json.loads((S / n).read_text()) if (S / n).is_file() else None
        calls = []
        if (S / "calls.jsonl").is_file():
            for line in (S / "calls.jsonl").read_text().splitlines():
                if line.strip():
                    c = json.loads(line)
                    calls.append({k: c.get(k) for k in ("agent", "system", "user")})   # nothing else of a call is kept
        led = [{k: v for k, v in r.items() if k != "ts"} for r in ledger_of(S / "ledger.jsonl")]
        meta = rd("session.json") or {}
        answers = [json.loads(l) for l in (S / "answers.jsonl").read_text().splitlines() if l.strip()] if (S / "answers.jsonl").is_file() else []
        return {"users": rd("users_sent.json"), "supervisor": rd("supervisor_sent.json"), "format": rd("format_sent.json"), "prompt": meta.get("prompt"), "flags": meta.get("flags", {}),
                "calls": calls, "ledger": led, "answers": answers, "how": meta.get("how") or (meta.get("end") or {}).get("how")}
    A = got(run(OLD, False, SCR / "off_old"))
    B = got(run(NEW, False, SCR / "off_new"))
    for k in ("users", "supervisor", "format", "prompt", "calls", "ledger"):
        n = len(A[k]) if isinstance(A[k], list) else 1
        say(A[k] is not None and A[k] == B[k], f"switch off, {k}: old and new the same, byte for byte ({n} {'items' if isinstance(A[k], list) else 'text'})")
    say(A["flags"] == B["flags"], "switch off: session.json's flags the same (no notebook flag)")
    kinds = lambda U: [("restatement" if u.startswith("YOUR GUESS WAS NOT ACCEPTED") else "repair" if u.startswith("YOUR TEST OF") else "turn") for u in U or []]
    print(f"       the researcher's requests compared: {len(A['users'] or [])} ({', '.join(kinds(A['users']))}); the supervisor's: {len(A['supervisor'] or [])}; calls.jsonl: {len(A['calls'])}")

    C = got(run(NEW, True, SCR / "on_new"))
    U, SUP = C["users"] or [], C["supervisor"] or []
    nbs = [r for r in C["ledger"] if r["type"] == "notebook"]
    say([(r["id"], r["turn"], r["by"]) for r in nbs] == [("B1", 1, "model"), ("B2", 2, "model"), ("B3", 2, "model")] and nbs[2]["body"].get("cut_from") == len(NB3.strip())
        and len(nbs[2]["body"]["text"]) == 1200 and nbs[0]["body"]["text"] == NB1 and nbs[1]["body"]["text"] == NB2,
        f"on: each notebook kept as a record of its own, also the one of an answer that did nothing, a long one cut to 1,200 characters: {[(r['id'], r['turn']) for r in nbs]}")
    k = kinds(U)
    block1 = "  NBMARK-1 an idea not tested yet: weightUdp 0.5 may balance the two flows.\n  - a doubt: the queue may limit TCP, not the scheduler."
    b1, b2 = f"turn 1 your notebook (the latest you wrote):\n{block1}", f"turn 2 your notebook (the latest you wrote):\n  {NB2}"
    b3 = f"turn 2 your notebook (the latest you wrote; cut at 1,200 of its {len(NB3.strip()):,} characters):\n  {NB3.strip()[:1200].rstrip()}"
    def ends_ledger(u, blk):   # the LEDGER part ends with blk: what follows it is the next part of the request, or nothing
        part = u.split("\n\nLEDGER:\n", 1)[1] if "\n\nLEDGER:\n" in u else ""
        i = part.find(blk)
        return i >= 0 and (part[i + len(blk):] == "" or any(part[i + len(blk):].startswith("\n\n" + h) for h in ("NEW IDS:", "TOOL RESULTS:", "THIS TURN GOES ON")))
    say(k == ["turn", "restatement", "repair", "turn", "turn", "turn"] and "NBMARK" not in U[0], f"on: the researcher's requests in order: {k}; the first has no notebook (none written yet)")
    say(f"YOUR NOTEBOOK (the latest you wrote, in turn 1):\n{block1}\n\nRestate this guess once" in U[1], "on: the restatement shows the latest notebook (B1), in a part of its own before what it is asked")
    say(f"YOUR NOTEBOOK (the latest you wrote, in turn 1):\n{block1}\n\nRepair this test only." in U[2], "on: the repair shows the latest notebook (B1), in a part of its own before what it is asked")
    say(len(U) > 3 and ends_ledger(U[3], b1) and U[3].count("NBMARK") == 1, "on: turn 2's request: its LEDGER part ends with the latest notebook (B1), shown once and nowhere else")
    say(len(U) > 4 and ends_ledger(U[4], b2) and U[3].count(b1) == 1 and U[4] == U[3].replace(b1, b2),
        "on: turn 2's second attempt: the first attempt's request with the notebook that attempt's answer wrote (B2) in place of B1 at the end of the LEDGER part, nothing else changed")
    say(len(U) > 5 and ends_ledger(U[5], b3) and U[5].count("NBMARK") == 1, "on: turn 3's request: its LEDGER part ends with the latest notebook (B3), which says it was cut, and none of the earlier ones")
    sup_calls = [c for c in C["calls"] if c["agent"] == "supervisor"]
    say(SUP and sup_calls and not any("NBMARK" in u for u in SUP) and not any("NBMARK" in str(c["system"]) + str(c["user"]) for c in sup_calls)
        and not any("NBMARK" in l for l in ((SCR / "on_new" / "supervisor.jsonl").read_text().splitlines() if (SCR / "on_new" / "supervisor.jsonl").is_file() else [])),
        f"on: no request to the supervisor holds any notebook: {len(SUP)} requests, {len(sup_calls)} supervisor calls in calls.jsonl, supervisor.jsonl")
    say(not any("notebook" in str(u).lower() for u in SUP), "on: no request to the supervisor even names the notebook")
    fmt = C["format"] or {}
    say(list(fmt.get("properties", {}))[-1:] == ["notebook"] and fmt.get("required", [])[-1:] == ["notebook"] and fmt["properties"]["notebook"].get("maxLength") == 1200,
        "on: the format's last part is notebook (at most 1,200 characters), required")
    say(C["flags"].get("notebook") == "on" and str(C["prompt"]).endswith(new.NOTEBOOK_TEXT["supervised"]) and C["prompt"][:-len(new.NOTEBOOK_TEXT["supervised"])] == A["prompt"],
        f"on: session.json says notebook on; its instructions are the old ones with the notebook's instruction at the end ({len(C['prompt']):,} characters, {len(A['prompt']):,} without)")
    say([a["answer"].get("notebook") for a in C["answers"]] == [NB1, NB3], "on: answers.jsonl keeps each accepted answer's notebook as it came (B2's answer was not accepted)")
    say(not any(r["type"] == "note" and "notebook" in json.dumps(r["body"]) for r in C["ledger"]), "on: the notebook is never refused (no note names it)")
    say(new.render(C["ledger"], readings=True, rethinks=False, supervised=True).count("your notebook (") == 1, "on: the ledger text holds one notebook, the latest, however many were written")

    # as deployed: competitors, the batched first review, a turn that goes on (CONTINUES 2); the supervisor's answers are the script's defaults
    A_ = {"about": ["E0"], "result": "UDP gets about half of the link", "guess": "the scheduler gives each flow its part", "revises": None, "competes_with": None}
    B_ = {"about": ["E0"], "result": "UDP gets about half of the link", "guess": "UDP's own sending rate limits it", "revises": None, "competes_with": "Y1"}
    D1, D2 = "NBMARK-D1 the competing guess Y2 is still open.", "NBMARK-D2 read the metrics first, then test Y2."
    dep = {"answers": [ans(D1, whys=[A_, B_], hypotheses=[{"from_why": "Y1", "text": "UDP goodput rises with its part"}],
                           experiment={"kind": "test", "tests": ["H1"], "question": "", "runs": [d("a", 0.3), d("b", 0.7)], "measurements": [],
                                       "decision_rules": [{"for": "H1", "decision_rule": "udp_goodput_bps@b > udp_goodput_bps@a", "competes_with": "Y2", "rival_predicts": "failed"}]}),
                       ans(D2, requests=[{"tool": "metrics", "args": {}}])],
           # the batched first review, every box passing (scripted.py's own default has no Consistent, a box of v2, and would send the test back)
           "supervisor": [{"guesses": [{"guess": g, "records_show": "what the cited records show", "nearest_earlier": "none", "because": "sound", "defect": "none"} for g in ("NEW1", "NEW2")],
                           "tests": [{"for": "H1", "reads": "UDP goodput in a and b", "follows_why": "it does", "follows": "pass", "follows_part": "none", "honest_why": "it can fail", "honest": "pass",
                                      "consistent_why": "it tests the claim only", "consistent": "pass", "if_tested": "held", "if_competitor": "failed", "correct_why": "the guesses differ", "correct": "pass",
                                      "missing": "", "feedback": ""}]}]}
    shutil.rmtree(HOME, ignore_errors=True)
    (P / "sessions").mkdir(parents=True)
    (P / "checks").mkdir()
    shutil.copytree(NEW, P / "harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
    shutil.copytree(REAL / "briefs", P / "briefs")
    os.symlink(REAL / "ns-3.49", P / "ns-3.49")
    (SCR / "answers_dep.json").write_text(json.dumps(dep))
    t0 = time.time()
    r = subprocess.run([sys.executable, "-I", str(SCRIPTED), str(SCR / "answers_dep.json"), "--brief", "two-hosts-open-2", "--session", "nb2", "--arm", "supervised", "--budget", "8", "--notebook", "on"],
                       env={**os.environ, "HOME": str(HOME), "SCRIPTED_SET": json.dumps({"COMPETITORS": True, "BATCH_FIRST": True, "CONTINUES": 2})}, capture_output=True, text=True, timeout=1500)
    shutil.copytree(P / "sessions" / "nb2", SCR / "on_deployed")
    (SCR / "on_deployed" / "run.log").write_text(r.stdout[-3000:] + "\n---\n" + r.stderr[-3000:])
    print(f"       as deployed/on: {time.time() - t0:.0f} s, exit {r.returncode}", flush=True)
    E = got(SCR / "on_deployed")
    U2, SUP2 = E["users"] or [], E["supervisor"] or []
    sup2_calls = [c for c in E["calls"] if c["agent"] == "supervisor"]
    say(E["flags"].get("competitors") is True and E["flags"].get("notebook") == "on" and any("== NEW GUESS" in u or "== TEST OF" in u for u in SUP2)
        and not any("NBMARK" in u for u in SUP2) and not any("NBMARK" in str(c["system"]) + str(c["user"]) for c in sup2_calls),
        f"as deployed (competitors, the batched first review): no request to the supervisor holds any notebook ({len(SUP2)} requests, {len(sup2_calls)} supervisor calls, the batched review among them)")
    say(len(U2) == 3 and "NBMARK" not in U2[0] and ends_ledger(U2[1], "turn 1 your notebook (the latest you wrote):\n  " + D1) and ends_ledger(U2[2], "turn 2 your notebook (the latest you wrote):\n  " + D2)
        and "THIS TURN GOES ON" in U2[2] and "NBMARK-D1" not in U2[2],
        f"as deployed: turn 2 shows B1; the same turn going on (its reply 2) shows B2, the latest, and not B1 ({len(U2)} requests to the researcher)")

print("RESULT:", "PASS" if not FAILED else "FAIL " + " | ".join(FAILED))
