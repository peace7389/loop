"""What to look for (2026-12-13, the operator; loop.py --look-for, control.py look_for). No model is asked and nothing is simulated.
    python3 -I test_look_for.py SCRATCH_DIR [MAIN_COMMIT]
L1  off: on every brief, in every arm and mode (supervised with and without a rival, ideas off and on; hypotheses; plain), the instructions and
    the answer format this tree builds with the switch off are byte for byte main's (MAIN_COMMIT, default main)
L2  on: in the arm supervised the instructions are the ones built off with LOOK_FOR_TEXT, the operator's words, as a paragraph of its own after
    "Stop when you can say both." (once, nothing else changed); the answer format does not change
L3  sizes: long-cable-compare-3 as the next session starts it (no rival, ideas on): off and on; every brief over 10,500 characters, off and on
L4  start: --look-for on with the arm hypotheses is refused and leaves no folder; a stored session (a copy of s084) continued with --look-for on is
    refused (it keeps its own); a new session's session.json records look_for (read in the code: the flags line)
L5  the server (control.start_session, the child process replaced by a stand-in): look_for true sends --look-for on; left out, nothing; true with
    the arm hypotheses, or not true/false, refused (400); a continued session never gets it"""
import json, os, re, shutil, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TREE = HERE.parent.parent
REAL = Path("/home/chunguck.kim/project")
PY = "/home/chunguck.kim/miniforge3/bin/python3"
SCR = Path(sys.argv[1]).resolve()
MAIN = sys.argv[2] if len(sys.argv) > 2 else "main"
assert "scratch" in str(SCR)
shutil.rmtree(SCR, ignore_errors=True)
FAILED = []


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


def home(name, harness_from):
    h = SCR / name
    (h / "project/sessions").mkdir(parents=True)
    (h / "project/checks/sessions").mkdir(parents=True)
    if harness_from == "tree":
        shutil.copytree(TREE / "harness", h / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
    else:   # a commit's harness, unpacked
        (h / "project/harness").mkdir()
        subprocess.run(f"git -C {REAL} archive {harness_from} harness | tar -x -C {h / 'project'}", shell=True, check=True)
    shutil.copytree(REAL / "briefs", h / "project/briefs")
    os.symlink(REAL / "ns-3.49", h / "project/ns-3.49")
    return h


def texts(h):
    r = subprocess.run([PY, "-I", str(HERE / "texts.py"), str(h / "texts.json")], env={**os.environ, "HOME": str(h), "PYTHONDONTWRITEBYTECODE": "1"},
                       capture_output=True, text=True, timeout=900)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-3000:])
    return json.loads((h / "texts.json").read_text())


print("L1  OFF: THE SAME AS MAIN")
hm, ht = home("main", MAIN), home("tree", "tree")
tm, tt = texts(hm), texts(ht)
off = {k[:-len("|look-for 0")]: v for k, v in tt.items() if k.endswith("|look-for 0")}
mo = {k[:-len("|look-for 0")]: v for k, v in tm.items()}
diff = [k for k in mo if mo[k] != off.get(k)]
say(set(mo) == set(off) and not diff, f"{len(mo)} texts ({len({k.split('|')[0] for k in mo})} briefs x arms and modes): {len(mo) - len(diff)} byte for byte main's"
    + (f"; different: {diff[:4]}" if diff else ""))

print("L2  ON: ONE PARAGRAPH, AFTER THE PURPOSE")
sys.path.insert(0, str(TREE / "harness"))
TEXT_RE = re.compile(r'LOOK_FOR_TEXT = \((.*?)\)   #', re.S)
src = (TREE / "harness/loop.py").read_text()
TEXT = "".join(json.loads(x) for x in re.findall(r'"(?:[^"\\]|\\.)*"', TEXT_RE.search(src).group(1)))
OPERATOR = ("Before you explain a result, look at each run in four ways. Over time, from its very start: is it settled or still changing? By group: does the total "
            "hide groups that differ? By single flow or server: is one far from the rest? For bad events: when and where, and did any happen before measuring began? "
            "Ask for the rows over time, not one number.")
