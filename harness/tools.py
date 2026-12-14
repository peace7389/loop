"""Read-only tools plus run(): all the model can reach. Every path a tool reads or writes is inside the current
session's folder (sessions/<id>/); a run id is accepted only if that session's own runs/index.json lists it.
A session works on one brief (briefs/<id>.json): the task, the fixed settings (system), the settings the model may
change (knobs), the goal and the limits. The brief is read once, when the session is created."""
import json, os, re, shutil, subprocess, time
from pathlib import Path
import network, rdma, records

ROOT = Path.home() / "project"
NS3, HARNESS, SESSIONS, BRIEFS = ROOT / "ns-3.49", ROOT / "harness", ROOT / "sessions", ROOT / "briefs"
SESSION = None          # the current session's folder, set by open_session(); no tool works before that
BRIEF = None            # what the current session was given: its brief (description filled in) plus MANIFEST
MANIFEST = json.loads((HARNESS / "manifest.json").read_text())  # the same for every brief: outputs, tools, how an experiment is run
OPTIONS = ("linkRate", "linkDelay", "mtu", "udpRate", "tcpVariant", "queuePkts", "duration", "seed", "weightUdp")  # program options every brief sets
EXTRA = ("queuePktsUdp", "queuePktsTcp", "tcpInitCwnd", "tcpBufBytes", "devQueuePkts")  # (build 6: TCP's first window in segments, TCP's send and receive buffer in bytes; not given: ns-3's 10 segments, 1 MB.
                                          # build 7: the length of each device's transmit queue in packets; not given: 10)
        # program options a brief may leave out (settings added after build 4): the program is then started without them
                                          # and does what it did before they existed. Here: a queue without its own length is as long as queuePkts says
KNOBS = ("weightUdp", "udpRate", "queuePkts", "tcpVariant", "duration", "seed", "linkRate", "linkDelay", "mtu") + EXTRA  # those a brief may make knobs: every option of the program (the answer format has a type for each)
KNOB_TYPES = {"weightUdp": "number", "udpRate": "string", "queuePkts": "integer", "tcpVariant": "string", "duration": "number", "seed": "integer",
              "linkRate": "string", "linkDelay": "string", "mtu": "integer", "queuePktsUdp": "integer", "queuePktsTcp": "integer", "tcpInitCwnd": "integer", "tcpBufBytes": "integer", "devQueuePkts": "integer"}  # their types in the answer format
RATES, STEPPED = ("udpRate", "linkRate"), ("weightUdp", "queuePkts", "duration", "seed", "mtu", "queuePktsUdp", "queuePktsTcp", "tcpInitCwnd", "tcpBufBytes", "devQueuePkts")  # knobs given as a rate ("400Mbps"); numeric knobs, which may have a step
DEFAULT_BRIEF = "two-hosts-open"
def policies(brief=None):
    """The scheduling policies a brief's program has: share and cap; and prio (the first flow of a scheduler's list is served first, the parts unused)
    for a brief with a network, whose program `net` has it."""
    if is_rdma(brief or BRIEF):   # an RDMA network has no scheduler to divide a link: the policy is not used
        return ("share",)
    return ("share", "cap", "prio") if (brief or BRIEF or {}).get("topology") else ("share", "cap")


def is_rdma(b):
    """A brief of the third kind: an RDMA data-center network on Jakob's simulator (rdma.py, 2026-11-30)."""
    return isinstance(b, dict) and b.get("program") == "rdma"


OPEN = ()               # the fixed settings a simulation of the session at hand may change (loop.py --change-fixed on, 2026-12-11), counted as knobs where the
                        # measures are worked out (rdma.outputs); () otherwise
POLICY = "share"        # the scheduling policy (how the scheduler divides the link: share or cap): the operator's choice, set by loop.py. It goes to
                        # the simulation as the environment variable TWOHOSTS_SCHED, never into the session's folder or anything a tool returns
RUN_TIMEOUT = 600
BIN = NS3 / "build/scratch/two-hosts/ns3.49-two-hosts-optimized"  # the built program, started directly (several at once)
NET_BIN = NS3 / "build/scratch/net/ns3.49-net-optimized"          # the program that builds a network from a description: for a brief that has "topology" (network.py)
KIND_TYPES = {"rate": "string", "time": "string", "choice": "string", "int": "integer", "number": "number", "text": "string"}  # a network setting's kind -> its type in the answer format


def outputs(brief=None):
    """The measures of a simulation with what each is: a brief with a network has its own (made from the network), every other brief the manifest's."""
    b = brief or BRIEF or {}
    if is_rdma(b):
        return rdma.outputs(b, OPEN) if OPEN else rdma.outputs(b)
    return network.outputs(b["topology"]) if b.get("topology") else MANIFEST["outputs"]


def kind(k, brief=None):
    """What kind of value setting k holds: rate, time, choice, int or number."""
    b = brief or BRIEF or {}
    if is_rdma(b):
        return rdma.kind(k)
    if b.get("topology"):
        return "choice" if "choices" in (b.get("knobs") or {}).get(k, {}) else network.kind(k)
    return "rate" if k in RATES else "time" if k == "linkDelay" else "choice" if k == "tcpVariant" else "number" if k in ("weightUdp", "duration") else "int"


def knob_type(k, brief=None):
    """The type of knob k in the answer format."""
    b = brief or BRIEF or {}
    return KIND_TYPES[kind(k, b)] if b.get("topology") or is_rdma(b) else KNOB_TYPES[k]


def command(opts, out, brief=None, topology=None):
    """The command that starts one simulation with these settings into folder out. For a brief with a network it first
    writes out/network.txt (the network with the settings at their values) and out/params.json (the settings used:
    `net` writes none); two-hosts takes its settings as options and writes its own params.json."""
    b = brief or BRIEF or {}
    if is_rdma(b):
        return rdma.command(opts, out)
    if not b.get("topology"):
        return [str(BIN)] + [f"--{k}={v}" for k, v in opts.items()] + [f"--out={out}"]
    run = {k: v for k, v in opts.items() if k in network.RUN}
    base = topology or b["topology"]   # topology: the brief's network with a simulation's own changes made (network.apply); a knob of an object that is gone there has nothing to set
    net = network.with_values(base, {k: v for k, v in opts.items() if k not in network.RUN and k in network.settings(base)})
    bad = network.problems(net)
    if bad:
        raise ValueError("the network cannot be built with these settings: " + "; ".join(bad))
    (Path(out) / "network.txt").write_text(network.text(net, run))
    (Path(out) / "params.json").write_text(json.dumps(opts) + "\n")
    return [str(NET_BIN), f"--net={Path(out) / 'network.txt'}", f"--out={out}"]

def _ok(k, v):
    """Whether the program can be started with setting k = v."""
    try:
        if k in ("linkRate", "udpRate"):
            return _rate_bps(v) >= (1 if k == "linkRate" else 0)
        if k == "linkDelay":
            return bool(re.fullmatch(r"\d+(\.\d+)?(ns|us|ms|s)", str(v)))
        if k == "tcpVariant":
            return bool(re.fullmatch(r"Tcp[A-Za-z0-9]+", str(v)))
        if k in ("mtu", "queuePkts", "seed", "queuePktsUdp", "queuePktsTcp", "tcpInitCwnd", "tcpBufBytes", "devQueuePkts"):
            return type(v) is int and v >= (576 if k == "mtu" else 4096 if k == "tcpBufBytes" else 1)
        if k in ("weightUdp", "duration"):
            return type(v) in (int, float) and (0.05 <= v <= 0.95 if k == "weightUdp" else v > 0)
        return k == "udpPacketBytes" and v == 1400   # set by the scenario; a brief can only state it
    except (TypeError, ValueError):
        return False

def task_text(b, opened=None):
    """The task as the model reads it, written here from the brief's aim and from the settings it leaves open, so that it
    cannot contradict them. Until 2026-11-17 the task was a text typed into the brief, and a brief made from another one
    kept the other's text: `trap` told the model "both at maximum rate", "find the best ratio" and "say what performance
    you chose to mean" while its UDP rate was fixed, five settings were open and its aim was given (session s031). A
    brief that still states a task of its own keeps it (the briefs and sessions made before); a brief without one gets
    this. The system itself is told in the description, not here; what a measure is, in the brief's list of outputs.
    The set-up page writes the same sentence as the form changes (brief_editor.js, taskText): keep the two alike.
    opened: the fixed settings a simulation may also change (loop.py --change-fixed on, 2026-12-11), named in one more clause; None: as before."""
    knobs, goal = b["knobs"], b["goal"]
    net = bool(b.get("topology") and (b.get("structure") or {}).get("may_change"))   # a network the AI may change (part 10: three sessions on after_fix kept to the two settings)
    may = (f"You may change {len(knobs)} setting{'' if len(knobs) == 1 else 's'} ({', '.join(knobs)})"
           + (" and the structure of the network (its hosts, links, flows and queues, within the brief's limits)" if net else "") + "; every other setting is fixed.")
    if opened:
        may = may[:-1] + (f", except that a simulation may also change {len(opened)} of the fixed settings, each with a reason ({', '.join(opened)}); "
                          "the network's shape stays fixed.")
    what = "settings and network" if net else "settings"
    if goal.get("kind") == "given":
        t, conds = goal["target"], goal.get("conditions") or []
        # v2 (A4, the operator's sentence, 2026-11-24): one purpose, the same as the first lines of the instructions
        return (f"Explain what decides {t['measure']}, and say which {what} give the {'largest' if t['direction'] == 'max' else 'smallest'} {t['measure']}"
                + (f" within the brief's conditions ({' and '.join(c.strip() for c in conds)})" if conds else "") + f". {may}")
    return f"No aim is given. Choose what 'performance' should mean for this system and say why; then explain what decides it, and say which {what} are best for it. {may}"

