"""The no-rival mode, proof 9.1 (plans/2026-12-10-no-rival-mode-plan.md): with the flag off, every text the harness builds is the same, byte for
byte, as main's harness (10db5fd) builds it from the same input. No model is asked and nothing is sent.

    same_texts.py dump OUT.json        run with HOME=<scratch home> whose project/harness is the harness under test, project/briefs the briefs,
                                       project/sessions filtered copies of the stored sessions (prepare_copies below: no draft record is copied)
    same_texts.py copies SRC DST       the filtered copies: session.json and ledger.jsonl of each stored session, without the records of type draft
                                       or scratch (they are skipped by their type, unread)
    same_texts.py compare OLD NEW      every text of OLD has its key in NEW with the same bytes; prints counts only, never a text

What is built (each item is kept as a sha256 of its bytes, with its length):
  constants   every module-level name of loop.py written in capitals whose value is text, a number, a list, a set or a dictionary
  texts       for every brief and every arm (supervised with and without competitors, hypotheses short and full, plain): the researcher's
              instructions and its answer format, as loop.built_texts builds them; text_audit.built for every brief
  ledger      for every stored session, with COMP set as the session started: the ledger as the researcher is shown it (render) at the end of
              every turn; each record as record_line gives it; guesses_text, live_guesses_text, competitor_text, _case; the states of the
              hypotheses and the guesses and the guesses refuted
  supervisor  for every supervised session: the request (and its answer format) of every review of a test before it runs, every ruling, every
              reading of a new guess and every second look after an objection, rebuilt from the ledger as it stood, with a scripted answer that
              passes every box; and what the harness made of that answer"""
import hashlib, inspect, json, re, sys
from pathlib import Path

DROP_TYPES = ('"type": "draft"', '"type": "scratch"')


def h(x):
    b = (x if isinstance(x, str) else json.dumps(x, sort_keys=True, default=str)).encode()
    return f"{hashlib.sha256(b).hexdigest()[:20]}:{len(b)}"


def prepare_copies(src, dst):
    src, dst = Path(src), Path(dst)
    n = 0
    for d in sorted(p for p in src.iterdir() if (p / "ledger.jsonl").is_file() and (p / "session.json").is_file()):
        out = dst / d.name
        out.mkdir(parents=True, exist_ok=True)
        (out / "session.json").write_text((d / "session.json").read_text())
        with (d / "ledger.jsonl").open() as f, (out / "ledger.jsonl").open("w") as g:
            for line in f:
                if any(t in line[:200] for t in DROP_TYPES):   # a draft or scratch record: skipped by its type, never parsed
                    continue
                g.write(line)
        n += 1
    print(f"{n} sessions copied (records of type draft or scratch left out)")


def plain(v):
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    if isinstance(v, (list, tuple)):
        return [plain(x) for x in v]
    if isinstance(v, (set, frozenset)):
        return sorted(json.dumps(plain(x), sort_keys=True) for x in v)
    if isinstance(v, dict):
        return {str(k): plain(x) for k, x in v.items()}
    if isinstance(v, re.Pattern):
        return "re:" + v.pattern
    if isinstance(v, Path):   # a path under the scratch home: the same file whichever home the dump ran in
        return "path:" + str(v).replace(str(Path.home()), "~")
    raise TypeError(type(v).__name__)