say(TEXT == OPERATOR, f"LOOK_FOR_TEXT is the operator's words exactly ({len(TEXT)} characters)")
AFTER = "and test that guess. Stop when you can say both.\n\n"
on_keys = [k for k in tt if k.endswith("|look-for 1")]
bad, built = [], 0
for k in on_keys:
    a, b = tt[k[:-1] + "0"], tt[k]
    if "not_built" in a or "not_built" in b:
        if a != b:
            bad.append((k, "built one way only"))
        continue
    built += 1
    want = a["system"].replace(AFTER, AFTER + TEXT + "\n\n")
    if not (a["system"].count(AFTER) == 1 and b["system"] == want and b["system"].count(TEXT) == 1 and b["schema"] == a["schema"]
            and b["system"].index(TEXT) < b["system"].index("A supervisor works apart from you.")):
        bad.append((k, "not as expected"))
say(on_keys and not bad, f"{built} supervised texts built on ({len(on_keys) - built} not built either way): each is the text off with the paragraph after the purpose, once, the answer format unchanged"
    + (f"; wrong: {bad[:3]}" if bad else ""))
not_sup = [k for k in tt if k.endswith("|look-for 1") and not k.split("|")[1] == "supervised"]
say(not not_sup, "the switch is built for the arm supervised only (the loop refuses it in the others: L4)")

print("L3  SIZES")
k = "long-cable-compare-3|supervised|rival 0|ideas 1|look-for "
n0, n1 = len(tt[k + "0"]["system"]), len(tt[k + "1"]["system"])
say(n1 - n0 == len(TEXT) + 2, f"long-cable-compare-3, no rival, ideas on: {n0:,} characters off, {n1:,} on (+{n1 - n0}: the paragraph and its blank line); the limit is 10,500")
for rv in ("rival 0", "rival 1"):   # each supervised mode on its own: briefs over 10,500 off and on, and those the paragraph takes over
    for idv in ("ideas 0", "ideas 1"):
        ks = [k for k in tt if k.split("|")[1:4] == ["supervised", rv, idv] and k.endswith("|look-for 0") and "system" in tt[k]]
        n_off = sum(len(tt[k]["system"]) > 10500 for k in ks)
        n_on = sum(len(tt[k[:-1] + "1"]["system"]) > 10500 for k in ks)
        lens = sorted({(len(tt[k]["system"]), len(tt[k[:-1] + "1"]["system"])) for k in ks if len(tt[k]["system"]) <= 10500 < len(tt[k[:-1] + "1"]["system"])})
        print(f"       supervised, {rv.replace('rival 0', 'no rival').replace('rival 1', 'a rival')}, {idv.replace(' 0', ' off').replace(' 1', ' on')}: "
              f"{n_off} of {len(ks)} briefs over 10,500 off, {n_on} on" + (f"; taken over by the paragraph: {n_on - n_off} ({', '.join(f'{x:,} -> {y:,}' for x, y in lens)})" if n_on > n_off else ""))
say(n1 <= 10500, f"the next session's instructions are under the limit: {n1:,} <= 10,500")

print("L4  START")
h4 = home("start", "tree")
env4 = {**os.environ, "HOME": str(h4), "PYTHONDONTWRITEBYTECODE": "1"}
loop_py = h4 / "project/harness/loop.py"
r = subprocess.run([PY, str(loop_py), "--session", "x1", "--brief", "long-cable-compare-3", "--arm", "hypotheses", "--look-for", "on"], cwd=h4 / "project/harness",
                   env=env4, capture_output=True, text=True, timeout=300)
