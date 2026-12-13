"""no_rival/scripted_nr.py with a model that sees only what a --one-name session sends (2026-12-13). Run as scripted_nr.py is run.
Between the harness and the script's answers stands a translator: it records every old word ("guess", "whys", "from_why") in what was sent
(NAME_LEFT, one line per request that has one), reads the request back under the harness's names for the script, and writes the script's answer
under the names of the format that was sent, checking each field against that format (unknown or missing fields go to NAME_LEFT too)."""
import json, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NR = (HERE.parent / "no_rival/scripted_nr.py").read_text()
WRAP = r'''
OLD_WORDS = re.compile(r"\b(guess|guesses|Guess|Guesses|GUESS|GUESSES|whys|WHYS|Whys|from_why)\b")
def _left(what):
    with open(os.environ.get("NAME_LEFT") or "/dev/null", "a") as f:
        f.write(json.dumps(what) + "\n")
def _old_schema(s):   # the sent format under the harness's names (the batched review's ideas were guesses)
    if isinstance(s, list):
        return [_old_schema(x) for x in s]
    if not isinstance(s, dict):
        return s
    o = {}
    for k, v in s.items():
        if k in ("properties", "required"):
            names = list(v)
            back = {"idea": "guess", "from_idea": "from_why", "ideas": "guesses" if "tests" in names else "whys"}
            o[k] = {back.get(p, p): _old_schema(x) for p, x in v.items()} if k == "properties" else [back.get(p, p) for p in v]
        else:
            o[k] = _old_schema(v)
    return o
def _props(s):
    if not isinstance(s, dict):
        return None
    for o in [s] + [x for x in (s.get("anyOf") or []) if isinstance(x, dict)]:
        if isinstance(o.get("properties"), dict):
            return o
    return None
def _new_answer(a, s, where="answer"):   # the script's answer under the sent format's names, each field checked against it
    if isinstance(a, list):
        return [_new_answer(x, (s or {}).get("items") or {}, where + "[]") for x in a]
    o = _props(s)
    if not isinstance(a, dict) or o is None:
        return a
    props, out = o["properties"], {}
    fwd = {"whys": "ideas", "guesses": "ideas", "guess": "idea", "from_why": "from_idea"}
    for k, v in a.items():
        n = fwd[k] if k not in props and fwd.get(k) in props else k
        if n not in props:
            _left({"field not in the sent format": f"{where}.{k}", "format has": list(props)})
        out[n] = _new_answer(v, props.get(n) or {}, f"{where}.{n}")
    miss = [k for k in o.get("required") or [] if k not in out]
    if miss:
        _left({"required fields missing": f"{where}: {miss}"})
    return out
_inner_ask = loop.ask
def ask_named(model, system, user, schema, draft, temperature, max_tokens):
    seen = sorted({m.group(0) for m in OLD_WORDS.finditer(system + "\n" + user)})
    if seen:
        i = OLD_WORDS.search(system + "\n" + user).start()
        _left({"old words sent": seen, "first at": (system + "\n" + user)[max(0, i - 80):i + 60]})
    if re.search(r"\b(guess|whys|from_why)\b", json.dumps(schema)):
        _left({"old words in the sent format": sorted(set(re.findall(r"\b(guess\w*|whys|from_why)\b", json.dumps(schema))))[:8]})
    sup = loop.is_sup(system)
    content, r, f, u = _inner_ask(model, loop.SUPERVISOR if sup else system, user.replace("== NEW IDEA ", "== NEW GUESS "), _old_schema(schema), draft, temperature, max_tokens)
    try:
        a = json.loads(content)
    except ValueError:
        return content, r, f, u
    return json.dumps(_new_answer(a, schema)), r, f, u
loop.ask = ask_named
'''
cut = 'sys.argv = ["loop.py", "--draft", "off"] + sys.argv[2:]'
ns = {"__name__": "scripted_name"}
exec(compile(NR.replace("\nmain()\n", "\n"), "scripted_nr.py", "exec"), ns)
src = ns["SCRIPTED"].read_text()
assert src.count(cut) == 1, "scripted.py has changed"
head, tail = src.split(cut)
exec(compile(head + ns["ROUTER"] + WRAP + cut + tail, str(ns["SCRIPTED"]), "exec"), {"__name__": "__main__", "__file__": str(ns["SCRIPTED"])})