def check_brief(b, brief_id):
    """Every reason a brief cannot be used, or none; returns it with the {placeholders} of its description filled
    (a fixed setting by its value, a knob as "the knob <name>", so that one description stays true whoever decides a
    setting) and, when it states no task of its own, with the task written by task_text.
    The one check for a brief: loop.py (through open_session) and control.py both use it."""
    k0, st0 = b.get("knobs"), b.get("structure")   # 2026-11-23: s060 on the brief asdg (no knob, the network fixed) stopped at its first call with a model server error
    if isinstance(k0, dict) and not k0 and not ("topology" in b and isinstance(st0, dict) and st0.get("may_change") is True):
        raise ValueError(f"brief {brief_id}: the AI may change nothing in it: leave at least one setting to the AI (a knob), or let it change the structure of the network")
    if "topology" in b:
        return _check_network_brief(b, brief_id)
    if is_rdma(b):
        return rdma.check(b, brief_id, task_text)
    knobs, system, goal, limits = (b.get(k) if isinstance(b.get(k), dict) else {} for k in ("knobs", "system", "goal", "limits"))
    num = lambda k, v: _rate_bps(v) if k in RATES else _seconds(v) if k == "linkDelay" else v
    bad = [] if b.get("id") == brief_id and re.fullmatch(r"[A-Za-z0-9_-]{1,60}", str(brief_id)) else ["id must equal the file name (letters, digits, - and _)"]
    bad += [f"'{k}' must be a text" for k in ("description",) if not isinstance(b.get(k), str) or not b[k].strip()]
    if b.get("task") is not None and (not isinstance(b["task"], str) or not b["task"].strip()):
        bad.append("'task' must be a text, or be left out: the harness then writes it from the aim and the settings")
    bad += [f"'{k}' is not a setting of the program" for k in list(knobs) + list(system) if k not in OPTIONS + EXTRA + ("udpPacketBytes",)]
    bad += [f"'{k}' is both fixed (system) and adjustable (knobs)" for k in knobs if k in system]
    bad += [f"'{k}' can only be a fixed setting (the answer format has no field for it)" for k in knobs if k in OPTIONS + EXTRA and k not in KNOBS]
    bad += [f"'{k}' is missing: give it a fixed value (system) or make it a knob" for k in OPTIONS if k not in knobs and k not in system]
    bad += [f"fixed setting '{k}': {v!r} is not a value the program accepts" for k, v in system.items() if k in OPTIONS + EXTRA + ("udpPacketBytes",) and not _ok(k, v)]
    if "queuePkts" in knobs and all(k in knobs or k in system for k in ("queuePktsUdp", "queuePktsTcp")):  # a knob that changes nothing makes tests that test nothing
        bad.append("'queuePkts' is a knob, but both queues have their own length (queuePktsUdp, queuePktsTcp), so it would change nothing: fix it, or leave one queue without its own length")
    for k, s in knobs.items():
        if k not in KNOBS or not isinstance(s, dict):
            continue
        if not isinstance(s.get("meaning"), str) or not s["meaning"].strip():
            bad.append(f"knob '{k}' needs a meaning (one line the model reads)")
        if "step" in s and ("choices" in s or k not in STEPPED):
            bad.append(f"knob '{k}': a step is for a numeric knob (not for one with choices, a rate or a time)")
        if "choices" in s:
            if not isinstance(s["choices"], list) or not s["choices"] or not all(_ok(k, c) for c in s["choices"]) or s.get("default") not in s["choices"]:
                bad.append(f"knob '{k}' needs a list of acceptable choices and a default that is one of them")
        elif not all(x in s and _ok(k, s[x]) for x in ("min", "max", "default")):
            bad.append(f"knob '{k}' needs min, max and default, each a value the program accepts (or a list of choices)")
        elif not num(k, s["min"]) <= num(k, s["default"]) <= num(k, s["max"]) or num(k, s["min"]) == num(k, s["max"]):
            bad.append(f"knob '{k}' needs min < max and a default between them")
        elif "step" in s:  # optional: the model's values are rounded to it, counted from the knob's min
            whole = type(s["min"]) is int and type(s["max"]) is int
            if k not in STEPPED or type(s["step"]) not in (int, float) or not 0 < s["step"] <= s["max"] - s["min"] or (whole and type(s["step"]) is not int):
                bad.append(f"knob '{k}': a step is a number above 0 and at most max - min, for a numeric knob (a whole number where the knob is one)")
    if goal.get("kind") == "given":
        t = goal.get("target") if isinstance(goal.get("target"), dict) else {}
        c = goal.get("conditions")
        if t.get("measure") not in MANIFEST["outputs"] or t.get("direction") not in ("max", "min"):
            bad.append("a given goal needs a target: a measure that is one of the outputs, and a direction max or min")
        if not isinstance(c, list) or not all(isinstance(x, str) and x.strip() for x in c):
            bad.append("a given goal needs a list of conditions, each a text (the list may be empty)")
        if "tolerance" in goal and (type(goal["tolerance"]) not in (int, float) or not 0 < goal["tolerance"] < 100):
            bad.append("goal.tolerance is a number of per cent above 0 and below 100: two results closer than this count as equal")
    elif goal.get("kind") != "open":
        bad.append("goal.kind must be open or given")
    bad += [f"limits.{k} must be a whole number of at least 1" for k in ("simulations", "simulations_per_experiment") if type(limits.get(k)) is not int or limits[k] < 1]
    used = set(re.findall(r"\{(\w+)\}", b["description"])) if isinstance(b.get("description"), str) else set()
    bad += [f"the description uses {{{k}}}, which is not one of the brief's settings" for k in sorted(used - set(system) - set(knobs))]
    if bad:
        raise ValueError(f"brief {brief_id}: " + "; ".join(bad))
    fill = lambda m: str(system[m.group(1)]) if m.group(1) in system else f"the knob {m.group(1)}"
    return {**b, "task": b["task"] if b.get("task") is not None else task_text(b), "description": re.sub(r"\{(\w+)\}", fill, b["description"])}