def dump(out_path):
    home = Path.home()
    assert "scratch" in str(home), "run with HOME set to a scratch home"
    sys.path.insert(0, str(home / "project/harness"))
    import loop, tools, rdma, network, text_audit
    loop.stage = lambda *a, **k: None   # never writes now.json
    out = {}

    # constants
    for k in sorted(dir(loop)):
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", k) or k in ("H", "API"):
            continue
        try:
            out[f"const {k}"] = h(plain(getattr(loop, k)))
        except TypeError:
            pass

    # the researcher's instructions and answer format, every brief, every arm
    H = tools.HARNESS
    has_rival = "rival" in inspect.signature(loop.built_texts).parameters
    def brief_of(bid):
        brief = {**tools.load_brief(bid), **tools.MANIFEST}
        if tools.is_rdma(brief):
            brief["outputs"] = rdma.outputs(brief); brief["tools"] = rdma.tools_told(brief["tools"])
        elif brief.get("topology"):
            brief["outputs"] = network.outputs(brief["topology"]); brief["tools"] = network.tools_told(brief["tools"])
        return brief
    combos = [("supervised", True, False, True), ("supervised", False, False, True), ("hypotheses", False, True, True), ("hypotheses", False, False, True), ("plain", False, False, True)]
    if has_rival:
        combos.append(("supervised", True, False, False))   # the no-rival mode: kept apart (NEW only)
    for bp in sorted(tools.BRIEFS.glob("*.json")):
        bid = bp.stem
        for arm, comp, short, rival in combos:
            key = f"texts {bid} {arm} comp={comp} short={short}" + ("" if rival else " NO-RIVAL")
            try:
                brief = brief_of(bid)
                loop.COMP["on"] = comp
                if "rival" in loop.COMP:
                    loop.COMP["rival"] = rival
                schema = loop.answer_format(json.loads((H / "schema.json").read_text()), brief)
                kw = {"rival": rival} if has_rival else {}
                schema, system = loop.built_texts(schema, (H / "prompt.txt").read_text(), brief, arm, comp, short, **kw)
                out[key + " system"], out[key + " schema"] = h(system), h(schema)
                if not rival:
                    out[key + " system LENGTH"] = len(system)
            except Exception as e:
                out[key + " error"] = f"{type(e).__name__}: {str(e)[:80]}"
        loop.COMP["on"] = False
        if "rival" in loop.COMP:
            loop.COMP["rival"] = True
        try:
            _b, texts = text_audit.built(bid)
            for k, v in texts.items():
                out[f"audit {bid} {k}"] = h(v)
        except Exception as e:
            out[f"audit {bid} error"] = f"{type(e).__name__}: {str(e)[:80]}"

    # the stored sessions
    for d in sorted(tools.SESSIONS.iterdir()):
        if not (d / "ledger.jsonl").is_file():
            continue
        sid = d.name
        meta = json.loads((d / "session.json").read_text())
        f = meta.get("flags") or {}
        arm = f.get("arm") or "hypotheses"
        comp = arm == "supervised" and bool(f.get("competitors", False))
        loop.COMP["on"] = comp
        if "rival" in loop.COMP:
            loop.COMP["rival"] = True
        tools.SESSION = d
        brief = meta.get("given") or {}
        tools.BRIEF = brief
        try:
            L = [json.loads(l) for l in (d / "ledger.jsonl").read_text().splitlines() if l.strip()]
        except ValueError:
            out[f"{sid} ledger unreadable"] = True
            continue
        def keep(key, fn):
            try:
                out[f"{sid} {key}"] = h(plain(fn()))
            except Exception as e:
                out[f"{sid} {key} error"] = f"{type(e).__name__}"
        turns = sorted({r.get("turn") for r in L if isinstance(r.get("turn"), int)})
        for t in turns:
            last = max(i for i, r in enumerate(L) if r.get("turn") == t)
            pre = L[:last + 1]
            keep(f"render turn {t}", lambda: loop.render(pre, readings=arm == "supervised", rethinks=arm == "hypotheses", supervised=arm == "supervised"))
            if arm == "supervised":
                keep(f"render-short turn {t}", lambda: loop.render(pre, readings=True, rethinks=False, supervised=True))
        keep("record_line", lambda: [loop.record_line(r, L) for r in L if r.get("type") not in loop.HIDDEN])
        st = None
        try:
            st = dict(loop.states(L)[0])
            for y, w in loop.why_states(L).items():
                st[y] = {**w, "stale": [], "idle": False}
        except Exception:
            pass
        if st is not None:
            keep("shown", lambda: [loop.shown(r, st) for r in L if r.get("type") not in loop.HIDDEN])
        keep("states", lambda: loop.states(L))
        keep("why_states", lambda: loop.why_states(L))
        keep("guess_refutations", lambda: loop.guess_refutations(L))
        keep("guesses_text", lambda: loop.guesses_text(L))
        hyps = [r["id"] for r in L if r.get("type") == "hypothesis"]
        for hid in hyps:
            keep(f"live_guesses_text {hid}", lambda: loop.live_guesses_text(L, hid))
        for x in [r for r in L if r.get("type") == "experiment"]:
            rules = (x.get("body") or {}).get("decision_rules") or []
            keep(f"competitor_text {x['id']}", lambda: loop.competitor_text(L, rules, x.get("body")))
            for hid in (x.get("body") or {}).get("tests") or []:
                keep(f"_case {x['id']} {hid}", lambda: loop._case(L, hid, [d_ for d_ in rules if d_.get("for") == hid]))
        if arm != "supervised":
            continue
        # the supervisor's requests, rebuilt with a scripted answer that passes every box
        def answer(schema, user):
            need = schema.get("required") or []
            props = schema.get("properties") or {}
            a = {}
            for k in need:
                p = props.get(k) or {}
                if "enum" in p:
                    a[k] = "pass" if "pass" in p["enum"] else "none" if "none" in p["enum"] else "held" if "held" in p["enum"] and k == "if_tested" else "failed" if "failed" in p["enum"] and k == "if_competitor" else "fits" if "fits" in p["enum"] and k == "fits_tested" else "does not fit" if "does not fit" in p["enum"] else p["enum"][0]
                elif p.get("type") == "boolean":
                    a[k] = k != "rival_is_weak"
                elif p.get("type") == "array":
                    a[k] = []
                else:
                    a[k] = f"scripted {k}"
            if "result" in need:
                facts = user.split("THE HARNESS'S CHECKS (facts):", 1)[-1].split("\n\n", 1)[0]
                a["result"] = "refuted" if ":  FAILED" in facts else "supported"
            return a
        def capture(fn, *a, **k):
            sent = []
            def ask(m, u, sc):
                sent.append((u, sc))
                return answer(sc, u)
            try:
                res = fn(*a, ask_fn=ask, **k)
            except Exception as e:
                return {"error": type(e).__name__, "sent": [(h(u), h(sc)) for u, sc in sent]}
            return {"sent": [(h(u), h(sc)) for u, sc in sent], "result": h(plain(res[0]) if isinstance(res, tuple) else plain(res)), "saw": h(res[1]) if isinstance(res, tuple) and len(res) > 1 else None}
        for i, x in enumerate(L):
            if x.get("type") == "experiment" and (x.get("body") or {}).get("kind") == "test":
                pre = L[:i]
                for hid in x["body"].get("tests") or []:
                    out[f"{sid} review {x['id']} {hid}"] = h(capture(loop.review_design, "m", brief, pre, x["body"], hid))
                    try:
                        out[f"{sid} review-parts {x['id']} {hid}"] = h(plain(loop.review_design("m", brief, pre, x["body"], hid, parts=True)))
                    except Exception as e:
                        out[f"{sid} review-parts {x['id']} {hid} error"] = type(e).__name__
            if x.get("type") == "why":
                out[f"{sid} ground {x['id']}"] = h(capture(loop.ground_of, "m", brief, L[:i], x["body"]))
                try:
                    out[f"{sid} ground-parts {x['id']}"] = h(plain(loop.ground_of("m", brief, L[:i], x["body"], parts=True)))
                except Exception as e:
                    out[f"{sid} ground-parts {x['id']} error"] = type(e).__name__
            if x.get("type") == "verdict" and x.get("by") == "supervisor" and not (x.get("body") or {}).get("after"):
                b = x["body"]
                xid, hid = b.get("experiment"), b.get("for")
                pre = L[:i]
                last_rev = next((r["body"] for r in reversed(pre) if r["type"] == "review" and r.get("by") == "supervisor" and r["body"].get("gate") == "design" and r["body"].get("for") == hid), None)
                out[f"{sid} ruling {x['id']}"] = h(capture(loop.rule_on, "m", brief, pre, xid, hid, b.get("doubt_if") or "", contested=None, review=last_rev if comp else None))
            if x.get("type") == "objection":
                to = next((r for r in L[:i] if r["id"] == (x.get("body") or {}).get("to")), None)
                if to is not None:
                    out[f"{sid} objection {x['id']}"] = h(capture(loop.answer_objection, "m", brief, L[:i], to, x["body"].get("because")))
    Path(out_path).write_text(json.dumps(out, indent=0, sort_keys=True) + "\n")
    print(f"{len(out)} items written; errors: {sum(1 for k in out if k.endswith(' error'))}")