say(r.returncode != 0 and "--look-for on is for the arm supervised only" in r.stderr and not (h4 / "project/sessions/x1").exists(),
    f"arm hypotheses with --look-for on: refused, no folder left ({r.stderr.strip().splitlines()[-1][:110] if r.stderr.strip() else r.returncode})")
shutil.copytree(REAL / "sessions/s084", h4 / "project/sessions/s084", ignore=shutil.ignore_patterns("runs"))
(h4 / "project/sessions/s084/runs").mkdir()
r = subprocess.run([PY, str(loop_py), "--session", "s084", "--brief", "long-cable-compare-3", "--look-for", "on"], cwd=h4 / "project/harness",
                   env=env4, capture_output=True, text=True, timeout=300)
say(r.returncode != 0 and "works without what to look for, so --look-for on does not apply to it" in r.stderr,
    f"s084 (a copy) continued with --look-for on: refused ({r.stderr.strip().splitlines()[-1][:110] if r.stderr.strip() else r.returncode})")
say('**({"look_for": True} if look_for else {})' in src and "flags" in src, "session.json's flags get look_for true when on (the line that writes the flags)")

print("L5  THE SERVER")
probe = r'''
import json, sys
sys.path.insert(0, sys.argv[1])
import control
class P:
    pid = 1
    def poll(self): return 0
got = []
control.subprocess.Popen = lambda cmd, **k: (got.append(cmd), P())[1]
out = {}
for name, body in (("on", {"brief": "long-cable-compare-3", "arm": "supervised", "look_for": True}), ("left out", {"brief": "long-cable-compare-3", "arm": "supervised"}),
                   ("hypotheses", {"brief": "long-cable-compare-3", "arm": "hypotheses", "look_for": True}), ("not a boolean", {"brief": "long-cable-compare-3", "arm": "supervised", "look_for": "on"}),
                   ("continued", {"brief": "long-cable-compare-3", "arm": "supervised", "look_for": True, "session": "s084"})):
    got.clear()
    try:
        control.start_session(body, who="test")
        out[name] = {"cmd": got[0] if got else None}
    except control.Refused as e:
        out[name] = {"refused": [e.args[0], str(e.args[1])[:160]] if len(e.args) > 1 else str(e)}
    control.STARTED.clear(); control.SESSION.clear()
print(json.dumps(out))
'''
h5 = home("server", "tree")
shutil.copytree(REAL / "sessions/s084", h5 / "project/sessions/s084", ignore=shutil.ignore_patterns("runs"))
r = subprocess.run([PY, "-I", "-c", probe, str(h5 / "project/harness")], cwd=h5 / "project/harness", env={**os.environ, "HOME": str(h5), "PYTHONDONTWRITEBYTECODE": "1"},
                   capture_output=True, text=True, timeout=120)
try:
    o = json.loads(r.stdout.strip().splitlines()[-1])
except Exception:
    print(r.stdout[-1500:], r.stderr[-2500:])
    o = {}
cmd = lambda n: " ".join((o.get(n) or {}).get("cmd") or [])
say("--look-for on" in cmd("on") and "--arm supervised" in cmd("on"), f"look_for true: the loop is started with --look-for on ({cmd('on')[-90:]!r})")
say(bool(cmd("left out")) and "--look-for" not in cmd("left out"), "look_for left out: no --look-for")
say("refused" in o.get("hypotheses", {}) and "look_for" in str(o["hypotheses"]["refused"]), f"look_for true with the arm hypotheses: refused ({o.get('hypotheses')})")
say("refused" in o.get("not a boolean", {}), f"look_for \"on\" (not true/false): refused ({o.get('not a boolean')})")
say(bool(cmd("continued")) and "--look-for" not in cmd("continued"), f"a continued session (s084): no --look-for sent, it keeps its own ({cmd('continued')[-70:]!r})")

print(f"\n{'PASS' if not FAILED else 'FAIL'}: {len(FAILED)} failed" + (f": {FAILED}" if FAILED else ""))
sys.exit(1 if FAILED else 0)