def _check_network_brief(b, brief_id):
    """check_brief for a brief that has "topology" (network.py). Its settings are the network's, by address
    (l1.rate, udp.rate, l1.queue.parts.udp, ...), and the four of a simulation that belong to no object (duration, seed,
    and optionally tcpInitCwnd, tcpBufBytes). The network holds each setting's fixed value; "knobs" names, by address,
    those the model may change (a knob's default is used in place of the network's value); "system" holds only the
    simulation's own settings. Its measures are made from the network."""
    t, knobs, system, goal, limits = b.get("topology"), *(b.get(k) if isinstance(b.get(k), dict) else {} for k in ("knobs", "system", "goal", "limits"))
    bad = [] if b.get("id") == brief_id and re.fullmatch(r"[A-Za-z0-9_-]{1,60}", str(brief_id)) else ["id must equal the file name (letters, digits, - and _)"]
    if not isinstance(b.get("description"), str) or not b["description"].strip():
        bad.append("'description' must be a text")
    if b.get("task") is not None and (not isinstance(b["task"], str) or not b["task"].strip()):
        bad.append("'task' must be a text, or be left out: the harness then writes it from the aim and the settings")
    bad += network.problems(t)
    if bad:
        raise ValueError(f"brief {brief_id}: " + "; ".join(bad))
    have, outs = network.settings(t), network.outputs(t)
    bad += [f"'{k}' is not a setting of this network (its settings: {', '.join(have)}) nor of a simulation ({', '.join(network.RUN)})" for k in list(knobs) + list(system) if k not in have and k not in network.RUN]
    bad += [f"'{k}' is a setting of the network: its fixed value stands in the network, not in system" for k in system if k in have]
    bad += [f"'{k}' is both fixed (system) and adjustable (knobs)" for k in knobs if k in system]
    bad += [f"'{k}' is missing: give it a fixed value (system) or make it a knob" for k in ("duration", "seed") if k not in knobs and k not in system]
    bad += [f"fixed setting '{k}': {v!r} is not a value the program accepts" for k, v in system.items() if k in network.RUN and not (type(v) in (int, float) and v > 0 if k == "duration" else network.ok(k, v))]
    num = lambda k, v: network.rate_bps(v) if network.kind(k) == "rate" else network.seconds(v) if network.kind(k) == "time" else v
    for k, s in knobs.items():
        if (k not in have and k not in network.RUN) or not isinstance(s, dict):
            continue
        fine = (lambda v: type(v) in (int, float) and v > 0) if k == "duration" else (lambda v: network.ok(k, v))
        numeric = network.kind(k) in ("int", "number")
        if not isinstance(s.get("meaning"), str) or not s["meaning"].strip():
            bad.append(f"knob '{k}' needs a meaning (one line the model reads)")
        if "step" in s and ("choices" in s or not numeric):
            bad.append(f"knob '{k}': a step is for a numeric knob (not for one with choices, a rate or a time)")
        if network.kind(k) == "choice" or "choices" in s:
            if network.kind(k) != "choice" or not isinstance(s.get("choices"), list) or not s["choices"] or not all(fine(c) for c in s["choices"]) or s.get("default") not in s["choices"]:
                bad.append(f"knob '{k}' needs a list of acceptable choices and a default that is one of them" if network.kind(k) == "choice" else f"knob '{k}' is not a setting with choices")
        elif not all(x in s and fine(s[x]) for x in ("min", "max", "default")):
            bad.append(f"knob '{k}' needs min, max and default, each a value the program accepts")
        elif not num(k, s["min"]) <= num(k, s["default"]) <= num(k, s["max"]) or num(k, s["min"]) == num(k, s["max"]):
            bad.append(f"knob '{k}' needs min < max and a default between them")
        elif "step" in s and numeric:
            whole = type(s["min"]) is int and type(s["max"]) is int
            if type(s["step"]) not in (int, float) or not 0 < s["step"] <= s["max"] - s["min"] or (whole and type(s["step"]) is not int):
                bad.append(f"knob '{k}': a step is a number above 0 and at most max - min (a whole number where the knob is one)")
    if "structure" in b:
        bad += network.structure_problems(b["structure"], t)
    if not bad:  # the network as a session starts it: every knob at its default
        try:
            bad += network.problems(network.with_values(t, {k: s["default"] for k, s in knobs.items() if k in have}))
        except (ValueError, KeyError, TypeError) as e:
            bad.append(f"the network cannot be built with the knobs at their defaults: {e}")
    if goal.get("kind") == "given":
        tg, c = goal.get("target") if isinstance(goal.get("target"), dict) else {}, goal.get("conditions")
        if tg.get("measure") not in outs or tg.get("direction") not in ("max", "min"):
            bad.append(f"a given goal needs a target: a measure that is one of the outputs ({', '.join(outs)}), and a direction max or min")
        if not isinstance(c, list) or not all(isinstance(x, str) and x.strip() for x in c):
            bad.append("a given goal needs a list of conditions, each a text (the list may be empty)")
        if "tolerance" in goal and (type(goal["tolerance"]) not in (int, float) or not 0 < goal["tolerance"] < 100):
            bad.append("goal.tolerance is a number of per cent above 0 and below 100: two results closer than this count as equal")
    elif goal.get("kind") != "open":
        bad.append("goal.kind must be open or given")
    bad += [f"limits.{k} must be a whole number of at least 1" for k in ("simulations", "simulations_per_experiment") if type(limits.get(k)) is not int or limits[k] < 1]
    used = set(re.findall(r"\{([\w.]+)\}", b["description"]))
    bad += [f"the description uses {{{k}}}, which is not one of the brief's settings" for k in sorted(used - set(have) - set(system) - set(knobs))]
    if bad:
        raise ValueError(f"brief {brief_id}: " + "; ".join(bad))
    fill = lambda m: f"the knob {m.group(1)}" if m.group(1) in knobs else str(system[m.group(1)] if m.group(1) in system else have[m.group(1)])
    return {**b, "task": b["task"] if b.get("task") is not None else task_text(b), "description": re.sub(r"\{([\w.]+)\}", fill, b["description"])}


def load_brief(brief_id):
    """briefs/<id>.json, checked, with its description filled in."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", str(brief_id)) or not (BRIEFS / f"{brief_id}.json").is_file():
        raise ValueError(f"unknown brief {brief_id!r}")
    return check_brief(json.loads((BRIEFS / f"{brief_id}.json").read_text()), brief_id)

def next_session_id():
    ids = [int(p.name[1:]) for p in SESSIONS.iterdir() if re.fullmatch(r"s\d{3}", p.name)] if SESSIONS.is_dir() else []
    return f"s{max(ids, default=0) + 1:03d}"

def open_session(sid=None, brief=None):
    """Make sessions/<sid>/ the only folder the tools can reach (sid None: a new id sNNN). A new session takes the
    named brief (default two-hosts-open); an existing one keeps what its session.json says it was given."""
    global SESSION, BRIEF
    sid = sid or next_session_id()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", sid):
        raise ValueError(f"bad session id {sid!r}")
    meta = SESSIONS / sid / "session.json"
    if meta.is_file():
        given = json.loads(meta.read_text())["given"]
        if brief and brief != given["id"]:
            raise ValueError(f"session {sid} works on brief {given['id']}, not {brief}")
    elif (SESSIONS / sid / "ledger.jsonl").is_file():
        raise ValueError(f"session {sid} was made before briefs existed and cannot be continued")
    else:
        given = {**load_brief(brief or DEFAULT_BRIEF), **MANIFEST}
        if is_rdma(given):  # an RDMA network: its own measures, its own record, no probe and no packet trace
            given["outputs"] = rdma.outputs(given)
            given["tools"] = rdma.tools_told(given["tools"])
        elif given.get("topology"):  # a brief with a network has measures of its own, and its series has other columns
            given["outputs"] = network.outputs(given["topology"])
            given["tools"] = network.tools_told(given["tools"])
    (SESSIONS / sid / "runs").mkdir(parents=True, exist_ok=True)
    SESSION, BRIEF = SESSIONS / sid, given
    return sid

def _runs():
    if SESSION is None:
        raise RuntimeError("no session is open")
    return SESSION / "runs"

def describe_system():
    if BRIEF is None:
        raise RuntimeError("no session is open")
    return BRIEF

def _rate_bps(s):
    m = re.fullmatch(r"\s*([0-9.]+)\s*([kMG]?)bps\s*", str(s))
    if not m:
        raise ValueError(f"bad rate {s!r}")
    return float(m.group(1)) * {"": 1, "k": 1e3, "M": 1e6, "G": 1e9}[m.group(2)]

class Missing(ValueError):
    """A design of the model's experiment that does not state every knob of the brief."""

def clamp(params, brief=None, design=None):
    """Keep only the brief's knobs and force each into its range. A setting the brief fixes (system) is not the
    model's to change: the brief's value is used. Returns (clean, {param: [asked, used]}).
    design: the label of a design of the model's experiment. Such a design states every knob of the brief (the answer
    format requires it; this is the guard): a missing knob raises Missing. Without design, a knob left out keeps the
    brief's default: the harness's own baseline, the operator's runs and sweeps, the recommendation of a report."""
    b = brief or BRIEF
    if design is not None and [k for k in b["knobs"] if k not in params]:
        raise Missing(f"design `{design}` does not state " + ", ".join(f"`{k}`" for k in b["knobs"] if k not in params))
    clean, clamps = {}, {k: [v, b["system"][k]] for k, v in params.items() if k in b["system"] and v != b["system"][k]}
    if b.get("topology"):  # a setting the network fixes is not the model's to change either: the network's value is used
        have = network.settings(b["topology"])
        clamps.update({k: [v, have[k]] for k, v in params.items() if k in have and k not in b["knobs"] and v != have[k]})
    for k, spec in b["knobs"].items():
        if k not in params:
            continue
        v = params[k]
        if "choices" in spec:
            nv = v if v in spec["choices"] else spec["default"]
        elif kind(k, b) == "rate":
            bps = min(max(_rate_bps(v), _rate_bps(spec["min"])), _rate_bps(spec["max"]))
            nv = f"{int(round(bps / 1e6))}Mbps"
            if abs(bps - _rate_bps(v)) < 1:
                nv = str(v).strip()
        elif kind(k, b) == "time":  # a time with its unit: inside the range it is kept as written, outside it the range's end is used
            sec = _seconds(v)
            nv = spec["min"] if sec < _seconds(spec["min"]) else spec["max"] if sec > _seconds(spec["max"]) else str(v).strip()
        else:
            nv = min(max(float(v), spec["min"]), spec["max"])
            if spec.get("step"):  # rounded to the knob's step, counted from its min; never past its max
                n = round((nv - spec["min"]) / spec["step"])
                while spec["min"] + n * spec["step"] > spec["max"] + 1e-12:
                    n -= 1
                nv = round(spec["min"] + n * spec["step"], 10)
            # a whole number where the setting is one: in a network by the setting's kind (a loss or a time whose lowest value is written 0 is not), else by how the brief writes its range
            nv = int(round(nv)) if (kind(k, b) == "int" if b.get("topology") or is_rdma(b) else isinstance(spec["min"], int)) else nv
        if nv != v:
            clamps[k] = [v, nv]
        clean[k] = nv
    return clean, clamps