def compare(old_p, new_p):
    old, new = json.loads(Path(old_p).read_text()), json.loads(Path(new_p).read_text())
    missing = [k for k in old if k not in new]
    differ = [k for k in old if k in new and old[k] != new[k]]
    added = [k for k in new if k not in old]
    kinds = {}
    for k in old:
        kind = k.split(" ")[0] if not re.match(r"s\d{3}", k) else ("session " + k.split(" ")[1])
        kinds[kind] = kinds.get(kind, 0) + 1
    print(f"OLD {len(old)} items, NEW {len(new)} items")
    print("compared, by kind: " + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())))
    print(f"the same: {len(old) - len(missing) - len(differ)}; different: {len(differ)}; missing in NEW: {len(missing)}; only in NEW: {len(added)}")
    for k in differ[:40]:
        print("  DIFFERENT", k)
    for k in missing[:40]:
        print("  MISSING", k)
    for k in added[:40]:
        print("  only in NEW", k, new[k] if "LENGTH" in k or k.endswith("error") else "")
    return not differ and not missing


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "dump":
        dump(sys.argv[2])
    elif cmd == "copies":
        prepare_copies(sys.argv[2], sys.argv[3])
    elif cmd == "compare":
        sys.exit(0 if compare(sys.argv[2], sys.argv[3]) else 1)