def _seconds(s):
    m = re.fullmatch(r"\s*([0-9.]+)\s*(ns|us|ms|s)\s*", str(s))
    if not m:
        raise ValueError(f"bad time {s!r}")
    return float(m.group(1)) * {"ns": 1e-9, "us": 1e-6, "ms": 1e-3, "s": 1.0}[m.group(2)]


def options(clean, brief=None):
    """Every option the program is started with: the brief's fixed settings, its knobs' defaults, then the chosen values."""
    b = brief or BRIEF
    if is_rdma(b):  # an RDMA network: every setting of its program, fixed or the knob's default, then the chosen values
        return {**b["system"], **{k: s["default"] for k, s in b["knobs"].items()}, **clean}
    if b.get("topology"):  # a network: its fixed settings stand in the network itself; here the simulation's own, the knobs' defaults, the chosen values
        return {**{k: v for k, v in b["system"].items() if k in network.RUN}, **{k: s["default"] for k, s in b["knobs"].items()}, **clean}
    return {**{k: v for k, v in b["system"].items() if k in OPTIONS + EXTRA}, **{k: s["default"] for k, s in b["knobs"].items()}, **clean}

def same(opts):
    """The settings and the seed of a simulation in a form that is equal exactly when the simulation would be the same
    (an option of EXTRA that was not given counts as not given: within one brief it is given always or never)."""
    if "simTimeMs" in opts:  # an RDMA network: every setting of its program, a number as a number
        return tuple((k, float(v) if type(v) in (int, float) else str(v)) for k in sorted(opts) for v in [opts[k]])
    if "linkRate" not in opts:  # the settings of a network, by address: every one of them, each as a number where it is one
        val = lambda k, v: network.rate_bps(v) if network.kind(k) == "rate" else network.seconds(v) if network.kind(k) == "time" else float(v) if type(v) in (int, float) else str(v)
        return tuple((k, val(k, opts[k])) for k in sorted(opts))
    return tuple((k, _rate_bps(opts[k]) if k in RATES else _seconds(opts[k]) if k == "linkDelay" else float(opts[k]) if type(opts[k]) in (int, float) else str(opts[k])) for k in OPTIONS + EXTRA if k in OPTIONS or k in opts)

LISTENED = ("probe.csv", "probe.json")   # the records a listening run adds (the program's probe); everything else it writes must be the plain run's
HARNESS_WRITES = ("params.json", "network.txt")   # written into a run's folder by the harness, not by the program


INSTRUMENT_WRITES = ("instrument.csv", "instrument.json")   # an instrument's record (--instruments on, harness/instruments.py)


def _listener_record(name):
    """Whether a file of a run's folder is a listener's record: the probe's, the picture's copy of it (picture_probe.csv, .json), or an
    instrument's (instrument.csv, .json as the program writes them; I<k>.csv, .json as the harness keeps them)."""
    return name in LISTENED or name.startswith("picture_probe.") or name in INSTRUMENT_WRITES or bool(re.fullmatch(r"I[0-9]+\.(csv|json)", name))


def _comparable(p, folder):
    """A file of a run as the check that nothing changed compares it (2026-12-12, the operator: "summary.json and run_info.txt are compared
    without folder paths, the run's name and wall_seconds"); every other file byte for byte."""
    f = str(folder).rstrip("/")
    if p.name == "summary.json":
        s = json.loads(p.read_text())
        for k in ("name", "wall_seconds"):
            s.pop(k, None)
            if isinstance(s.get("settings"), dict):
                s["settings"].pop(k, None)
        return json.dumps(s, sort_keys=True).replace(f + "/", "").replace(f, "")
    if p.name == "run_info.txt":
        return "\n".join(l for l in p.read_text().replace(f + "/", "").replace(f, "").splitlines() if not l.startswith("wall_seconds"))
    return p.read_bytes()


def same_files(plain, listened):
    """Whether a listening run wrote what the plain run wrote: the same files, each the same (_comparable), the listener's records and what the
    harness writes left out (2026-12-12: until then only metrics.json and series.csv were compared)."""
    names = lambda d: {p.name for p in Path(d).iterdir() if p.is_file() and not _listener_record(p.name) and p.name not in HARNESS_WRITES}
    a, b = names(plain), names(listened)
    return bool(a) and a == b and all(_comparable(Path(plain) / n, plain) == _comparable(Path(listened) / n, listened) for n in a)


def run_many(param_sets, structures=None, probe=None, fixed=None):
    """Several simulations at once, each in its own runs/<id>/ of the session: clamp, start the built program for all
    of them, wait, parse the metrics, append to the session's runs/index.json in order. One result per set, in order.
    structures: for a brief with a network whose structure the model may change, the changes of each simulation
    (network.apply), or None; a simulation that has some is run on the changed network, which its result names.
    probe: seconds between the samples of a finer record that only listens (probe.csv), or None. Each simulation is then run twice at once
    (2026-12-12, the operator: "One plain twin for every listened simulation; the twin's files are the run's result; only the listener's record
    is taken from the listened run"): plainly into runs/<id>/, whose files are its result, and with the probe into runs/<id>/_listen/, from
    which only the probe's records are kept, and only if it wrote every other file as the plain run did (same_files). Each result says so
    ("probe_same"). Until 2026-12-12 the simulation itself ran with the probe and only the first of the batch had a plain twin.
    fixed: for a session in which a simulation may change fixed settings (loop.py --change-fixed on), each simulation's checked changes {name: value}
    (loop.fixed_of), put over its clamped knobs; None: none."""
    RUNS = _runs()   # an RDMA network: more time (a simulation takes minutes); its program has a probe too (2026-12-03, rdma.py)
    first = max([int(p.name[1:]) for p in RUNS.iterdir() if re.fullmatch(r"r\d{3}", p.name)], default=0) + 1
    jobs, results, deadline = [], [], time.time() + (rdma.RUN_TIMEOUT if is_rdma(BRIEF) else RUN_TIMEOUT)
    env = {"LD_LIBRARY_PATH": str(rdma.LIB)} if is_rdma(BRIEF) else {"LD_LIBRARY_PATH": str(NS3 / "build/lib"), "TWOHOSTS_SCHED": POLICY}
    nets = {}
    for i, params in enumerate(param_sets):
        clean, clamps = clamp(params)
        if fixed and fixed[i]:   # the changes of fixed settings, checked by the loop before anything runs (clamp keeps only the knobs)
            clean = {**clean, **fixed[i]}
        rid = f"r{first + i:03d}"
        out = RUNS / rid
        out.mkdir()
        if structures and structures[i]:
            nets[rid] = network.apply(BRIEF["topology"], structures[i], (BRIEF.get("structure") or {}).get("new_link"))
        cmd = command(options(clean), out, topology=nets.get(rid))
        proc = subprocess.Popen(cmd, cwd=out, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        listen = None
        if probe:   # the same simulation with the probe, into a folder of its own that is not kept
            ldir = out / "_listen"
            ldir.mkdir()
            listen = (ldir, subprocess.Popen([c.replace(str(out), str(ldir)) if c.startswith("--out=") else c for c in cmd] + [f"--probe={probe}"] + probe_ports(), cwd=ldir, env=env,
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        jobs.append((rid, clean, clamps, out, time.time(), proc, listen))
    for rid, clean, clamps, out, t0, proc, listen in jobs:
        try:
            said = proc.communicate(timeout=max(1, deadline - time.time()))[0]
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            said = f"no result after {rdma.RUN_TIMEOUT if is_rdma(BRIEF) else RUN_TIMEOUT} s"
        same = None
        if listen:   # the probe changed nothing if the listening run wrote every file as the plain run did
            ldir, lproc = listen
            try:
                lproc.communicate(timeout=max(1, deadline - time.time()))
            except subprocess.TimeoutExpired:
                lproc.kill()
                lproc.communicate()
            same = proc.returncode == 0 and lproc.returncode == 0 and same_files(out, ldir)
            if same:
                for f in LISTENED:
                    if (ldir / f).is_file():
                        shutil.move(str(ldir / f), str(out / f))
            shutil.rmtree(ldir, ignore_errors=True)
        res = {"id": rid, "params": clean, "clamped": clamps, "seconds": round(time.time() - t0, 1), **({"topology": nets[rid]} if rid in nets else {})}
        if probe:
            res["probe_same"] = same
        if proc.returncode or not (out / "metrics.json").exists():
            results.append({**res, "error": (said or f"exit {proc.returncode}")[-800:]})
            continue
        res.update(metrics=shown(json.loads((out / "metrics.json").read_text())), used=json.loads((out / "params.json").read_text()))
        with (RUNS / "index.json").open("a") as f:
            f.write(json.dumps({"id": rid, "params": res["used"], "metrics": res["metrics"]}) + "\n")
        results.append(res)
    return results

def run(params):
    """One simulation: see run_many."""
    return run_many([params])[0]

def _dir(run_id):
    """The folder of a run of THIS session: the id must be one that the session's own index lists."""
    if not any(r["id"] == run_id for r in list_runs()):
        raise ValueError(f"unknown run {run_id!r}")
    return _runs() / run_id

def shown(m):
    """A simulation's measures as the researcher is told of them. An RDMA network's program writes every measure it has, 0 for a kind of flow the
    traffic cannot have or a pause that cannot happen; the AI gets the brief's outputs only (rdma.outputs; 2026-12-03, Claude chat's finding c)."""
    out = BRIEF.get("outputs") if BRIEF and is_rdma(BRIEF) else None
    return {k: v for k, v in m.items() if k in out} if isinstance(out, dict) else m

def metrics(run_id):
    return shown(json.loads((_dir(run_id) / "metrics.json").read_text()))

def series(run_id, every_n=1, probe=False, t_from=None, t_to=None, columns=None):
    """A simulation's record over time (series.csv), or the probe's (probe.csv, probe=True): at most 100 rows, every every_n-th or further apart.
    t_from, t_to: only the rows after t_from, up to t_to (a row at time t stands for the step that ends at t, as in measure). columns: only these
    (a list, or names separated by commas), t first. (2026-12-03: an RDMA network's probe has some forty columns and a row every 10 us, and
    what a tool answers is cut at 6,000 characters.)"""
    if probe and not (_dir(run_id) / "probe.csv").is_file():
        return "this simulation has no probe record yet: ask for probe(run_id) first"
    rows = (_dir(run_id) / ("probe.csv" if probe else "series.csv")).read_text().splitlines()
    head, body = rows[0].split(","), [r for r in rows[1:] if r.strip()]
    if t_from is not None or t_to is not None:
        lo, hi = (float("-inf") if t_from is None else float(t_from)), (float("inf") if t_to is None else float(t_to))
        body = [r for r in body if lo < float(r.split(",", 1)[0]) <= hi]
    if columns:
        want = [str(x).strip() for x in (columns.split(",") if isinstance(columns, str) else columns) if str(x).strip()]
        unknown = [x for x in want if x not in head]
        if unknown:
            return f"error: {', '.join(unknown)}: not recorded here. The columns: {', '.join(head[1:])}"
        idx = [0] + [head.index(x) for x in want if x != head[0]]
        rows = [",".join(head[i] for i in idx)]
        body = [",".join(r.split(",")[i] for i in idx) for r in body]
    step = max(int(every_n), 1, -(-len(body) // 100))
    return "\n".join([rows[0]] + body[::step][:100]) + ("" if body else "\n(no row in this window)")

PROBE_EVERY = 0.01   # seconds between the probe's samples when none is asked for (two hosts, a network; an RDMA network: rdma.PROBE_EVERY)
PROBE_LOG = "probes.jsonl"   # in the session's folder: each probe the harness ran on a simulation that existed, and whether the result was the same


def probe_every():
    """The probe's step when none is asked for, for this session's kind of system."""
    return rdma.PROBE_EVERY if is_rdma(BRIEF) else PROBE_EVERY


def _columns(run_id):
    """The columns of a run's two records over time: (series.csv, probe.csv or [])."""
    d = _dir(run_id)
    head = lambda f: (d / f).open().readline().strip().split(",")[1:] if (d / f).is_file() else []
    return head("series.csv"), head("probe.csv")


def _probe_step(p):
    """The step in seconds of a probe record (its first two rows), or None."""
    with open(p) as f:
        f.readline()
        a, b = f.readline(), f.readline()
    try:
        return round(float(b.split(",", 1)[0]) - float(a.split(",", 1)[0]), 12)
    except ValueError:
        return None


def _kept_probe(d, run_id, every):
    """R1 (2026-12-12, the operator: "One probe record per run. Run again only for a finer step"): the step of a probe record the run keeps at
    the step asked, else None. The researcher's own (probe.csv), or the one kept when the simulation ran for its picture (picture.FILE), which
    then becomes the researcher's: it is moved to probe.csv, with its probe.json. probes.jsonl says where it came from.
    Only at the step asked, not at a finer one (2026-12-13): a finer record would answer a coarser step with other rows than the run asked for
    gives, which changes what the researcher reads (s084 asked r001 at 5 ms; its picture kept 1 ms), and stage 1 changes no agent text. A
    coarser step runs again, as before; taking the finer record for it waits for the operator."""
    import picture
    for name, js, said in (("probe.csv", "probe.json", "an earlier probe of this run"), (picture.FILE, picture.FILE_JSON, "the listening run beside the simulation when it ran")):
        p = d / name
        step = _probe_step(p) if p.is_file() else None
        if step is None:
            continue
        if records.ON["on"]:   # A + B (2026-12-13): the rest of the operator's decision 5: a record at the step asked or a finer one is taken; it answers at its own step
            if step > every * (1 + 1e-9) or not _has_ports(p):
                continue
        elif abs(step - every) > every * 1e-9:
            continue
        if name != "probe.csv":
            p.rename(d / "probe.csv")
            if (d / js).is_file():
                (d / js).rename(d / "probe.json")
        with (SESSION / PROBE_LOG).open("a") as f:
            f.write(json.dumps({"run": run_id, "every": step, "same_result": True, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "kept": said}) + "\n")
        return step
    return None


def probe(run_id, every=None):
    """A finer look at a simulation that has already run (2026-11-18, the operator: the researcher may ask for measurements the simulator did
    not record, and may not change what a simulation gives). The harness runs the same simulation again, same settings, same seed, same
    scheduling policy, with the program's probe: trace sinks that only listen (TCP's round-trip time, retransmission timeout, bytes in flight,
    slow-start threshold and the receiver's window; the longest wait in each queue; the device's transmit queue), sampled every `every` seconds.
    It keeps probe.csv only if metrics.json and series.csv of that second run are byte for byte those of the first. Costs no simulation.
    An RDMA network (2026-12-03, plans/2026-12-03-self-incast-plan.md, step 3): its program's probe (rdma.PROBE_COLUMNS), every rdma.PROBE_EVERY
    unless asked otherwise, and probe.json, the same measures over the measured part, which the answer gives too."""
    d = _dir(run_id)
    R = is_rdma(BRIEF)
    every = probe_every() if every is None else float(every)
    if R:
        params = json.loads((d / "params.json").read_text())
        every = min(max(every, rdma.PROBE_MIN), float(params.get("simTimeMs", rdma.SETTINGS["simTimeMs"][5])) / 1000.0)
    else:
        every = min(max(every, 0.001), 1.0)
    kept = _kept_probe(d, run_id, every)
    if kept is not None:   # a record at this step is there already: no simulation is run again (R1, 2026-12-12)
        every = kept
    else:
        tmp = d / "_probe"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir()
        try:
            env, limit = {"LD_LIBRARY_PATH": str(NS3 / "build/lib"), "TWOHOSTS_SCHED": POLICY}, RUN_TIMEOUT
            if R:   # the same command as the simulation's own, its name included (rdma.command writes params.json into tmp)
                cmd = [f"--name={run_id}" if c.startswith("--name=") else c for c in rdma.command(params, tmp)]
                env, limit = {"LD_LIBRARY_PATH": str(rdma.LIB)}, rdma.RUN_TIMEOUT
            elif (d / "network.txt").is_file():
                cmd = [str(NET_BIN), f"--net={d / 'network.txt'}", f"--out={tmp}"]
            else:
                cmd = [str(BIN)] + [f"--{k}={v}" for k, v in json.loads((d / "params.json").read_text()).items()] + [f"--out={tmp}"]
            r = subprocess.run(cmd + [f"--probe={every}"] + (probe_ports() if R else []), cwd=tmp, env=env, capture_output=True, text=True, timeout=limit)
            same = r.returncode == 0 and same_files(d, tmp)   # every file the simulation wrote, as it wrote it the first time (2026-12-12; until then metrics.json and series.csv)
            with (SESSION / PROBE_LOG).open("a") as f:
                f.write(json.dumps({"run": run_id, "every": every, "same_result": same, "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")
            if not same:
                return f"error: the simulation run again with the probe did not give the same result as before ({(r.stderr or '')[-200:] or 'its measures or its series differ'}): the probe's record is not kept"
            shutil.move(str(tmp / "probe.csv"), str(d / "probe.csv"))
            if R and (tmp / "probe.json").is_file():
                shutil.move(str(tmp / "probe.json"), str(d / "probe.json"))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    rows = (d / "probe.csv").read_text().splitlines()
    over = json.loads((d / "probe.json").read_text()) if R and (d / "probe.json").is_file() else None
    if R and records.ON["on"]:
        return probe_answer(run_id, every, rows, over)
    return json.dumps({"run": run_id, "every_s": every, "samples": len(rows) - 1, "columns": rows[0].split(",")[1:], "same_result": True,
                       **({"measured_part": over} if over else {}),
                       "note": ("the same simulation run again with a probe that only listens; its measures and its series are byte for byte those of the first run. "
                                + ("measured_part: the same measures over the measured part (ports: for each kind of port, its number, the largest and the mean data queue in KB, the data packets that left, "
                                   "those marked there and their share, the share of the time paused; leaves: for each leaf its data up and in by kind of cable and on each of its uplinks (up_spine<k>) in Gb/s, and the share it put on short uplinks; "
                                   "servers: for each server its data packets that reached their receiver marked, the notices it received, and the data that arrived at its leaf's port to it in Gb/s). " if over else "")
                                + ("Read it with measure (of: any of these columns) or series(run_id, every_n, probe=true, t_from, t_to, columns)" if R else
                                   "Read it with measure (of: any of these columns) or series(run_id, every_n, probe=true)"))})


MEASURE_STATS = {"mean": "the average", "min": "the lowest sample", "max": "the highest sample", "std": "the standard deviation", "first": "the first sample", "last": "the last sample",
                 "p05": "the value 5 % of the samples lie below", "p50": "the median", "p95": "the value 95 % of the samples lie below", "slope": "the change per second (a straight line through the samples)",
                 "rate": "(last - first) / seconds: for a column that counts up, like drops", "time_above": "the seconds spent above level", "time_below": "the seconds spent below level",
                 "first_time_above": "the first time it is above level (null: never)", "first_time_below": "the first time it is below level (null: never)"}


LEVEL_STATS = ("time_above", "time_below", "first_time_above", "first_time_below")   # the statistics that compare with a level


def of_tree(of):
    """The expression of a measurement's `of`, as Python reads it (SyntaxError if it is none). measure and an experiment's measurements read it
    the same way (2026-12-12, R2)."""
    import ast
    return ast.parse(str(of), mode="eval")


def of_names(tree):
    """The names an `of` uses: the columns it reads (abs, min and max are functions, not columns)."""
    import ast
    return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} - {"abs", "min", "max"}


def measure(run_id, of, stat="mean", t_from=None, t_to=None, level=None):
    """A measurement the researcher defines (2026-11-18, the operator: it may come up with the measurements it needs, and may not change what a
    simulation gives). The harness computes it from what a simulation that has already run recorded over time (series.csv): nothing is simulated
    for it, so no result can change by it, and it costs no simulation. of: a column of the series, or arithmetic over columns and numbers
    (+ - * /, parentheses, abs, min, max), for example "udp_bps + tcp_bps" or "cwnd / 1448". stat: one of MEASURE_STATS. t_from, t_to: the
    window in seconds of the simulation (left out: the measured seconds, from 2 s to the end); a sample at time t stands for the step that ends at t, so the window holds the samples after t_from, up to t_to (rate also takes the sample at t_from: the count it starts from). level: the number time_above and the like compare with."""
    import ast, math
    if stat not in MEASURE_STATS:
        return f"error: stat must be one of {', '.join(MEASURE_STATS)}"
    coarse, fine = _columns(run_id)
    try:
        tree = of_tree(of)
    except SyntaxError:
        return f"error: of must be a column of the series or arithmetic over columns: {', '.join(coarse)}" + (f"; of the probe: {', '.join(fine)}" if fine else "")
    # arithmetic over columns and nothing else: a call of anything but abs, min, max, an attribute, an index or a text is refused before any column is looked up
    plain = lambda n: (isinstance(n, (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Name, ast.Load, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.USub)) or (isinstance(n, ast.Constant) and type(n.value) in (int, float))
                       or (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("abs", "min", "max") and not n.keywords))
    if not all(plain(n) for n in ast.walk(tree)):
        return f"error: cannot read {str(of)[:80]} in of: use the columns of the series ({', '.join(coarse)}), numbers, + - * /, parentheses, abs, min, max"
    used = of_names(tree)
    # the record that holds every column named: the series the simulation wrote, or the probe's finer one (probe(run_id) makes it)
    source = "series.csv" if used <= set(coarse) else "probe.csv" if fine and used <= set(fine) else None
    if source is None:
        return (f"error: {', '.join(sorted(used - set(coarse) - set(fine))) or of} is not recorded for this simulation. The series has: {', '.join(coarse)}. "
                + (f"The probe has: {', '.join(fine)}" if fine else rdma.PROBE_ASK if is_rdma(BRIEF) else "A finer record with TCP's round-trip time, its retransmission timeout, bytes in flight, the receiver's window and the waiting times in the queues is made by probe(run_id): ask for it first"))
    rows = (_dir(run_id) / source).read_text().splitlines()
    cols = rows[0].split(",")
    data = [dict(zip(cols, map(float, r.split(",")))) for r in rows[1:] if r.strip()]
    funcs = {"abs": abs, "min": min, "max": max}
    def val(n, row):
        if isinstance(n, ast.Expression):
            return val(n.body, row)
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return float(n.value)
        if isinstance(n, ast.Name) and n.id in row:
            return row[n.id]
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -val(n.operand, row)
        if isinstance(n, ast.BinOp) and type(n.op) in (ast.Add, ast.Sub, ast.Mult, ast.Div):
            a, b = val(n.left, row), val(n.right, row)
            return a + b if isinstance(n.op, ast.Add) else a - b if isinstance(n.op, ast.Sub) else a * b if isinstance(n.op, ast.Mult) else (a / b if b else float("nan"))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in funcs and not n.keywords:
            return funcs[n.func.id](*[val(a, row) for a in n.args])
        raise ValueError(ast.unparse(n) if hasattr(ast, "unparse") else "that")
    start = rdma.measured_from_s(json.loads((_dir(run_id) / "params.json").read_text())) if is_rdma(BRIEF) else 2.0   # the measured part: an RDMA simulation's from measureFromMs
    lo, hi = (start if t_from is None else float(t_from)), (data[-1]["t"] if t_to is None else float(t_to))
    # a sample at time t stands for the step that ends at t (a rate is counted over it), so a window from lo to hi holds the samples after lo, up to hi
    # (2026-11-24: the sample at lo was taken too; in the default window that is the last step of the second that is not measured, s059 H12)
    # rate, the change of a column that counts up, starts from the count at lo: for it the sample at lo is kept
    win = [r for r in data if (lo - 1e-9 <= r["t"] if stat == "rate" else lo + 1e-9 < r["t"]) and r["t"] <= hi + 1e-9]
    if not win:
        return f"error: no sample between {lo:g} s and {hi:g} s (the series runs from {data[0]['t']:g} s to {data[-1]['t']:g} s)"
    try:
        ts, xs = [r["t"] for r in win], [val(tree, r) for r in win]
    except (ValueError, TypeError) as e:   # TypeError: a function given the wrong number of values (the coherence audit, 2026-11-22)
        return f"error: cannot read {e} in of: use the columns of the series ({', '.join(cols[1:])}), numbers, + - * /, parentheses, abs, min, max"
    step = (ts[-1] - ts[0]) / (len(ts) - 1) if len(ts) > 1 else 0.1   # the record's own step, before undefined samples leave
    keep = [i for i in range(len(xs)) if not math.isnan(xs[i])]   # each value with its own time (the coherence audit, 2026-11-22: values were paired with the wrong times)
    ts, xs = [ts[i] for i in keep], [xs[i] for i in keep]
    if not xs:
        return f"error: {of} is not defined at any sample between {lo:g} s and {hi:g} s (it divides by zero there, or reads a quantity with no value)"
    if stat in LEVEL_STATS:
        if type(level) not in (int, float):
            return f"error: {stat} needs level, the number to compare with"
        hit = [(t, x) for t, x in zip(ts, xs) if (x > level if "above" in stat else x < level)]
        value = round(len(hit) * step, 3) if stat.startswith("time_") else (hit[0][0] if hit else None)
    else:
        n, srt = len(xs), sorted(xs)
        mean = sum(xs) / n
        pct = lambda q: srt[min(n - 1, max(0, round(q * (n - 1))))]
        tm = sum(ts) / n
        den = sum((t - tm) ** 2 for t in ts)
        value = {"mean": mean, "min": srt[0], "max": srt[-1], "std": (sum((x - mean) ** 2 for x in xs) / n) ** 0.5, "first": xs[0], "last": xs[-1], "p05": pct(0.05), "p50": pct(0.5), "p95": pct(0.95),
                 "slope": sum((t - tm) * (x - mean) for t, x in zip(ts, xs)) / den if den else 0.0, "rate": (xs[-1] - xs[0]) / (ts[-1] - ts[0]) if ts[-1] > ts[0] else 0.0}[stat]
        value = round(value, 6)
    return _with_idle({"run": run_id, "of": str(of), "stat": stat, **({"level": level} if level is not None else {}), "from_s": lo, "to_s": hi, "samples": len(xs), "value": value,
                       "note": "computed by the harness from the series this simulation recorded when it ran: nothing was simulated again" if source == "series.csv" else
                               "computed by the harness from the probe's record of this simulation (the same simulation run again with trace sinks that only listen, its result unchanged)"})

# ------------------------------------------------------------------------------------------------ A + B (--records on, 2026-12-13)
# plans/2026-12-12-measurement-design.md: the records every RDMA run already writes (records.py: flow_rate, flows, ports) and each switch port's
# own columns in the probe (the program's --probePorts). With --records off nothing here is reached: TOOLS is as before, and the program is
# never asked for the ports (records.ON).
def probe_ports():
    """The program's flag for each switch port's own columns in probe.csv: only with --records on (an RDMA network)."""
    return ["--probePorts=1"] if records.ON["on"] and is_rdma(BRIEF) else []


def _has_ports(p):
    """Whether a probe record holds each switch port's own columns (made with --probePorts)."""
    with open(p) as f:
        return bool(re.search(r",(L\d+|S\d+)_(L\d+|S\d+|h\d+)_qmax_kb(,|$)", f.readline().strip()))


def probe_answer(run_id, every, rows, over):
    """The probe's answer with --records on: its columns in fewer words (each switch port's by their pattern) and the ports' names, so that it
    stays under the 6,000 characters of an answer."""
    cols = rows[0].split(",")[1:]
    ports = [c[:-len("_qmax_kb")] for c in cols if re.fullmatch(r"(L\d+|S\d+)_(L\d+|S\d+|h\d+)_qmax_kb", c)]
    return json.dumps({"run": run_id, "every_s": every, "samples": len(rows) - 1, "columns": records.say_columns(cols), "ports": ports, "same_result": True,
                       **({"measured_part": over} if over else {}),
                       "note": ("the same simulation run again with a probe that only listens; its measures and its series are byte for byte those of the first run. "
                                + ("measured_part: the same measures over the measured part (ports: for each kind of port, its number, the largest and the mean data queue in KB, the data packets that left, "
                                   "those marked there and their share, the share of the time paused; leaves: for each leaf its data up and in by kind of cable and on each of its uplinks (up_spine<k>) in Gb/s, and the share it put on short uplinks; "
                                   "servers: for each server its data packets that reached their receiver marked, the notices it received, and the data that arrived at its leaf's port to it in Gb/s). " if over else "")
                                + "each switch port's own columns: " + records.PORT_COLUMNS_SAY + ". "
                                + "Read it with measure (of: any of these columns) or series(run_id, every_n, probe=true, t_from, t_to, columns)")})


def _csv_rows(cols, rows, every_n, t_from, t_to, columns, items=False):
    """series' way of answering, for a record built by the harness: a window, chosen columns, at most 100 rows."""
    fmt = lambda x: x if isinstance(x, str) else "" if x is None else (f"{x:g}" if isinstance(x, float) else str(x))
    body = rows
    if not items and (t_from is not None or t_to is not None):
        lo, hi = (float("-inf") if t_from is None else float(t_from)), (float("inf") if t_to is None else float(t_to))
        body = [r for r in body if lo < r[0] <= hi]
    head = list(cols)
    if columns:
        want = [str(x).strip() for x in (columns.split(",") if isinstance(columns, str) else columns) if str(x).strip()]
        unknown = [x for x in want if x not in head]
        if unknown:
            return f"error: {', '.join(unknown)}: not in this record. Its columns: {records.say_columns(head[1:]) if not items else ', '.join(head)}"
        idx = [0] + [head.index(x) for x in want if x != head[0]]
        head, body = [head[i] for i in idx], [[r[i] for i in idx] for r in body]
    step = max(int(every_n), 1, -(-len(body) // 100))
    return "\n".join([",".join(head)] + [",".join(fmt(x) for x in r) for r in body[::step][:100]]) + ("" if body else "\n(no row in this window)")


def series_r(run_id, every_n=1, probe=False, t_from=None, t_to=None, columns=None, record=None, where=None):
    """series with --records on: record is series (left out), probe, flow_rate, flows or ports. flows and ports have a row per item (where: a filter,
    records.parse_where); series and probe answer as series always did."""
    rec = "probe" if probe is True else (record or "series")
    if rec in ("series", "probe") and where in (None, ""):
        return series(run_id, every_n, rec == "probe", t_from, t_to, columns)
    d = _dir(run_id)
    if rec == "flow_rate":
        if where not in (None, ""):
            return "error: where filters the items of flows or ports; flow_rate has a row per time"
        cols, rows = records.flow_rate(d)
        return _csv_rows(cols, rows, every_n, t_from, t_to, columns)
    if rec in records.ITEM_RECORDS:
        if t_from is not None or t_to is not None:
            return f"error: {rec} has a row per {rec[:-1]}, not per time: t_from and t_to do not apply (each column's meaning says over which part of the simulation it counts)"
        flt, bad = records.parse_where(where, rec)
        if bad:
            return "error: " + bad
        its = [it for it in records.items(d, rec) if records.keep(rec, it, flt)]
        cols = list(records.FLOWS_COLUMNS if rec == "flows" else records.PORTS_COLUMNS)
        return _csv_rows(cols, [[it[c] for c in cols] for it in its], every_n, None, None, columns, items=True)
    if records.INSTR.match(str(rec)):   # --instruments on: an instrument's record kept for this simulation
        got = records.instrument_record(d, rec)
        if not got:
            kept = records.instruments_kept(d)
            return f"error: no record of {rec} is kept for {run_id}" + (f" (it keeps: {', '.join(kept)})" if kept else " (it keeps no instrument's record)")
        by, cols, rows = got
        if by == "t":
            if where not in (None, ""):
                return f"error: where filters the items of flows or ports; {rec} has a row per time"
            return _csv_rows(cols, rows, every_n, t_from, t_to, columns)
        if t_from is not None or t_to is not None:
            return f"error: {rec} has a row per {by}, not per time: t_from and t_to do not apply"
        flt, bad = records.parse_where(where, by + "s")
        if bad:
            return "error: " + bad
        named = {it["port" if by == "port" else "flow"]: it for it in records.items(d, by + "s")}
        rows = [r for r in rows if r[0] not in named or records.keep(by + "s", named[r[0]], flt)] if flt else rows
        return _csv_rows(cols, rows, every_n, None, None, columns, items=True)
    return "error: record is one of series, probe, flow_rate, flows, ports" + (", or an instrument's (I1, I2, ...)" if INSTRUMENTS["on"] else "")


def _plain_of(tree):
    import ast
    return all(isinstance(n, (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Name, ast.Load, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.USub)) or (isinstance(n, ast.Constant) and type(n.value) in (int, float))
               or (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("abs", "min", "max") and not n.keywords) for n in ast.walk(tree))


def measure_r(run_id, of, stat="mean", t_from=None, t_to=None, level=None, over=None, where=None):
    """measure with --records on: over the time (left out; the series, the flows' rates and the probe, together where their rows have the same
    times), or over the flows or the ports (records.over_items; where: a filter). A measurement that reads only the series or only the probe is
    measure's own, answered as always."""
    import math
    if over in (None, "", "time") and where in (None, ""):
        try:
            used = of_names(of_tree(of))
        except SyntaxError:
            used = None
        coarse, fine = _columns(run_id)
        if used is None or used <= set(coarse) or (fine and used <= set(fine)):
            return measure(run_id, of, stat, t_from, t_to, level)
    try:
        tree = of_tree(of)
    except SyntaxError:
        return "error: of must be a column or arithmetic over columns (+ - * /, parentheses, abs, min, max)"
    if not _plain_of(tree):
        return f"error: cannot read {str(of)[:80]} in of: use columns, numbers, + - * /, parentheses, abs, min, max"
    d, used = _dir(run_id), of_names(tree)
    if over in records.ITEM_RECORDS:
        if any(x is not None for x in (t_from, t_to, level)):
            return f"error: over the {over}, each item has one number per column (its meaning says over which part of the simulation it counts): t_from, t_to and level do not apply (give null)"
        out = records.over_items(d, over, tree, of, stat, where)
        if isinstance(out, str):
            return out
        return json.dumps({"run": run_id, "of": str(of), "stat": stat, "over": over, **({"where": where} if where else {}), **out,
                           "note": f"computed by the harness from what this simulation wrote when it ran ({'summary.json, flows.csv' if over == 'flows' else 'ports.csv'}): nothing was simulated again"})
    if over not in (None, "", "time"):
        return "error: over is time (left out), flows or ports"
    if where not in (None, ""):
        return "error: where filters the items of flows or ports (over: flows or ports); over the time it does not apply"
    if stat not in MEASURE_STATS:
        return f"error: stat must be one of {', '.join(MEASURE_STATS)}"
    recs = {n: records.time_record(d, n) for n in records.TIME_RECORDS}
    recs = {n: r for n, r in recs.items() if r}
    order = list(records.TIME_RECORDS)
    for n in (records.instruments_kept(d) if any(records.INSTR_COLUMN.match(c) for c in used) else []):   # an instrument's record over the time (--instruments on)
        got = records.instrument_record(d, n)
        if got and got[0] == "t":
            recs[n] = (["t"] + [f"{n}_{c}" for c in got[1][1:]], got[2])
            order.append(n)
    owner = {}
    for n in order:
        for c in (recs[n][0][1:] if n in recs else []):
            owner.setdefault(c, n)
    unknown = sorted(used - set(owner))
    if unknown:
        mine = [c for c in unknown if records.INSTR_COLUMN.match(c)]
        return (f"error: {', '.join(unknown)} is not recorded for this simulation. The series has: {', '.join(recs['series'][0][1:])}. The flows' rates (flow_rate, at the series' times): "
                f"{records.say_columns(recs['flow_rate'][0][1:]) if 'flow_rate' in recs else 'none'}. " + (f"The probe has: {records.say_columns(recs['probe'][0][1:])}" if "probe" in recs else rdma.PROBE_ASK)
                + (f". Instruments' records over the time kept for it: " + ("; ".join(f"{n}: {', '.join(recs[n][0][1:])}" for n in order[len(records.TIME_RECORDS):]) or "none")
                   + " (a record by port or by flow is read over the ports or the flows)" if mine else ""))
    need = sorted({owner[c] for c in used}, key=order.index)
    times = {n: [round(r[0], 9) for r in recs[n][1]] for n in need}
    if len({tuple(t) for t in times.values()}) > 1:
        return ("error: arithmetic across records needs rows at the same times: " + "; ".join(f"{n} has a row every {records.step_of(recs[n][1]) or 0:g} s" for n in need)
                + ". Ask for the probe at the series' step (probe(run_id, every)) to combine them, or measure each on its own")
    idx = {n: {c: i for i, c in enumerate(recs[n][0])} for n in need}
    data = []
    for k in range(len(times[need[0]])):
        row = {"t": recs[need[0]][1][k][0]}
        for n in need:
            for c in used:
                if owner[c] == n:
                    row[c] = recs[n][1][k][idx[n][c]]
        data.append(row)
    return _measure_rows(run_id, of, tree, data, stat, t_from, t_to, level, "computed by the harness from " + " and ".join(
        {"series": "the series this simulation recorded when it ran", "flow_rate": "the flows' rates (each flow's data delivered in order, from goodput.csv)",
         "probe": "the probe's record of this simulation"}.get(n, f"the record of the instrument {n}") for n in need) + ": nothing was simulated again for it")


def _measure_rows(run_id, of, tree, data, stat, t_from, t_to, level, note):
    """measure's statistic over a window of rows (each {t, column: value}), as measure computes it."""
    import ast, math
    funcs = {"abs": abs, "min": min, "max": max}
    def val(n, row):
        if isinstance(n, ast.Expression):
            return val(n.body, row)
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return float(n.value)
        if isinstance(n, ast.Name) and n.id in row:
            return row[n.id]
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -val(n.operand, row)
        if isinstance(n, ast.BinOp) and type(n.op) in (ast.Add, ast.Sub, ast.Mult, ast.Div):
            a, b = val(n.left, row), val(n.right, row)
            return a + b if isinstance(n.op, ast.Add) else a - b if isinstance(n.op, ast.Sub) else a * b if isinstance(n.op, ast.Mult) else (a / b if b else float("nan"))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in funcs and not n.keywords:
            return funcs[n.func.id](*[val(a, row) for a in n.args])
        raise ValueError(ast.unparse(n) if hasattr(ast, "unparse") else "that")
    start = rdma.measured_from_s(json.loads((_dir(run_id) / "params.json").read_text()))
    lo, hi = (start if t_from is None else float(t_from)), (data[-1]["t"] if t_to is None else float(t_to))
    win = [r for r in data if (lo - 1e-9 <= r["t"] if stat == "rate" else lo + 1e-9 < r["t"]) and r["t"] <= hi + 1e-9]
    if not win:
        return f"error: no sample between {lo:g} s and {hi:g} s (the record runs from {data[0]['t']:g} s to {data[-1]['t']:g} s)"
    try:
        ts, xs = [r["t"] for r in win], [val(tree, r) for r in win]
    except (ValueError, TypeError) as e:
        return f"error: cannot read {e} in of"
    step = (ts[-1] - ts[0]) / (len(ts) - 1) if len(ts) > 1 else 0.1
    keep = [i for i in range(len(xs)) if not math.isnan(xs[i])]
    ts, xs = [ts[i] for i in keep], [xs[i] for i in keep]
    if not xs:
        return f"error: {of} is not defined at any sample between {lo:g} s and {hi:g} s (it divides by zero there, or reads a quantity with no value)"
    if stat in LEVEL_STATS:
        if type(level) not in (int, float):
            return f"error: {stat} needs level, the number to compare with"
        hit = [(t, x) for t, x in zip(ts, xs) if (x > level if "above" in stat else x < level)]
        value = round(len(hit) * step, 3) if stat.startswith("time_") else (hit[0][0] if hit else None)
    else:
        n, srt = len(xs), sorted(xs)
        mean = sum(xs) / n
        pct = lambda q: srt[min(n - 1, max(0, round(q * (n - 1))))]
        tm = sum(ts) / n
        den = sum((t - tm) ** 2 for t in ts)
        value = {"mean": mean, "min": srt[0], "max": srt[-1], "std": (sum((x - mean) ** 2 for x in xs) / n) ** 0.5, "first": xs[0], "last": xs[-1], "p05": pct(0.05), "p50": pct(0.5), "p95": pct(0.95),
                 "slope": sum((t - tm) * (x - mean) for t, x in zip(ts, xs)) / den if den else 0.0, "rate": (xs[-1] - xs[0]) / (ts[-1] - ts[0]) if ts[-1] > ts[0] else 0.0}[stat]
        value = round(value, 6)
    return _with_idle({"run": run_id, "of": str(of), "stat": stat, **({"level": level} if level is not None else {}), "from_s": lo, "to_s": hi, "samples": len(xs), "value": value, "note": note})


def grep_trace(run_id, pattern, limit=50):
    rx, hits = re.compile(str(pattern)[:200]), []
    if not (_dir(run_id) / "flowmon.xml").is_file():
        return "this simulation has no packet trace (" + ("its simulator writes none" if is_rdma(BRIEF) else "the program that builds a network writes none") + ")"
    for line in (_dir(run_id) / "flowmon.xml").open():
        if rx.search(line):
            hits.append(line.strip()[:300])
        if len(hits) >= min(int(limit), 50):
            break
    return "\n".join(hits) or "no match"

def list_runs():
    p = _runs() / "index.json"
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()] if p.exists() else []

TOOLS = {"describe_system": describe_system, "metrics": metrics, "series": series, "measure": measure, "probe": probe, "grep_trace": grep_trace, "list_runs": list_runs}
TOOLS_RECORDS = {**TOOLS, "series": series_r, "measure": measure_r}   # --records on (loop.py puts it in TOOLS's place)
# B5 of s088's review (--idle-note on; the operator, 2026-12-14): r010 and r011 ran 1 s, and every one of their flows had all its data before then
# (r011 by 0.825 s), so their averages over the measured part count time in which nothing was left to send. With the switch on, the run's record
# and each of measure's readings over time say when the last flow finished, when that is before the end of their window.
IDLE_NOTE = {"on": False}   # loop.py sets it


def flows_done_s(run_id):
    """When the last flow of the run had all its data at the receiver (flows.csv's data_done_us), in seconds, if every flow did; else None."""
    import csv
    try:
        with open(_runs() / str(run_id) / "flows.csv", newline="") as f:
            done = [float(r["data_done_us"]) for r in csv.DictReader(f)]
    except (OSError, KeyError, ValueError, TypeError):
        return None
    return round(max(done) / 1e6, 6) if done and min(done) >= 0 else None


def idle_say(run_id, end_s):
    """The note for a number of the run whose window ends at end_s: {"all_done_s", "idle_s", "say"} when every flow finished before end_s, else None."""
    done = flows_done_s(run_id)
    if done is None or end_s is None or done >= float(end_s) - 1e-9:
        return None
    idle = round(float(end_s) - done, 6)
    return {"all_done_s": done, "idle_s": idle, "say": f"every flow of {run_id} had all its data by {done:.3f} s, so the last {idle:.3f} s of this window "
                                                        f"(to {float(end_s):g} s) had nothing left to send: an average over it counts that time"}


def _with_idle(out):
    """A reading over time, as JSON, with the idle note when the switch is on and every flow finished before the reading's window ended."""
    n = idle_say(out["run"], out.get("to_s")) if IDLE_NOTE["on"] else None
    return json.dumps({**out, "idle": {k: n[k] for k in ("all_done_s", "idle_s")}, "note": f"{out.get('note', '')} NOTE: {n['say']}".strip()} if n else out)


INSTRUMENTS = {"on": False}   # --instruments on (loop.py sets it): an instrument's records are read as well (records.instrument_record)
