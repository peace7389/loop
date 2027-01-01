"""The loop: rebuild the prompt from the ledger, ask the model once, do what its answer asks, append records.
One session = one folder, sessions/<id>/, and one brief (briefs/<id>.json, the assignment): session.json (what the
session was given), ledger.jsonl and drafts.jsonl are written here, runs/ by tools.run_many, and nothing in it is shared with another
session. The scheduling policy of each simulation (the operator's choice) goes to checks/operator.jsonl, outside that folder.

A turn's answer may state new hypotheses, drop hypotheses, give verdicts, and design ONE experiment: a set of
simulations with one purpose, run at once. An experiment that tests hypotheses carries decision rules, comparisons
stated before the simulations run, each with a rival explanation under which it would fail; the harness evaluates each
decision rule itself from the measured values (decision_rules.py) and records a check. A verdict is accepted only for a
hypothesis that has a checked decision rule. The budget counts simulations; a simulation with the same settings and seed
as one of an earlier experiment of the session is not run again.
The answer format (schema.json) gets its params object from the session's brief: every design states every knob. A plan
that cannot test anything is cut back before it runs (trim): a design that repeats another of the same experiment, a
decision rule that compares a simulation with itself, a knob listed as varied that does not vary.
Each turn's accepted answer is kept as received in sessions/<id>/answers.jsonl, which no tool reads.
A session ends with the model's final report: when the model sets done, or in one last turn after the budget is used
up. The accepted report goes to the ledger and to report.json; session.json records how the session ended.
Who else may write what: control.py's docstring."""
import argparse, json, os, re, signal, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests
import cards, decision_rules, instruments, network, picture, rdma, records, thinking_cut, tools

ROOT = Path.home() / "project"
# TRIAL ONLY (branch compact-record-trial, never merged): LOOP_API names another model server (the compact record's trial: Qwen4 on GPU 7)
H, OPERATOR, API = ROOT / "harness", ROOT / "checks/operator.jsonl", os.environ.get("LOOP_API") or "http://127.0.0.1:18000/v1"
LEDGER = SID = None  # the current session's ledger and id, set in main()
CAP = 6000  # characters of any tool result or ledger body shown to the model
TOLERANCE = 1.0  # per cent: two results closer than this count as equal. The brief's goal may state its own (goal.tolerance); main() puts that here.
DEFAULT_TOLERANCE = 1.0  # what a brief that states none gets
# v2 (C4): what the tolerance means in a decision rule, as decision_rules.py and decided_by_little apply it; said with each turn's tolerance
TOLERANCE_IN_A_RULE = "in a decision rule == holds for two values closer than that; <, <=, > and >= compare the numbers as measured, and a check that two measured results decide by less is marked"
# a run id cited for its simulation: "r002", "series r001", "run: r001", or after the simulation's label, which may hold digits, dots
# and dashes ("cross1 r002", "timely_ecmp_0.1_0.3 (r007)"; s076: a finding of the supervisor about "cross1 r002" was left out)
RUN_REF = re.compile(r"(?:[\w.\- ]*?[\s:(]\s*)?(r\d+)\)?")
LEDGER_TOKENS = 100_000  # the loop stops when the rendered ledger is larger than this
WAIT = "the report cannot be accepted yet: "   # said once per session; the answer after it is taken as it comes
NEED = WAIT + "a hypothesis that has a checked decision rule needs a verdict. Still without one: "
FREE_TURNS = 2  # once the budget is used up, this many more turns to look and to test on simulations already run, before the report-only turn (s048, 2026-11-22: the receiver-window guess needed only measurements of runs it had, and the last turn took only the report)
UNUSABLE = 3  # the loop stops after this many turns in a row without a usable answer (each turn is already two attempts)
PREFIX = {"why": "Y", "rethink": "K", "judge": "J", "hypothesis": "H", "drop": "W", "experiment": "X", "simulation": "S", "evidence": "E", "check": "C", "verdict": "V", "report": "R",
          "malformed": "M", "note": "N", "draft": "D", "request": "Q", "result": "T", "turn": "U", "review": "G", "objection": "O",
          "finding": "F", "decision": "A", "findings_end": "Z", "repair": "P", "notebook": "B", "shown_by_reading": "L", "instrument": "I",
          "still_missing": "SM", "agreement": "AG", "view": "VW", "card": "CD", "card_check": "CK", "proposal": "PP", "proposal_answer": "PA", "picture_look": "PL", "theme_decision": "TD"}   # findings (2026-11-22): a thing the results do not explain, the researcher's decision on one, the end tally; --both-agree on (2026-12-30): the supervisor's list at 4 simulations left, its answer on ending
# who produced the content of a record, written into it as "by": the model (what it wrote), the simulator (what was
# measured), the harness (what it computed, found or decided itself), the operator (the person; no record type is theirs yet)
SOURCES = ("model", "harness", "simulator", "operator", "supervisor")   # supervisor: the second agent of the arm "supervised" (its reviews, and there the verdicts)
BY = {"draft": "model", "why": "model", "rethink": "model", "judge": "harness", "hypothesis": "model", "drop": "model", "experiment": "model", "verdict": "model", "report": "model",
      "simulation": "simulator", "evidence": "harness", "check": "harness", "malformed": "harness", "note": "harness", "request": "model", "result": "harness", "turn": "harness", "review": "supervisor", "objection": "model",
      "finding": "model", "decision": "model", "findings_end": "harness", "repair": "model", "notebook": "model", "shown_by_reading": "model", "instrument": "model",
      "still_missing": "supervisor", "agreement": "supervisor", "view": "harness", "card": "model", "card_check": "supervisor", "proposal": "model", "proposal_answer": "model", "picture_look": "supervisor", "theme_decision": "model"}   # --compact-record on (2026-12-31)
HIDDEN = ("draft", "scratch", "simulation", "request", "result", "turn", "judge", "finding", "decision", "findings_end", "still_missing", "agreement", "view", "card", "card_check", "proposal", "proposal_answer", "picture_look", "theme_decision")  # kept on disk, not replayed: what the model wrote before its answer, and the
                                             # simulation records (the evidence record has one line for each of them)
# ---- a brief with a network whose structure the model may change (TOPOLOGY.md, stage 5): a simulation may carry "structure", a list of changes
# against the brief's network (network.apply); it is then run on the changed network, which has measures of its own
def may_change(brief=None):
    b = brief or tools.describe_system()
    return bool(b.get("topology") and (b.get("structure") or {}).get("may_change"))


def built(brief, edits):
    """The brief's network with these changes made, a new link as the brief's structure says (network.apply; 2026-11-23: structure.new_link)."""
    return network.apply(brief["topology"], edits, (brief.get("structure") or {}).get("new_link"))


def edits_of(r, brief=None):
    """The changes a design asks for, as a list of plain objects with every field; none where the brief does not let the structure be changed."""
    return [{k: (e.get(k) or "") for k in network.EDIT} for e in (r.get("structure") or []) if isinstance(e, dict)] if may_change(brief) else []


def aim_measures(brief):
    """The measures the brief's aim is about: its target and those its conditions name. They must exist in every network that is simulated."""
    g, outs = brief.get("goal") or {}, tools.outputs(brief)
    if g.get("kind") != "given":
        return set()
    return {g["target"]["measure"]} | {m for c in g.get("conditions") or [] for m in outs if re.search(rf"\b{re.escape(m)}\b", c)}


LIMIT_WORDS = ("this brief allows at most", "a network holds at most", "may not be removed (the operator keeps it)", "which this network would not have")   # network.py's limits


def structure_problem(edits, brief=None, example=True):
    """None if the brief's network with these changes may be simulated; otherwise why not, ending with one change written correctly for this
    network (s053, 2026-11-22: H1's change was written wrongly in every round)."""
    b = brief or tools.describe_system()
    if not edits:
        return None
    try:
        t1 = built(b, edits)
        bad = network.problems(t1) + network.changed_problems(b["topology"], t1, b.get("structure") or {}, b.get("goal") or {}, aim_measures(b))
    except (ValueError, KeyError, TypeError) as e:
        bad = [str(e)]
    if not bad:
        return None
    if all(any(w in x for w in LIMIT_WORDS) for x in bad):   # written correctly, asks for more than the brief allows (s056 H10: 3 flows)
        more = any("at most" in x for x in bad)
        return "; ".join(bad) + ". The change is written correctly, but this brief does not allow it" + (": change a part the network has instead of adding one" if more else "")
    ok = change_example(b) if example else None
    return "; ".join(bad) + (f". A change written correctly for this network, for example: {json.dumps(ok)}" if ok else "")


def change_example(brief):
    """One network change written correctly for this brief, built and checked on its network: a list of changes, or None. The first that can be
    simulated of: a queue taken out and put back of the same kind, a plain queue (fifo) put in front of a host's device. It shows the form and
    suggests no change (2026-11-23, the operator: "describe, never suggest"; it was a scheduler in place of a queue)."""
    t = brief.get("topology")
    if not t or not (brief.get("structure") or {}).get("may_change"):
        return None
    blank = {k: "" for k in network.EDIT}
    tries = [[{**blank, "do": "remove", "kind": "queue", "id": l["id"], "on": h}, {**blank, "do": "add_queue", "kind": (q or {}).get("kind") or "fifo", "id": l["id"], "on": h}]
             for l, h, q, _ in network.queues(t)] + [[{**blank, "do": "add_queue", "kind": "fifo", "id": l["id"], "on": h}] for l in t.get("links") or [] for h in l.get("between") or []]
    for edits in tries:
        if structure_problem(edits, brief, example=False) is None:
            return edits
    return None


MEASURES = {}   # the measurements the experiment in hand defines itself: {name: its definition}. Set when an answer's experiment is read (sort_out)
TWO_HOSTS_COLUMNS = (["udp_bps", "tcp_bps", "cwnd", "drops_band0", "drops_band1", "q_band0", "q_band1", "qmin_band0", "qmin_band1"],
                     ["udp_bps", "tcp_bps", "cwnd", "ssthresh", "inflight", "rwnd", "rtt_ms", "rto_ms", "wait_band0_ms", "wait_band1_ms", "q_band0", "q_band1", "devq"])   # what two-hosts records: its series, its probe


def outputs_of(edits, brief=None):
    """The measures of the brief's network with these changes made (the brief's own where there is none), and the measurements the experiment
    in hand defines itself: a decision rule and a need may name those like any measure."""
    b = brief or tools.describe_system()
    own = {n: f"your own measurement: {m['stat']} of {m['of']}" + (f" over the {m['over']}" + (f" where {m['where']}" if m.get("where") else "") if m.get("over") in records.ITEM_RECORDS else "") for n, m in MEASURES.items()}
    return {**(network.outputs(built(b, edits)) if edits else tools.outputs(b)), **own}


def measurement_problem(ex, brief):
    """None if the measurements an experiment defines can be made; otherwise what is wrong (2026-11-18, the operator: the researcher comes up with
    the measurements it needs, the simulator produces them, and it cannot change what a simulation gives). A measurement is a name, a column of
    what a simulation records over time or arithmetic over columns (of), a statistic (stat), a window in seconds, and a level where the statistic
    compares with one. The simulations of such an experiment are run with the program's probe, which only listens."""
    ms = ex.get("measurements")
    if ms in (None, []):
        return None
    if not isinstance(ms, list) or not all(isinstance(m, dict) for m in ms) or len(ms) > 8:
        return "measurements is a list of at most 8, each with name, of, stat, t_from, t_to, level and with"
    def cols_of(r):   # what one design records, on its own network (the coherence audit, 2026-11-22: the brief's network was used)
        if tools.is_rdma(brief):   # an RDMA network records its own columns (rdma.py)
            return rdma.record_columns(brief)
        if not brief.get("topology"):
            return TWO_HOSTS_COLUMNS
        e = edits_of(r, brief) if isinstance(r, dict) else []
        if e and structure_problem(e, brief):
            return None   # a change that cannot be made: experiment_problem refuses it with its own reason
        try:
            return network.record_columns(built(brief, e) if e else brief["topology"])
        except (ValueError, KeyError, TypeError):
            return None
    designs = [(r.get("label"), cols_of(r)) for r in ex.get("runs") or [] if isinstance(r, dict)]
    designs = [(l, c) for l, c in designs if c] or [("the brief's network", rdma.record_columns(brief) if tools.is_rdma(brief) else network.record_columns(brief["topology"]) if brief.get("topology") else TWO_HOSTS_COLUMNS)]
    series, fine = designs[0][1]
    outs, seen = tools.outputs(brief), set()
    for r in ex.get("runs") or []:   # the names of the outputs of every design's network, which a measurement may not take
        if isinstance(r, dict) and edits_of(r, brief) and not structure_problem(edits_of(r, brief), brief):
            try:
                outs = {**outs, **network.outputs(built(brief, edits_of(r, brief)))}
            except (ValueError, KeyError, TypeError):
                pass
    for m in ms:
        n = m.get("name")
        if not (isinstance(n, str) and re.fullmatch(r"[a-z][a-z0-9_]{1,30}", n)) or n in outs or n in seen:
            return f"a measurement needs a name of its own: 2 to 31 lower-case letters, digits and _, beginning with a letter, not the name of an output and not used twice ({n!r})"
        seen.add(n)
        if records.ON["on"] and tools.is_rdma(brief):   # A + B (2026-12-13): over the time or over the flows or the ports, with a filter
            bad = records_problem(m, n, brief)
            if bad:
                return bad
            continue
        if m.get("stat") not in tools.MEASURE_STATS:
            return f"measurement {n}: stat must be one of {', '.join(tools.MEASURE_STATS)}"
        if m["stat"] in tools.LEVEL_STATS and type(m.get("level")) not in (int, float):
            return f"measurement {n}: {m['stat']} needs level, the number to compare with"
        if any(m.get(k) is not None and type(m.get(k)) not in (int, float) for k in ("t_from", "t_to")) or (type(m.get("t_from")) in (int, float) and type(m.get("t_to")) in (int, float) and m["t_to"] <= m["t_from"]):
            return f"measurement {n}: t_from and t_to are seconds of the simulation (or null: the measured seconds), t_from before t_to"
        try:
            used = tools.of_names(tools.of_tree(m.get("of")))
        except SyntaxError:
            used = None
        lacking = [(l, c) for l, c in designs if not used or not (used <= set(c[0]) or used <= set(c[1]))]
        if lacking:
            l, (series, fine) = lacking[0]
            return (f"measurement {n}: of must be a column a simulation records, or arithmetic over columns of one record" + (f", in every design: design {l} does not record it" if len(designs) > 1 and len(lacking) < len(designs) else "")
                    + f". What {l if len(designs) > 1 or l != designs[0][0] else 'a simulation'} records: the series (every {'0.001 s or more' if tools.is_rdma(brief) else '0.1 s'}): {', '.join(series)}. "
                    f"The probe (every {tools.probe_every():g} s; it only listens): {', '.join(fine)}")
    return None


def records_problem(m, n, brief):
    """What is wrong with an experiment's measurement with --records on (A + B, 2026-12-13), or None. over: time (the series and the flows' rates,
    which have the same times; or the probe on its own: an experiment's probe has a row every tools.probe_every() seconds) or flows or ports
    (one statistic over those items, where: a filter)."""
    over, where = m.get("over") or "time", m.get("where")
    if over not in ("time",) + records.ITEM_RECORDS:
        return f"measurement {n}: over is time, flows or ports"
    try:
        tree = tools.of_tree(m.get("of"))
    except SyntaxError:
        return f"measurement {n}: of must be a column or arithmetic over columns (+ - * /, parentheses, abs, min, max)"
    if not tools._plain_of(tree):
        return f"measurement {n}: of must be a column or arithmetic over columns (+ - * /, parentheses, abs, min, max)"
    used = tools.of_names(tree)
    if over in records.ITEM_RECORDS:
        if m.get("stat") not in records.ITEM_STATS:
            return f"measurement {n}: over the {over}, stat is one of {', '.join(records.ITEM_STATS)}"
        if any(m.get(k) is not None for k in ("t_from", "t_to", "level")):
            return f"measurement {n}: over the {over}, each item has one number per column: t_from, t_to and level are null"
        nums = records.numeric_columns(over) + (records.instrument_columns(tools._runs(), over[:-1]) if INSTRUMENTS["on"] else [])   # --instruments on: a proved instrument's record by port or by flow
        if not used <= set(nums):
            return f"measurement {n}: {', '.join(sorted(used - set(nums)))} is not a number of the {over}. Its numbers: {', '.join(nums)}"
        bad = records.parse_where(where, over)[1]
        return f"measurement {n}: {bad}" if bad else None
    if where not in (None, ""):
        return f"measurement {n}: where filters the items of flows or ports (over: flows or ports); over the time it is null"
    if m.get("stat") not in tools.MEASURE_STATS:
        return f"measurement {n}: over the time, stat is one of {', '.join(tools.MEASURE_STATS)}"
    if m["stat"] in tools.LEVEL_STATS and type(m.get("level")) not in (int, float):
        return f"measurement {n}: {m['stat']} needs level, the number to compare with"
    if any(m.get(k) is not None and type(m.get(k)) not in (int, float) for k in ("t_from", "t_to")) or (type(m.get("t_from")) in (int, float) and type(m.get("t_to")) in (int, float) and m["t_to"] <= m["t_from"]):
        return f"measurement {n}: t_from and t_to are seconds of the simulation (or null: the measured seconds), t_from before t_to"
    series, fine = rdma.record_columns(brief)
    timed = set(series) | {u for u in used if re.fullmatch(r"flow\d+_gbps", u)}
    if used <= timed or used <= set(fine):
        return None
    mine = set(records.instrument_columns(tools._runs(), "t")) if INSTRUMENTS["on"] else set()   # --instruments on: a proved instrument's record over the time
    if mine and used & mine and used <= timed | mine:
        return None   # its rows must be at the series' times to combine with it: measure says so if they are not, and the rule is then not checked
    if used <= timed | set(fine):
        return (f"measurement {n}: of combines the probe's columns (a row every {tools.probe_every():g} s in an experiment) with the series' or the flows' rates (a row every "
                "series step, 1 ms or more): arithmetic needs rows at the same times; measure each on its own")
    return (f"measurement {n}: {', '.join(sorted(used - timed - set(fine)))} is not recorded. Over the time: the series ({', '.join(series)}), the flows' rates (flow<i>_gbps), "
            f"the probe ({records.say_columns(fine)})")


def records_format(schema):
    """The answer format with --records on: an experiment's measurement has over and where, and the statistics over items (A + B, 2026-12-13)."""
    schema = json.loads(json.dumps(schema))
    for ex in schema["properties"]["experiment"].get("anyOf") or []:
        it = ((ex.get("properties") or {}).get("measurements") or {}).get("items")
        if not isinstance(it, dict):
            continue
        it["properties"]["stat"]["enum"] = list(it["properties"]["stat"].get("enum") or tools.MEASURE_STATS) + [k for k in records.ITEM_STATS if k not in tools.MEASURE_STATS]
        it["properties"]["of"]["description"] = RECORDS_OF
        it["properties"]["over"] = {"type": "string", "enum": ["time", *records.ITEM_RECORDS], "description": RECORDS_OVER}
        it["properties"]["where"] = {"type": ["string", "null"], "description": RECORDS_WHERE}
        it["required"] = [k for k in it["required"] if k not in ("over", "where")] + ["over", "where"]
    return schema


def needs_probe(own, brief):
    """Whether an experiment's own measurements read the probe (with --records off: any measurement does)."""
    if not records.ON["on"]:
        return bool(own)
    series = set(rdma.record_columns(brief)[0])
    for m in own:
        if (m.get("over") or "time") != "time":
            continue
        try:
            used = tools.of_names(tools.of_tree(m.get("of")))
        except SyntaxError:
            return True
        if not all(u in series or re.fullmatch(r"flow\d+_gbps", u) for u in used):
            return True
    return False


def design_key(clean, edits):
    """What makes two designs the same simulation: the same settings and seed, on the same network."""
    return (tools.same(tools.options(clean)), net_key(edits))


def net_key(edits, brief=None):
    """The network a list of changes builds, as one text: two lists that build the same network are the same simulation (2026-11-23: a link written
    from b to c or from c to b, a rate written in another unit, changes made in another order, a change that changes nothing). The names of new
    objects count: they are part of what is measured. A list that cannot be built keys as written."""
    if not edits:
        return "[]"
    b = brief or tools.describe_system()
    try:
        t, t0 = built(b, edits), json.loads(json.dumps(b["topology"]))
        def norm(n):
            n = json.loads(json.dumps(n))
            for l in n["links"]:
                l["rate"] = network.rate_bps(l["rate"])
                for x in (l.get("ends") or {}).values():
                    if "rate" in x:
                        x["rate"] = network.rate_bps(x["rate"])
                for q in [l.get("queue")] + [x.get("queue") for x in (l.get("ends") or {}).values()]:   # a plain queue: no parts (a queue put back holds empty ones)
                    if isinstance(q, dict) and q.get("kind") != "scheduler":
                        for k in ("parts", "largest_rate", "classes"):
                            q.pop(k, None)
            for f in n["flows"]:
                if "rate" in f:
                    f["rate"] = network.rate_bps(f["rate"])
            return json.dumps(n, sort_keys=True)
        k = norm(t)
        return "[]" if k == norm(t0) else k
    except (ValueError, KeyError, TypeError):
        return json.dumps(edits, sort_keys=True)


def edits_say(edits):
    """A list of changes in a few words, for an evidence line."""
    one = lambda e: (f"+host {e['id']}" if e["do"] == "add_host" else f"+link {e['id']} {e['from']}-{e['to']}" if e["do"] == "add_link" else f"+{e['kind']} flow {e['id']} {e['from']}>{e['to']}" + (" at a constant rate" if e.get("app") == "onoff" and e["kind"] == "tcp" else "") if e["do"] == "add_flow"
                     else f"+{e['kind'] or 'scheduler'} in {e['on']} for {e['id']}" if e["do"] == "add_queue" else (f"-queue in {e['on']} for {e['id']}" if e.get("on") else f"-queue for {e['id']}") if e.get("kind") == "queue" else f"-{e['kind']} {e['id']}")
    return ", ".join(one(e) for e in edits)


STRUCTURE = """

In this session you may also change the structure of the network. A simulation of an experiment carries structure: a list of changes made, in order, to the network of the brief (always to the brief's network, never to that of an earlier simulation); an empty list runs the network as it is. A change states every field (do, id, kind, from, to, on, rate, type, app), with "" where one does not apply:
   - do add_host: id, a new name (at most 12 lower-case letters and digits, beginning with a letter). A new host has no link and no flow until a change adds them; a host with more than one link forwards packets.
   - do add_link: id, from and to (the two hosts it joins) and rate (state it, written as the brief writes rates). One link for each two hosts. A new link has a one-way delay of 50us, carries packets of at most 1500 bytes, and puts a device (a network card) with a transmit queue of 10 packets in each of its two hosts and, in front of each device, in its host, a plain queue of 100 packets, first in, first out.
   - do add_flow: id, kind (udp or tcp: the socket), from, to, and rate for udp (left empty: 100Mbps) or type for tcp (left empty: TcpCubic). app is the application that sends: "" for the usual one (udp: packets of 1400 bytes at a constant rate; tcp: always has data, as fast as TCP accepts), or onoff with kind tcp for a TCP flow that sends at the constant rate you state in rate.
   - do add_queue: id (the link), on (the host: the queue stands in it, in front of its device on that link) and kind (state it). A queue is added only where none stands: to put another kind where one stands, remove that one first, in the same list. A new queue holds 100 packets; each of a link's two hosts may have one in front of its device. The kinds: codel: one queue, it drops packets that have waited longer than a target time; fifo: one queue, first in, first out, it drops a packet that arrives when it is full; fqcodel: a queue for each flow, served in turn, each dropping as codel does; pfifofast: three queues by a packet's priority, the higher served first; pie: one queue, it drops arriving packets at random, more often the longer packets wait; red: one queue, it drops arriving packets at random, more often the fuller it is; scheduler: this project's own: a queue for each flow that passes it, each with a part (all equal when added); how it serves them is not told.
   - do remove: kind (host, link, flow or queue) and id (of a queue: the link its device is on; on names the host where both hosts of that link have one). A host goes with its links and with the flows that start or end at it. Where a queue is removed, a plain queue of 100 packets, first in, first out, stands in its place.
Packets take the way with the fewest links from their sender to their receiver; the ways are worked out once, before traffic starts, and a flow needs exactly one such way.
The brief's structure says how many hosts, links and flows a network may have at most, and which objects you may not remove; what the goal measures cannot be removed either. A simulation whose network cannot be built is refused with the reason, and the rest of the experiment is not run. A changed network has measures of its own (a new flow f has f_goodput_bps, and so on, as the brief's outputs are named); a decision rule may only name a measure that exists in every simulation it names. A change of structure is a hypothesis like any other: say what it should change and why, before you run it. In the final report, structure is the list of changes you recommend (an empty list: the network as given), and the settings and expected values are read on that network."""


def structure_text(brief):
    """The structure paragraph for this brief (STRUCTURE): where the brief caps a new link (structure.new_link, 2026-11-23), its add_link line
    says the cap, the empty rate and the delay, from the same field the harness enforces (stated_new_link checks it at the start)."""
    nl = (brief.get("structure") or {}).get("new_link")
    if not nl:
        return STRUCTURE
    # v2: the line on a new link is the same in every brief; a brief that caps new links has its numbers in it (it had a longer line of its own, and an empty rate gave the cap)
    old, old2 = "rate (state it, written as the brief writes rates)", "A new link has a one-way delay of 50us,"
    assert STRUCTURE.count(old) == 1 and STRUCTURE.count(old2) == 1
    return STRUCTURE.replace(old, f"rate (state it; at most {nl['rate_max']} in this brief)").replace(old2, f"A new link has a one-way delay of {nl['delay']} in this brief,")


def stated_new_link(text, brief):
    """The cap and the delay of a new link as the instructions state them, against the brief's structure.new_link (one source per rule, as stated_rules)."""
    nl = (brief.get("structure") or {}).get("new_link")
    if not nl:
        return
    caps, delays = re.findall(r"rate \(state it; at most (\S+) in this brief\)", text), re.findall(r"a one-way delay of (\S+) in this brief", text)
    if caps != [nl["rate_max"]] or delays != [nl["delay"]]:
        raise ValueError(f"the instructions state a new link's cap as {caps or 'nothing'} and its delay as {delays or 'nothing'}, the brief has {nl['rate_max']} and {nl['delay']}")


def spend_cap(left, per):
    """The most new simulations one experiment may run when `left` are left: half of them (rounded up), and never more than the
    brief allows in one experiment. Until 2026-11-17 an experiment could take all that was left, and a session often spent three
    experiments of the largest size and had three simulations for the comparison that decided its answer (s012: 12, 12, 12, 3, 1)."""
    return max(1, min(per, (left + 1) // 2))


def needs_problem(ex, brief, planned, full=True):
    """None if a test's needs tie each tested hypothesis to simulations that can decide it; otherwise what is wrong (2026-11-17, the
    operator: "after the AI formed a hypothesis, it clearly chooses what it needs to know and subsequently forms simulations").
    For each tested hypothesis one need: what must be known, the one knob that differs between the simulations made for it, the
    measure that decides it, those simulations. Checked here: the simulations of a need differ in that knob and in nothing else;
    the hypothesis's decision rules name only those simulations and that measure; every simulation is made for some hypothesis.
    planned: plan()'s rows of the experiment's designs (their clamped settings and their changes of structure).
    full False: the experiment as it was sent, before trim(): only that each need is there and readable. What its simulations
    differ in, what its rules name and whether a simulation serves no hypothesis are judged on what trim() leaves, like the budget."""
    text = lambda v: isinstance(v, str) and bool(v.strip())
    tests, needs, rules = ex.get("tests") or [], ex.get("needs"), ex.get("decision_rules") or []
    row = {r["label"]: r for r in planned}
    if not isinstance(needs, list) or sorted(n.get("for") for n in needs if isinstance(n, dict)) != sorted(tests) or len(needs) != len(tests):
        return "a test experiment needs one entry in needs for each hypothesis it tests (for: the hypothesis), written before the simulations: what you must know to decide it"
    used = set()
    for n in needs:
        h, sims, varies = n["for"], n.get("simulations"), n.get("varies")
        if n.get("derived") and not text(n.get("measure")):   # a need the harness derived from the rules (the short reply): its rule names no measure the harness can read
            return f"the decision rule for {h} names no measure: write it as measure@label, for example an output or a measurement of your own in the simulation with that label"
        if not n.get("derived") and (not text(n.get("to_know")) or not text(n.get("measure"))):
            return f"the need of {h} must say to_know (what you must know to decide {h}, in one sentence) and measure (the output that decides it)"
        if not isinstance(sims, list) or not sims or len(set(sims)) != len(sims) or set(sims) - set(row):
            return f"the need of {h} must list its simulations: labels of this experiment's designs, each once"
        if varies not in (*changeable(brief), "none", *(["structure"] if may_change(brief) else [])):
            return f"the need of {h}: varies must be a knob of the brief, or none (a single simulation against a number you state)"
        if not full:
            continue
        if FIXED["on"]:   # the mode: the simulations' changes of fixed settings count, each as one changed setting
            with_fixed = {l: {**row[l]["params"], **{x["setting"]: x["value"] for x in row[l].get("fixed") or []}} for l in sims}
            differ = sorted({k for a in sims for b in sims for k in changeable(brief) if with_fixed[a].get(k) != with_fixed[b].get(k)})
        else:
            differ = sorted({k for a in sims for b in sims for k in brief["knobs"] if row[a]["params"].get(k) != row[b]["params"].get(k)})
        other_net = any(row[a]["structure"] != row[b]["structure"] for a in sims for b in sims)
        if varies == "none":
            if len(sims) != 1:
                return f"the need of {h} says nothing varies, so it is decided by one simulation against a number; it lists {len(sims)}. Name the knob that varies between them, or keep one"
        elif len(sims) < 2:
            return f"the need of {h} says `{varies}` varies but lists one simulation: a comparison needs at least two that differ in `{varies}`"
        elif varies == "structure":
            if differ or not other_net:
                return (f"the need of {h} says the structure varies, but its simulations " + (f"also differ in {', '.join(differ)}" if differ else "all have the same structure")
                        + ": make them differ in the structure and in nothing else")
        else:
            if differ != [varies] or other_net:
                extra = [k for k in differ if k != varies] + (["the structure"] if other_net else [])
                return (f"the need of {h} says its simulations differ only in `{varies}`, but they " + (f"also differ in {', '.join(extra)}" if extra else f"all have the same `{varies}`")
                        + f": change the designs so that `{varies}` alone differs between them (a difference in the measure then has one possible cause), or test that in another hypothesis")
        outs = {k: v for r in planned for k, v in outputs_of(r["structure"], brief).items()}
        for d in rules:
            if d.get("for") != h:
                continue
            try:
                named = decision_rules.pairs(d.get("decision_rule"), outs, list(row))
            except decision_rules.DecisionRuleError:
                continue   # said by the check of the rule itself
            stray = sorted({l for _, l in named} - set(sims))
            if stray:
                return f"the decision rule for {h} names `{stray[0]}`, which is not one of the simulations its need lists ({', '.join(sims)}): a rule is decided by the simulations made for its hypothesis"
            if n["measure"] not in {m for m, _ in named}:
                return f"the decision rule for {h} does not name `{n['measure']}`, the measure its need says decides it"
        used |= set(sims)
    idle = [l for l in row if l not in used] if full else []
    if idle:
        return (f"simulation `{idle[0]}` is made for no hypothesis: no need lists it" + (f" (nor {', '.join('`' + l + '`' for l in idle[1:4])})" if idle[1:] else "")
                + ". Run only what a hypothesis needs: remove it, or say which hypothesis needs it and why")
    return None


def evidence_measures():
    """The measures of an evidence line: the session's, without those that only repeat settings (two of two-hosts; ideal_gbps of an RDMA network)."""
    return [k for k in tools.outputs() if k not in ("link_rate_bps", "weight_udp", "ideal_gbps")]

def load_ledger():
    return [json.loads(l) for l in LEDGER.read_text().splitlines() if l.strip()] if LEDGER.exists() else []

def append(ledger, turn, type_, parent, body, rid=None, by=None):
    """One more record. Ids count up per type (H1, X1, S1, E1, C1, ...); the harness's own first experiment is X0, S0, E0."""
    rec = {"id": rid or f"{PREFIX[type_]}{sum(r['type'] == type_ and r['id'] not in ('X0', 'S0', 'E0') for r in ledger) + 1}", "turn": turn, "type": type_,
           "by": by or BY[type_], "parent": parent, "body": body, "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}
    assert rec["by"] in SOURCES, rec["by"]
    with LEDGER.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    ledger.append(rec)
    return rec["id"]

def states(ledger):
    """Every hypothesis's state (open, or its verdict's result, or dropped), and the hypotheses that have a checked decision rule."""
    st = {r["id"]: "open" for r in ledger if r["type"] == "hypothesis"}
    for r in ledger:
        if r["type"] == "verdict":
            st[r["body"]["for"]] = r["body"]["result"]
        elif r["type"] == "drop" and r["body"]["for"] in st:   # a hypothesis (with --ideas on a drop may give up a guess: why_states)
            st[r["body"]["for"]] = "dropped"
    return st, {r["body"]["for"] for r in ledger if r["type"] == "check" and r["body"]["result"] in ("held", "failed")}

def why_states(ledger):
    """Every why's standing now: {id: {"worth": verify | set_aside | refuted | revised, "at": the place in the ledger of the record that last settled
    it, "as": the why that revised it}}. A why is not fixed by how it was first stated (2026-11-17, the operator: "I want the cause and effect in the
    stages of the chain strong and grounded by whys, but I don't want it fixed by the initially formed whys"): a rethink changes its standing, and a
    later why may revise it."""
    out = {}
    for i, r in enumerate(ledger):
        b = r["body"]
        if r["type"] == "why":
            out[r["id"]] = {"worth": b["worth"], "at": i}
            if b.get("revises") in out and b["revises"] != r["id"]:
                out[b["revises"]] = {"worth": "revised", "at": i, "as": r["id"]}
        elif r["type"] == "rethink" and b.get("for") in out:
            out[b["for"]] = {"worth": b["now"], "at": i}
        elif r["type"] == "drop" and b.get("for") in out:   # --ideas on (2026-12-12): a guess given up, with the reason (before, drop took hypotheses only)
            out[b["for"]] = {"worth": "dropped", "at": i, "why": b.get("why")}
    return out


def standing_ruling(ledger, hid):
    """The ruling that stands on a hypothesis: its last ruling by the supervisor, or by the harness from the checks (the no-rival mode, 2026-12-10). A
    second look after an objection that let the ruling stand keeps the first ruling's boxes; one that changed it stands with its own result and no
    fits (the supervisor gave none). A ruling by the harness has no fits: a guess is refuted through it only when every hypothesis from it was refuted."""
    vs = [r for r in ledger if r["type"] == "verdict" and r.get("by") in ("supervisor", "harness") and r["body"].get("for") == hid]
    if not vs:
        return None
    last = vs[-1]
    if last["body"].get("after") and last["body"].get("stands"):
        obj = next((r for r in ledger if r["id"] == last["body"]["after"]), None)
        first = next((r for r in ledger if obj and r["id"] == obj["body"].get("to")), None)
        return first or last
    return last


def guess_refutations(ledger):
    """The arm "supervised": {guess: the ruling that refutes it}. A guess that does not fit the result of a test the standing ruling found fair (its
    fits, stage 5 of the coherence audit, 2026-11-22: the code applies the supervisor's boxes and does not judge); and, as before, a guess every
    hypothesis of which was ruled refuted (the latest of their rulings). A revised guess is not refuted: it was replaced.
    --test-look on (2026-12-13, the operator: "An idea counts as failed or confirmed only when the supervisor says the result decides the whole idea"):
    only a refuted ruling whose look says it decides the whole idea, the latest such ruling of the idea (idea_decided)."""
    if TEST_LOOK["on"]:
        revised = {r["body"].get("revises") for r in ledger if r["type"] == "why" and r["body"].get("revises")}
        return {y: vid for y, (vid, st) in idea_decided(ledger).items() if st == "failed" and y not in revised}
    out, by_h = {}, {}
    hyps = {r["id"]: r["body"].get("from_why") for r in ledger if r["type"] == "hypothesis"}
    for hid in hyps:
        v = standing_ruling(ledger, hid)
        if v is None:
            continue
        by_h[hid] = v
        b = v["body"]
        if b.get("fair") and not b.get("fits_contradicted"):
            for y, f in (b.get("fits") or {}).items():
                # v2 (item 4): the tested guess is refuted through its hypothesis only where the review found that the hypothesis follows from it (s058: H1 did
                # not follow from Y1, failed, and Y1 was marked refuted); a ruling made before the box Follows existed counts as before
                if f == "does not fit" and not (y == hyps.get(hid) and b.get("follows") not in (None, "pass")):
                    out.setdefault(y, v["id"])
    of = {}
    for hid, y in hyps.items():
        if y:
            of.setdefault(y, []).append(hid)
    for y, hs in of.items():
        if y not in out and all(h in by_h and by_h[h]["body"].get("result") == "refuted" and by_h[h]["body"].get("follows") in (None, "pass") for h in hs):
            out[y] = by_h[hs[-1]]["id"]
    revised = {r["body"].get("revises") for r in ledger if r["type"] == "why" and r["body"].get("revises")}
    return {y: v for y, v in out.items() if y not in revised}


def idea_decided(ledger):
    """--test-look on: {idea: (ruling id, "confirmed" | "failed")}, from the standing rulings on the hypotheses from each idea whose supervisor's look
    says the result decides the whole idea: the latest such ruling counts (supported: confirmed; refuted: failed). An idea with none is not decided."""
    pos = {r["id"]: i for i, r in enumerate(ledger)}
    best = {}
    for h in [r for r in ledger if r["type"] == "hypothesis" and r["body"].get("from_why")]:
        v = standing_ruling(ledger, h["id"])
        lk = look_of(ledger, v["id"]) if v is not None else None
        if lk and lk.get("decides") == "whole" and v["body"].get("result") in ("supported", "refuted"):
            y = h["body"]["from_why"]
            if y not in best or pos[v["id"]] > pos[best[y][0]]:
                best[y] = (v["id"], "confirmed" if v["body"]["result"] == "supported" else "failed")
    return best


def revise_family(ledger, y):
    """The guesses linked to y by revises, in either direction and through each other (y itself included)."""
    links = [(r["id"], r["body"].get("revises")) for r in ledger if r["type"] == "why" and r["body"].get("revises")]
    fam, grew = {y}, True
    while grew:
        grew = False
        for a, b in links:
            if (a in fam) != (b in fam):
                fam |= {a, b}
                grew = True
    return fam


def competitor_problem(d, ledger):
    """The arm "supervised" with competitors: what is wrong with the guess a decision rule competes with, or None (checked before any call)."""
    cw, h = d.get("competes_with"), d.get("for")
    whys = {r["id"]: r for r in ledger if r["type"] == "why"}
    if not isinstance(cw, str) or not cw.strip():
        return f"the decision rule for {h} names the guess it competes with: competes_with, the id of another guess (for example Y3), whose cause would make the rule come out otherwise"
    if cw not in whys:
        return (f"the decision rule for {h} competes with {cw}, which is not a guess in the ledger: name an existing guess, or write the competing guess first (it is "
                "reviewed like any guess) and test against it in a later turn")
    later = next((r["id"] for r in ledger if r["type"] == "why" and r["body"].get("revises") == cw), None)
    if later:
        own_y = next((r["body"].get("from_why") for r in ledger if r["type"] == "hypothesis" and r["id"] == h), None)
        own_fam = revise_family(ledger, own_y) if own_y else set()
        return f"the decision rule for {h} competes with {cw}, which {later} revised: " + (f"name the live guess ({later}, or another)" if later not in own_fam else
                                                                                         f"{later} is {h}'s own guess, so name another live guess that explains the same result otherwise, or write one")
    refuted = guess_refutations(ledger).get(cw)
    if refuted:
        return f"the decision rule for {h} competes with {cw}, which the ruling {refuted} refuted: name a live guess"
    own = next((r["body"].get("from_why") for r in ledger if r["type"] == "hypothesis" and r["id"] == h), None)
    if own and cw in revise_family(ledger, own):
        return (f"the decision rule for {h} competes with {cw}, which is {h}'s own guess {own}" + (" or one linked to it by revises" if cw != own else "")
                + ": a test tells its guess from ANOTHER explanation of the same result")
    if d.get("rival_predicts") not in ("held", "failed"):
        return f"the decision rule for {h} needs rival_predicts: held or failed, what the rule gives if {cw} is true and {own or 'its own guess'} is false"
    if d["rival_predicts"] == "held":
        return f"this decision rule would hold if {cw} were true too, so it cannot tell the two apart: choose simulations where the two guesses give different results"
    return None


def tested_whys(ledger):
    """The guesses that were just tested and not yet looked at again: {why: ["H4: C4 held", ...]}. A why is in it when it is still marked
    verify and a decision rule of a hypothesis that comes from it was checked after the why was last settled (stated, rethought or replaced).
    This is the review of the step from one hypothesis to the next (2026-11-17, the operator: "the most significant upgrade"; s042, turn 3: the
    model's three rethinks named K4, K5, K6 instead of the whys, were refused, and it went on to new hypotheses without the review)."""
    ws, from_why, out = why_states(ledger), {r["id"]: r["body"].get("from_why") for r in ledger if r["type"] == "hypothesis"}, {}
    for i, r in enumerate(ledger):
        y = from_why.get(r["body"].get("for")) if r["type"] == "check" else None
        if y in ws and ws[y]["worth"] == "verify" and i > ws[y]["at"]:
            out.setdefault(y, []).append(f"{r['body']['for']}: {r['id']} {r['body']['result']}")
    return out


def look_again(due):
    """The words for the guesses that are due: Y4 (H4: C4 held; H5: C5 failed), Y5 (H6: C6 held)."""
    return ", ".join(f"{y} ({'; '.join(v)})" for y, v in sorted(due.items(), key=lambda q: int(q[0][1:])))


def since(ledger, at, readings=False):
    """The results recorded after place `at` of the ledger: ids of evidence tables, checks and verdicts; with readings, also what the tools
    returned (T). A rethink may rest on a reading (s048, 2026-11-22: the rethink of Y11 in the light of r010's measurements T10 to T12 was refused,
    note N2, because readings did not count). A reading is new to a why when its request was made in the turn the why was settled or later: what a
    turn's requests return is seen only in the next turn, though it stands before that turn's whys in the ledger (s048: T10 to T12 were asked for in
    turn 5 with Y11 and seen in turn 6). A reading alone does not make a why due for a rethink: that stays with results (readings=False)."""
    t0 = ledger[at]["turn"] if 0 <= at < len(ledger) else -1
    return [r["id"] for i, r in enumerate(ledger) if (i > at and r["type"] in ("evidence", "check", "verdict")) or (readings and r["type"] == "result" and (i > at or r["turn"] >= t0))]


STANDING = {"verify": "worth verifying", "set_aside": "set aside", "refuted": "refuted", "supported": "supported", "revised": "revised", "dropped": "given up"}


def plan(ledger, runs, complete=True):
    """Each simulation an experiment asks for: its clamped params, and whether it has to be run. A simulation with the same
    settings and seed as an earlier one of the session ("prior": that simulation record), or as an earlier one of the same
    experiment ("twin": that one's label), is not run again. complete: each design must state every knob of the brief
    (tools.Missing otherwise); only the harness's own baseline, whose design is empty, is planned without that."""
    out = []
    for r in runs:
        clean, clamps = tools.clamp(r.get("params") or {}, design=r["label"] if complete else None)
        edits = edits_of(r)
        fx = fixed_checked(r)[0] if FIXED["on"] else []   # the mode (--change-fixed on): the design's checked changes of fixed settings
        key = design_key({**clean, **{x["setting"]: x["value"] for x in fx}}, edits)
        prior = next((q for q in ledger if q["type"] == "simulation" and "metrics" in q["body"] and not q["body"].get("same_as")
                      and (tools.same(q["body"]["params"]), net_key(q["body"].get("structure") or [])) == key), None)   # the earlier one keyed as this one is, by the network its changes build (2026-11-24: it was keyed by the list as written, which no key of a changed network equals, so s061 ran three simulations four times)
        out.append({"label": r["label"], "params": clean, "clamped": clamps, "structure": edits, "key": key, "prior": prior, "twin": None if prior else next((q["label"] for q in out if q["key"] == key), None),
                    **({"fixed": fx} if fx else {})})
    return out

def decided_by_little(rule, labels, values, ledger):
    """The comparisons of a decision rule that were decided by less than the tolerance: [{left, op, right, percent}]. A comparison of two results
    whose sides differ by less than the tolerance is decided by nothing: its two sides count as equal. The check keeps the result the rule gives
    (held or failed) and says beside it which comparisons were that close, so that the model, and a reader, do not take a difference of a few
    hundredths of a per cent for a finding (s031: three checks rested on differences of 0.02 %; of the 459 checks of s001 to s031, 75 compared two different simulations less than 1 % apart).
    Two results: both sides measured, or one side measured and the other a number that is an earlier result of this session written out (the
    model often copies a result into a later rule as a number). A number the rule states of its own (a limit, a margin) is not a result."""
    earlier = {v for q in ledger if q["type"] == "simulation" for v in (q["body"].get("metrics") or {}).values() if type(v) in (int, float) and v}
    results = lambda kinds, a, b: kinds == ("measured", "measured")   # v2 (C5): two measured results, and nothing the rule states (a margin, a threshold; s061 C3: "10.0 against 10.0")
    return [{"left": a, "op": op, "right": b, "percent": round(100 * abs(a - b) / max(abs(a), abs(b)), 6)}
            for a, op, b, kinds in decision_rules.comparisons(rule, {**tools.outputs(), **{k: "" for v in values.values() for k in v}}, labels, values)
            if results(kinds, a, b) and op != "==" and max(abs(a), abs(b)) > 0 and 100 * abs(a - b) / max(abs(a), abs(b)) < TOLERANCE]

def experiment(ledger, turn, parent, ex, zero=False):
    """What the harness does with an experiment: record the design and the decision rules as stated; run at once all its
    simulations that have not been run before in this session (one simulation record each, a note for each one reused);
    one evidence record, a line per simulation; then one check record per decision rule. Returns how many were run."""
    brief = tools.describe_system()
    runs, stated = plan(ledger, ex["runs"], complete=not zero), ex.get("decision_rules") or []
    own = [m for m in ex.get("measurements") or [] if isinstance(m, dict) and m.get("name") in MEASURES] if not zero else []   # the measurements this experiment defines itself
    xid = append(ledger, turn, "experiment", parent, {"kind": ex["kind"], "tests": ex.get("tests") or [], "question": ex.get("question") or "", "varied": ex.get("varied") or [],
                                                      "control": ex.get("control") or None, "runs": [{**{k: r[k] for k in ("label", "params", "clamped") + (("structure",) if r["structure"] else ())}, **({"fixed": r["fixed"]} if r.get("fixed") else {})} for r in runs], "decision_rules": stated,
                                                      **({"needs": ex["needs"]} if ex.get("needs") else {}), **({"measurements": own} if own else {}),
                                                      **({"observations": ex["observations"]} if ex.get("observations") else {})},
                 rid="X0" if zero else None, by="harness" if zero else None)
    fresh = [r for r in runs if not r["prior"] and not r["twin"]]
    stage("sims", xid)
    results = dict(zip((r["label"] for r in fresh), tools.run_many([r["params"] for r in fresh], [r["structure"] for r in fresh], probe=tools.probe_every() if needs_probe(own, brief) else picture.PROBE_S if PICTURE["on"] else None,
                                                                **({"fixed": [{x["setting"]: x["value"] for x in r.get("fixed") or []} for r in fresh]} if FIXED["on"] else {}))))
    which = {}   # {run_id: {name: the item}}: min or max over the flows or the ports (--records on)
    def measured(run_id):
        """The experiment's own measurements of one simulation: {name: value}. A simulation that ran earlier has no finer record yet: the harness
        runs it again with the probe, and uses that record only if the result is the same."""
        out = {}
        if needs_probe(own, brief) and "probe.csv" not in [p.name for p in tools._dir(run_id).iterdir()]:
            try:   # one that fails gives no finer record: its measurements are left out, and its rules say "not checked" (the coherence audit, 2026-11-22)
                said = tools.probe(run_id)
            except Exception as e:
                said = f"error: {type(e).__name__}"
            if said.startswith("error"):
                return {}
        for m in own:
            try:   # each measurement on its own: one that fails leaves the others (the coherence audit, 2026-11-22)
                said = (tools.measure_r(run_id, m["of"], m["stat"], m.get("t_from"), m.get("t_to"), m.get("level"), over=m.get("over"), where=m.get("where")) if records.ON["on"]
                        else tools.measure(run_id, m["of"], m["stat"], m.get("t_from"), m.get("t_to"), m.get("level")))
            except Exception as e:
                said = f"error: {type(e).__name__}"
            v = json.loads(said).get("value") if said.startswith("{") else None
            if v is not None:
                out[m["name"]] = v
                if said.startswith("{") and json.loads(said).get("which"):   # min or max over the flows or the ports (--records on): which item
                    which.setdefault(run_id, {})[m["name"]] = json.loads(said)["which"]
        return out
    if PICTURE["on"]:   # each fresh simulation's picture, from its own files, right after it ran (--picture on)
        for res in results.values():
            if "metrics" in res:
                res["picture"] = picture_of(res, bool(own))
    OPERATOR.parent.mkdir(parents=True, exist_ok=True)
    with OPERATOR.open("a") as f:  # the operator's line of each simulation run: session, run, scheduling policy, seconds. No tool reads that file
        for res in results.values():
            f.write(json.dumps({"session": SID, "id": res["id"], "policy": tools.POLICY, "seconds": res["seconds"]}) + "\n")
    if INSTRUMENTS["on"] and own:   # --instruments on: an instrument its measurements name is proved on each of its simulations first, at once
        ids = [(r["prior"]["body"].get("run_id") if r["prior"] and "metrics" in r["prior"]["body"] else (results.get(r["label"]) or {}).get("id") if "metrics" in (results.get(r["label"]) or {}) else None)
               for r in runs if not r["twin"]]
        attach_instruments(ledger, turn, xid, own, [i for i in dict.fromkeys(ids) if i])
    values, lines, made = {}, [], {}  # made: label -> the simulation record that holds its result
    for r in runs:
        changed = ", ".join(f"{k}={v}" for k, v in r["params"].items() if v != brief["knobs"][k]["default"]) or "defaults"
        if r["structure"]:
            changed += f"; structure: {edits_say(r['structure'])}"
        first = r["prior"] or made.get(r["twin"])  # the earlier simulation with the same settings and seed, if any
        if first and "metrics" in first["body"]:
            body = {"label": r["label"], "run_id": first["body"]["run_id"], "params": first["body"]["params"], "metrics": first["body"]["metrics"], "same_as": first["id"],
                    **({k: first["body"][k] for k in ("structure", "topology") + (("fixed_changed", "why") if FIXED["on"] else ()) if k in first["body"]})}
        else:
            res = results.get(r["label"]) or results[r["twin"]]  # (a twin of a simulation that failed shares its failure)
            body = {"label": r["label"], "run_id": res["id"], "params": res.get("used") or r["params"], **({"metrics": res["metrics"]} if "metrics" in res else {"error": res["error"]}),
                    **({"structure": r["structure"], "topology": res["topology"]} if r["structure"] and "topology" in res else {})}   # a simulation on a changed network: the changes, and the network it was run on
            if r.get("fixed"):   # the mode (--change-fixed on): what it changed beyond the brief ({name: [the brief's value, the value used]}) and why
                body["fixed_changed"] = {x["setting"]: [brief["system"].get(x["setting"]), body["params"].get(x["setting"], x["value"])] for x in r["fixed"]}
                body["why"] = {x["setting"]: x["why"] for x in r["fixed"]}
            if "picture" in res and "metrics" in body:   # --picture on: its picture, as numbers
                body["picture"] = res["picture"]
        if FIXED["on"] and body.get("fixed_changed"):   # the mode: the evidence line says what the simulation changed beyond the brief, and why
            changed += "; " + fixed_body_say(body)
        if own and "metrics" in body:
            if (results.get(r["label"]) or {}).get("probe_same") is False:   # the simulation without the probe gave another result: its finer record is not used
                body["probe"] = "not used: the same simulation run without the probe gave another result"
            else:
                try:   # a measurement that fails is left out with its reason: it never stops the session after its simulations ran (the coherence audit, 2026-11-22)
                    mine = measured(body["run_id"])
                except Exception as e:
                    mine, body["measured_error"] = {}, f"{type(e).__name__}: {' '.join(str(e).split())[:200]}"
                body["metrics"], body["own"] = {**body["metrics"], **mine}, sorted(mine)   # own: which of its measures the experiment defined itself
                if which.get(body["run_id"]):   # --records on: min or max over the flows or the ports also says which item
                    body["which"] = which[body["run_id"]]
        if IDLE_NOTE["on"] and "metrics" in body and run_idle(body):   # B5 (--idle-note on): every flow finished before the end of the run's measured part
            body["idle"] = run_idle(body)
        sid = append(ledger, turn, "simulation", xid, body, rid="S0" if zero else None)
        made[r["label"]] = ledger[-1]
        if "same_as" in body:
            append(ledger, turn, "note", sid, {"text": f"simulation {r['label']} of {xid} has the same settings and seed as {first['id']} (run {body['run_id']}): the earlier result is returned, "
                                                       "nothing was run again, and it is not counted against the budget", "simulation": sid, "same_as": first["id"]})
        if "metrics" in body:
            values[r["label"]] = body["metrics"]
            lines.append(f"{r['label']} {body['run_id']} {changed} | " + " ".join(f"{k}={body['metrics'][k]}" + (f" ({body['which'][k]})" if k in (body.get("which") or {}) else "") for k in (body["metrics"] if "structure" in body else evidence_measures() + list(body.get("own") or [])) if k in body["metrics"])
                         + (f" (the result of {first['id']}: same settings and seed, not run again)" if "same_as" in body else "")
                         + (f" NOTE: {body['idle']['note']}" if "idle" in body else ""))
        else:
            lines.append(f"{r['label']} {body['run_id']} {changed} | FAILED: {' '.join(body['error'].split())[:300]}")
    append(ledger, turn, "evidence", xid, {"experiment": xid, "lines": lines}, rid="E0" if zero else None)
    stage("checks", xid)
    labels = [r["label"] for r in runs]
    for d in stated:
        try:
            held, numbers = decision_rules.check(d["decision_rule"], {**tools.outputs(), **{k: "" for v in values.values() for k in v}}, labels, values)   # a changed network's own measures count too
            result = "held" if held else "failed"
            close = decided_by_little(d["decision_rule"], labels, values, ledger)
        except Exception as e:  # it was readable (validate), so: a simulation it names gave no value; anything else is "not checked" with its reason (the coherence audit, 2026-11-22)
            result, numbers, close = "not checked", str(e), []
        append(ledger, turn, "check", xid, {"for": d["for"], "experiment": xid, "decision_rule": d["decision_rule"], **({"rival": d.get("rival"), "rival_predicts": d.get("rival_predicts")} if COMP["rival"] else {}), **({"competes_with": d["competes_with"]} if d.get("competes_with") else {}),
                                            "with_numbers": numbers, "result": result, **({"tolerance": TOLERANCE, "within_tolerance": close} if close else {})})
    return len(fresh)

def baseline(ledger):
    """Before turn 1 of a new ledger: the harness's own experiment X0, one simulation with every setting at its default
    (turn 0, not counted in the budget), so the model's first turn starts from an observed record."""
    if not ledger:
        experiment(ledger, 0, None, {"kind": "explore", "question": "what the system does with every setting at its default (run by the harness before turn 1)",
                                     "runs": [{"label": "default", "params": {}}]}, zero=True)

def shown(r, st):
    """One record's body as the prompt shows it. The full body stays in ledger.jsonl."""
    b, t, flat = r["body"], r["type"], lambda v: " ".join(str(v).split())
    if t == "why":
        w = st.get(r["id"]) if isinstance(st.get(r["id"]), dict) else {"worth": b["worth"]}   # its standing now, which a rethink or a later why may have changed
        now = STANDING[w["worth"]] + (f" as {w['as']}" if w.get("as") else "") + (f" by the ruling {w['by']}" + (", which found that it does not fit the result of a fair test" if w.get("through") == "fit" else " on a hypothesis that follows from it") + ": no new hypothesis is accepted from it" + ((", and no guess may name it as another explanation of the same result" if not COMP["rival"] else ", and no guess or test may name it as a competitor") if COMP["on"] else "") + "; a new guess may revise it" if w.get("by") else "") + (f"; stated before the results of {', '.join(w['stale'][:3])}: rethink it before a new hypothesis comes from it" if w.get("stale") else "") + ("; no hypothesis has come from it yet" if w.get("idle") else "")
        return (f"[{now}] " + (f"revises {b['revises']}: " if b.get("revises") else "") + (f"beside {b['beside']}, which stays open: " if b.get("beside") else "") + (f"competes with {b['competes_with']}: " if b.get("competes_with") else "") + f"about {', '.join(b['about'])}: {flat(b['result'])} | guess: {flat(b['guess'])}"
                + (f" | not visible: {flat(b['unseen'])}" if b.get("unseen") else "") + (f" | for the goal: {flat(b['matters'])}" if b.get("matters") else "") + (f" | {flat(b['reason'])}" if b.get("reason") else "")
                + (f" [restated in the same turn: first not accepted by the {b['restated'].get('by')}: {flat(b['restated'].get('reason'))[:240]}" + (f"; accepted as contested: {flat('; '.join(b['contested']))[:240]}" if b.get("contested") else "") + "]" if b.get("restated") else ""))   # 2026-11-22
    if t == "rethink":
        return f"of {b['for']} in the light of {', '.join(b['in_light_of'])}: now {STANDING[b['now']]}. {flat(b['because'])}"
    if t == "hypothesis":
        return (f"({st.get(r['id'], 'open')}) " + (f"from {b['from_why']}: " if b.get("from_why") else "") + f"{flat(b['text'])}" + (f" | prediction: {flat(b['prediction'])}" if b.get("prediction") else "")
                + (f" | its question: {flat(b['question'])}" if b.get("question") else "") + (f" | why it matters: {flat(b['why'])}" if b.get("why") else ""))   # all it stated (2026-11-22)
    if t == "drop":
        return f"{b['for']}: {flat(b['why'])}"
    if t == "shown_by_reading":   # --shown-by-reading on (2026-12-13): the researcher's claim
        return f"the reading {b['reading']} shows that {b['guess']} {SHOWS.get(b.get('shows'), 'holds')}: {flat(b['how'])}"
    if t == "review" and b.get("gate") == "shown_by_reading":
        return (f"by the supervisor, on {b['for']} (does the reading {b['reading']} show that the guess {b['guess']} {SHOWS.get(b.get('shows'), 'holds')}?): "
                f"{b['answer']}. {flat(b['because'])}")
    if t == "review" and b.get("gate") == "close":   # --close-by-idea on (2026-12-13): the supervisor's confirmation of a close
        return (f"by the supervisor, on the close {b['for']} of {b['finding']} (does {', '.join(b.get('ideas') or []) or 'the idea'} answer it?): {b['answer']}. {flat(b['because'])}"
                + (" The finding is open again." if b["answer"] == "no" else ""))
    if t == "review" and b.get("gate") == "park":   # --run-start on (2026-12-13): the supervisor's judgement of a park
        return (f"by the supervisor, on the park {b['for']} of {b['finding']} (does it stand?): {b['answer']}. {flat(b['because'])}"
                + (" The finding is open again." if b["answer"] == "no" else ""))
    if t == "experiment":
        sims = "; ".join(f"{x['label']} {{{', '.join(f'{k}={v}' for k, v in x['params'].items()) or 'defaults'}}}"
                         + ("".join(f" [{k}: asked {a}, used {u}]" for k, (a, u) in x["clamped"].items())) + (f" [{fixed_items_say(x['fixed'])}]" if x.get("fixed") else "") for x in b["runs"])
        return ((f"test of {', '.join(b['tests'])}" + (f" | its question: {flat(b['question'])}" if b.get("question") else "") if b["kind"] == "test" else f"explore: {flat(b['question'])}") + (f" | varied: {', '.join(b['varied'])}" if b["varied"] else "")
                + (f" | control: {b['control']}" if b["control"] else "") + f" | simulations: {sims}"
                + "".join(f" | decision rule for {x['for']}: {flat(x.get('decision_rule', x.get('rule')))}" + (f" (rival: {flat(x['rival'])})" if x.get("rival") else "") + (f" (competes with {x['competes_with']})" if x.get("competes_with") else "")
                          for x in b.get("decision_rules", b.get("rules", []))))
    if t == "evidence":
        return f"of {b['experiment']}, one line per simulation (label, run id, settings changed from the defaults | measured):\n" + "\n".join("    " + l for l in b["lines"])
    if t == "check":
        # the rival stands with the result: a rule that FAILED came out as the rival explanation predicted, and that explanation is the first thing to
        # read then (it stood only in the experiment's line, some records earlier; s031: the rival of H2 named the limit the session spent its budget around)
        if b.get("competes_with") and b.get("rival_predicts") in ("held", "failed") and b["result"] in ("held", "failed"):   # the competing guess (stage 5): what it predicted; whether it fits is the supervisor's ruling
            b = {**b, "rival": f"the guess {b['competes_with']}"}
        rival = "" if not b.get("rival") or b.get("rival_predicts") not in ("held", "failed") or b["result"] not in ("held", "failed") else (
            f"  [the rule was declared to give {b['rival_predicts'].upper()} under {flat(b['rival'])}, and gave {b['result'].upper()}]")
        close = "".join(f"  [NOTE: {q['left']} against {q['right']}: the two sides differ by {q['percent']:.3g} %, less than the tolerance of {b['tolerance']:g} %. The result stands as the numbers give it, "
                        "but a difference this small is no evidence of a difference.]" for q in b.get("within_tolerance") or [])
        return f"of the decision rule for {b['for']} in {b['experiment']}: {flat(b.get('decision_rule', b.get('rule')))}  ->  {b['with_numbers']}  :  {b['result'].upper()}{rival}{close}"
    if t == "verdict" and r.get("by") == "supervisor" and b.get("questions"):   # the three questions (stage 5): which failed, and which guess fits the result
        qs = b["questions"]
        return (f"by the supervisor on {b['for']}: {b['result']}. {flat(b['because'])}" + ("" if b.get("fair") else " Not a fair test: " + "; ".join(f"{q.capitalize()} {'could not be told' if qs[q]['box'] == CANNOT else 'failed'}: {flat(qs[q]['why']) or NO_REASON}" for q in qs if qs[q]["box"] != "pass") + ".")
                + (" " + "; ".join(f"the guess {y} {f} this result" for y, f in (b.get("fits") or {}).items()) + ("." if b.get("fair") and not b.get("fits_contradicted") else " (not applied: " + ("its boxes contradicted each other" if b.get("fits_contradicted") else "the test was not fair") + ").") if b.get("fits") else "")
                + (" The review had not found that the hypothesis follows from its guess: this ruling is about the hypothesis, and the guess is not refuted by it." if b.get("follows") not in (None, "pass") and b.get("result") == "refuted" else "")
                + (f" A fair test: {flat(b['next'])}" if b.get("next") else "") + (f" [after your objection {b['after']}: {'the ruling stands' if b.get('stands') else 'the ruling is changed'}]" if b.get("after") else "")
                + (f" What the records show: {flat(b['shows'])}" if b.get("shows") else ""))
    if t == "verdict" and r.get("by") == "supervisor":
        return (f"by the supervisor on {b['for']}: {b['result']}. {flat(b['because'])}" + ("" if b.get("fair", True) else f" The test was not a fair test ({DEFECTS.get(b.get('defect'), b.get('defect'))}).")
                + (f" A fair test: {flat(b['next'])}" if b.get("next") else "") + (f" [after your objection {b['after']}: {'the ruling stands' if b.get('stands') else 'the ruling is changed'}]" if b.get("after") else "")
                + (f" What the records show: {flat(b['shows'])}" if b.get("shows") else "") + (f" Defect named: {DEFECTS.get(b['defect'], b['defect'])}." if b.get("fair", True) and b.get("defect") not in (None, "", "none") else "")
                + (f" It said beforehand it would doubt the test if: {flat(b['doubt_if'])}" if b.get("doubt_if") else ""))
    if t == "verdict" and r.get("by") == "harness":   # the no-rival mode (2026-12-10): the harness rules from the checks, with no supervisor call
        return (f"by the harness on {b['for']}, from its checks: {b['result']}. {flat(b['because'])}"
                + (" The review had not found that the hypothesis follows from its guess: this ruling is about the hypothesis, and the guess is not refuted by it." if b.get("follows") not in (None, "pass") and b.get("result") == "refuted" else ""))
    if t == "verdict":
        return f"on {b['for']}: {b['result']}. {flat(b['because'])} Next: {flat(b['next'])}"
    if t == "review" and b.get("gate") == "test_look":   # --test-look on (2026-12-13): the supervisor's look after the harness's ruling
        return (f"by the supervisor, its look at the ruling {b['verdict']} on {b['for']} (from the idea {b.get('idea')}), with the result in hand: {DECIDES_SAYS[b['decides']]}"
                + (f" ({flat(b['part'])})" if b["decides"] == "part" and b.get("part") else "") + f". {flat(b['because'])}")
    if t == "review" and b.get("gate") == "instrument":   # --instruments on: the supervisor's two questions before the build
        return (f"by the supervisor of the instrument {b['for']}, before it was built: " + ("approved" if b["decision"] == "approved" else "SENT BACK, it was not built")
                + f" (only reads: {'yes' if b.get('only_reads') else 'no'}; measures what it says: {'yes' if b.get('measures_what_it_says') else 'no'}). {flat(b.get('because'))}")
    if t == "review" and b.get("gate") == "ground" and b["decision"] == "sent_back":
        return (f"by the supervisor of a guess it did not accept (“{flat(b.get('guess'))[:200]}”" + (f", about the result “{flat(b['result'])[:200]}”" if b.get("result") else "") + f"): {GROUNDS_COMP.get(b['defect'], b['defect'])}. The records show: {flat(b['records_show'])} {flat(b['because'])}"
                + (f" The nearest earlier guess: {flat(b['nearest_earlier'])}" if b.get("nearest_earlier") else ""))
    if t == "review" and b.get("gate") == "ground":
        if b.get("unread"):   # the coherence audit, 2026-11-22: it was shown as sound
            return f"by the supervisor of the guess {b['for']}, before anything is built on it: not read (the supervisor's reading could not be read), and the guess is accepted unread"
        return (f"by the supervisor of the guess {b['for']}, before anything is built on it: " + ("sound: it starts from what the records show" if b["defect"] == "none" else f"accepted with a warning ({(grounds_now() if IDEAS['on'] else GROUNDS_COMP).get(b['defect'], b['defect'])})" if b.get("warning") else f"accepted on its second statement, but the supervisor still objects ({GROUNDS_COMP.get(b['defect'], b['defect'])})")
                + f". The records show: {flat(b['records_show'])} {flat(b['because'])}" + (f" The nearest earlier guess: {flat(b['nearest_earlier'])}" if b.get("nearest_earlier") else ""))
    if t == "review" and b.get("round"):   # a round of the review of a test before it runs (2026-11-22, after the reviews of s047 and s050)
        rules = "; ".join(f"{flat(d.get('decision_rule'))} (" + (f"competes with {d['competes_with']}" if d.get("competes_with") else f"your rival: {flat(d.get('rival'))}") + f"; under it: {str(d.get('rival_predicts')).upper()})" if COMP["rival"] else flat(d.get("decision_rule")) for d in (b.get("test") or {}).get("decision_rules") or [])   # the no-rival mode: the rule alone
        verdict = {"approved": "approved", "sent_back": "SENT BACK, and repaired in the same turn", "contested": "run, but the supervisor still objects after the last round", "dropped": "refused in the last round: the hypothesis is dropped",
                   "held": "HELD: not run in this turn, the hypothesis stays open (see the note)",
                   "not_run": "not run: the harness could not use the last repair, and the hypothesis stays open"}.get(b["decision"], b["decision"])
        return (f"by {'the harness' if r.get('by') == 'harness' else 'the supervisor'} of the test of {b['for']}, round {b['round']} of {REVIEW_ROUNDS}, before any simulation: {verdict}. The test: {rules}."
                + ((f" Follows {b['follows']}," if b.get("follows") else "") + (" Honest {honest}, Consistent {consistent}, Correct {correct}." if COMP["rival"] else " Honest {honest}, Consistent {consistent}.").format(**b) if b.get("honest") else "")   # the questions (stage 5; Follows since v2; three in the no-rival mode)
                + (f" Feedback: {flat(b['feedback'])}" if b.get("feedback") else "") + (f" A stronger rival: {flat(b['stronger_rival'])}" if b.get("rival_is_weak") else "")
                + (f" It would doubt the test if: {flat(b['doubt_if'])}" if b.get("doubt_if") and r.get("by") != "harness" else ""))
    if t == "repair":
        return (f"your repair of the test of {b['for']} for round {b['round']}: {flat(b.get('decision_rule'))}" + ((" (" + (f"competes with {b['competes_with']}" if b.get("competes_with") else f"rival: {flat(b.get('rival'))}") + f"; under it: {str(b.get('rival_predicts')).upper()})") if COMP["rival"] else "")
                + (f"; simulations: {', '.join(str(x.get('label')) for x in b.get('runs') or [] if isinstance(x, dict))}" if b.get("runs") else ""))
    if t == "review":
        return (f"by the supervisor of the test of {b['for']}, before any simulation: " + {"approved": "approved", "sent_back": "SENT BACK, the test was not run", "contested": "run, but the supervisor still objects"}[b["decision"]]
                + (f". Defect: {DEFECTS.get(b['defect'], b['defect'])}" if b["defect"] != "none" else "") + f". {flat(b['because'])}"
                + (f" A rival explanation: {flat(b['rival'])} (under it the rule would have {b['rival_outcome'].upper() if b['rival_outcome'] in ('held', 'failed') else 'an outcome that cannot be told'})" if b.get("rival") else "")
                + (f" It would doubt the test if: {flat(b['doubt_if'])}" if b.get("doubt_if") else ""))
    if t == "objection":
        return f"to {b['to']}: {flat(b['because'])}"
    if t == "malformed":
        return f"an answer the harness could not use, so nothing in it was recorded or run: {flat(b['error'])}"
    if t == "note" and r.get("by") == "model" and b.get("requests"):
        return "a turn of requests only: " + "; ".join(f"{q.get('tool')}({json.dumps(q.get('args') or {})})" for q in b["requests"] if isinstance(q, dict))
    return json.dumps(b)

def instrument_line(r, newest=False):
    """An instrument record as the agents read it in the ledger (--instruments on)."""
    b, flat = r["body"], lambda v: " ".join(str(v).split())
    rep = b.get("reproduces")
    head = (f"[{r['id']}] turn {r['turn']} instrument: says {flat(b.get('says'))!r}; every {b.get('every')} s; runs {', '.join(map(str, b.get('runs') or [])) or 'none'}; "
            + (f"reproduces {json.dumps(rep)}" if isinstance(rep, dict) else f"no known number ({flat(b.get('none_because'))[:300]})"))
    if newest:
        return head + "; its code:\n    " + str(b.get("code")).replace("\n", "\n    ")
    return head + f"; its code: {len(str(b.get('code')))} characters (kept in the ledger)"

# ---- --gap-limit (the operator's decision 3c of 2026-12-18, queue item 3; F4 of the review of s101-s116): seven of eleven reports named reordering
# as a cause for the local flows, though the runs hold at most 29,609 packets out of order against a reorder buffer of 262,144, and no tool result
# showed the buffer beside a gap. With the switch on, every reorder gap in packets that the agents are shown stands beside its run's reorder buffer
# (reorderPkts), "29609 of 262144 (11%)": the measures GAPS in evidence lines, a simulation's line and the metrics tool; each flow's gap in the
# picture; the flows' FLOW_GAPS in a series of the flows record, in measure over the flows (a statistic that keeps the unit) and in an experiment's
# own measurement of that kind. Only what is shown changes: every record keeps its numbers as stored. Off: every text as before.
GAP_LIMIT = {"on": False}
GAPS = ("max_reorder_pkts", "max_gap_local_pkts", "max_gap_cross_pkts")   # a simulation's measures that are gaps in packets
FLOW_GAPS = ("max_reorder_pkts", "max_gap_pkts")                         # the flows record's
GAP_STATS = ("min", "max", "mean", "p05", "p50", "p95")                    # over the flows, those that keep the unit (not sum)


def _num(v):
    return type(v) in (int, float)


def gap_of(n, limit):
    """What follows a gap of n packets: "of 262144 (11%)", limit being its run's reorderPkts."""
    if not limit or limit <= 0:
        return "of 0 (no reorder buffer)"
    p = 100.0 * float(n) / float(limit)
    pct = "0" if p == 0 else f"{p:.0f}" if p >= 9.5 else f"{p:.1f}" if p >= 0.95 else f"{p:.2f}" if p >= 0.005 else "<0.01"
    return f"of {int(limit) if float(limit).is_integer() else limit} ({pct}%)"


def gap_said(n, limit):
    """A gap with its limit, as a JSON reading gets it: "29609 of 262144 (11%)"."""
    return f"{int(n) if float(n).is_integer() else round(float(n), 1)} {gap_of(n, limit)}"


def run_limit(ledger, run):
    """A run's reorder buffer (its params' reorderPkts), from its simulation record; None if none says it. ledger: the records, or {id: record}."""
    for q in (ledger.values() if isinstance(ledger, dict) else ledger):
        if q["type"] == "simulation" and q["body"].get("run_id") == run and _num((q["body"].get("params") or {}).get("reorderPkts")):
            return q["body"]["params"]["reorderPkts"]
    return None


def gap_names(ledger, xid):
    """The gaps an experiment's evidence lines show: GAPS, and its own measurements of a flows' gap by a statistic that keeps the unit."""
    x = next((r for r in ledger if r["type"] == "experiment" and r["id"] == xid), None)
    own = [m["name"] for m in ((x or {}).get("body") or {}).get("measurements") or [] if isinstance(m, dict) and isinstance(m.get("name"), str)
           and str(m.get("of")).strip() in FLOW_GAPS and m.get("stat") in GAP_STATS and m.get("over") == "flows"]
    return GAPS + tuple(own)


def gap_line(line, limit, names=GAPS):
    """An evidence line (label run settings | measured) with each gap of its measured part beside the reorder buffer."""
    head, sep, tail = line.rpartition(" | ")   # the measured part is after the last " | " (a fixed setting's reason may hold one)
    if not sep or not _num(limit):
        return line
    rx = r"(?<![\w.])(" + "|".join(map(re.escape, names)) + r")=(\d+(?:\.\d+)?)(?![\w.])"
    return head + sep + re.sub(rx, lambda m: f"{m.group(0)} {gap_of(float(m.group(2)), limit)}", tail)


def ev_lines(e, ledger, sims=None):
    """An evidence record's lines as the agents are shown them: as stored; --gap-limit on: each gap beside its simulation's reorder buffer."""
    if not GAP_LIMIT["on"]:
        return e["body"]["lines"]
    names = gap_names(ledger, e["body"].get("experiment"))
    return [gap_line(l, (((s or {}).get("body") or {}).get("params") or {}).get("reorderPkts"), names) for l, s in zip(e["body"]["lines"], (sims or line_sims(ledger))(e))]


def ev_shown(e, ledger):
    """An evidence record as shown (ev_lines): itself when off."""
    return {**e, "body": {**e["body"], "lines": ev_lines(e, ledger)}} if GAP_LIMIT["on"] and e["type"] == "evidence" else e


def _gaps_json(text, limit):
    """A JSON text (perhaps cut) with each of GAPS as "29609 of 262144 (11%)"; a number the cut stops in is left as it is."""
    rx = r'"(' + "|".join(GAPS) + r')": (\d+(?:\.\d+)?)(?=[,}\]])'
    return re.sub(rx, lambda x: f'"{x.group(1)}": "{gap_said(float(x.group(2)), limit)}"', text)


def _run_gaps(seg):
    """One run of list_runs' answer (its id, params and metrics): its gaps beside its own reorderPkts."""
    m = re.search(r'"reorderPkts": (\d+(?:\.\d+)?)(?=[,}])', seg)
    return _gaps_json(seg, float(m.group(1))) if m else seg


def gap_reading(r, by, text, cut):
    """A reading's text as shown (--gap-limit on): the gaps of the metrics tool and of list_runs (each run's own), measure's value over the flows
    of a flows' gap, and the gap columns of a series of the flows record, each beside the run's reorder buffer. cut: the text is cut, so its last
    line may stop inside a number. Off: text."""
    if not GAP_LIMIT["on"]:
        return text
    tool, args = r["body"].get("tool"), (by.get(r.get("parent")) or {}).get("body", {}).get("args") or {}
    if tool == "list_runs" and not text.startswith("error"):
        return "".join(_run_gaps(s) for s in re.split(r'(?=\{"id": ")', text))
    limit = run_limit(by, args.get("run_id")) if isinstance(args, dict) else None
    if limit is None or text.startswith("error"):
        return text
    if tool == "metrics":
        return _gaps_json(text, limit)
    if tool == "measure":
        try:
            d = json.loads(text)
        except ValueError:
            return text
        if not isinstance(d, dict):
            return text
        if str(d.get("of")).strip() in FLOW_GAPS and d.get("over") == "flows" and d.get("stat") in GAP_STATS and _num(d.get("value")):
            return json.dumps({k2: v2 for k, v in d.items() for k2, v2 in ([(k, v), ("against_reorderPkts", gap_said(v, limit))] if k == "value" else [(k, v)])})
        return text
    rows = text.split("\n")
    cols = rows[0].split(",")
    if tool != "series" or args.get("record") != "flows" or not set(cols) & set(FLOW_GAPS):
        return text
    at = [i for i, c in enumerate(cols) if c in FLOW_GAPS]
    def row(x):
        v = x.split(",")
        return ",".join(f"{c} {gap_of(float(c), limit)}" if i in at and re.fullmatch(r"\d+(\.\d+)?", c) else c for i, c in enumerate(v)) if len(v) == len(cols) else x
    return "\n".join([rows[0]] + [row(x) if k < len(rows) - 1 or not cut else x for k, x in enumerate(rows[1:], 1)])


READINGS_ROOM = 40_000   # characters of readings given in full; past it, the older long ones are shortened (reading_forms)
def reading(r, by, short=False):
    """One reading: what a tool returned when the researcher looked, with its id, its turn, the tool and its arguments, in full up to CAP characters
    (its line breaks kept). The researcher's ledger text and the supervisor are given every reading of the session, the same way (2026-11-22, the
    operator: "keep every lookup result in the notebook, so both agents see the same thing"). Until then a reading was shown once, in the turn after
    its request (the arm "supervised": then one line of 260 characters), and the supervisor a selection of its own."""
    out, args = str(r["body"].get("result")), json.dumps((by.get(r.get("parent")) or {}).get("body", {}).get("args") or {})
    head = f"[{r['id']}] turn {r['turn']} reading {r['body'].get('tool')}({args}) returned:\n    "
    if short and len(out) > 1500:
        return head + gap_reading(r, by, out[:600], True).replace("\n", "\n    ") + f"\n    (... {len(out) - 600} more characters of this reading are left out here, to keep the ledger within its size: ask again with the same request for the whole of it)"
    return head + gap_reading(r, by, out[:CAP], len(out) > CAP).replace("\n", "\n    ") + (f"\n    (cut here: {len(out)} characters in all)" if len(out) > CAP else "")

def reading_forms(ledger):
    """Each reading's text as the researcher and the supervisor are given it, by its id. While the readings together hold at most READINGS_ROOM
    characters, each stands in full (up to CAP); past that, a long reading (a series, a probe: over 1,500 characters) older than the newest four
    is shortened to its first 600 characters and says how much was left out (2026-11-22, after s047/s048: every reading is kept for both agents,
    and the ledger must stay within LEDGER_TOKENS; measure and metrics readings are short and stay whole)."""
    by, res = {r["id"]: r for r in ledger}, [r for r in ledger if r["type"] == "result"]
    full, newest = sum(min(len(str(r["body"].get("result"))), CAP) for r in res) <= READINGS_ROOM, {r["id"] for r in res[-4:]}
    return {r["id"]: reading(r, by, short=not full and r["id"] not in newest) for r in res}

def render(ledger, readings=True, rethinks=True, supervised=False):
    """The ledger as text for the prompt: one line per record, and in an evidence record one line per simulation. Every reading (what a tool returned)
    stays in it in full, in its place, with its id, so that the researcher keeps all it found and a later guess can name the reading it starts from.
    The researcher's own observations of each turn stand in it too, in their place, as "turn N your observations: ..." (2026-11-22, the operator:
    "I want the researcher to see all lookup results and its own observations previously accumulated all the time"): until then a turn's
    observations were kept in its first record but shown only for a turn of requests only. The supervisor is never given them.
    readings: no longer used (every arm keeps the readings since 2026-11-22)."""
    st = dict(states(ledger)[0])
    for y, w in why_states(ledger).items():   # a why with its standing now, and whether results have come in since it was last settled
        st[y] = {**w, "stale": since(ledger, w["at"]) if w["worth"] == "verify" and rethinks else [], "idle": w["worth"] == "verify" and not any(r["type"] == "hypothesis" and r["body"].get("from_why") == y for r in ledger)}   # rethinks: only the arm "hypotheses" has them (the coherence audit, 2026-11-22)
    if supervised:   # a guess refuted by a ruling, as sort_out holds it (stage 5 of the coherence audit, 2026-11-22: it was refused with no sign in this text)
        for y, v in guess_refutations(ledger).items():
            if isinstance(st.get(y), dict) and st[y].get("worth") == "verify":
                hid = next((r["body"].get("for") for r in ledger if r["id"] == v), None)   # the hypothesis that ruling is about: this guess's own, or another guess's (then this one was its competitor)
                own = any(r["type"] == "hypothesis" and r["id"] == hid and r["body"].get("from_why") == y for r in ledger)
                st[y] = {**st[y], "worth": "refuted", "by": v, "through": "own" if own else "fit", "idle": False}
    by = {r["id"]: r for r in ledger}
    out, forms, seen = [], reading_forms(ledger), set()   # seen: the simulations whose picture stands above (--picture on)
    for r in ledger:
        b = r.get("body") or {}
        if r["type"] == "notebook":   # the researcher's notebook (2026-12-10, --notebook on): only the latest is shown, last (below)
            continue
        if r.get("by") == "model" and b.get("observations"):
            out.append(f"turn {r['turn']} your observations: " + " ".join(str(b["observations"]).split())[:CAP])
        if r["type"] == "note" and r.get("by") == "model" and not b.get("requests"):
            continue   # a note that holds only the observations of an answer none of whose parts was recorded
        if r["type"] == "result":
            out.append(forms[r["id"]])
        elif r["type"] == "instrument":   # --instruments on: the newest one's code in full (to fix it), the earlier ones by their sentence
            out.append(instrument_line(r, newest=r["id"] == next((q["id"] for q in reversed(ledger) if q["type"] == "instrument"), None)))
        elif r["type"] == "evidence" and PICTURE["on"]:   # --picture on: each simulation's line, and under it its picture
            out.append(f"[{r['id']}] turn {r['turn']} evidence " + evidence_pictured(r, ledger, seen))
        elif r["type"] not in HIDDEN:
            out.append(f"[{r['id']}] turn {r['turn']} {r['type']} " + shown(ev_shown(r, ledger), st)[:CAP])   # ev_shown: --gap-limit on
    nb = notebook_block(ledger)   # the researcher's latest notebook, last; none without --notebook on, and the text is as before
    if nb:
        out.append(nb)
    return "\n".join(out) or "(empty)"

class ModelServerError(RuntimeError):
    pass

def post(url, body, timeout):
    """One request to the model server; ModelServerError when it fails or answers with an error."""
    try:
        r = requests.post(url, json=body, timeout=timeout).json()
    except Exception as e:
        raise ModelServerError(f"{type(e).__name__}: {e}")
    if not isinstance(r, dict) or "error" in r or r.get("object") == "error":
        raise ModelServerError(json.dumps(r)[:600])
    return r

LIVE = {"call": None, "last": 0.0}   # the call being made: what live_call.json says of it


def live_write(done=False, **kw):
    """live_call.json beside the ledger (2026-11-22, the operator: "they should be able to see tokens directly"): the call of the model being made, as
    it comes in: its number, turn, agent and step, when it began, how long it has run, what the agent has written so far (reasoning, answer) and
    whether it is done. Written whole (a temporary file, then a rename); never stops the session."""
    c = LIVE.get("call")
    if not c:
        return
    try:
        c.update(kw)
        c["done"], c["seconds"] = done, round(time.time() - c["t0"], 1)
        p = tools.SESSION / "live_call.json"
        tmp = p.with_name("live_call.json.tmp")
        tmp.write_text(json.dumps({k: v for k, v in c.items() if k != "t0"}) + "\n")
        os.replace(tmp, p)
    except (OSError, TypeError, ValueError, NameError):
        pass


def post_stream(url, body, timeout, headers=None, draft_limit=0, before=""):
    """One request to the model server, streamed: the same answer as post() gives ({"choices": [{"message": {content, reasoning}, "finish_reason"}],
    "usage"}), and while it comes in, live_call.json says what has been written so far, about once a second. ModelServerError when it fails.
    headers: sent with the request (a model on OpenRouter: its key). draft_limit: the request is ended once the draft (the reasoning before the answer)
    has that many tokens, and "cut" says how many it had (ask_remote). before: a draft written in an earlier request, shown before this one's."""
    reasoning, content, finish, usage = [], [], None, {}
    served, cut, counted = None, None, 0   # the provider that served it (OpenRouter); the draft's length where the harness ended it (draft_limit)
    try:
        with requests.post(url, json={**body, "stream": True, "stream_options": {"include_usage": True}}, headers=headers, timeout=timeout, stream=True) as r:
            if r.status_code != 200:
                try:
                    err = r.json()
                except ValueError:
                    err = r.text
                raise ModelServerError(json.dumps(err)[:600])
            # an event stream is UTF-8 (the SSE standard), but requests reads a text/* reply without a charset as Latin-1: every non-ASCII character of the
            # supervisor's answers on OpenRouter came out mangled ("≈" as "â\x89\x88"; s069, s070, s077, s078; found 2026-12-10)
            r.encoding = "utf-8"
            for line in r.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data: "):
                    continue
                if line[6:].strip() == "[DONE]":
                    break
                ch = json.loads(line[6:])
                if not isinstance(ch, dict) or "error" in ch:
                    raise ModelServerError(json.dumps(ch)[:600])
                usage = ch.get("usage") or usage
                served = ch.get("provider") or served
                for c in ch.get("choices") or []:
                    d = c.get("delta") or {}
                    if d.get("reasoning") or d.get("reasoning_content"):
                        reasoning.append(d.get("reasoning") or d.get("reasoning_content"))
                    if d.get("content"):
                        content.append(d["content"])
                    finish = c.get("finish_reason") or finish
                if not getattr(QUIET, "on", False) and time.time() - LIVE["last"] >= 1.0:   # of several calls made together, one is shown as it comes in
                    LIVE["last"] = time.time()
                    live_write(reasoning=before + "".join(reasoning), answer="".join(content))
                if draft_limit and not content and sum(map(len, reasoning)) - counted >= 200:   # the draft so far, counted every 200 characters
                    counted = sum(map(len, reasoning))
                    n = draft_count("".join(reasoning))
                    if n >= draft_limit:
                        cut = n
                        break
    except ModelServerError:
        raise
    except Exception as e:
        raise ModelServerError(f"{type(e).__name__}: {e}")
    return {"choices": [{"message": {"content": "".join(content), "reasoning": "".join(reasoning)}, "finish_reason": finish}], "usage": usage, "provider": served, "cut": cut}


def count_tokens(model, text):
    """Tokens of a text, counted by the model server's own tokenizer."""
    return post(api_of(model).removesuffix("/v1") + "/tokenize", {"model": model, "prompt": text}, 300)["count"]

THINK = {"limit": True}   # False once the model server has said that it cannot limit the draft


def draft_tokens(max_tokens, supervisor=False):
    """The most tokens the model may spend on its draft (its reasoning before the answer): half of the answer's limit, so that the other half is always
    left for the answer itself. Without it a draft could use the whole limit and leave no answer at all (s045, s046: 5 of 11 answers were empty for
    that reason). The model server ends the draft at that length and the model goes on to its answer.
    supervisor: the supervisor's main requests (more tokens than its follow-up question) draft at most SUP_DRAFT of that, rounded to hundreds
    (2026-11-29: the operator's choice after the test of 2026-11-27, every request of s067 asked again: its decisions as often the same as with
    the whole half, 50 of 64 against 49 of 64, and 40 % less time; a third of it gave 42 of 64)."""
    if supervisor and max_tokens > AGAIN_TOKENS:
        return max(128, int(round(max_tokens // 2 * SUP_DRAFT, -2)))
    return max(128, max_tokens // 2)


SUP_DRAFT = 0.55   # the supervisor's draft: this share of half its limit (2026-11-29)


def room(model, system, draft, max_tokens):
    """(most tokens of the request, the thinking's limit; 0: thinking off) of one call as it is sent: the supervisor on OpenRouter thinks up to
    REMOTE_DRAFT (remote_room), every other call up to draft_tokens."""
    if not draft:
        return max_tokens, 0
    if SUP_ROOM["draft"] and is_sup(system) and max_tokens > AGAIN_TOKENS:   # --shared-picture on: the look's own thinking limit (PICTURE_DRAFT), set around that request only
        return remote_room(max_tokens, SUP_ROOM["draft"])
    if model in REMOTE and is_sup(system):
        return remote_room(max_tokens)
    if LOCAL_DRAFT and is_sup(system) and max_tokens > AGAIN_TOKENS:   # the supervisor on the model server, with a room of its own (2026-12-11); its follow-up question keeps its 1,000 (the operator, 2026-11-22)
        return remote_room(max_tokens, LOCAL_DRAFT)
    return max_tokens, draft_tokens(max_tokens, is_sup(system))


def room_text(model, system, draft, max_tokens):
    """The line that ends every request of every agent (2026-12-08, the operator: "We should tell them how much tokens they are given"): its room
    in this request, as room() gives it, and what happens at the thinking's limit (end_gently)."""
    most, limit = room(model, system, draft, max_tokens)
    if not limit:
        return f"\n\nYOUR ROOM: your answer may be up to {most:,} tokens long."
    return (f"\n\nYOUR ROOM: you may think for up to {limit:,} tokens before your answer, and your thinking and your answer together may be up to "
            f"{most:,} tokens. Thinking that reaches {limit:,} tokens is ended there, and you are then asked to write your answer at once.")


def think_limit(system, draft, max_tokens, usage):
    """The most tokens a call's thinking could use, as calls.jsonl records it (thinking_limit, 2026-12-07: harness/thinking_cut.py counts the calls whose
    thinking ran to it): on OpenRouter the limit the harness kept, on the model server the one it was sent; None: thinking off, or a model server that
    cannot limit it. Only recorded: nothing is asked or sent differently."""
    if not draft:
        return None
    if isinstance(usage, dict) and ("provider" in usage or "draft_limit" in usage):   # the limit the harness kept (OpenRouter; the model server since 2026-12-08)
        return usage.get("draft_limit") or None
    return draft_tokens(max_tokens, is_sup(system)) if THINK["limit"] else None


QUIET = threading.local()   # .on: this thread's call is not the one live_call.json follows (calls made together)
TOGETHER = True   # the supervisor's requests of the same kind in one step are sent together (2026-11-27)


# ---- the supervisor's model on OpenRouter (2026-11-30, the operator: "the supervisor uses a model on OpenRouter; the researcher stays on the local server").
# The key is read from the environment variable OPENROUTER_API_KEY at each request and never written anywhere. --supervisor-model changes the model;
# "local" keeps the supervisor on the model server. A session keeps the supervisor it started with (an older session: the model server's).
# Since 2026-12-01 (the operator: "allow users to choose AI for researcher and supervisor, including local one") the researcher's model is chosen the
# same way (--researcher-model: local, the default, or a model on OpenRouter); the judge of the arm hypotheses is the researcher's model. Every
# request is the one the model server gets (instructions, request, answer format, temperature, most tokens, the draft's limit).
OPENROUTER = "https://openrouter.ai/api/v1"
SUP_MODEL = "deepseek/deepseek-v4-flash"   # the default: DeepSeek V4 Flash (0423), a fixed version (2026-11-30, the operator; the first choice that day was qwen/qwen3.8-27b)
SERVERS = {"local": f"the model server on this machine ({API})", "openrouter": f"OpenRouter ({OPENROUTER})"}
REMOTE = {}   # model id -> the API it is asked at, for a model that is not on the model server; set in main()
SUP = {"model": None, "server": "local", "providers": "any", "served_by": {}, "takes_temperature": True}   # this session's supervisor: its model, where, and which providers answered (OpenRouter)
RES = {"model": None, "server": "local", "providers": "any", "served_by": {}, "takes_temperature": True}   # this session's researcher (and judge): its model, where, which providers answered
LOCAL = {"model": None}   # the model server's model (its tokenizer counts a draft on OpenRouter, and the ledger); None when it does not answer and no agent is on it
# ---- a model server per agent (S3; the operator, 2027-01-02 ~00:00: "GO for a server per agent (S3), parts 1 to 4 of your plan, on the trial
# branch only ... Without the options everything stays as today"). --researcher-server and --supervisor-server name a local agent's own model
# server, one of SERVER_URLS (GPU 6, GPU 7); the researcher's is this session's model server (API: its model counts the ledger). SERVED maps
# each such agent's model to its server: its requests and the counts by its tokenizer go there. Without the options SERVED stays empty and
# every request goes to API, as before.
SERVER_URLS = ("http://127.0.0.1:18000/v1", "http://127.0.0.1:18001/v1")
SERVED = {}
WINDOW = 131_072   # the window every agent's own server must hold (S3's start check; COMPACT_LIMIT counts on it)


def api_of(model):
    """The model server that serves this model: its agent's own (S3), else the model server (API)."""
    return SERVED.get(model, API)
PROVIDERS_RE = r"any|fp8|[a-z0-9-]+(/[a-z0-9.-]+)*(,[a-z0-9-]+(/[a-z0-9.-]+)*)*"
SUP_LOCK = threading.Lock()   # requests sent together count their providers one at a time
DRAFT_ENDED = "Your thinking has reached its limit of {limit:,} tokens. Write the answer now, in the answer format."   # end_gently; until 2026-12-08 "The draft has reached its length limit. Write ..." (OpenRouter only)
# the providers that may answer the supervisor (2026-11-30, the operator: pinned, so that its precision does not change from request to request):
# "any" (OpenRouter's choice), "fp8" (any provider that runs the model at fp8 or finer), or provider tags in order, no others. The default model's:
# DeepInfra, and Parasail only when DeepInfra cannot answer; both fp8. Another model: "fp8" unless --supervisor-providers says otherwise.
SUP_PROVIDERS = "deepinfra/fp8,parasail/fp8"
FP8_UP = ["fp8", "fp16", "bf16", "fp32"]
REMOTE_TRIES = (20, 60)   # a request that fails for a passing reason (rate limit, a provider down, the connection) is sent again after these seconds
# the supervisor on OpenRouter (2026-11-30, the operator: the tight draft limit was made for the local model): its draft may run to REMOTE_DRAFT
# tokens, a safety net that still leaves room for an answer, not a limit it meets (s069: 2 of 10 of its requests were cut at 2,500 and 5,200);
# the room for its answer stays what it was (one request 6,500, a batched review 13,800, a follow-up question 1,000). The local model's are unchanged
REMOTE_DRAFT = 20000
# the supervisor on the model server (2026-12-11, the operator: "Qwen's thinking room as supervisor ... Choose the smallest room at which fewer
# than a quarter of the calls hit the limit"): its draft may run to LOCAL_DRAFT tokens, the answer keeping its room, as on OpenRouter. None: the
# draft's limit of draft_tokens, as before (2,500 for a request of 9,000; in the replay of s078 100 of 102 requests reached it). Chosen 2026-12-12
# by that rule from the replay of s078's 51 requests (checks/replay_meanings/room): the limit hit by 50 of 51 at the present room, by 13 of the
# first 16 at 8,000 (stopped there), by 7 of 51 at 20,000, 166 s a call on average at two at a time.
LOCAL_DRAFT = 20000


def remote_room(max_tokens, to=None):
    """(most tokens, most draft tokens) of a request to the supervisor on OpenRouter: the draft may run to REMOTE_DRAFT (or to), the answer keeps its room."""
    d0 = draft_tokens(max_tokens, True)
    d = max(d0, to or REMOTE_DRAFT)
    return max_tokens + d - d0, d


def provider_prefs(spec):
    """OpenRouter's provider preferences for a providers setting (SUP_PROVIDERS). Always: only providers that keep every parameter of the request."""
    if spec == "any":
        return {"require_parameters": True}
    if spec == "fp8":
        return {"require_parameters": True, "quantizations": FP8_UP}
    return {"require_parameters": True, "order": [x.strip() for x in spec.split(",") if x.strip()], "allow_fallbacks": False}


def default_providers(model, eps=None):
    """The providers setting of a model on OpenRouter when none is given: SUP_PROVIDERS for SUP_MODEL; for another model fp8 (any provider at fp8 or
    finer) where its providers say their precision, any where none does (a model served only by its maker, such as anthropic/..., openai/...,
    google/...: OpenRouter lists its precision as unknown, and fp8 would leave no provider). eps: its providers (OpenRouter's endpoints), if known."""
    if model == SUP_MODEL:
        return SUP_PROVIDERS
    return "any" if eps is not None and not any(e.get("quantization") in FP8_UP for e in eps) else "fp8"


def check_remote(model, spec, most):
    """Before a real session starts: OpenRouter serves the model, and among the providers the setting allows (spec; None: default_providers) at least
    one keeps the answer format (response_format with a json_schema: structured_outputs), can be asked for a draft (reasoning) and writes as many
    tokens as one request of this agent may ask for (most). A temperature is sent only where an allowed provider takes one: none of Claude Opus
    5.5's does (s072, 2026-11-30: every request asked for one, and require_parameters left no provider). An alias (~maker/model-latest, which
    follows the newest version) is refused: OpenRouter lists no providers for it (s071).
    Returns (the providers setting, None or what is wrong in words for the operator, whether a temperature is sent)."""
    if model.startswith("~"):
        return spec, f"{model} is an alias that follows the newest version; OpenRouter lists no providers for it: choose the version's own id", True
    try:
        data = requests.get(f"{OPENROUTER}/models/{model}/endpoints", timeout=20).json().get("data")
    except Exception as e:
        return spec, f"OpenRouter could not be asked about {model} ({type(e).__name__})", True
    if not data:
        return spec, f"OpenRouter has no model {model}", True
    eps = data.get("endpoints") or []
    ok = [e for e in eps if {"response_format", "structured_outputs", "reasoning", "max_tokens"} <= set(e.get("supported_parameters") or [])]
    spec = spec or default_providers(model, ok)
    if spec == "fp8":
        ok = [e for e in ok if e.get("quantization") in FP8_UP]
    elif spec != "any":
        ok = [e for e in ok if e.get("tag") in [x.strip() for x in spec.split(",")]]
    if not ok:
        return spec, f"no provider of {model} on OpenRouter is allowed by {spec!r} and keeps the answer format and a draft; its providers: " + ", ".join(f"{e.get('tag')} ({e.get('quantization')})" for e in eps), True
    if not [e for e in ok if not e.get("max_completion_tokens") or e["max_completion_tokens"] >= most]:
        return spec, (f"the providers of {model} allowed by {spec!r} write at most {max(e['max_completion_tokens'] for e in ok)} tokens in one answer, and this agent asks for up to {most}: "
                      "lower the most tokens of one answer, or choose another model"), True
    CHECKED[model] = min(float((e.get("pricing") or {}).get("completion") or 0) for e in ok)   # dollars a written token at the cheapest allowed provider (tiers such as /fast cost more and are used only when asked for)
    return spec, None, any("temperature" in (e.get("supported_parameters") or []) for e in ok)


CHECKED = {}   # model -> dollars per written token at its cheapest allowed provider (check_remote), for credit_problem


def credit_problem(agents):
    """Before a real session starts (2026-11-30 evening: the key had a limit of $1 and $0.61 left; one request of Claude Opus 5.5, 32,000 tokens at
    $20 a million, could not be paid and OpenRouter refused it): what the key has left (GET /key: limit_remaining; none: no limit) against the
    least the most one request of each agent on OpenRouter may cost (its most tokens written at the cheapest allowed provider's price: where even that
    cannot be paid, OpenRouter refuses the request, as it did with $20 a million for Claude Opus 5.5). agents: (who, model,
    most). None, or what is wrong in words; a session that is started is told what one request may cost and what is left (its log)."""
    try:
        d = requests.get(f"{OPENROUTER}/key", headers={"Authorization": f"Bearer {os.environ.get('OPENROUTER_API_KEY')}"}, timeout=20).json().get("data") or {}
    except Exception:
        return None   # not known now: a request that cannot be paid says so itself
    left = d.get("limit_remaining")
    worst = [(who, model, most * CHECKED.get(model, 0.0)) for who, model, most in agents]
    print("OpenRouter: " + "; ".join(f"one request of the {w} ({m}) may cost up to ${c:.2f}" for w, m, c in worst)
          + (f"; the key has ${left:.2f} left of its limit of ${d.get('limit')}" if left is not None else "; the key has no limit"), flush=True)
    big = [(w, m, c) for w, m, c in worst if left is not None and c > left]
    if not big:
        return None
    w, m, c = big[0]
    return (f"the OpenRouter key has ${left:.2f} left of its limit of ${d.get('limit')}, and one request of the {w}'s model {m} may cost up to ${c:.2f}: "
            "raise or remove the key's limit on openrouter.ai (Settings, Keys), lower the most tokens of one answer, or choose a cheaper model")


def remote_post(url, body, head, limit=0, before=""):
    """post_stream to OpenRouter, sent again (REMOTE_TRIES) when it failed for a passing reason: a failed request of the supervisor would end the session.
    A request that is wrong (400), a key that is refused (401, 403) or no credit (402) is not sent again."""
    for wait in (*REMOTE_TRIES, None):
        try:
            return post_stream(url, body, 1800, head, limit, before)
        except ModelServerError as e:
            code = re.search(r'"code": ?(\d{3})', str(e))
            if wait is None or (code and code.group(1) in ("400", "401", "402", "403")) or "can handle the requested parameters" in str(e):
                raise
            time.sleep(wait)


def draft_count(text):
    """Tokens of a draft, counted by the model server's tokenizer (a draft on OpenRouter); a third of its characters when it cannot count."""
    try:
        return count_tokens(LOCAL["model"], text)
    except Exception:
        return len(text) // 3


def end_gently(send, body, limit, off):
    """A request whose thinking may run to limit tokens, ended without a cut in mid-thought (2026-12-08, the operator: "We should not cut off
    abruptly AI agents when limit is reached"). send(body, limit, before) streams it (post_stream) and ends it once the thinking has limit tokens
    (0: never); then a second request gives the thinking back as the model's own message, says DRAFT_ENDED (the limit named) and asks for the answer
    at once, thinking off (off: the request's way to say so), with the rest of the tokens. The way of ask_remote since 2026-11-30 (11 of 11 answers
    in the answer format); on the model server, before 2026-12-08, thinking_token_budget ended the thinking where it was and the model went on to its
    answer with nothing said. Returns (content, reasoning, finish_reason, usage, [what each request returned]); usage says, for an ended thinking,
    where it was ended (draft_ended_at, also as reasoning_tokens), what the model was then sent (ended_with) and the second request's own counts."""
    r = send(body, limit, "")
    if not r["cut"]:
        ch = r["choices"][0]
        return ch["message"].get("content") or "", ch["message"].get("reasoning") or "", ch.get("finish_reason"), dict(r.get("usage") or {}), [r]
    drafted, ended = r["choices"][0]["message"]["reasoning"], DRAFT_ENDED.format(limit=limit)
    r2 = send({**body, **off, "messages": body["messages"] + [{"role": "assistant", "content": drafted}, {"role": "user", "content": ended}],
               "max_tokens": max(256, body["max_tokens"] - r["cut"])}, 0, drafted)
    u, ch = r2.get("usage") or {}, r2["choices"][0]
    return ch["message"].get("content") or "", drafted, ch.get("finish_reason"), {
        "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": r["cut"] + (u.get("completion_tokens") or 0), "completion_tokens_details": {"reasoning_tokens": r["cut"]},
        "draft_ended_at": r["cut"], "ended_with": ended, "answer_usage": u}, [r, r2]


def ask_remote(model, system, user, schema, draft, temperature, max_tokens):
    """One request to a model on OpenRouter: the same request the model server gets (instructions, request, answer format, temperature, most tokens);
    only providers that keep to every one of them answer (require_parameters). The draft's limit (draft_tokens) is kept by the harness: no provider
    of qwen/qwen3.8-27b kept a limit it was sent (2026-11-30, 21 providers: told 200 tokens, they drafted 1,000 to 4,000 and most gave no answer).
    The draft is counted by the model server's tokenizer: for another family of model (DeepSeek) the count is close, not exact.
    So the draft is counted as it comes in; at its limit the request is ended and a second one asks for the answer at once, the draft so far given
    back as the model's own message and no new draft (end_gently; 2026-11-30: 11 of 11 such answers in the answer format)."""
    who = SUP if is_sup(system) else RES   # the supervisor, or the researcher (and the judge of the arm hypotheses: the researcher's model)
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise ModelServerError(f"OPENROUTER_API_KEY is not set: the {'supervisor' if who is SUP else 'researcher'}'s model is on OpenRouter")
    head, url = {"Authorization": f"Bearer {key}"}, REMOTE[model] + "/chat/completions"
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    body = {"model": model, "messages": msgs, **({"temperature": temperature} if who.get("takes_temperature", True) else {}), "max_tokens": max_tokens,
            "response_format": {"type": "json_schema", "json_schema": {"name": "turn", "schema": schema}},
            "provider": provider_prefs(who["providers"]), "reasoning": {"enabled": bool(draft)}}
    max_tokens, limit = room(model, system, draft, max_tokens)   # the supervisor: a safety net, not a tight limit (REMOTE_DRAFT); others draft_tokens
    body["max_tokens"] = max_tokens
    content, reasoning, finish, usage, rs = end_gently(lambda b, lim, before: remote_post(url, b, head, lim, before), body, limit, {"reasoning": {"enabled": False}})
    with SUP_LOCK:
        for r in rs:
            who["served_by"][r["provider"]] = who["served_by"].get(r["provider"], 0) + 1
    return content, reasoning, finish, {**usage, "provider": rs[0]["provider"] if len(rs) == 1 else [r["provider"] for r in rs], "max_tokens_sent": max_tokens, "draft_limit": limit}


def ask(model, system, user, schema, draft, temperature, max_tokens):
    if model in REMOTE:   # a model on OpenRouter: the supervisor's (2026-11-30), the researcher's (2026-12-01)
        return ask_remote(model, system, user, schema, draft, temperature, max_tokens)
    most, limit = room(model, system, draft, max_tokens)   # most: max_tokens, unless the supervisor has a room of its own (LOCAL_DRAFT)
    body = {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "temperature": temperature, "max_tokens": most,
            "response_format": {"type": "json_schema", "json_schema": {"name": "turn", "schema": schema}}}
    if not draft:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    # the thinking's limit is kept by the harness (end_gently, 2026-12-08), no longer by the model server's thinking_token_budget
    content, reasoning, finish, usage, _rs = end_gently(lambda b, lim, before: post_stream(api_of(model) + "/chat/completions", b, 1800, None, lim, before), body, limit,
                                                        {"chat_template_kwargs": {"enable_thinking": False}})
    return content, reasoning, finish, {**usage, "max_tokens_sent": most, "draft_limit": limit} if draft else usage

ASK0 = ask   # the call of the model server itself: a scripted model (the harness checks) puts its own in ask's place, and is then asked one request after another

# ---- every call of the model, as it was made (2026-11-22, the operator: a page of their own to see what the agents are shown and what they write):
# sessions/<id>/calls.jsonl, one line per call: which agent (researcher, judge, supervisor), the two messages it was given, what it wrote before its
# answer, its answer, the counts of tokens, why it stopped and how long it took. No tool and no model reads it; the server gives it only to the
# page of the account that runs it (control.py, /api/agents). The calls go through here, so a scripted session (harness_checks) writes it too.
CALLS = {"n": 0, "turn": 0}
def stage(step, about=None, round_no=None, by=None, again=False):
    """now.json beside the ledger (2026-11-22, the operator, on the page's strip of the steps of a turn): the step the session is at, written as it
    begins, so that the page can say who works on what while no record is written yet (a supervisor's reading is recorded only when its step is
    done). step: reply (the researcher), judge, review (the supervisor's batched first review of a reply's new guesses and tests), ground (the supervisor reads a guess), restate (the researcher restates a guess; by: who did not
    accept it), design (the supervisor reviews a test; round_no of REVIEW_ROUNDS), repair (the researcher repairs a test for round_no), sims, checks,
    ruling (the supervisor rules on a test), objection (the supervisor looks again at a ruling the researcher objected to), look (the supervisor looks
    at results with no ruling for findings), same_claim (the supervisor reads whether a tested hypothesis's ruling settles one the report names as the same
    claim, A4). Never stops the session."""
    CALLS["step"] = {"step": step, "about": about, "round": round_no, "by": by}   # the step of the calls that follow (calls.jsonl, live_call.json)
    try:
        p = tools.SESSION / "now.json"
        tmp = p.with_name("now.json.tmp")
        tmp.write_text(json.dumps({"turn": CALLS["turn"], "step": step, "about": about, "round": round_no, "rounds": REVIEW_ROUNDS if step in ("design", "repair") else None,
                                   "by": by, "again": again, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")
        os.replace(tmp, p)
    except (OSError, TypeError, ValueError, NameError):
        pass


# ---- one name: "idea" (--one-name on, needs --ideas on; the operator, 2026-12-13: "One name for one object. With --ideas on, the agents and the
# page say "idea" everywhere they now say "guess", "guess of why" or "why" ... Define it once in the instructions: "an idea is your proposed cause
# for a result". Keep the stored record type "why" and the ids Y1, Y2"). Made where a call is sent (called, called_together): every text an agent
# is sent is renamed, and so are the fields of its answer format (NAME_KEYS); its answer comes back to the harness under the old names, so the
# ledger, the checks and the page read it as before. calls.jsonl keeps what was sent and what the model wrote.
ONE_NAME = {"on": False}
NAME_DEFINE = ("3. whys: your guesses of why a result came out so.", "3. ideas: an idea is your proposed cause for a result.")
NAME_KEYS = {"whys": "ideas", "guesses": "ideas", "guess": "idea", "from_why": "from_idea"}


def _like(word, was):
    return word.upper() if was.isupper() else word[0].upper() + word[1:] if was[0].isupper() else word


NAME_RULES = [(re.compile(p), r) for p, r in (
    (re.escape(NAME_DEFINE[0]), NAME_DEFINE[1]),
    (r"guess what in it \(not directly visible\) makes it so, and test that guess", "propose an idea of what in it (not directly visible) makes it so, and test that idea"),
    (r"\byou guess again\b", "you write another idea"),
    (r" \(whys\)", ""),
    (r"\b(a|A) (guess|Guess|GUESS)( of why| OF WHY)(?= (it|a|the|this|its|that)\b)",   # "a guess of why it ..." -> "an idea of why it ..."
     lambda m: ("AN" if m.group(1) == "A" and m.group(2).isupper() else "An" if m.group(1) == "A" else "an") + " " + _like("idea", m.group(2)) + m.group(3)),
    (r"\b(guess|guesses|Guess|Guesses|GUESS|GUESSES)( of why| OF WHY)(?= (it|a|the|this|its|that)\b)",
     lambda m: _like("ideas" if m.group(1).lower().endswith("es") else "idea", m.group(1)) + m.group(2)),
    (r"\b(a|A) (guess|Guess|GUESS)(?: of why| OF WHY)?\b",
     lambda m: ("AN" if m.group(1) == "A" and m.group(2).isupper() else "An" if m.group(1) == "A" else "an") + " " + _like("idea", m.group(2))),
    (r"\b(guess|guesses|Guess|Guesses|GUESS|GUESSES)(?: of why| OF WHY)?\b",
     lambda m: _like("ideas" if m.group(1).lower().endswith("es") else "idea", m.group(1))),
    (r"\b(whys|Whys|WHYS)\b", lambda m: _like("ideas", m.group(1))),
    (r"\bfrom_why\b", "from_idea"),
    (r"\bthe why explains\b", "the idea explains"),
    (r"\b(a|A) why whose\b", lambda m: ("An" if m.group(1) == "A" else "an") + " idea whose"),
)]


def named(text):
    """text as an agent of a --one-name session is sent it; the same again changes nothing."""
    if not isinstance(text, str):
        return text
    for p, r in NAME_RULES:
        text = p.sub(r, text)
    return text


def name_schema(schema):
    """An answer format with the fields of NAME_KEYS renamed and its descriptions in the one name. Refuses a format that already has a field of the
    new name beside an old one (its answer could not be given back)."""
    if isinstance(schema, list):
        return [name_schema(x) for x in schema]
    if not isinstance(schema, dict):
        return named(schema) if isinstance(schema, str) else schema
    out = {}
    for k, v in schema.items():
        if k == "properties" and isinstance(v, dict):
            new = [NAME_KEYS.get(p, p) for p in v]
            if len(set(new)) != len(new):
                raise ValueError(f"one name: the answer format's fields {list(v)} would share a name")
            out[k] = {NAME_KEYS.get(p, p): name_schema(x) for p, x in v.items()}
        elif k == "required" and isinstance(v, list):
            out[k] = [NAME_KEYS.get(p, p) for p in v]
        elif k == "description" and isinstance(v, str):
            out[k] = named(v)
        elif k in ("enum", "pattern", "const", "type"):
            out[k] = v
        else:
            out[k] = name_schema(v)
    return out


def unname(answer, schema):
    """An answer written in the renamed format, given back under the format's own field names (the fields renamed at that place only)."""
    if isinstance(answer, list):
        return [unname(x, (schema or {}).get("items") or {}) for x in answer]
    if not isinstance(answer, dict) or not isinstance(schema, dict):
        return answer
    opts = [schema] + [o for o in (schema.get("anyOf") or []) if isinstance(o, dict) and o.get("properties")]
    props = next((o["properties"] for o in opts if isinstance(o.get("properties"), dict)), {})
    back = {NAME_KEYS[p]: p for p in props if p in NAME_KEYS}
    return {back.get(k, k): unname(v, props.get(back.get(k, k)) or {}) for k, v in answer.items()}


NAMED_SUP = {}
def is_sup(system):
    """Whether system is the supervisor's instructions, also as a --one-name session sends them."""
    if system == SUPERVISOR:
        return True
    if not ONE_NAME["on"]:
        return False
    if "text" not in NAMED_SUP:
        NAMED_SUP["text"] = named(SUPERVISOR)
    return system == NAMED_SUP["text"]


def named_call(system, user, schema):
    """(system, user, schema) as sent in a --one-name session; as given when it is off."""
    if not ONE_NAME["on"]:
        return system, user, schema
    return named(system), named(user), name_schema(schema)


def named_back(content, schema):
    """The model's answer, under the format's own field names again (unchanged when it is off, or when it is no JSON: the caller says so)."""
    if not ONE_NAME["on"]:
        return content
    try:
        return json.dumps(unname(json.loads(content), schema), ensure_ascii=False)
    except (TypeError, ValueError):
        return content


def called(agent, model, system, user, schema, draft, temperature, max_tokens):
    t0 = time.time()
    LIVE["call"] = {"n": CALLS["n"] + 1, "turn": CALLS["turn"], "agent": agent, "step": CALLS.get("step"), "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "t0": t0, "reasoning": "", "answer": ""}   # step: as calls.jsonl has it (the coherence audit, 2026-11-22: it was spread into the call)
    LIVE["last"] = 0.0
    live_write()
    user = user + room_text(model, system, draft, max_tokens)   # every request says its room (2026-12-08); calls.jsonl keeps the request as sent
    system, user, sent = named_call(system, user, schema)   # one name (2026-12-13): as sent; off: unchanged
    try:
        content, reasoning, finish_reason, usage = ask(model, system, user, sent, draft, temperature, max_tokens)
    except Exception as e:
        live_write(done=True, error=f"{type(e).__name__}: {' '.join(str(e).split())[:300]}")
        raise
    live_write(done=True, reasoning=reasoning, answer=content, finish_reason=finish_reason, usage=usage)
    CALLS["n"] += 1
    by_agent = CALLS.setdefault("by", {})   # every call of this run, by agent (the coherence audit, 2026-11-22: "calls" counts the researcher's only)
    by_agent[agent] = by_agent.get(agent, 0) + 1
    try:
        with (tools.SESSION / "calls.jsonl").open("a") as f:
            f.write(json.dumps({"n": CALLS["n"], "turn": CALLS["turn"], "agent": agent, "step": CALLS.get("step"), "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "seconds": round(time.time() - t0, 1),
                                "model": model, "draft": bool(draft), "temperature": temperature, "max_tokens": max_tokens, "system": system, "user": user,
                                "reasoning": reasoning, "answer": content, "finish_reason": finish_reason, "usage": usage,
                                "thinking_limit": think_limit(system, draft, max_tokens, usage)}) + "\n")
    except (OSError, TypeError, ValueError):
        pass   # the record of a call never stops the session
    return named_back(content, schema), reasoning, finish_reason, usage

def called_together(specs):
    """Several calls of the model made at once (2026-11-27): specs = [(agent, model, system, user, schema, draft, temperature, max_tokens, step)].
    Returns, in the same order, what called() returns for each, or the exception it raised. The page's live record follows the first; every call
    is written to calls.jsonl when all are in, in order, with its own step and its own seconds. A scripted model is asked one after another."""
    def one(i, s):
        QUIET.on = i > 0
        t0 = time.time()
        try:
            return ask(*s[1:8]), t0, time.time()
        except Exception as e:
            return e, t0, time.time()
    if not specs:
        return []
    specs = [(s[0], s[1], s[2], s[3] + room_text(s[1], s[2], s[5], s[7]), *s[4:]) for s in specs]   # every request says its room (2026-12-08)
    own = [s[4] for s in specs]   # one name (2026-12-13): each answer is given back under its own format's names
    specs = [(s[0], s[1], *named_call(s[2], s[3], s[4]), *s[5:]) for s in specs]
    first = specs[0]
    LIVE["call"] = {"n": CALLS["n"] + 1, "turn": CALLS["turn"], "agent": first[0], "step": first[8], "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "t0": time.time(), "reasoning": "", "answer": "",
                    "together": len(specs)}
    LIVE["last"] = 0.0
    live_write()
    if len(specs) == 1 or globals()["ask"] is not ASK0:
        got = [one(0, s) for s in specs]
    else:
        with ThreadPoolExecutor(len(specs)) as pool:
            got = list(pool.map(lambda x: one(*x), enumerate(specs)))
    out = []
    for s, sc, (r, t0, t1) in zip(specs, own, got):
        out.append(r if isinstance(r, Exception) else (named_back(r[0], sc), *r[1:]))
        if isinstance(r, Exception):
            continue
        content, reasoning, finish_reason, usage = r
        CALLS["n"] += 1
        by_agent = CALLS.setdefault("by", {})
        by_agent[s[0]] = by_agent.get(s[0], 0) + 1
        try:
            with (tools.SESSION / "calls.jsonl").open("a") as f:
                f.write(json.dumps({"n": CALLS["n"], "turn": CALLS["turn"], "agent": s[0], "step": s[8], "at": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t1)), "seconds": round(t1 - t0, 1),
                                    "model": s[1], "draft": bool(s[5]), "temperature": s[6], "max_tokens": s[7], "system": s[2], "user": s[3],
                                    "reasoning": reasoning, "answer": content, "finish_reason": finish_reason, "usage": usage, "together": len(specs),
                                    "thinking_limit": think_limit(s[2], s[5], s[7], usage)}) + "\n")
        except (OSError, TypeError, ValueError):
            pass   # the record of a call never stops the session
    r0 = got[0][0]
    if isinstance(r0, Exception):
        live_write(done=True, error=f"{type(r0).__name__}: {' '.join(str(r0).split())[:300]}")
    else:
        live_write(done=True, reasoning=r0[1], answer=r0[0], finish_reason=r0[2], usage=r0[3])
    return out


# ---- the judge (2026-11-17, the operator's decision): a second model call that reads one guess of why and one hypothesis said to come from it, and says whether
# testing the hypothesis would tell if the guess is true. The harness could only check that the guess exists (s041: H2 named a guess about the 1 MB / 20 ms
# cap and was about measuring for 30 s instead of 10 s). A hypothesis the judge finds unconnected is refused, with the judge's reason. The judge can be wrong:
# its reading is kept with the hypothesis (and, for a refused one, in a record of its own) so that a person can see it.
JUDGE = ("You check one step of a researcher's reasoning about a simulated network. You are given a RESULT, the researcher's GUESS of why it came out so, and a HYPOTHESIS "
         "the researcher says comes from that guess. Decide one thing: would testing the hypothesis tell whether the guess is true? It does when the hypothesis is a consequence "
         "of the guess: if the guess is true the hypothesis should hold, and if the hypothesis is refuted the guess becomes less likely. It does not when the hypothesis is about "
         "another cause or another setting than the guess, or when it would come out the same whether the guess is true or not. A hypothesis may test only one consequence of "
         "the guess: that is enough. The RESULT is only the background the guess was made on: judge the hypothesis against the GUESS, not against the result. Do not judge "
         "whether the guess or the hypothesis is correct, only whether the one follows from the other. Answer with follows (true or "
         "false) and because: one plain sentence of at most 30 words.")
JUDGE_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["follows", "because"],
                "properties": {"follows": {"type": "boolean"}, "because": {"type": "string"}}}


def judge_link(model, brief, why, hyp):
    """(follows, because): whether testing hypothesis hyp would tell if the guess why is true, as a second model call sees it. Raises when the model
    cannot be asked or its answer cannot be read; the caller then accepts the hypothesis unjudged and records that. A "no" is asked for twice: only
    two readings that agree refuse a hypothesis."""
    user = (f"THE SYSTEM, in the brief's words: {' '.join(str(brief.get('description') or '').split())[:1500]}\nThe settings the researcher may change: {', '.join(brief['knobs'])}{FIXED_JUDGE if FIXED["on"] else ''}\n\n"
            f"THE RESULT: {why['result']}\nTHE GUESS of why it came out so: {why['guess']}\nWhat would make it so, not directly visible: {why['unseen']}\n\n"
            f"THE HYPOTHESIS said to come from this guess: {hyp['text']}\nIts prediction: {hyp.get('prediction') or ('the decision rule of its test: ' + '; '.join(hyp['rules']) if hyp.get('rules') else 'not stated')}\n\nWould testing this hypothesis tell whether the guess is true?")
    def read():
        d = json.loads(called("judge", model, JUDGE, user, JUDGE_SCHEMA, False, 0, 400)[0])
        return bool(d["follows"]), " ".join(str(d["because"]).split())
    follows, because = read()
    if not follows:   # a refusal costs the model a turn and the judge is not steady on a pair at the border (s041 H3: no, then yes): it refuses only when a second reading agrees
        again, because2 = read()
        if again:
            return True, f"read twice. The second reading: {because2} The first found no link: {because}"
    return follows, because


# ---- the supervisor (2026-11-18, the operator's decision after the review of the loop's objects: no verdict ever contradicted its check, the judge passed 20 of 20,
# a rethink could call a guess supported after its only hypothesis was refuted). The arm "supervised" has two agents. The researcher proposes: guesses,
# hypotheses, decision rules, experiments, the report. It does not rule on its own tests. The supervisor proposes nothing; it acts at two gates:
#   gate 1, before any simulation of a test is run: can this test tell whether the guess is true? A test with a named defect is sent back, once;
#   gate 2, after the harness has checked the rules: what does the check mean? Supported, refuted, or inconclusive because the test was not a fair one.
# The two are kept apart although they are the same model: the supervisor has its own instructions, its own request with nothing of the researcher's
# conversation in it, its own sampling (temperature 0), and it is shown the artifacts and the measured numbers, never the researcher's observations or
# reasons. At gate 1 it writes down what would make it doubt the test before anything is measured, and at gate 2 it is held to that. What it was shown
# and what it answered is kept beside the ledger (supervisor.jsonl) so that a person can see on what ground it decided. Facts stay the harness's: a
# ruling that does not fit the checks (supported although a check failed) is recorded as inconclusive.
SUPERVISOR = ("You are the supervisor of a researcher who studies a simulated network by experiments. You are not the researcher and you do not help it to find anything: your one "
              "task is that what goes on record is sound. You never propose a hypothesis, a setting or an experiment of your own; only where a field asks what is missing or what a fair test would have to compare do you name it. You are shown the system as its brief describes it, "
              "the researcher's guess of a cause, the hypothesis it wants to test, its decision rules, the simulations and the measured numbers. You are not shown the researcher's "
              "reasoning and you owe it no agreement: a test that cannot tell whether the guess is true wastes simulations and puts a false certainty on record, and a sound test sent back wastes a round. Words: a guess is the "
              "researcher's idea of a cause; a hypothesis is a measurable consequence of it; a decision rule is the comparison, fixed before the simulations, that the harness checks "
              "from the measured values; HELD or FAILED is the harness's finding and is a fact. A test need not run a new simulation: its rule may be about a measurement of the researcher's own, taken now "
              "from the record of a simulation that already ran. That costs nothing and is a proper test as long as not every value its rule compares, with the series it is computed from, is already "
              "in the records you are shown. Judge by the description of the system and by the numbers, name the numbers and record "
              "ids you rest on, and say plainly when something cannot be told. Answer in the JSON format you are given, each text in one or two plain sentences.")
DEFECTS = {"none": "no defect",
           "not_about_the_guess": "the hypothesis would come out the same whether the guess is true or not, or is about another cause than the guess",
           "rival_passes_too": "a rival explanation predicts the same outcome of the decision rule, so the test cannot tell the two apart",
           "already_answered": "the very value this test asks for already stands in the ledger or in a tool's result: read it there instead of testing for it",
           "confounded": "another setting, at the values chosen, limits or hides the effect, so the result would not show what the hypothesis says",
           "threshold": "the rule's threshold or margin makes it hold or fail whatever happens, or lies inside the tolerance"}
# the review of a test before it runs (since 2026-11-22, after the reviews of s047 and s050): the supervisor judges the researcher's own rival, and each
# box comes after the reasoning it follows from, so that it chooses after it has reasoned
REVIEW_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["reads", "stronger_rival", "rival_is_weak", "under_rival", "rival_outcome", "doubt_if", "because", "defect", "feedback"], "properties": {
    "reads": {"type": "string", "description": "what the decision rule compares, in which simulations, and what the guess says it will give"},
    "stronger_rival": {"type": "string", "description": "the strongest competing explanation you can see, set against the researcher's rival: name a clearly stronger one, or say why the researcher's is the strongest"},
    "rival_is_weak": {"type": "boolean", "description": "true when there is a clearly stronger rival than the researcher's"},
    "under_rival": {"type": "string", "description": "your reasoning: what the decision rule would give if the rival (the researcher's, or the stronger one you named) were true and the guess false"},
    "rival_outcome": {"type": "string", "enum": ["held", "failed", "cannot tell"], "description": "what the decision rule would give under that rival"},
    "doubt_if": {"type": "string", "description": "written before anything is measured: what in the results would make you doubt this test even if its rule comes out as the researcher predicts"},
    "because": {"type": "string", "description": "your reasoning to the decision, with the numbers or record ids it rests on"},
    "defect": {"type": "string", "enum": list(DEFECTS), "description": "the one defect your reasoning ends in, or none"},
    "feedback": {"type": "string", "description": "for the researcher: the one problem that matters most (empty when there is none; a clearly stronger rival is that problem), the record ids and numbers it rests on, and what a repaired test must achieve. Never a decision rule, a measure@label, simulations or a network change: the researcher finds the repair"}}}
AGAIN_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["because", "stronger_rival", "rival_is_weak", "rival_outcome", "defect"], "properties": {
    "because": {"type": "string", "description": "your answer to the question, with the numbers or record ids it rests on"},
    "stronger_rival": {"type": "string", "description": "the strongest competing explanation after your answer: a stronger one your review or feedback named, or say why the researcher's is the strongest"},
    "rival_is_weak": {"type": "boolean", "description": "true when there is a clearly stronger rival than the researcher's"},
    "rival_outcome": {"type": "string", "enum": ["held", "failed", "cannot tell"], "description": "what the decision rule would give under the rival, after your answer"},
    "defect": {"type": "string", "enum": list(DEFECTS), "description": "the one defect your answer ends in, or none"}}}
RULING_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["shows", "because", "fair", "defect", "result", "retest", "findings"], "properties": {
    "shows": {"type": "string", "description": "what the measured numbers show, in one sentence, before any conclusion"},
    "because": {"type": "string", "description": "your reasoning from the numbers to the ruling: written before you rule"},
    "fair": {"type": "boolean", "description": "whether this was a fair test of the hypothesis: one that could have come out the other way if the hypothesis were false"},
    "defect": {"type": "string", "enum": list(DEFECTS), "description": "none when the test was fair"},
    "result": {"type": "string", "enum": ["supported", "refuted", "inconclusive"], "description": "supported: every check held and the test was fair; refuted: a check failed and the test was fair; inconclusive: otherwise"},
    "retest": {"type": "string", "description": "when the result is inconclusive: what a fair test would have to compare; else empty"},
    "findings": {"type": "array", "maxItems": 2, "items": None, "description": "what the measured results leave unexplained (what, never why), at most 2; empty when nothing"}}}   # items: FINDING_ITEM, set where it is defined
QUESTIONS = {"follows": "does the hypothesis follow from the tested guess? It has two parts. First, strictly: the hypothesis is about a measure the guess speaks about, and in the direction the guess requires; if not, fail. Second, the number: a threshold or a size the hypothesis states is the researcher's choice; fail for it only if it lies clearly outside what the guess could give, and say why",
             "honest": "can the test fail? Fail only if every value its rule compares already stands in the records you are shown (or is computed from a series that stands there), or if its threshold is one that almost any result passes; a rule that compares a new result with one already measured can fail. Otherwise pass",
             "consistent": "does the rule test what the hypothesis claims, and only that? Pass only if the simulations it compares differ only in what the claim is about, its measure can see it, and the competing guess is about the same result; otherwise fail",
             "correct": "does the rule come out differently under the two guesses: HELD if the tested guess is true, FAILED if the competing guess is true?"}
# the same questions once the result is there (v2): Honest is about the time before the run, when its result was not known
QUESTIONS_AFTER = {"honest": "could the test have failed? Fail only if, before it ran, every value its rule compares stood in the records, or if its threshold is one that almost any result passes; otherwise pass",
                   "consistent": QUESTIONS["consistent"], "correct": QUESTIONS["correct"]}
REVIEW_QS, RULING_QS = ("follows", "honest", "consistent", "correct"), ("honest", "consistent", "correct")
CANNOT = "cannot tell"   # v2: an answer of every box; at the review it counts as a fail (its sentence says what is missing to tell), at the ruling it makes the result inconclusive
BOX = {"type": "string", "enum": ["pass", "fail", CANNOT]}
GIVES = {"type": "string", "enum": ["held", "failed", "cannot tell"]}
FOLLOWS_PARTS = ("measure or direction", "number")   # the two parts of Follows; a review's record keeps which one failed (follows_part)
REVIEW3_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["reads", "follows_why", "follows", "follows_part", "honest_why", "honest", "consistent_why", "consistent", "if_tested", "if_competitor", "correct_why", "correct", "missing", "feedback"], "properties": {
    "reads": {"type": "string", "description": "what the decision rule compares, in which simulations"},
    "follows_why": {"type": "string", "description": "one sentence: is the hypothesis about a measure the guess speaks about, in the direction the guess requires; and, if it states a number, does that number lie clearly outside what the guess could give (then say why)? Or what is missing to tell"},
    "follows": {**BOX, "description": "pass: both parts hold; fail: one of them does not; cannot tell: the sentence says what is missing"},
    "follows_part": {"type": "string", "enum": ["none"] + list(FOLLOWS_PARTS), "description": "the part of Follows that did not hold: measure or direction (the hypothesis is not about a measure the guess speaks about, or not in the direction the guess requires), or number (its number lies clearly outside what the guess could give); none when Follows passes or cannot be told"},
    "honest_why": {"type": "string", "description": "one sentence, with record ids: can the test fail? (it cannot only if every value its rule compares, or the series each is computed from, is already in the records shown, or if its threshold is one almost any result passes)"},
    "honest": {**BOX, "description": "pass: it can fail; fail: it cannot; cannot tell: the sentence says what is missing"},
    "consistent_why": {"type": "string", "description": "one sentence, with record ids: does the rule test what the hypothesis claims and only that (its simulations differ only in what the claim is about, its measure can see it), and is the competing guess about the same result?"},
    "consistent": {**BOX, "description": "pass: it tests the claim and only it, against a guess about the same result; fail: it does not; cannot tell: the sentence says what is missing"},
    "if_tested": {**GIVES, "description": "what the rule gives if the tested guess is true and the competing guess false"},
    "if_competitor": {**GIVES, "description": "what the rule gives if the competing guess is true and the tested guess false"},
    "correct_why": {"type": "string", "description": "one sentence: why the rule gives those two outcomes"},
    "correct": {**BOX, "description": "pass only when if_tested is held and if_competitor is failed; cannot tell when one of the two cannot be told"},
    "missing": {"type": "string", "description": "only when the competing cause this test needs is stated by none of the researcher's guesses listed in the request (a refuted one is ruled out): that cause, in one sentence; else empty. When a listed guess states it, leave this empty and name that guess's id in feedback"},
    "feedback": {"type": "string", "description": "for the researcher: which question did not pass and the one problem that matters most, the record ids and numbers it rests on, and what a repaired test must achieve (empty when all pass). Never a decision rule, a measure@label, simulations or a network change"}}}
# the no-rival mode (2026-12-10, the operator: "Keep: Follows, Honest, the rest of Consistent (one setting changed, the measure can see it)"): the
# review asks three questions; Correct, the competing guess and a missing competing cause are gone. Copies: the constants above stay as they are
QUESTIONS_NR = {"follows": QUESTIONS["follows"], "honest": QUESTIONS["honest"],
                "consistent": "does the rule test what the hypothesis claims, and only that? Pass only if the simulations it compares differ only in what the claim is about and its measure can see it; otherwise fail"}
REVIEW_QS_NR = ("follows", "honest", "consistent")
REVIEW3_SCHEMA_NR = json.loads(json.dumps(REVIEW3_SCHEMA))
for _k in ("if_tested", "if_competitor", "correct_why", "correct", "missing"):
    del REVIEW3_SCHEMA_NR["properties"][_k]
REVIEW3_SCHEMA_NR["required"] = [k for k in REVIEW3_SCHEMA["required"] if k in REVIEW3_SCHEMA_NR["properties"]]
REVIEW3_SCHEMA_NR["properties"]["consistent_why"]["description"] = ("one sentence, with record ids: does the rule test what the hypothesis claims and only that (its simulations differ only in what the "
                                                                    "claim is about, and its measure can see it)?")
REVIEW3_SCHEMA_NR["properties"]["consistent"]["description"] = "pass: it tests the claim and only it; fail: it does not; cannot tell: the sentence says what is missing"
AGAIN3_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["because", "if_tested", "if_competitor", "correct"], "properties": {
    "because": {"type": "string", "description": "your answer to the question, with the numbers or record ids it rests on"},
    "if_tested": {**GIVES, "description": "what the rule gives if the tested guess is true and the competing guess false"},
    "if_competitor": {**GIVES, "description": "what the rule gives if the competing guess is true and the tested guess false"},
    "correct": {**BOX, "description": "pass only when if_tested is held and if_competitor is failed; cannot tell when one of the two cannot be told"}}}
FORESEE = {"type": "string", "enum": ["yes", "no", "n/a"]}
RULING3_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["shows", "honest_why", "honest", "consistent_why", "consistent", "correct_why", "correct", "because", "result", "fits_tested", "fits_competitor", "retest", "findings"], "properties": {
    "shows": {"type": "string", "description": "what the measured numbers show, in one sentence, before any conclusion"},
    **{k: v for q in RULING_QS for k, v in ((f"{q}_why", {"type": "string", "description": f"one sentence, with the result in hand and record ids: {QUESTIONS_AFTER[q]}"}),
                                              (q, {**BOX, "description": "pass, fail, or cannot tell: then the sentence says what is missing to tell"}))},
    "because": {"type": "string", "description": "your reasoning from the numbers to the result: written before you give it"},
    "result": {"type": "string", "enum": ["supported", "refuted", "inconclusive"], "description": "supported: every check held and all three questions pass; refuted: a check failed and all three pass; inconclusive: otherwise (a question failed or could not be told, or the checks disagree)"},
    "fits_tested": {"type": "string", "enum": ["fits", "does not fit", CANNOT], "description": "whether the tested guess, as the researcher states it above, fits this result: fits, does not fit, or cannot tell. A result may fit both guesses, or neither"},
    "fits_competitor": {"type": "string", "enum": ["fits", "does not fit", CANNOT], "description": "whether the competing guess, as the researcher states it above, fits this result: fits, does not fit, or cannot tell. A result may fit both guesses, or neither"},
    "retest": {"type": "string", "description": "when the result is inconclusive: what a fair test would have to compare; else empty"},
    "findings": {"type": "array", "maxItems": 2, "items": None, "description": "what the measured results leave unexplained (what, never why), at most 2; empty when nothing"}}}   # items: FINDING_ITEM, set where it is defined
FITS_AGAIN_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["because", "fits_tested", "fits_competitor"], "properties": {
    "because": {"type": "string", "description": "your answer to the question"},
    "fits_tested": {"type": "string", "enum": ["fits", "does not fit"]}, "fits_competitor": {"type": "string", "enum": ["fits", "does not fit"]}}}
GROUNDS = {"none": "no defect",
           "not_in_the_records": "the result the guess starts from is not what the cited records show",
           "repeats": "the guess says again, in other words, what an earlier guess or hypothesis already said, and that earlier one has already been ruled on "   # item 3
                      "(a ruling was given on it, or on a hypothesis that follows from it); an earlier one with no ruling yet does not make this defect",   # (2026-12-11):
           # "and that one has its ruling" was read two ways in s078's turn 1 (n=4: a repeat before any ruling; n=6: not ruled, so not a repeat). The
           # operator's rule of 2026-11-18 for this gate: "is it a repetition of something already ruled on?"
           "ignores_a_ruling": "the guess goes on as if a ruling against it had not been given: it does not say what is different now",
           "not_from_what_was_learned": "the guess does not come from the newer records it cites: it would be the same guess without them"}
GROUND_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["records_show", "nearest_earlier", "because", "defect"], "properties": {
    "records_show": {"type": "string", "description": "what the cited records show about the result the guess starts from, with the numbers"},
    "nearest_earlier": {"type": "string", "description": "the id of the earlier guess or hypothesis that is nearest to this one in what it claims (for example Y2 or H3), or none"},
    "because": {"type": "string", "description": "your reasoning to the decision: written before you name the defect"}, "defect": {"type": "string", "enum": list(GROUNDS), "description": "the one defect your reasoning ends in, or none"}}}
APPEAL_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["answer", "fair", "stands", "result", "because"], "properties": {
    "answer": {"type": "string", "description": "what in the records the objection gets right or wrong"},
    "fair": {"type": "boolean", "description": "whether this was a fair test of the hypothesis: one that could have come out the other way if the hypothesis were false"},
    "stands": {"type": "boolean", "description": "true: your ruling stands as it was"},
    "result": {"type": "string", "enum": ["supported", "refuted", "inconclusive"]}, "because": {"type": "string"}}}
GROUNDS_COMP = {**GROUNDS, "no_cause": "the guess says that something makes no difference, or that nothing happens, without naming what in the system would make it so"}   # stage 5
GROUND_SCHEMA_COMP = {**GROUND_SCHEMA, "properties": {**GROUND_SCHEMA["properties"], "defect": {"type": "string", "enum": list(GROUNDS_COMP), "description": "the one defect your reasoning ends in, or none"}}}
IDEAS_REPEATS = "the guess says again, in other words, what an earlier guess says (name that guess in nearest_earlier): it is then joined to that guess, not refused"


def grounds_now():
    """The defects the supervisor may name for a new guess in the session at hand. --ideas on (2026-12-12, the operator: "The chain rule goes, and with it
    the supervisor's defect 'not from what was learned'"; "A guess that says again what a standing guess says is joined to it, not refused")."""
    G = GROUNDS_COMP if COMP["on"] else GROUNDS
    if not IDEAS["on"]:
        return G
    return {k: (IDEAS_REPEATS if k == "repeats" else v) for k, v in G.items() if k != "not_from_what_was_learned"}


def ground_schema_now():
    """The format of the supervisor's reading of a new guess in the session at hand: its defects are grounds_now()'s."""
    S = GROUND_SCHEMA_COMP if COMP["on"] else GROUND_SCHEMA
    if not IDEAS["on"]:
        return S
    return {**S, "properties": {**S["properties"], "defect": {"type": "string", "enum": list(grounds_now()), "description": "the one defect your reasoning ends in, or none"}}}


GROUND_WARNINGS = ("not_from_what_was_learned",)   # the arm "supervised": defects of a guess the supervisor records as a warning; the guess is accepted (2026-11-22, the operator, after s050 and s051: most refusals were this one, and in s050 turn 6 a guess that quantified an earlier one with new readings was refused)
REFUSED_ONCE = "turn"   # the arm "supervised": a guess about the same records is refused once in a turn ("turn"; the coherence audit, 2026-11-22: once in the session left those records unguarded for the rest of it), or once in the session ("session": the rule before part D)
RESTATE_GUESSES = True   # the arm "supervised": a guess that is not accepted (by the harness or the supervisor) comes back once in the same turn to be restated, and is then accepted, contested if it still fails: its hypotheses and test go ahead (2026-11-22, the operator: no cascade)
RESTATE_SYSTEM = ("You are the researcher. One of your guesses of why a result came out so was not accepted as you stated it. Restate it once, from the reason you are given: "
                  "what records it starts from, the result, the guess, and the earlier guess it states more exactly, if any. Answer with one JSON object in the format you are given.")
COMPARISONS_MOST = 3   # the arm "supervised": the most comparisons in one decision rule (the operator, 2026-11-22, after s052 H4's rule of twelve); stated in LEAN_PROMPT and the repair prompt
REVIEW_ROUNDS = 3        # the arm "supervised": the most rounds of review for one test in one turn (the first proposal and its repairs; 2026-11-22, after the reviews of s047 and s050)
AFTER_ROUNDS = "contested"   # what becomes of a test still refused after the last round: "contested" (it runs, and the review and the ruling say that the supervisor objects) or "dropped" (its hypothesis is dropped with the supervisor's last reason)
RULE_IN_TEXT = re.compile(r"[A-Za-z_][A-Za-z0-9_.]*@[A-Za-z0-9_]+")   # a decision rule's measure@label: the supervisor's feedback never holds one
REPAIR_SYSTEM = ("You are the researcher. The supervisor, or the harness, sent back one of your tests before any of its simulations was run. Repair that test only, from the "
                 "feedback: a decision rule that can tell your guess from a competing explanation, the strongest rival you can think of, what the rule would give if that rival were "
                 "true, and the simulations only if they must change. Answer with one JSON object in the format you are given.")
REPAIR_SYSTEM_COMP = ("You are the researcher. The supervisor, or the harness, sent back one of your tests before any of its simulations was run. Repair that test only, from the "   # v2 (C8)
                      "feedback: a decision rule that can tell your guess from the guess it competes with (a guess already written: a cause no guess states yet cannot be named "
                      "here), what the rule would give if that guess were true, and the simulations only if they must change. Answer with one JSON object in the format you are given.")
REPAIR_SYSTEM_NR = ("You are the researcher. The supervisor, or the harness, sent back one of your tests before any of its simulations was run. Repair that test only, from the "   # the no-rival mode (2026-12-10)
                    "feedback: a decision rule that tests your hypothesis, and the simulations only if they must change. Answer with one JSON object in the format you are given.")
SHORT_CALL_TOKENS = 12000   # a repair and a restatement (2026-11-22, the operator chose it after the review of s050 to s053): 6,000 of them reasoning; a whole reply keeps its own
CONTINUES = 2   # (2026-11-22, the operator: "Turn 1 and 2 passed without any hypothesis are not what I intended. Fix it") a reply that states no hypothesis, test, drop, verdict, objection or report is followed by another call in the same turn, at most this many times: what it asked for is answered at once
LABEL_MOST = 20   # a simulation's label: letters, digits and _, at most this many (the refusal, the answer format's maxLength, prompt.txt and LEAN_PROMPT say it)

def bad_labels(runs):
    """The labels of these simulations a decision rule cannot name. Looked at before any rule is read (2026-12-04, s075 H15: the label
    timely_ecmp_0.1_0.3 was read in the rule as timely_ecmp_0, the simulation itself was left out as one no rule names, and the round
    was refused with "no simulation in this experiment is labelled timely_ecmp_0")."""
    return [str(r.get("label")) for r in runs if isinstance(r, dict) and not re.fullmatch(rf"[A-Za-z0-9_]{{1,{LABEL_MOST}}}", str(r.get("label")))]

def label_refusal(bad=()):
    return f"every simulation needs its own label: letters, digits and _ only, at most {LABEL_MOST} characters" + (f" ({', '.join(bad)} is not one)" if bad else "")
PLAIN_WORDS = ("hypothes", "verdict", "decision rule", "decision_rule", "rethink")   # what the arm "plain" is never told about (checked on its whole system text)
HOW_TO_RUN = {   # the brief's how_to_run as each arm is shown it (the coherence audit, 2026-11-22: "the params that differ from the defaults", though a run states every knob; the plain arm was told of decision rules)
    "plain": "An experiment is a set of simulations with one purpose, run at once. Fill the 'experiment' field of your answer: its question and the simulations (runs: a label and a value for every knob). The harness runs the simulations and appends the evidence (one line per simulation).",
    "other": "An experiment is a set of simulations with one purpose, run at once. Fill the 'experiment' field of your answer: its kind (test or explore), the simulations (runs: a label and a value for every knob), and for a test the decision rules, comparisons stated before the simulations run. The harness runs the simulations, appends the evidence (one line per simulation) and checks every decision rule itself."}
STRUCTURE_PLAIN = (("a decision rule may only name a measure that exists in every simulation it names", "an experiment's simulations are compared on the measures that exist in every one of them"),
                   ("A change of structure is a hypothesis like any other: say what it should change and why, before you run it.", "Say what a change of structure should change and why, before you run it."))
REQUESTS_MOST = 3   # the arms "hypotheses" and "plain": the most requests answered in one reply (stated in prompt.txt; the answer format's maxItems; a cut is noted)
LOOK_TURNS = 3   # the arms "hypotheses" and "plain": the most turns in a row with requests only; then the turn's text asks for a decision
LOOKS = 6   # the arm "supervised": the most requests in one turn, and the most turns in a row that only look (the operator, 2026-11-18: observe the system whenever it wants, rather than try many simulations)
COMPETITORS = True   # the arm "supervised": a decision rule names the guess it competes with, and the supervisor reviews and rules with three questions (stage 5 of the coherence audit, 2026-11-22; a session keeps what it started with)
IDEAS = {"on": False}   # --ideas on (2026-12-12, the operator: "IDEAS ARE FREE AND TRACKED"): no chain rule, a guess said again is joined to the one it repeats, the ideas
                         # are listed with their standing at the top of every turn and in the final report, which also gets the rulings its claims cite (set in main, as COMP)
# A + B (2026-12-13, the operator: "Build A + B"; plans/2026-12-12-measurement-design.md): with --records on, an experiment's measurement may
# also be over the flows or the ports, with a filter; the instructions say so in one sentence after the measurement's fields (RECORDS_TEXT), and
# the answer format has over and where. Off: every text as before, byte for byte.
RECORDS_TEXT = (" With the records of every simulation (the tools series and measure name them in the brief): over (time, or flows or ports: one statistic "
                "over those items, stat min, max, mean, sum, p05, p50, p95, of a column of that record or arithmetic over its columns; t_from, t_to and level null) "
                "and where (a filter on the items, as measure takes it; null: all of them).")
RECORDS_AFTER = "and level (the number time_above and the like compare with; null otherwise)."
RECORDS_OF = ("over the time: a column a simulation records over time, or arithmetic over columns of the series and the flows' rates (flow<i>_gbps), or of the probe; "
              "over flows or ports: a column of that record, or arithmetic over its columns")
RECORDS_OVER = "time: a statistic over the window of a record over time; flows or ports: one statistic over those items, each with one number per column"
RECORDS_WHERE = "with flows or ports: a filter on the items, key=value[,value...] parts joined by ; (flows: class, leaf, server; ports: kind, leaf, spine, server); null: all of them"
LOOK_FOR = {"on": False}   # --look-for on (2026-12-13, the operator): LOOK_FOR_TEXT in the researcher's instructions, after the work's purpose (set in main, as IDEAS)
LOOK_FOR_TEXT = ("Before you explain a result, look at each run in four ways. Over time, from its very start: is it settled or still changing? By group: does the total "
                 "hide groups that differ? By single flow or server: is one far from the rest? For bad events: when and where, and did any happen before measuring began? "
                 "Ask for the rows over time, not one number.")   # the operator's words, 2026-12-13, as given
LOOK_FOR_AFTER = "and test that guess. Stop when you can say both.\n\n"   # the end of the purpose's paragraph: the sentences stand as a paragraph of their own after it
COMP ={"on": False, "rival": True}   # whether the session at hand works with competitors, and whether its tests name one (rival False: the no-rival mode, 2026-12-10; both set in main)
LOOK_AFTER_REPLY = True   # the arm "supervised" (2026-11-27, the operator: "Why doesn't the researcher propose findings?"): the supervisor looks for findings after the researcher's reply to a result, never before; the ruling asks for none
BATCH_FIRST = True   # the arm "supervised": the new guesses and tests of a reply are reviewed in one request (stage 4 of the coherence audit, 2026-11-22; the operator's sheet "Fixes from s052 and s053", 4a)
AGAIN_TOKENS = 2000   # the supervisor's follow-up question: 1,000 of them reasoning (the operator, 2026-11-22: a thinking budget of 1,000)
SUPERVISOR_FILE = "supervisor.jsonl"   # beside the ledger: for each record of the supervisor, what it was shown and what it answered


def stated_rules(text, arm):
    """The numbers the instructions state for rules the harness enforces, against the constants that enforce them (the coherence audit, 2026-11-22:
    one source per rule). ValueError at the start of the session when they differ; the texts stay plain text that the checks can read."""
    want = [("a label's length", r"at most (\d+) characters", LABEL_MOST)] + ([("the requests of one reply", r"at most (\d+) in one reply", REQUESTS_MOST)] if arm != "supervised" else
                                                                                [("a decision rule's comparisons", r"at most (\d+) comparisons", COMPARISONS_MOST)])
    for what, pat, n in want:
        found = [int(x) for x in re.findall(pat, text)]
        if not found or any(x != n for x in found):
            raise ValueError(f"the instructions state {what} as {found or 'nothing'}, the harness enforces {n}")


def fields_text(schema, indent="  "):
    """The fields of an answer as the model is to write them, in their order, each with what it holds (the coherence audit, 2026-11-22: the schema
    reached the model server only as a constraint, so the supervisor never saw its fields and guessed what each meant)."""
    out = []
    for k, v in (schema.get("properties") or {}).items():
        kind = ("true or false" if v.get("type") == "boolean" else "one of: " + ", ".join(map(str, v["enum"])) if v.get("enum") else
                "a list" if v.get("type") == "array" else "a number" if v.get("type") in ("number", "integer") else "text")
        out.append(f"{indent}{k} ({kind}){': ' + v['description'] if v.get('description') else ''}")
        items = v.get("items") if v.get("type") == "array" else None
        if isinstance(items, dict) and items.get("properties"):
            out.append(f"{indent}  each item of {k}:")
            out.append(fields_text(items, indent + "    "))
        elif isinstance(items, dict) and items.get("anyOf"):   # one form per kind (the shared picture's proposals, 2027-01-01): each kind's own fields
            forms = [o for o in items["anyOf"] if isinstance(o, dict) and o.get("properties")]
            common = [f for f in forms[0]["properties"] if all(o["properties"].get(f) == forms[0]["properties"][f] for o in forms)] if forms else []
            out.append(f"{indent}  each item of {k}, in the form of its kind (every field of that form given):")
            out += [fields_text({"properties": {f: x for f, x in o["properties"].items() if f not in common}}, indent + "    ") for o in forms]
            if common:
                out.append(f"{indent}    and in every form:")
                out.append(fields_text({"properties": {f: forms[0]["properties"][f] for f in common}}, indent + "      "))
    return "\n".join(out)


NO_REASON = "(the supervisor gave no reason)"   # a box that failed or could not be told, with its reason left empty


SUP_FIELDS = lambda schema: "\n\nYOUR ANSWER: one JSON object with these fields, in this order:\n" + fields_text(schema)   # what each field holds (the coherence audit, 2026-11-22)
AHEAD = {}   # a request's text -> the supervisor's answer fetched ahead for it (or the exception that call raised)


class _Asked(Exception):
    """Raised by the stand-in that takes a request instead of sending it (asked_first)."""


def asked_first(fn):
    """The first request fn(ask_fn) would send to the supervisor, taken and not sent: (user, schema, max_tokens), or None when it sends none or
    cannot be built. fn is a function of the harness that takes ask_fn (review_design, rule_on, ...)."""
    got = []
    def take(model, user, schema, max_tokens=9000):
        got.append((user, schema, max_tokens))
        raise _Asked()
    try:
        fn(take)
    except _Asked:
        return got[0]
    except Exception:
        return None
    return None


def supervise_ahead(model, requests):
    """Sends several requests to the supervisor together: requests = [(user, schema, max_tokens, step)]. Each answer waits in AHEAD under the
    request's text; supervise() takes it when the code that asks one after another comes to that very request."""
    specs = [("supervisor", SUP["model"] or model, SUPERVISOR, u + SUP_FIELDS(sc), sc, True, 0, mt, st) for u, sc, mt, st in requests]
    for (u, _sc, _mt, _st), r in zip(requests, called_together(specs)):
        AHEAD[u] = r if isinstance(r, Exception) else r[0]


def supervise(model, user, schema, max_tokens=9000):
    """One request to the supervisor: its own instructions, a request of its own (nothing of the researcher's conversation), temperature 0. The model
    reasons before it answers, as the researcher does; that reasoning is not kept (its answer says its ground)."""
    if user in AHEAD:   # the answer fetched ahead for exactly this request (2026-11-27: requests of one kind are sent together)
        got = AHEAD.pop(user)
        if isinstance(got, Exception):
            raise got
        content = got
    else:
        content = called("supervisor", SUP["model"] or model, SUPERVISOR, user + SUP_FIELDS(schema), schema, True, 0, max_tokens)[0]
    try:
        d = json.loads(content)
        if not isinstance(d, dict):
            raise ValueError("the supervisor's answer is not a JSON object")
        return d
    except ValueError:
        d = findings_cut(content) if "findings" in (schema.get("properties") or {}) else None
        if d is None:
            raise
        return d


def findings_cut(content):
    """An answer of the supervisor cut off in its findings, which stand last in its format (s053, 2026-11-22: a sound ruling, then "It is not a
    finding." to the limit): what stands before them, with no findings and marked findings_cut; None when that is not a whole object."""
    m = re.search(r',\s*"findings"\s*:', content)
    if not m:
        return None
    try:
        d = json.loads(content[:m.start()] + "}")
    except ValueError:
        return None
    return {**d, "findings": [], "findings_cut": True} if isinstance(d, dict) else None


def measures_part(brief):
    """The measures' meanings for the researcher's short calls, the repair and the restatement (fix 4 of the agent-inputs review; the operator,
    2026-12-11: "the short calls get the records the guess cites and the meanings of the measures"): a reply has them in its brief, the short calls
    had none of them (s078: 0 of the 14 in its 14 short calls)."""
    outs = brief.get("outputs")
    return ("THE MEASURES, as the brief describes them: " + "; ".join(f"{k}: {v}" for k, v in outs.items()) + ".\n\n") if isinstance(outs, dict) and outs else ""


def cited_part(about, ledger):
    """The records a guess cites that its restatement does not show already, neither among what was learned since the last guess nor among what
    has been measured (fix 4 of the agent-inputs review; the operator, 2026-12-11: "the short calls get the records the guess cites"): in s078 a
    cited record was missing from 4 of 7 restatements (T1 twice, T9, the note N16)."""
    since = learned_since(ledger)
    shown = {r["id"] for r in ledger if r["id"] in (since or ()) and r["type"] != "simulation"} | set(re.findall(r"^\s*\[([A-Z]{1,2}\d+)\]", _measured(ledger), re.M))
    ids = {r["id"]: r for r in ledger}
    cited = [i for i in dict.fromkeys(x for x in (about or []) if isinstance(x, str)) if i in ids and i not in shown]
    return ("THE RECORDS YOUR GUESS CITES (those not shown elsewhere here):\n" + "\n".join(record_line(ids[i], ledger) for i in cited) + "\n\n") if cited else ""


def meanings_part(brief):
    """What the supervisor is told the measures mean and, for an RDMA network, what the probe's columns mean (fix 1 of the agent-inputs review,
    plans/2026-12-11-agent-inputs-review.md; the operator, 2026-12-11: "give the supervisor the meanings of the measures and of the probe's columns").
    The researcher reads the same meanings in its brief (outputs) and in its tools' description (probe); until then the supervisor judged rules and
    readings over measures it was never told the meaning of (s078: none of its 51 requests had one)."""
    outs = brief.get("outputs")
    t = ("THE MEASURES, as the researcher is told them: " + "; ".join(f"{k}: {v}" for k, v in outs.items()) + ".\n") if isinstance(outs, dict) and outs else ""
    if tools.is_rdma(brief):
        t += ("THE PROBE'S RECORD (a finer look at a simulation the researcher may ask for; its readings use these names). The kinds of switch port: "
              + "; ".join(f"{k}: {m}" for k, m in rdma.PROBE_KINDS.items()) + ". Its columns: " + "; ".join(f"{c}: {m}" for c, m in rdma.PROBE_COLUMNS.items()) + ".\n")
    return t


def _system_for_supervisor(brief):
    knobs = "; ".join(f"{k} ({', '.join(map(str, s['choices'])) if 'choices' in s else str(s['min']) + ' to ' + str(s['max'])}, default {s['default']})" for k, s in brief["knobs"].items())
    st = brief.get("structure") or {}
    net = ""
    if brief.get("topology") and st.get("may_change"):   # the supervisor is told that the network itself may change (s056 H5, s053 H1: a scheduler was judged "outside the permitted settings")
        most = ", ".join(f"{n} {k[:-1] if n == 1 and k.endswith('s') else k}" for k, n in (st.get("most") or {}).items())
        nl = st.get("new_link") or {}   # no example of a change (2026-11-23, the operator: "describe, never suggest")
        net = ("THE NETWORK MAY CHANGE TOO: in this brief a simulation may change the structure of the network (add or remove hosts, links, flows and queues), "
               "as a legitimate way to test a guess" + (f"; at most {most}" if most else "")
               + (f"; never removed: {', '.join(st['locked'])}" if st.get("locked") else "")
               + (f"; a new link carries at most {nl['rate_max']} and has a one-way delay of {nl['delay']}" if nl else "") + ". A planned simulation's change is shown with it (network changed: ...).\n")
    return (f"THE SYSTEM, in the brief's words: {' '.join(str(brief.get('description') or '').split())[:3000]}\nTHE SETTINGS THE RESEARCHER MAY CHANGE: {knobs}\n" + (FIXED_SUPERVISOR if FIXED["on"] else "") + net
            + meanings_part(brief) + f"TOLERANCE: {TOLERANCE:g} %: {TOLERANCE_IN_A_RULE}.\n")


def _measured(ledger, only=None, labels=None, others=False, pictures=False, seen=None):
    """Every simulation measured so far as the evidence tables give it (label, run, settings changed from the defaults | measured), or those of one experiment.
    labels (v2): of that experiment, only the simulations with these labels (those a test's rules name); others: only the rest.
    pictures (--picture on, 2026-12-11): each simulation's line followed by its picture (picture_block); seen: the simulations whose picture already
    stands above in the same request (it grows). Off, or pictures left out: one line per simulation, as before."""
    named = lambda l: l.split(" ", 1)[0] in (labels or ())
    if pictures and PICTURE["on"]:
        sims, by, seen = line_sims(ledger), {r["id"]: r for r in ledger}, set() if seen is None else seen
        rows = [(f"  [{r['id']}] " + l, s) for r in ledger if r["type"] == "evidence" and (only is None or r["body"]["experiment"] == only)
                for l, s in zip(ev_lines(r, ledger, sims), sims(r)) if labels is None or named(l) != others][-60:]   # ev_lines: --gap-limit on
        return "\n".join(x for t, s in rows for x in [t] + picture_block(s, by, seen, "    ")) or "  (nothing yet)"
    sims = line_sims(ledger) if GAP_LIMIT["on"] else None
    lines = [f"  [{r['id']}] " + l for r in ledger if r["type"] == "evidence" and (only is None or r["body"]["experiment"] == only) for l in ev_lines(r, ledger, sims) if labels is None or named(l) != others]
    return "\n".join(lines[-60:]) or "  (nothing yet)"


def _looked(ledger, runs=None, room=None):
    """Every reading of the session (what the tools returned when the researcher looked: series, measure, metrics, probe, a trace search, the
    description of the system), in the same form as in the researcher's ledger text (reading): the supervisor is given what the researcher is given
    (2026-11-22, the operator). From s044 (2026-11-18) to then it was shown the readings of the simulations at hand, newest first, each cut at
    1,800 characters and 5,000 to 9,000 in all. runs and room are no longer used."""
    forms = reading_forms(ledger)
    return "\n".join(forms[r["id"]] for r in ledger if r["type"] == "result") or "  (the researcher has asked the tools for nothing yet)"


def _case(ledger, hid, rules, h=None, w=None):
    """One hypothesis as the supervisor is shown it: the result its guess is about, the guess, the hypothesis, its decision rules. Not the researcher's reasons.
    h, w: the hypothesis and its guess when they are not in the ledger yet (the batched first review, 2026-11-22)."""
    flat = lambda v: " ".join(str(v).split())
    h = h if h is not None else next(r["body"] for r in ledger if r["type"] == "hypothesis" and r["id"] == hid)
    w = w if w is not None else next((r["body"] for r in ledger if r["type"] == "why" and r["id"] == h.get("from_why")), None)
    return ((f"THE RESULT the guess is about: {flat(w['result'])}\nTHE GUESS of why it came out so: {flat(w['guess'])}\n" + (f"What would make it so, not directly visible: {flat(w['unseen'])}\n" if w.get("unseen") else "") if w else "")
            + f"THE HYPOTHESIS {hid}: {flat(h['text'])}\n" + "".join(f"DECISION RULE: {flat(d['decision_rule'])}\n" for d in rules))


def review_design(model, brief, ledger, ex, hid, ask_fn=None, round_no=1, earlier=(), case=None, parts=False, pre=None, pre_saw=None, seen=None):
    """Gate 1. The supervisor's review of the test of one hypothesis, before any of its simulations is run: (review, what it was shown).
    Since 2026-11-22 (the operator, after the reviews of s047 and s050: the supervisor invented the rival itself, and its boxes defect and rival_outcome
    disagreed 12 times in s047, the harness siding with rival_outcome each time) it judges the researcher's own rival: is there a clearly stronger one,
    and would the rule really give rival_predicts under it. Approved only with no defect, no clearly stronger rival and the rule failing under the
    rival, as the researcher says. Boxes that contradict each other are asked about once more, one direct question; still contradictory, it is a
    refusal. Its feedback says what is wrong and never the repair: a part that holds a decision rule (measure@label) is cut.
    round_no, earlier: the round, and the feedback of the earlier rounds of this test (in this turn).
    seen (--picture on): the simulations whose picture already stands above in the same request (the batched first review); an earlier simulation the
    design reuses has its picture under its planned line.
    review = {reads, stronger_rival, rival_is_weak, under_rival, rival_outcome, doubt_if, because, defect, feedback, approved, rival, again?, cut?}"""
    flat = lambda v: " ".join(str(v).split())
    rules = [d for d in ex.get("decision_rules") or [] if d.get("for") == hid]
    need = next((n for n in ex.get("needs") or [] if n.get("for") == hid), {})
    planned = plan(ledger, [r for r in ex["runs"] if r["label"] in (need.get("simulations") or [r["label"] for r in ex["runs"]])])
    by, seen = ({q["id"]: q for q in ledger} if PICTURE["on"] else {}), (set() if seen is None else seen)   # --picture on: an earlier simulation the design reuses, with its picture
    sims = "\n".join(x for r in planned for x in [f"  {r['label']} {{{', '.join(f'{k}={v}' for k, v in r['params'].items())}}}" + (f"; network changed: {edits_say(r['structure'])}" if r.get("structure") else "") + (f"; {fixed_items_say(r['fixed'])}" if r.get("fixed") else "") + (f"  (already run as {r['prior']['id']}: its result is in the table above and will be returned, not run again)" if r["prior"] else "  (new)")]
                     + (picture_block(r["prior"], by, seen, "    ") if r["prior"] else []))
    theirs = "".join(f"THE RESEARCHER'S RIVAL for this rule: {flat(d.get('rival'))}\nWHAT THE RESEARCHER SAYS THE RULE GIVES IF THAT RIVAL IS TRUE: {str(d.get('rival_predicts')).upper()}\n" for d in rules) if not COMP["on"] else competitor_text(ledger, rules, ex) if COMP["rival"] else ""
    # v2 (B3, B6): each earlier round with the test as it stood then; the harness's reason without the example change it gives the researcher
    before = "".join(f"ROUND {k} of this test" + (f", as it stood then: {flat(rest[0])}" if rest and rest[0] else "") + f"\n  {who} sent it back: {flat(re.sub(r'[.] A change written correctly for this network, for example: .*$', '', str(fb)))}\n" for k, who, fb, *rest in earlier)
    item = (case if case is not None else _case(ledger, hid, rules))
    item = (item
            + "".join(f"A MEASUREMENT THE RESEARCHER DEFINES FOR THIS TEST: {m['name']} = {m['stat']} of {m['of']}" + (f" against the level {m['level']}" if m.get("level") is not None else "") + f", from {_from_s(m, ex.get('runs'))} s to {m.get('t_to') if m.get('t_to') is not None else 'the end'} (computed by the harness from what each simulation records; the probe only listens)\n" for m in ex.get("measurements") or [])
            + (f"What the researcher says it must know to decide it: {flat(need['to_know'])}\n" if need.get("to_know") else "") + f"Between the simulations its rule compares, the one setting that differs: {need.get('varies') or 'not stated'}; the measure the rule is about: {need.get('measure') or 'not stated'}\n"
            + theirs + f"THE SIMULATIONS PLANNED FOR IT:\n{sims}\n\n")
    ask = (QUESTIONS_ASK if COMP["rival"] else QUESTIONS_ASK_NR) if COMP["on"] else ("Before any of these simulations is run: can this test tell the guess from the researcher's rival? Judge the researcher's rival, do not replace it with your own. First say what "
            "the rule compares. Then say whether you see a clearly stronger rival (name it, or say why the researcher's is the strongest). Then reason what the decision rule would give if that "
            "rival (the researcher's, or the stronger one) were true and the guess false, and give that outcome. Then say what would make you doubt the test even if it comes out as predicted, "
            "reason to the decision, and name the defect, or none. Last, feedback for the researcher: the one problem that matters most (a clearly stronger rival is that problem), "
            "the record ids and numbers it rests on, and what a repaired test must achieve. The feedback never contains a decision rule, a measure@label, simulations or a network "
            "change: the researcher must find the repair itself. The defects: "
            + "; ".join(f"{k}: {v}" for k, v in DEFECTS.items()) + ". A test is not defective for being small or for testing only one consequence of the guess.")
    if parts:   # the pieces of this review, for the batched first review
        return {"item": item, "ask": ask}
    user = (_system_for_supervisor(brief) + f"\nWHAT HAS BEEN MEASURED SO FAR:\n{_measured(ledger)}\n\nEVERY READING OF THE SESSION, as the researcher's ledger holds them (what the tools returned when the researcher looked: measurements too):\n{_looked(ledger)}\n\n" + (guesses_text(ledger) if COMP["on"] and COMP["rival"] else "") + item + (f"THIS IS ROUND {round_no} of at most {REVIEW_ROUNDS} for this test. The test above is the researcher's answer to these rounds; it may be unchanged, so judge it as it stands and compare it with the "
                                                                                                                 f"earlier rounds. A test sent back in round {REVIEW_ROUNDS} is run all the same, marked as contested" + ((", unless Consistent does not pass or you name a competing cause that is no guess yet: then it is not run and its hypothesis stays open" if COMP["rival"] else
                                                                                                                 ", unless Consistent does not pass: then it is not run and its hypothesis stays open") if COMP["on"] else "") + f".\n{before}\n" if round_no > 1 else "") + ask)
    d = pre if pre is not None else (ask_fn or supervise)(model, user, (REVIEW3_SCHEMA if COMP["rival"] else REVIEW3_SCHEMA_NR) if COMP["on"] else REVIEW_SCHEMA)   # pre: its answer in the batched first review
    if COMP["on"]:   # the three questions (stage 5)
        return _review3(model, d, user, hid, rules, round_no, ask_fn, pre, pre_saw)
    predicts = next((str(x.get("rival_predicts")) for x in rules if x.get("rival_predicts") in ("held", "failed")), "failed")
    rev = {"reads": flat(d.get("reads")), "stronger_rival": flat(d.get("stronger_rival")), "rival_is_weak": bool(d.get("rival_is_weak")), "under_rival": flat(d.get("under_rival")),
           "rival_outcome": d.get("rival_outcome") if d.get("rival_outcome") in ("held", "failed", "cannot tell") else "cannot tell", "doubt_if": flat(d.get("doubt_if")),
           "because": flat(d.get("because")), "defect": d.get("defect") if d.get("defect") in DEFECTS else "none", "feedback": flat(d.get("feedback"))}
    def judge(r):   # (approved, what contradicts what, or None)
        ok = r["defect"] == "none" and not r["rival_is_weak"] and r["rival_outcome"] == predicts
        if r["defect"] == "none" and (r["rival_is_weak"] or r["rival_outcome"] != predicts):
            return False, (f"you named no defect, but you said that a clearly stronger rival exists" if r["rival_is_weak"] else
                           f"you named no defect, but you said that under the rival the rule would give {r['rival_outcome'].upper()}, where the researcher says {predicts.upper()}")
        if r["defect"] == "rival_passes_too" and not r["rival_is_weak"] and r["rival_outcome"] == predicts:
            return False, f"you named the defect that a rival passes the rule too, but you said that under the rival the rule would give {predicts.upper()}, as the researcher says, so the rule tells the two apart"
        return ok, None
    ok, clash = judge(rev)
    if clash:   # the two boxes contradict each other: one direct question, and the decision from its answer (2026-11-22: no siding with one box)
        # the question shows the rival the review itself named, and its box rival_is_weak may change (the coherence audit, 2026-11-22: s052 H2's feedback
        # named a stronger rival, the question asked only about the researcher's, the test was approved, and it was ruled inconclusive for that very rival)
        q = (user + f"\n\nYOUR REVIEW: defect {rev['defect']}; under the rival the rule would give {rev['rival_outcome'].upper()}; a clearly stronger rival: {'yes' if rev['rival_is_weak'] else 'no'}. "
             f"The strongest rival you named: {rev['stronger_rival'] or '(none)'} Your feedback: {rev['feedback'] or '(none)'}\n"
             f"These do not fit together: {clash}. One question: take the strongest rival there is, the researcher's or one your review or feedback names; under it, would this rule give "
             f"{predicts.upper()}, as the researcher says, or not? Answer it; then say again which rival is the strongest and whether it is clearly stronger than the researcher's, "
             "the outcome under it, and the defect.")
        try:
            stage("design", hid, round_no, again=True)
            a = (ask_fn or (lambda m, u, s: supervise(m, u, s, AGAIN_TOKENS)))(model, q, AGAIN_SCHEMA)
            if not isinstance(a, dict):
                raise ValueError("not an object")
        except (ValueError, KeyError, TypeError) as e:   # a follow-up that cannot be read leaves the contradiction standing: a refusal (it was a run unreviewed)
            a = None
            ok = False
            rev["again"] = {"question": clash, "unread": f"{type(e).__name__}", "still": clash}
        if a is not None:
            again = {"question": clash, "because": flat(a.get("because")), "stronger_rival": flat(a.get("stronger_rival") or rev["stronger_rival"]), "rival_is_weak": bool(a.get("rival_is_weak")),
                     "rival_outcome": a.get("rival_outcome") if a.get("rival_outcome") in ("held", "failed", "cannot tell") else "cannot tell", "defect": a.get("defect") if a.get("defect") in DEFECTS else "none"}
            rev["again"] = again
            ok, clash2 = judge({**rev, "rival_is_weak": again["rival_is_weak"], "rival_outcome": again["rival_outcome"], "defect": again["defect"]})
            if clash2:   # still contradictory: a refusal
                ok = False
                rev["again"]["still"] = clash2
            else:
                rev["rival_is_weak"], rev["stronger_rival"], rev["rival_outcome"], rev["defect"] = again["rival_is_weak"], again["stronger_rival"], again["rival_outcome"], again["defect"]
        user = q + "\n[the answer: " + (json.dumps(a) if a is not None else "could not be read") + "]"
    if not ok and not rev["feedback"]:   # a refusal always says what is wrong
        said = (rev.get("again", {}).get("still") or clash or "").replace("you named", "it named").replace("you said", "it said")   # for the researcher: of the supervisor, not to it
        rev["feedback"] = DEFECTS.get(rev["defect"]) if rev["defect"] != "none" else "the supervisor's review contradicted itself: " + said
    if RULE_IN_TEXT.search(rev["feedback"]):   # the feedback never writes the repair: a part that holds a decision rule is cut, and the record says so
        parts = re.split(r"(?<=[.;!?])\s+", rev["feedback"])
        kept = [x for x in parts if not RULE_IN_TEXT.search(x)]
        rev["feedback"], rev["cut"] = " ".join(kept) or "(the harness cut the whole feedback: it wrote a decision rule)", len(parts) - len(kept)
    rev["approved"] = ok
    rev["rival"] = rev["stronger_rival"] if rev["rival_is_weak"] else ""   # the rival the supervisor names itself: only a clearly stronger one (the review's "rival" since 2026-11-18)
    if pre is not None:   # what it was shown: the batched request (and a follow-up question, asked alone)
        user = (pre_saw or "") + "\n\n[this test was answered in the batched first review of the turn]" + (f"\n\n[then asked alone]:\n{user}" if rev.get("again") else "")
    return rev, user


def record_line(r, ledger):
    """One record as the supervisor and a short call of the researcher are shown it: a result table, a simulation, a check, a reading in full, a review,
    a ruling (gate 0, the restatement and the repair; the coherence audit, 2026-11-22: the restatement and the repair were given ids only)."""
    flat = lambda v: " ".join(str(v).split())
    b = r["body"]
    if r["type"] == "evidence":
        return f"[{r['id']}] measured in {b['experiment']}:\n" + "\n".join("    " + l for l in ev_lines(r, ledger))   # ev_lines: --gap-limit on
    if r["type"] == "instrument":   # --instruments on: its code was the supervisor's to review before it was built
        return instrument_line(r)
    if r["type"] == "simulation":
        lim, gaps = ((b.get("params") or {}).get("reorderPkts"), gap_names(ledger, r.get("parent"))) if GAP_LIMIT["on"] else (None, ())   # --gap-limit on: each gap beside the run's reorder buffer
        return (f"[{r['id']}] simulation {b.get('label')} {{{', '.join(f'{k}={v}' for k, v in (b.get('params') or {}).items())}}} | "
                + " ".join(f"{k}={v}" + (f" {gap_of(v, lim)}" if k in gaps and _num(v) and _num(lim) else "") for k, v in (b.get("metrics") or {}).items()))
    if r["type"] == "check":
        return f"[{r['id']}] check for {b['for']}: {flat(b['decision_rule'])}  ->  {b['with_numbers']}  :  {b['result'].upper()}"
    if r["type"] == "result":   # in full, as the researcher's ledger holds it (until 2026-11-22: one line of 1,500 characters)
        return reading(r, {x["id"]: x for x in ledger})
    if r["type"] == "shown_by_reading":   # --shown-by-reading on (2026-12-13)
        return (f"[{r['id']}] the researcher names the reading {b.get('reading')} as showing that the guess {b.get('guess')} {SHOWS.get(b.get('shows'), 'holds')}: "
                f"{flat(b.get('how') or '')}")
    if r["type"] == "review" and b.get("gate") == "shown_by_reading":
        return (f"[{r['id']}] the supervisor, on {b.get('for')} (does the reading {b.get('reading')} show that the guess {b.get('guess')} {SHOWS.get(b.get('shows'), 'holds')}?): "
                f"{b.get('answer')}. {flat(b.get('because') or '')}")
    if r["type"] == "review" and b.get("gate") == "close":   # --close-by-idea on (2026-12-13)
        return f"[{r['id']}] the supervisor, on the close {b.get('for')} of {b.get('finding')} (does {', '.join(b.get('ideas') or []) or 'the idea'} answer it?): {b.get('answer')}. {flat(b.get('because') or '')}"
    if r["type"] == "review" and b.get("gate") == "park":   # --run-start on (2026-12-13)
        return f"[{r['id']}] the supervisor, on the park {b.get('for')} of {b.get('finding')} (does it stand?): {b.get('answer')}. {flat(b.get('because') or '')}"
    if r["type"] == "review" and b.get("gate") == "test_look":   # --test-look on (2026-12-13)
        return (f"[{r['id']}] the supervisor's look at the ruling {b.get('verdict')} on {b.get('for')} (the idea {b.get('idea')}): {DECIDES_SAYS.get(b.get('decides'), b.get('decides'))}"
                + (f" ({flat(b['part'])})" if b.get("decides") == "part" and b.get("part") else "") + f". {flat(b.get('because') or '')}")
    if r["type"] == "review":
        return f"[{r['id']}] the {'harness' if r.get('by') == 'harness' else 'supervisor'}'s review of {b.get('for') or 'a guess'}: {b.get('decision')}." + (f" {flat(b['because'])}" if b.get("because") is not None else f" {flat(b['feedback'])}" if b.get("feedback") else "") + (f" The rival it named: {flat(b['rival'])}" if b.get("rival") else "")
    if r["type"] == "verdict":
        return f"[{r['id']}] ruling on {b['for']}: {b['result']}. {flat(b['because'])}"
    return f"[{r['id']}] {r['type']}: {flat(json.dumps(b))[:600]}"


QUESTIONS_ASK = ("Before any of these simulations is run, answer four questions about this test, each with one sentence that cites record ids, then its box: pass, fail, or cannot tell "
                 "(then the sentence says what is missing to tell). Follows: " + QUESTIONS["follows"] + ". Honest: " + QUESTIONS["honest"] + ". Consistent: " + QUESTIONS["consistent"]
                 + ". Correct: say what the rule gives if the tested guess is true and the competing guess false, and "
                 "what it gives if the competing guess is true and the tested guess false; pass only when the first is HELD and the second FAILED. Judge the competing guess the researcher "
                 "named, do not replace it with your own. If the competing cause this test needs is a guess listed above other than the one the rule names, say so in feedback with its id; only if none of them states it, name it in missing. Last, feedback for the researcher: which "
                 "question did not pass and the one problem that matters most, the record ids and numbers it rests on, and what a repaired test must achieve. The feedback never contains a "
                 "decision rule, a measure@label, simulations or a network change: the researcher must find the repair itself. A test is not wanting for being small or for testing only "
                 "one consequence of the guess. A test that passes runs; one that does not goes back to the researcher to repair.")


QUESTIONS_ASK_NR = ("Before any of these simulations is run, answer three questions about this test, each with one sentence that cites record ids, then its box: pass, fail, or cannot tell "   # the no-rival mode (2026-12-10)
                    "(then the sentence says what is missing to tell). Follows: " + QUESTIONS_NR["follows"] + ". Honest: " + QUESTIONS_NR["honest"] + ". Consistent: " + QUESTIONS_NR["consistent"]
                    + ". Last, feedback for the researcher: which question did not pass and the one problem that matters most, the record ids and numbers it rests on, and what a repaired test must "
                    "achieve. The feedback never contains a decision rule, a measure@label, simulations or a network change: the researcher must find the repair itself. A test is not wanting for "
                    "being small or for testing only one consequence of the guess. A test that passes runs; one that does not goes back to the researcher to repair.")


def guesses_text(ledger, new=None):
    """Every guess of the researcher with its standing, for the supervisor's review of a test with competitors (it judges whether a competing cause is
    missing: s055, 2026-11-23, it held a test for a cause one of the guesses stated). new: {id: its name in the batched first review} for the reply's
    own new guesses, marked as new (s056, 2026-11-23: unmarked, the supervisor named a new guess as its own nearest earlier guess)."""
    flat = lambda v: " ".join(str(v).split())
    refuted, ws, new = guess_refutations(ledger), why_states(ledger), new or {}
    lines = [f"  [{r['id']}] " + (f"(new in this reply: {new[r['id']]} below) " if r["id"] in new else "")
             + (f"(refuted by {refuted[r['id']]}) " if r["id"] in refuted else f"(revised as {ws[r['id']]['as']}) " if (ws.get(r["id"]) or {}).get("as") else "")
             + f"{flat(r['body'].get('guess'))}" + (f" | competes with {r['body']['competes_with']}" if r["body"].get("competes_with") else "") for r in ledger if r["type"] == "why"]
    return "THE RESEARCHER'S GUESSES SO FAR (a competing cause may already be one of them):\n" + ("\n".join(lines) or "  (none)") + "\n\n"


def live_guesses_text(ledger, hid):
    """The guesses a repaired rule of this hypothesis may name in competes_with, for the request for a repair (the review of 2026-11-27, B6: the
    request asked for "an existing live guess" and listed none; s065 P3 named the refuted Y5). Listed: exactly those competitor_problem accepts."""
    flat = lambda v: " ".join(str(v).split())
    lines = [f"  [{r['id']}] {flat(r['body'].get('guess'))}" for r in ledger if r["type"] == "why" and competitor_problem({"for": hid, "competes_with": r["id"], "rival_predicts": "failed"}, ledger) is None]
    return "THE GUESSES A RULE OF THIS TEST MAY COMPETE WITH NOW (live: not refuted, not revised, not your hypothesis's own guess nor one linked to it by revises):\n" + ("\n".join(lines) or "  (none: a competing cause that is no guess yet is written as a guess in your next reply)") + "\n\n"


def competitor_text(ledger, rules, ex=None):
    """The guess each rule competes with, as the supervisor is shown it (stage 5): its result and its guess, from the ledger or from the reply at hand."""
    flat = lambda v: " ".join(str(v).split())
    whys = {r["id"]: r["body"] for r in ledger if r["type"] == "why"}
    out = ""
    for d in rules:
        w = whys.get(d.get("competes_with")) or {}
        out += f"THE GUESS THIS RULE COMPETES WITH [{d.get('competes_with')}]: the result it explains: {flat(w.get('result'))} | its guess: {flat(w.get('guess'))}\n"
    return out


UNREAD_REVIEW = "the supervisor's review of this test could not be read"   # v2: the reason of every box of a review that could not be read twice


def review_or_cannot(note, model, brief, ledger, ex, hid, **k):
    """review_design, and what happens when its answer cannot be read (v2, the operator's decision of 2026-11-25): it is asked for once more, alone;
    unreadable again, the review counts as "cannot tell" in every box, so the test is sent back as any box that could not be told sends it back
    (a test that ran unreviewed had no answer to Follows, and its guess could be refuted through it). note(text) writes the ledger's note. A session
    without competitors has no boxes: the error is raised again, and its test is run unreviewed as before."""
    try:
        return review_design(model, brief, ledger, ex, hid, **k)
    except (ValueError, KeyError, TypeError) as e:
        if not COMP["on"]:
            raise
        note(f"the supervisor's review of the test of {hid} could not be read ({type(e).__name__}): it is asked for once more")
    again = {**k, "pre": None, "pre_saw": None}
    try:
        return review_design(model, brief, ledger, ex, hid, **again)
    except (ValueError, KeyError, TypeError) as e:
        note(f"the supervisor's review of the test of {hid} could not be read a second time ({type(e).__name__}): it counts as \"cannot tell\" in every box, and the test is sent back")
    qs = REVIEW_QS if COMP["rival"] else REVIEW_QS_NR   # the no-rival mode: three boxes (2026-12-10)
    d = {"reads": "", **{q + "_why": UNREAD_REVIEW for q in qs}, **{q: CANNOT for q in qs}, **({"if_tested": "cannot tell", "if_competitor": "cannot tell", "missing": ""} if COMP["rival"] else {}),
         "feedback": UNREAD_REVIEW + ", twice, so no box could be told. Send the test again, as it is or changed."}
    rev, saw = review_design(model, brief, ledger, ex, hid, **{**again, "pre": d, "pre_saw": ""})
    rev["unread"] = True
    return rev, saw


def _review3(model, d, user, hid, rules, round_no, ask_fn, pre, pre_saw):
    """The three questions' review of one test (stage 5): (review, what it was shown). The boxes are read as given; Correct is checked against the two
    predictions (pass only with HELD and FAILED); on a contradiction one follow-up question, and still contradictory it is a refusal."""
    flat = lambda v: " ".join(str(v).split())
    box = lambda v: v if v in ("pass", "fail", CANNOT) else "fail"
    gives = lambda v: v if v in ("held", "failed", "cannot tell") else "cannot tell"
    QS = REVIEW_QS if COMP["rival"] else REVIEW_QS_NR
    if COMP["rival"]:
        rev = {"reads": flat(d.get("reads")), **{q + "_why": flat(d.get(q + "_why") or "") for q in REVIEW_QS}, **{q: box(d.get(q)) for q in REVIEW_QS},
               "if_tested": gives(d.get("if_tested")), "if_competitor": gives(d.get("if_competitor")), "missing": flat(d.get("missing") or ""), "feedback": flat(d.get("feedback") or ""),
               "competes_with": next((x.get("competes_with") for x in rules if x.get("competes_with")), None), "defect": "none"}
    else:   # the no-rival mode (2026-12-10): Follows, Honest and Consistent; no competing guess, no predictions under it
        rev = {"reads": flat(d.get("reads")), **{q + "_why": flat(d.get(q + "_why") or "") for q in QS}, **{q: box(d.get(q)) for q in QS}, "feedback": flat(d.get("feedback") or ""), "defect": "none"}
    if rev["follows"] == "fail":   # which of the two parts of Follows failed, as the supervisor said it (the operator, 2026-11-25: "Record which part failed")
        rev["follows_part"] = d.get("follows_part") if d.get("follows_part") in FOLLOWS_PARTS else "not said"
    def clash_of(r):   # what contradicts what, or None
        differs = r["if_tested"] == "held" and r["if_competitor"] == "failed"
        if r["correct"] == "pass" and not differs:
            return f"you passed Correct, but you said the rule gives {r['if_tested'].upper()} if the tested guess is true and {r['if_competitor'].upper()} if the competing guess is true: pass needs HELD and FAILED"
        if r["correct"] == "fail" and differs:
            return "you failed Correct, but you said the rule gives HELD if the tested guess is true and FAILED if the competing guess is true: then the two guesses give different outcomes"
        return None
    clash = clash_of(rev) if COMP["rival"] else None   # Correct against the two predictions: not in the no-rival mode
    if clash:
        q = (user + f"\n\nYOUR REVIEW: Correct {rev['correct']}; if the tested guess is true the rule gives {rev['if_tested'].upper()}; if the competing guess {rev['competes_with']} is true, "
             f"{rev['if_competitor'].upper()}. These do not fit together: {clash}. One question: if {rev['competes_with']} were true and the tested guess false, what would this rule give, and if the "
             "tested guess were true? Answer it, then give the two outcomes and the box Correct again.")
        try:
            stage("design", hid, round_no, again=True)
            a = (ask_fn or (lambda m, u, sc: supervise(m, u, sc, AGAIN_TOKENS)))(model, q, AGAIN3_SCHEMA)
            if not isinstance(a, dict):
                raise ValueError("not an object")
        except (ValueError, KeyError, TypeError) as e:   # unreadable: the contradiction stands, a refusal
            a = None
            rev["again"] = {"question": clash, "unread": type(e).__name__, "still": clash}
        if a is not None:
            again = {"question": clash, "because": flat(a.get("because")), "if_tested": gives(a.get("if_tested")), "if_competitor": gives(a.get("if_competitor")), "correct": box(a.get("correct"))}
            rev["again"] = again
            clash2 = clash_of({**rev, **{k: again[k] for k in ("if_tested", "if_competitor", "correct")}})
            if clash2:
                rev["again"]["still"] = clash2
            else:
                rev.update({k: again[k] for k in ("if_tested", "if_competitor", "correct")})
        user = q + "\n[the answer: " + (json.dumps(a) if a is not None else "could not be read") + "]"
    ok = not (rev.get("again") or {}).get("still") and not (clash and "again" not in rev) and all(rev[q] == "pass" for q in QS)
    failed = [q for q in QS if rev[q] != "pass"]   # a box that says cannot tell does not pass (v2)
    cannot = [q for q in QS if rev[q] == CANNOT]
    if cannot:
        rev["cannot_tell"] = cannot
    rev["defect"] = failed[0] if failed else ("contradiction" if not ok else "none")   # which question did not pass (the figures and the page read the boxes)
    if not ok and not rev["feedback"]:   # a refusal always says what is wrong
        rev["feedback"] = ("; ".join(f"{q.capitalize()} {'could not be told' if rev[q] == CANNOT else 'failed'}: {rev[q + '_why'] or NO_REASON}" for q in failed) if failed else
                           "the supervisor's review contradicted itself: " + (rev.get("again", {}).get("still") or clash or "").replace("you passed", "it passed").replace("you failed", "it failed").replace("you said", "it said"))
    if RULE_IN_TEXT.search(rev["feedback"]):
        bits = re.split(r"(?<=[.;!?])\s+", rev["feedback"])
        kept = [x for x in bits if not RULE_IN_TEXT.search(x)]
        rev["feedback"], rev["cut"] = " ".join(kept) or "(the harness cut the whole feedback: it wrote a decision rule)", len(bits) - len(kept)
    rev["approved"] = ok
    if COMP["rival"]:
        rev["rival"] = ""
    if pre is not None:
        user = (pre_saw or "") + "\n\n[this test was answered in the batched first review of the turn]" + (f"\n\n[then asked alone]:\n{user}" if rev.get("again") else "")
    return rev, user


def gkey(w):
    """What makes a guess the same for gate 0's reading: its guess, the records it cites and the result it states (a restatement that corrects its
    result is read again; the coherence audit, 2026-11-22)."""
    return (" ".join(str(w.get("guess")).split()), tuple(w.get("about") or []), " ".join(str(w.get("result")).split()))


def ground_of(model, brief, ledger, why, ask_fn=None, parts=False, pre=None, pre_saw=None, seen=None):
    """Gate 0. The supervisor's reading of one new guess before anything is built on it: is the result it starts from what the records it cites show,
    and is it more than an earlier guess or hypothesis said again? (ground, what it was shown). ground = {records_show, nearest_earlier, defect, because}.
    The supervisor is shown the cited records as the ledger holds them, the session's guesses and hypotheses with their rulings, and of the new guess
    its three statements (the result, the guess, what would make it so): not why the researcher thinks it worth verifying.
    --picture on: with the cited records, the picture of each simulation they name (cited_pictured); seen: the simulations whose picture already
    stands above in the same request (the batched first review)."""
    flat = lambda v: " ".join(str(v).split())
    st = states(ledger)[0]
    cited = [r for r in ledger if r["id"] in why["about"]]
    record = lambda r: record_line(r, ledger)
    new = None if IDEAS["on"] else learned_since(ledger)   # --ideas on: no chain, so no record is marked NEW and nothing is asked about it
    def mark(r):   # the mark at the end of the record's first line: at the end of a result table it read as "only the last simulation is new" (the review of 2026-11-27, C2: s066 G11, G13, G22)
        text = record(r)
        if new is None or r["id"] not in new:
            return text
        first, _, rest = text.partition("\n")
        return first + "   <- NEW since the researcher's earlier guesses (the whole record)" + ("\n" + rest if rest else "")
    earlier = "\n".join([f"  [{r['id']}] guess: {flat(r['body']['guess'])}" for r in ledger if r["type"] == "why"]
                        + [f"  [{r['id']}] hypothesis ({st.get(r['id'], 'open')}): {flat(r['body']['text'])}" for r in ledger if r["type"] == "hypothesis"]) or "  (none yet)"
    rulings = "\n".join(f"  [{r['id']}] on {r['body']['for']}: {r['body']['result']}. {flat(r['body']['because'])}" for r in ledger if r["type"] == "verdict") or "  (none yet)"
    runs = {r["body"].get("run_id") for r in cited if r["type"] == "simulation"} | {q["body"].get("run_id") for r in cited if r["type"] == "evidence" for q in ledger if q["type"] == "simulation" and q.get("parent") == r["body"]["experiment"]}
    seen = set() if seen is None else seen
    cites = "\n".join(cited_pictured(r, mark(r), ledger, seen) for r in cited) or "  (it cites the brief only: nothing has been measured for it)"
    G = grounds_now()
    rival_w = next((r["body"] for r in ledger if r["type"] == "why" and r["id"] == why.get("competes_with")), None) if COMP["on"] and why.get("competes_with") else None
    the_guess = (f"The result it starts from, as the researcher states it: {flat(why['result'])}\nThe guess of why: {flat(why['guess'])}\n" + (f"What would make it so, not directly visible: {flat(why['unseen'])}\n" if why.get("unseen") else ""))
    if rival_w and not COMP["rival"]:   # the no-rival mode: an optional mark, not judged by the supervisor (the operator, 2026-12-10, decision 3; worded 2026-12-11)
        the_guess += (f"The researcher marks it as another explanation of the same result as {why['competes_with']}, whose guess is: {' '.join(str(rival_w.get('guess')).split())} "
                      f"(about {', '.join(rival_w.get('about') or [])}), so it may cite {why['competes_with']}'s records without a new one. Here the defect repeats means that it "
                      f"names the same cause as {why['competes_with']}.\n")
    elif rival_w:   # a declared competitor (stage 5)
        the_guess += (f"It competes with {why['competes_with']}, whose guess is: {' '.join(str(rival_w.get('guess')).split())} (about {', '.join(rival_w.get('about') or [])}). The researcher declares it a competitor of "
                      f"{why['competes_with']}, so it may cite {why['competes_with']}'s records without a new one: whether it is about the same result is for you to say; here the defect repeats means that it names the same cause as {why['competes_with']}.\n")
    ask = ("Before anything is built on this guess: first say what the cited records show about the result it starts from. Then name the earlier guess or hypothesis nearest to it. Then name the defect, or none. "
            "The defects: " + "; ".join(f"{k}: {v}" for k, v in G.items()) + ". A guess may be wrong and still be sound here: you judge whether it starts from what was measured and adds something, "
            "not whether it is true. A guess that takes up an earlier one with a stated difference (another cause, another range, a reason why the earlier test was not fair) is not a repetition."
            + ("" if new is None else " This is not the researcher's first guess, and a later guess has to be the fruit of what was learned since the earlier ones. The records marked NEW are what it says it "
               "learned from. Say in your reasoning what they show that the earlier guesses did not have, and ask: would the researcher have made this same guess without them? If yes, the citation is "
               "for form only and the defect is not_from_what_was_learned."))
    if parts:   # the pieces of this review, for the batched first review
        return {"cites": cites, "guess": the_guess, "earlier": earlier, "rulings": rulings, "ask": ask}
    user = (_system_for_supervisor(brief) + "\nTHE RECORDS THE NEW GUESS CITES:\n" + cites
            + "\n\nEVERY READING OF THE SESSION, as the researcher's ledger holds them (the researcher asked; the harness read it from what the simulations recorded over time: these are measurements too, and a guess may start from them):\n" + _looked(ledger)
            + "\n\nTHE NEW GUESS\n" + the_guess + "\n"
            + f"THE SESSION'S EARLIER GUESSES AND HYPOTHESES:\n{earlier}\n\nTHE RULINGS SO FAR:\n{rulings}\n\n" + ask)
    d = pre if pre is not None else (ask_fn or supervise)(model, user, ground_schema_now())   # pre: its answer in the batched first review
    if pre is not None:
        user = pre_saw or ""
    return {"records_show": flat(d["records_show"]), "nearest_earlier": flat(d["nearest_earlier"]), "defect": d["defect"] if d["defect"] in G and not (rival_w and d["defect"] == "not_from_what_was_learned") else "none", "because": flat(d["because"])}, user



def _from_s(m, runs=None):
    """Where a measurement the researcher defines starts, in the words the agents read: its t_from, else where the measured part starts, as
    tools.measure computes it (an RDMA simulation from its measureFromMs, the others from 2 s). Until 2026-12-11 the words always said 2 s: on an
    RDMA network of 300 ms the supervisor took a window for one outside the simulation and sent a test back three times (s078, H12, turn 11)."""
    if m.get("t_from") is not None:
        return m["t_from"]
    if FIXED["on"] and tools.is_rdma(tools.BRIEF):   # the mode (--change-fixed on): a simulation that changes measureFromMs is measured from its own (runs: the experiment's designs)
        own = [(x.get("label"), fixed_of(x)["measureFromMs"]) for x in runs or [] if isinstance(x, dict) and "measureFromMs" in fixed_of(x)]
        if own:
            return f"{rdma.measured_from_s((tools.BRIEF or {}).get('system') or {}):g} (in " + ", ".join(f"{l}: {float(v) / 1000:g}" for l, v in own) + ")"
    return f"{rdma.measured_from_s((tools.BRIEF or {}).get('system') or {}):g}" if tools.is_rdma(tools.BRIEF) else 2

def _test_terms(ledger, xid, hid):
    """What a test was judged against before it ran, for its ruling and a second look (the coherence audit, 2026-11-22: the ruling saw neither): the
    researcher's rival of each rule and what it said the rule gives under it, a stronger rival the supervisor named in its last review, and the
    measurements the experiment defined."""
    flat = lambda v: " ".join(str(v).split())
    checks = [r for r in ledger if r["type"] == "check" and r["body"]["experiment"] == xid and r["body"]["for"] == hid]
    rev = next((r["body"] for r in reversed(ledger) if r["type"] == "review" and r.get("by") == "supervisor" and r["body"].get("gate") == "design" and r["body"].get("for") == hid), None)
    x = next((r["body"] for r in ledger if r["id"] == xid), {})
    out = "".join(f"THE RESEARCHER'S RIVAL for the rule {flat(c['body']['decision_rule'])}: {flat(c['body']['rival'])}; it said the rule gives {str(c['body'].get('rival_predicts')).upper()} if that rival is true\n" for c in checks if c["body"].get("rival"))
    if rev and rev.get("rival_is_weak") and rev.get("stronger_rival"):
        out += f"THE STRONGER RIVAL YOU NAMED IN YOUR REVIEW: {flat(rev['stronger_rival'])} (you said the rule gives {str(rev.get('rival_outcome')).upper()} under it)\n"
    out += "".join(f"A MEASUREMENT THE EXPERIMENT DEFINED: {m['name']} = {m['stat']} of {m['of']}" + (f" against the level {m['level']}" if m.get("level") is not None else "") + f", from {_from_s(m, x.get('runs'))} s to {m.get('t_to') if m.get('t_to') is not None else 'the end'}\n" for m in x.get("measurements") or [] if isinstance(m, dict))
    return out


def batch_schema(ng, nt):
    """The answer of the batched first review: one item for each new guess (gate 0's fields) and one for each test (round 1's fields). ng, nt: the
    names of the guesses (G1, G2, ...) and the hypotheses of the tests, given back exactly (an enum: a real call wrote "H1 UDP goodput rises with
    its part"); a number gives the names G1.. and H1.. (the older form)."""
    gn = ng if isinstance(ng, list) else [f"NEW{i + 1}" for i in range(ng)]
    tn = nt if isinstance(nt, list) else [f"H{i + 1}" for i in range(nt)]
    ng, nt = len(gn), len(tn)
    GS = ground_schema_now()
    g_item = {"type": "object", "additionalProperties": False, "required": ["guess"] + GS["required"],
              "properties": {"guess": {"type": "string", "enum": gn or ["NEW1"], "description": "the guess's name in this request, exactly as its heading writes it"}, **GS["properties"]}}
    R = (REVIEW3_SCHEMA if COMP["rival"] else REVIEW3_SCHEMA_NR) if COMP["on"] else REVIEW_SCHEMA
    t_item = {"type": "object", "additionalProperties": False, "required": ["for"] + R["required"],
              "properties": {"for": {"type": "string", "enum": tn or ["H1"], "description": "the id of the hypothesis whose test this item reviews, exactly as its heading writes it"}, **R["properties"]}}
    return {"type": "object", "additionalProperties": False, "required": ["guesses", "tests"], "properties": {
        "guesses": {"type": "array", "minItems": ng, "maxItems": ng, "items": g_item, "description": "one item for each new guess, in their order"},
        "tests": {"type": "array", "minItems": nt, "maxItems": nt, "items": t_item, "description": "one item for each test, in their order"}}}


def first_review(model, brief, ledger, guesses, tests, ask_fn=None, tledger=None, new=None):
    """The batched first review of a reply (stage 4 of the coherence audit, 2026-11-22): every new guess (gate 0) and every test (round 1) in one
    request; what all of them share is written once. guesses: the guesses as stated; tests: [(hypothesis, its test, its case text or None)].
    Returns (an answer or None for each guess, an answer or None for each test, what was shown). The answers are the raw items: each is then read
    as a review of its own would be (ground_of, review_design with pre)."""
    seen = set()   # --picture on: each simulation's picture once in the request, where it first stands
    gp = [ground_of(model, brief, ledger, w, parts=True, seen=seen) for w in guesses]
    tp = [review_design(model, brief, tledger or ledger, ex, hid, case=case, parts=True, seen=seen) for hid, ex, case in tests]   # tledger: with the reply's own guesses, which a rule may compete with (stage 5)
    user = (_system_for_supervisor(brief) + f"\nWHAT HAS BEEN MEASURED SO FAR:\n{_measured(ledger)}\n\nEVERY READING OF THE SESSION, as the researcher's ledger holds them (what the tools returned "
            f"when the researcher looked: these are measurements too, and a guess may start from them):\n{_looked(ledger)}\n\n"
            + (f"THE SESSION'S EARLIER GUESSES AND HYPOTHESES:\n{gp[0]['earlier']}\n\nTHE RULINGS SO FAR:\n{gp[0]['rulings']}\n\n" if gp else "")
            + (guesses_text(tledger or ledger, new) if COMP["on"] and COMP["rival"] and tests else "")
            + f"THIS REQUEST HOLDS EVERY NEW GUESS AND EVERY NEW TEST OF THE RESEARCHER'S REPLY IN THIS TURN ({len(guesses)} guess{'es' if len(guesses) != 1 else ''}, {len(tests)} test{'s' if len(tests) != 1 else ''}). "
              "Judge each on its own, as if it were asked alone, and answer each in its own item.\n\n"
            + (f"The researcher's guesses listed above already hold this reply's new guesses ({', '.join(f'{g} is {y}' for y, g in new.items())}): the nearest earlier guess of a new guess is "
               "one from before this reply, never the guess itself.\n\n" if new and COMP["on"] and COMP["rival"] and tests else "")
            + "".join(f"== NEW GUESS NEW{i + 1} ==\nTHE RECORDS IT CITES:\n{q['cites']}\nTHE GUESS:\n{q['guess']}\n" for i, q in enumerate(gp))
            + "".join(f"== TEST OF {hid} ==\n{q['item']}" for (hid, _, _), q in zip(tests, tp))
            + (f"FOR EACH NEW GUESS (an item of guesses, named NEW1, NEW2, ... as above): {gp[0]['ask']}\n\n" if gp else "")
            + (f"FOR EACH TEST (an item of tests, by its hypothesis): {tp[0]['ask']}" if tp else ""))
    n = len(guesses) + len(tests)
    d = (ask_fn or (lambda m, u, sc: supervise(m, u, sc, 9000 + 2000 * (n - 1))))(model, user, batch_schema([f"NEW{i + 1}" for i in range(len(guesses))], [hid for hid, _, _ in tests]))   # 4,500 reasoning tokens and 1,000 more for each further item
    lead = lambda v: (m.group(1) if (m := re.match(r"\s*(NEW\d+|H\d+)\b", str(v))) else str(v))   # an id with words after it is read by its id
    gs, ts = {}, {}
    for x in d.get("guesses") or []:
        if isinstance(x, dict):
            gs.setdefault(lead(x.get("guess")), x)
    for x in d.get("tests") or []:
        if isinstance(x, dict):
            ts.setdefault(lead(x.get("for")), x)
    return [gs.get(f"NEW{i + 1}") for i in range(len(guesses))], [ts.get(hid) for hid, _, _ in tests], user


def restated_since(ledger, turn, ex, hid):
    """The guesses a test names (its hypothesis's own, and those its rules compete with) that were restated in this turn with other words: the
    batched first review read them as first stated (2026-11-27, s065 H3: the approval stood against a competitor that had changed)."""
    flat = lambda v: " ".join(str(v).split())
    h = next((r["body"] for r in ledger if r["type"] == "hypothesis" and r["id"] == hid), {})
    named = {h.get("from_why")} | {d.get("competes_with") for d in ex.get("decision_rules") or [] if d.get("for") == hid}
    was = lambda r, k: flat((r["body"]["restated"].get("was") or {}).get(k))
    return sorted(r["id"] for r in ledger if r["type"] == "why" and r.get("turn") == turn and r["id"] in named and isinstance(r["body"].get("restated"), dict)
                  and (was(r, "guess") != flat(r["body"].get("guess")) or was(r, "result") != flat(r["body"].get("result"))))   # the review shows both (B5: s057 Y24 changed its result only)


def values_before(ledger, xid, checks):
    """Which of the values a test's rules compare stood in the records before the test ran, as a fact for the ruling (2026-11-27, s065 H8: the test's
    own table, which carries the run ids of simulations not run again, was taken for earlier records). A value stood before when its simulation
    was not run again (same_as) and the value is not a measurement this test took of it (own). Returns the line, or "" when nothing can be told.
    The review of 2026-11-27 (C3): a rule is fixed before any simulation of its turn runs, so a simulation another test of the same turn ran first
    was not known to it; and a measurement an earlier experiment took of the same simulation was. Four groups, by the records: (1) of a simulation
    this test ran; (2) of a simulation run earlier in the same turn; (3) a measurement this test took of a simulation of an earlier turn, which
    no earlier simulation record holds (a reading may have shown the series: the readings say); (4) held by a simulation record of an earlier turn."""
    turn = next((r.get("turn") for r in ledger if r["id"] == xid), None)
    mine = [(i, r) for i, r in enumerate(ledger) if r["type"] == "simulation" and r.get("parent") == xid]
    sims = {r["body"].get("label"): (i, r["body"]) for i, r in mine}
    groups = {1: [], 2: [], 3: [], 4: []}
    for c in checks:
        for name, label in re.findall(r"([A-Za-z_][A-Za-z0-9_]*)@([A-Za-z0-9_]+)", str(c["body"].get("decision_rule"))):
            if label not in sims:
                continue
            at, s = sims[label]
            held = [r for r in ledger[:at] if r["type"] == "simulation" and r.get("parent") != xid and r["body"].get("run_id") == s.get("run_id") and name in (r["body"].get("metrics") or {})]
            first = next((r for r in ledger[:at] if r["id"] == s.get("same_as")), None)
            if not s.get("same_as"):
                g = 1
            elif held:
                g = 4 if any(r.get("turn") != turn for r in held) else 2
            elif name in (s.get("own") or []) and first is not None:
                g = 3 if first.get("turn") != turn else 2
            else:
                continue   # nothing the records tell
            term = f"{name}@{label}" + (f" (in {held[0]['id']})" if held else f" (of {s['same_as']}'s simulation)" if g != 1 else "")
            if not any(term in v for v in groups.values()):
                groups[g].append(term)
    if not any(groups.values()):
        return ""
    said = ((1, "of a simulation this test ran"), (2, "of a simulation run earlier in this same turn, after this test's rule was fixed"),
            (3, "a measurement this test took of a simulation of an earlier turn (computed now; whether a reading had shown that series is in the readings above)"),
            (4, "in a simulation's record of an earlier turn, so known when the rule was fixed"))
    return "OF THE VALUES THESE RULES COMPARE (facts of the records): " + "; ".join(f"{text}: {', '.join(groups[g])}" for g, text in said if groups[g]) + ".\n\n"


def test_key(ex, hid, h_text):
    """What makes a test the same in the batched first review and in round 1: its hypothesis, its rules and the simulations they name."""
    rules = [{k: d.get(k) for k in ("decision_rule", "rival", "rival_predicts", "competes_with")} for d in ex.get("decision_rules") or [] if d.get("for") == hid]   # competes_with, and the measurements below: B5
    rules.append({"measurements": [m for m in ex.get("measurements") or [] if isinstance(m, dict) and any(re.search(rf"(?<![A-Za-z0-9_]){re.escape(str(m.get('name')))}@", str(d.get("decision_rule"))) for d in ex.get("decision_rules") or [] if d.get("for") == hid)]})
    need = next((n for n in ex.get("needs") or [] if n.get("for") == hid), {})
    runs = [{k: r.get(k) for k in ("label", "params", "structure") + (("fixed",) if FIXED["on"] else ())} for r in ex.get("runs") or [] if r.get("label") in (need.get("simulations") or [q.get("label") for q in ex.get("runs") or []])]
    return json.dumps([" ".join(str(h_text).split()), rules, runs], sort_keys=True)


def rule_on(model, brief, ledger, xid, hid, doubt_if, ask_fn=None, contested=None, review=None):
    """Gate 2. The supervisor's ruling on one tested hypothesis after the harness has checked its rules: (ruling, what it was shown).
    ruling = {shows, fair, defect, result, because, retest, checks}. The checks are facts: supported needs every check HELD, refuted needs one that
    FAILED, and either needs a fair test; a ruling that does not fit is recorded as inconclusive, and the record says that the harness changed it."""
    flat = lambda v: " ".join(str(v).split())
    checks = [r for r in ledger if r["type"] == "check" and r["body"]["experiment"] == xid and r["body"]["for"] == hid]
    rules = [{"decision_rule": c["body"]["decision_rule"]} for c in checks]
    lines = "\n".join(f"  [{c['id']}] {flat(c['body']['decision_rule'])}  ->  {c['body']['with_numbers']}  :  {c['body']['result'].upper()}"
                       + "".join(f"  (note: {q['left']} against {q['right']} differ by {q['percent']:.3g} %)" for q in c["body"].get("within_tolerance") or []) for c in checks)
    named = sorted({l for c in checks for l in re.findall(r"@([A-Za-z0-9_]+)", c["body"]["decision_rule"])})   # v2 (B10): under the test, only the simulations its rules name
    rest = _measured(ledger, xid, named, others=True)
    comp = competitor_text(ledger, [c["body"] for c in checks if c["body"].get("competes_with")][:1]) if COMP["on"] else ""   # v2 (B2): the competing guess in the researcher's words, as at the review
    user = (_system_for_supervisor(brief) + "\n" + _case(ledger, hid, rules) + comp + f"\nTHE SIMULATIONS THIS TEST'S RULES NAME, as measured:\n{_measured(ledger, xid, named, pictures=True)}\n\n"
            + (f"OTHER SIMULATIONS OF THE SAME EXPERIMENT (they belong to other tests of it, not to this one):\n{rest}\n\n" if rest != "  (nothing yet)" else "")
            + f"THE BASELINE and what was measured before:\n{_measured([r for r in ledger if not (r['type'] == 'evidence' and r['body']['experiment'] == xid)])}\n\n"
            f"EVERY READING OF THE SESSION, as the researcher's ledger holds them (what the tools returned when the researcher looked: measurements too):\n{_looked(ledger)}\n\nTHE HARNESS'S CHECKS (facts):\n{lines}\n\n" + values_before(ledger, xid, checks) + _test_terms(ledger, xid, hid) + "\n" + (f"Before the simulations you wrote what would make you doubt this test: {doubt_if}\n\n" if doubt_if else "")
            + (f"BEFORE IT RAN, the review of this test ended with you still objecting, after the last round: {flat(contested)}\n\n" if contested else "")   # contested (2026-11-22)
            + "What does this test show about the hypothesis? supported: every check HELD and the test was a fair one. refuted: a check FAILED and the test was a fair one. inconclusive: the test "
              "was not fair (name the defect and what a fair test would compare), or the checks disagree. A check that failed because another setting limited the result, or one that held "
              "although it would have held under a rival explanation too, is not a fair test. The defects: " + "; ".join(f"{k}: {v}" for k, v in DEFECTS.items()) + "."
            + ("" if LOOK_AFTER_REPLY else f"\n\nTHE FINDINGS SO FAR:\n{findings_for_supervisor(ledger)}\n" + SUP_FINDINGS_ASK))   # findings (2026-11-22); since 2026-11-27 the supervisor's findings come from its look after the researcher's reply
    if COMP["on"]:   # the same three questions with the result in hand (stage 5)
        return _rule3(model, ledger, user, hid, checks, review, ask_fn)
    d = (ask_fn or supervise)(model, user, RULING_SCHEMA)
    res = [c["body"]["result"] for c in checks]
    fits = {"supported": all(x == "held" for x in res) and d["fair"], "refuted": any(x == "failed" for x in res) and d["fair"], "inconclusive": True}.get(d["result"], False)
    ruling = {"shows": flat(d["shows"]), "fair": bool(d["fair"]), "defect": d["defect"] if d["defect"] in DEFECTS else "none", "result": d["result"] if fits else "inconclusive", "because": flat(d["because"]),
              "retest": flat(d.get("retest") or ""), "checks": [c["id"] for c in checks], "findings": list(d.get("findings") or []) if isinstance(d.get("findings"), list) else [], **({"findings_cut": True} if d.get("findings_cut") else {}), **({} if fits else {"changed_by_harness": f"the supervisor said {d['result']}, which does not fit the checks ({', '.join(res)}) or its own finding that the test was {'fair' if d['fair'] else 'not fair'}"})}
    return ruling, user


# ---- the supervisor's look after each test, without rivals (2026-12-13, the operator: "in the mode without rivals, bring back the supervisor's look
# after each test. The harness still rules on the prediction from its rule. The supervisor then answers one question with the result in hand: does
# this result decide the whole idea, only the prediction, or only a part of the idea (which part)? The ideas list shows its answer beside the ruling.
# An idea counts as failed or confirmed only when the supervisor says the result decides the whole idea.") --test-look on, with --no-rival and --ideas ----
TEST_LOOK = {"on": False}
DECIDES = {"the whole idea": "whole", "only the prediction": "prediction", "only a part of the idea": "part"}
DECIDES_SAYS = {"whole": "it decides the whole idea", "prediction": "it decides only the prediction", "part": "it decides only a part of the idea"}
TEST_LOOK_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["decides", "part", "because"], "properties": {
    "decides": {"type": "string", "enum": list(DECIDES), "description": "what this result decides"},
    "part": {"type": "string", "description": "only a part of the idea: which part, in the idea's own terms; otherwise empty"},
    "because": {"type": "string", "description": "one or two sentences: what in the idea the prediction carries, and what it leaves untouched"}}}
TEST_LOOK_TOKENS = 9000
TEST_LOOK_ASK = ("A TEST HAS RUN, AND THE HARNESS HAS RULED ON ITS PREDICTION FROM ITS RULE: {vid} {result} ({because}). That ruling stands.\n"
                 "With the result in hand, answer one question: does this result decide the whole idea, only the prediction, or only a part of the "
                 "idea (which part)? The idea is the researcher's proposed cause for a result; the hypothesis is what it predicted from the idea.")


def test_look(model, brief, ledger, vid, ask_fn=None):
    """--test-look on: the supervisor's look at the harness's ruling vid (supported or refuted) on a hypothesis that comes from an idea. Returns
    (answer, what it was shown), answer = {decides: whole | prediction | part, part, because}; None when there is nothing to ask (an inconclusive
    ruling, which decides nothing; a hypothesis from no idea)."""
    flat = lambda v: " ".join(str(v).split())
    by = {r["id"]: r for r in ledger}
    v = by.get(vid)
    if not v or v["body"].get("result") not in ("supported", "refuted"):
        return None
    hid, xid = v["body"].get("for"), v["body"].get("experiment")
    h = by.get(hid)
    y = by.get(((h or {}).get("body") or {}).get("from_why"))
    if not h or not y or y["type"] != "why":
        return None
    checks = [by[c] for c in v["body"].get("checks") or [] if c in by]
    lines = "\n".join(f"  [{c['id']}] {flat(c['body']['decision_rule'])}  ->  {c['body']['with_numbers']}  :  {c['body']['result'].upper()}" for c in checks)
    named = sorted({l for c in checks for l in re.findall(r"@([A-Za-z0-9_]+)", c["body"]["decision_rule"])})
    w = y["body"]
    user = (_system_for_supervisor(brief) + "\n"
            + f"THE IDEA {y['id']} (turn {y['turn']}), the researcher's proposed cause:\nTHE RESULT it explains: {flat(w.get('result'))}\nTHE IDEA: {flat(w.get('guess'))}\n"
            + (f"What would make it so, not directly visible: {flat(w['unseen'])}\n" if w.get("unseen") else "")
            + f"THE HYPOTHESIS {hid}, from it: {flat(h['body'].get('text'))}\n" + (f"ITS PREDICTION: {flat(h['body']['prediction'])}\n" if h["body"].get("prediction") else "")
            + f"\nTHE SIMULATIONS ITS RULES NAME, as measured:\n{_measured(ledger, xid, named, pictures=True)}\n\nTHE HARNESS'S CHECKS (facts):\n{lines}\n\n"
            + TEST_LOOK_ASK.format(vid=vid, result=v["body"]["result"].upper(), because=flat(v["body"].get("because"))))
    listed = idea_findings(ledger, y["id"]) if CLOSE_PART["on"] and v["body"]["result"] == "supported" else []   # --close-part on: a held test, the idea's open findings
    if listed:
        user += "\n\n" + CLOSE_PART_HEAD + "\n".join(f"  [{f['id']}] {flat(f['text'])[:300]}" for f in listed) + "\n" + CLOSE_PART_ASK
    d = (ask_fn or supervise)(model, user, close_part_schema([f["id"] for f in listed]) if listed else TEST_LOOK_SCHEMA, TEST_LOOK_TOKENS)
    dec = DECIDES.get(flat(d.get("decides")).lower())
    if dec is None:
        raise ValueError(f"the supervisor's look answered decides = {flat(d.get('decides'))[:60]!r}, none of the three")
    return {"decides": dec, "part": flat(d.get("part") or "") if dec == "part" else "", "because": flat(d.get("because") or ""),
            **({"finding": flat(d.get("finding") or "none")[:40]} if listed else {})}, user


def look_rulings(model, brief, ledger, turn, vids, log, ask_fn=None):
    """--test-look on: the supervisor's look at each of these rulings of the harness (test_look), sent together when there are several: what the
    result decides of its idea. A review record each (gate test_look, parent the ruling), and log(id, "test_look", shown, answer) as its other calls
    (supervisor.jsonl); a look that cannot be read leaves a note, and that ruling decides nothing of the idea. ask_fn: a stand-in for the checks.
    Returns the looks asked which finding their part explains (--close-part on): [(ruling, look, answer)], for part_close once the answer's own
    decisions are in (nothing is closed here, so each request stays as it was sent ahead)."""
    reqs = [(vid, asked_first(lambda take, vid=vid: test_look(model, brief, ledger, vid, ask_fn=take))) for vid in vids]
    reqs = [(vid, r) for vid, r in reqs if r]
    if len(reqs) > 1 and ask_fn is None:
        supervise_ahead(model, [(u, sc, mt, {"step": "test_look", "about": vid, "round": None, "by": None}) for vid, (u, sc, mt) in reqs])
    named = []
    for vid, _r in reqs:
        v = next(r for r in ledger if r["id"] == vid)
        try:
            stage("test_look", vid)
            got = test_look(model, brief, ledger, vid, ask_fn=ask_fn)
        except Exception as e:   # its look is not needed to go on (as the look for findings): a note, and the session goes on
            append(ledger, turn, "note", vid, {"text": f"the supervisor's look at {vid} could not be read ({type(e).__name__}): the ruling stands, and it decides nothing of the idea"})
            continue
        if got is None:
            continue
        d, saw = got
        hid = v["body"]["for"]
        yid = next((r["body"].get("from_why") for r in ledger if r["id"] == hid), None)
        gid = append(ledger, turn, "review", vid, {"gate": "test_look", "for": hid, "verdict": vid, "idea": yid, **d}, by="supervisor")
        log(gid, "test_look", saw, d)
        if "finding" in d:   # --close-part on
            named.append((vid, gid, d))
    AHEAD.clear()
    return named


def look_of(ledger, vid):
    """--test-look on: the supervisor's look at the ruling vid (its review record's body), or None."""
    return next((r["body"] for r in reversed(ledger) if r["type"] == "review" and r.get("by") == "supervisor" and r["body"].get("gate") == "test_look"
                 and r["body"].get("verdict") == vid), None)


# --keep-open (queue item 2 after s089; the operator, 2026-12-15: "keep an idea open when its only failed tests decided only the prediction (s089 lost
# DCTCP's climb, Y14, this way; s088 lost the drops)"). In every case on record the idea was closed by the researcher's own revision after such a test,
# and the revision kept only a part of it (s089 Y14 -> Y16; s088 Y15 -> Y27, Y23 -> Y28, Y29 -> Y35). With it on (needs --test-look on), a new guess that
# revises such an idea is recorded beside it: the old one stays open (worth verifying), the new one keeps the pointer as "beside", and a note says why.
# A give-up (drop) is left as it is: it carries the researcher's own reason.
KEEP_OPEN = {"on": False}


def kept_open(ledger, y):
    """--keep-open on: [{hypothesis, ruling, look}] for y's failed tests when every one of them, in the supervisor's look, decides only the prediction
    and none of y's tests decided the whole idea; else None (then a revision closes it, as before)."""
    fails = []
    for h in ledger:
        if h["type"] != "hypothesis" or h["body"].get("from_why") != y:
            continue
        v = standing_ruling(ledger, h["id"])
        if v is None or v["body"].get("result") not in ("supported", "refuted"):
            continue
        lk = look_of(ledger, v["id"])
        if not lk or lk.get("decides") == "whole":
            return None
        if v["body"]["result"] == "refuted":
            if lk.get("decides") != "prediction":
                return None
            fails.append({"hypothesis": h["id"], "ruling": v["id"], "look": next(q["id"] for q in reversed(ledger) if q["type"] == "review" and q["body"] is lk)})
    return fails or None


def kept_open_words(old, new, kept):
    """The note to the researcher when --keep-open keeps old open beside new."""
    hs = ", ".join(x["hypothesis"] for x in kept)
    looks = ", ".join(x["look"] for x in kept)
    return (f"{old} stays open: its only failed test{'s' if len(kept) > 1 else ''}, {hs}, decided only the prediction (the supervisor's look {looks}), not "
            f"its mechanism; {new} is recorded beside it, not in its place. Test {old}'s mechanism, or give it up with a reason")


# --close-part (the operator's decision 3f of 2026-12-18: "closing: a passed test ruled to decide a part closes the finding about that part"). Since s087
# the look answered "part" 141 times and "whole" never, so no idea was confirmed and 12 of 585 findings ever closed. The look's part is in the idea's
# own words and names no finding; the records tie a finding to an idea only by the decisions on it (they name the idea, an idea linked to it by revises
# or beside, or a hypothesis from one of them). With the switch on, the look at a held ruling is also shown those findings still open and names the
# one its part explains, or none; when it says "only a part", the harness closes that finding after the answer's own decisions (a decision of the
# harness: refs the ruling and the look). A finding raised again is a new finding, as before. Needs --test-look on.
CLOSE_PART = {"on": False}
CLOSE_PART_HEAD = "THE OPEN FINDINGS TIED TO THIS IDEA (by the researcher's decisions on them; a finding is what the results do not yet explain):\n"
CLOSE_PART_ASK = ("One more question, as the test held: if this result decides only a part of the idea, does that part explain the measured result one "
                  "of these findings names? If so, give that finding in finding (the harness then closes it); otherwise none.")


def idea_kin(ledger, y):
    """y and the ideas linked to it by revises or beside (--keep-open), in either direction and through each other."""
    links = [(r["id"], r["body"].get(k)) for r in ledger if r["type"] == "why" for k in ("revises", "beside") if r["body"].get(k)]
    kin, grew = {y}, True
    while grew:
        grew = False
        for a, b in links:
            if (a in kin) != (b in kin):
                kin |= {a, b}
                grew = True
    return kin


def idea_findings(ledger, y):
    """--close-part on: the findings not closed that the records tie to the idea y: a decision on it named y, an idea of y's kin, or a hypothesis
    from one of them (finding_states' links). In ledger order."""
    kin = idea_kin(ledger, y)
    tied = kin | {r["id"] for r in ledger if r["type"] == "hypothesis" and r["body"].get("from_why") in kin}
    return [f for f in finding_states(ledger).values() if f["status"] in ("open", "working", "parked") and tied & set(f["links"])]


def close_part_schema(ids):
    """--close-part on: the look's answer format with finding (one of the listed findings, or none) after part."""
    p = TEST_LOOK_SCHEMA["properties"]
    return {**TEST_LOOK_SCHEMA, "required": ["decides", "part", "finding", "because"], "properties": {"decides": p["decides"], "part": p["part"],
            "finding": {"type": "string", "enum": list(ids) + ["none"], "description": "only a part of the idea: the finding above whose measured result that part explains; otherwise none"},
            "because": p["because"]}}


def part_close(ledger, turn, vid, gid, d):
    """--close-part on: the harness closes the finding the look gid (answer d) names, when the ruling vid held, the look says it decides only a part of
    the idea, and that finding is one its request listed (the idea's open findings before the look) and still not closed. A decision of the harness
    (refs: the ruling and the look; auto: why). Its id, or None: nothing closes."""
    by, at = {r["id"]: r for r in ledger}, next((i for i, r in enumerate(ledger) if r["id"] == gid), None)
    v, m = by.get(vid), re.match(r"\s*(F\d+)\b", str(d.get("finding") or ""))
    h = by.get(((v or {}).get("body") or {}).get("for")) or {"body": {}}
    y = h["body"].get("from_why")
    if not (v and m and y and at is not None and d.get("decides") == "part" and v["body"].get("result") == "supported"):
        return None
    fid = m.group(1)
    if fid not in [f["id"] for f in idea_findings(ledger[:at], y)] or (finding_states(ledger).get(fid) or {}).get("status") not in ("open", "working", "parked"):
        return None
    return append(ledger, turn, "decision", fid, {"for": fid, "action": "close", "refs": [vid, gid], "reason": "",
                                                  "auto": f"{h['id']}'s test held ({vid}) and the supervisor's look {gid} says it decides a part of {y} that explains {fid}"
                                                          + (f": {_cut(d.get('part'), 300)}" if d.get("part") else "")}, by="harness")


# ---- a reading on record may show a guess holds (--shown-by-reading on; 2026-12-13, the operator: "A DIRECT MEASUREMENT COUNTS AS A TEST. When the
# researcher says that a reading on record decides an idea, and the supervisor agrees, the idea's standing becomes "shown by a reading", with the reading's
# id. The supervisor answers in a call it already makes, with yes or no and one sentence. A hypothesis given up as "already readable" then no longer leaves
# its idea "not tested"."). The researcher names the guess and the reading in shown_by_reading: a record shown_by_reading (L1, L2, ...). The supervisor
# answers in its look after a reply (sup_findings_of), the next one it makes (no call of its own): a review record (gate shown_by_reading, parent the
# claim) with yes or no and one sentence. Yes: the guess stands as shown by that reading (idea_list). Needs --ideas on.
SHOWN = {"on": False}
# after s089 (2026-12-15): a claim of this kind that named a guess of the same answer, by the id it was about to get, was refused as "not on record"
# (N48-N50: Y30, Y31, Y32, never asked again), because the claims were checked against the ledger before the answer's guesses were recorded.
# --shown-same-answer on: such a claim waits until the answer's guesses are sorted out, names the id its guess got (as a hypothesis's from_why
# does), and is recorded after it; a claim on a guess of the answer that was not accepted is refused, and says so. Off: as before.
SHOWN_SAME = {"on": False}
SHOWN_AFTER = "testing one is your choice."   # the end of the ideas' sentences in the instructions (IDEAS_CHAIN): the rule goes after it
# The rule in full stands in the instructions and counts under their limit of 10,500 characters (the operator, 2026-12-13: the answer format's
# descriptions are not read by the model: on the local model server the format only constrains what it writes). The operator's answer of the same
# evening: a reading may also show an idea wrong; with the supervisor's yes the standing is "contradicted by a reading".
SHOWN_TEXT = (" A reading on record that already shows a guess holds, or that it is wrong, as a test of it would (also one for which you give up a hypothesis "
              "as already readable), goes in shown_by_reading: guess, reading, shows (holds or wrong) and how (one sentence); if the supervisor agrees, "
              "the guess stands as shown or contradicted by that reading.")
SHOWS = {"holds": "holds", "wrong": "is wrong"}
SHOWN_FIELD = {"type": "array", "description": "readings on record that already show a guess holds or is wrong; may be empty",
               "items": {"type": "object", "additionalProperties": False, "required": ["guess", "reading", "shows", "how"],
                         "properties": {"guess": {"type": "string", "description": "the guess's id (for example Y3)"},
                                        "reading": {"type": "string", "description": "the reading's id (for example T5)"},
                                        "shows": {"type": "string", "enum": list(SHOWS), "description": "holds or wrong"},
                                        "how": {"type": "string", "description": "one sentence: which of the reading's numbers show it"}}}}
SHOWN_ASK = ("FOR EACH CLAIM ABOVE (by its id, for example L1): does the reading show what the researcher says, that the guess holds or that it is wrong, "
             "as a test of the guess would? Answer yes or no, and one sentence. Yes only when the reading's own numbers show it, not only that they do not "
             "contradict it (or do not support it).")
SHOWN_ANSWERS = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["claim", "answer", "because"],
                                            "properties": {"claim": {"type": "string"}, "answer": {"type": "string", "enum": ["yes", "no"]}, "because": {"type": "string"}}}}


def shown_format(schema):
    """--shown-by-reading on: the answer format with shown_by_reading, right after drop (in the properties and in required)."""
    props, req = {}, []
    for k, v in schema["properties"].items():
        props[k] = v
        if k == "drop":
            props["shown_by_reading"] = SHOWN_FIELD
    for k in schema["required"]:
        req.append(k)
        if k == "drop":
            req.append("shown_by_reading")
    if "shown_by_reading" not in props or "shown_by_reading" not in req:
        raise ValueError("the answer format has no drop: --shown-by-reading on puts its field after it")
    return {**schema, "properties": props, "required": req}


def shown_pending(ledger):
    """--shown-by-reading on: the researcher's claims the supervisor has not answered yet (asked in its next look)."""
    answered = {r["body"].get("for") for r in ledger if r["type"] == "review" and r["body"].get("gate") == "shown_by_reading"}
    return [r for r in ledger if r["type"] == "shown_by_reading" and r["id"] not in answered]


def shown_part(ledger, claims):
    """--shown-by-reading on: the part of the supervisor's look that asks about the claims: each with what it says (holds or is wrong), the result its
    guess is about, the guess, the reading in full (as the researcher's ledger holds it) and the researcher's sentence; then the question."""
    by, forms, flat = {r["id"]: r for r in ledger}, reading_forms(ledger), lambda v: " ".join(str(v).split())
    out = "THE RESEARCHER SAYS A READING ON RECORD ALREADY SHOWS THAT A GUESS HOLDS, OR THAT IT IS WRONG:\n"
    for c in claims:
        b = c["body"]
        w = by.get(b["guess"]) or {"turn": "?", "body": {}}
        out += (f"== {c['id']} (turn {c['turn']}): THE READING {b['reading']} SHOWS THAT THE GUESS {b['guess']} {SHOWS.get(b.get('shows'), 'holds').upper()} ==\n"
                f"THE RESULT the guess is about: {flat(w['body'].get('result'))}\nTHE GUESS {b['guess']} (turn {w['turn']}): {flat(w['body'].get('guess'))}\n"
                f"THE READING {b['reading']}:\n{forms.get(b['reading'], '(not in the ledger)')}\nTHE RESEARCHER: {flat(b['how'])}\n")
    return out + "\n" + SHOWN_ASK


def take_shown(ledger, turn, claims, answers, saw, log):
    """--shown-by-reading on: the supervisor's answers to the claims, a review record each (gate shown_by_reading, parent the claim), logged with what
    the look was shown. A claim it did not answer stays pending: it is asked again in the supervisor's next look. The ids written."""
    got = {}
    for x in answers or []:
        m = re.match(r"\s*(L\d+)\b", str(x.get("claim") or "")) if isinstance(x, dict) else None
        if m and x.get("answer") in ("yes", "no") and str(x.get("because") or "").strip():
            got.setdefault(m.group(1), x)
    out = []
    for c in claims:
        x = got.get(c["id"])
        if x is not None:
            gid = append(ledger, turn, "review", c["id"], {"gate": "shown_by_reading", "for": c["id"], "guess": c["body"]["guess"], "reading": c["body"]["reading"],
                                                           "shows": c["body"].get("shows", "holds"), "answer": x["answer"], "because": " ".join(str(x["because"]).split())},
                         by="supervisor")
            log(gid, "shown_by_reading", saw, x)
            out.append(gid)
    return out


def shown_by(ledger):
    """--shown-by-reading on: {guess: {reading, claim, review, because, shows}}: the latest claim on each guess the supervisor agreed with (holds: the
    guess is shown by the reading; wrong: contradicted by it)."""
    claims = {r["id"]: r for r in ledger if r["type"] == "shown_by_reading"}
    out = {}
    for r in ledger:
        if r["type"] == "review" and r["body"].get("gate") == "shown_by_reading" and r["body"].get("answer") == "yes" and r["body"].get("for") in claims:
            c = claims[r["body"]["for"]]
            out[c["body"]["guess"]] = {"reading": c["body"]["reading"], "claim": c["id"], "review": r["id"], "because": r["body"].get("because"), "shows": c["body"].get("shows", "holds")}
    return out


def shown_claims(ledger, y, final=False):
    """--shown-by-reading on: every reading named for the guess y, with what the supervisor answered: agreed, not agreed, or (not answered) waiting for
    its next look; at the final report: claimed, not checked (the operator, 2026-12-13: "A claim never answered is shown in the report as 'claimed,
    not checked'")."""
    ans = {r["body"].get("for"): r for r in ledger if r["type"] == "review" and r["body"].get("gate") == "shown_by_reading"}
    out = []
    for c in (r for r in ledger if r["type"] == "shown_by_reading" and r["body"].get("guess") == y):
        a = ans.get(c["id"])
        out.append({"claim": c["id"], "reading": c["body"]["reading"], "shows": c["body"].get("shows", "holds"),
                    "status": ("claimed, not checked" if final else "waiting for the supervisor") if a is None else "agreed" if a["body"].get("answer") == "yes" else "not agreed",
                    **({"review": a["id"], "because": a["body"].get("because") or ""} if a is not None else {})})
    return out


def shown_said(ledger, y, final=False):
    """--shown-by-reading on: the readings named for the guess y that the supervisor did not agree with, or has not answered yet, in words ("" if none)."""
    out = []
    for c in shown_claims(ledger, y, final):
        head = f"the reading {c['reading']} named as showing it {SHOWS.get(c['shows'], 'holds')} ({c['claim']})"
        if c["status"] == "not agreed":
            out.append(f"{head}: the supervisor: no, {_cut(c['because'], 160)}")
        elif c["status"] in ("claimed, not checked", "waiting for the supervisor"):
            out.append(f"{head}: " + ("claimed, not checked" if c["status"] == "claimed, not checked" else "the supervisor has not answered yet"))
    return "; ".join(out)


# ---- the start of a run is part of the experiment (--run-start on; 2026-12-13, the operator: "Say in the brief's description that what happens before
# measuring begins belongs to the explanation. "Before the measured window" is not accepted as a reason to park a finding. The harness refuses such a
# park and says why."). The sentence goes at the end of the brief's description, which both agents read (a new session's; session.json keeps it);
# a park whose reason puts the finding before the measured window is refused with RUN_START_REFUSED (settle_findings). The operator's answer of the
# same evening: "Let the supervisor judge each park in its look, yes or no with one sentence. Keep the text pattern as a first, quick refusal": every
# park that passes the pattern is asked in the supervisor's next look (no call of its own); no: the harness opens the finding again (a decision
# "reopen" by the harness), and it is due at once.
RUN_START = {"on": False}
RUN_START_SENTENCE = " What happens before measuring begins is part of the experiment: the start of each run belongs to the explanation."
BEFORE_WINDOW = re.compile(r"\b(?:before|outside|prior to|ahead of|precede\w*)\s+(?:the\s+|its\s+|our\s+|each\s+)?(?:measur\w*|\d+(?:\.\d+)?\s*ms\b)|\bpre-?measur\w*|\bunmeasured\b"
                           r"|\b(?:not|never)\s+(?:in|inside|within|part of)\s+(?:the\s+)?measur\w*\s+(?:window|part|period|interval|time)|\b(?:is|are|was|were)\s+not\s+measured\b", re.I)
RUN_START_REFUSED = ("a finding is not parked because it lies before the measured window: what happens before measuring begins belongs to the explanation "
                     "(the brief's description says so). Work on it (a reading of the run's start, for example a series from 0 ms), close it with what explains it, "
                     "or park it for another reason")
PARK_ASK = ("FOR EACH PARK ABOVE (by its id, for example A12): does it stand? It does not stand when its reason sets the finding aside because it happens "
            "before measuring begins or outside the measured window, in any words: what happens before measuring begins belongs to the explanation. "
            "Answer yes (it stands) or no, and one sentence.")
PARK_ANSWERS = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["park", "answer", "because"],
                                           "properties": {"park": {"type": "string"}, "answer": {"type": "string", "enum": ["yes", "no"]}, "because": {"type": "string"}}}}


def before_window(reason):
    """--run-start on: whether a park's reason puts the finding before (or outside) the measured window."""
    return bool(BEFORE_WINDOW.search(str(reason or "")))


def parks_pending(ledger):
    """--run-start on: the researcher's parks the supervisor has not judged yet and that still stand (no later decision on their finding), asked in its
    next look."""
    judged = {r["body"].get("for") for r in ledger if r["type"] == "review" and r["body"].get("gate") == "park"}
    last = {r["body"].get("for"): r["id"] for r in ledger if r["type"] == "decision"}
    return [r for r in ledger if r["type"] == "decision" and r.get("by") == "model" and r["body"].get("action") == "park" and r["id"] not in judged
            and last.get(r["body"].get("for")) == r["id"]]


def parks_part(ledger, parks):
    """--run-start on: the part of the supervisor's look that asks about the parks: each with its finding and the researcher's reason; then the question."""
    fs = finding_states(ledger)
    out = "THE RESEARCHER PARKED THESE FINDINGS (set aside for now):\n"
    for p in parks:
        b, f = p["body"], fs.get(p["body"]["for"]) or {}
        out += (f"== {p['id']} (turn {p['turn']}): THE PARK OF {b['for']} ==\nTHE FINDING {b['for']} (raised by {'the researcher' if f.get('by') == 'model' else 'you'} "
                f"in turn {f.get('turn', '?')}): {_flat(f.get('text', ''))}\nTHE REASON: {_flat(b.get('reason', ''))}\n")
    return out + "\n" + PARK_ASK


def take_parks(ledger, turn, parks, answers, saw, log):
    """--run-start on: the supervisor's answers on the parks, a review record each (gate park, parent the park). No: the finding is opened again (a
    decision "reopen" by the harness), unless a later decision of the researcher already stands on it. A park it did not answer stays pending."""
    got = {}
    for x in answers or []:
        m = re.match(r"\s*(A\d+)\b", str(x.get("park") or "")) if isinstance(x, dict) else None
        if m and x.get("answer") in ("yes", "no") and str(x.get("because") or "").strip():
            got.setdefault(m.group(1), x)
    out = []
    for p in parks:
        x = got.get(p["id"])
        if x is None:
            continue
        fid, because = p["body"]["for"], " ".join(str(x["because"]).split())
        gid = append(ledger, turn, "review", p["id"], {"gate": "park", "for": p["id"], "finding": fid, "answer": x["answer"], "because": because}, by="supervisor")
        log(gid, "park", saw, x)
        out.append(gid)
        last = [r for r in ledger if r["type"] == "decision" and r["body"].get("for") == fid]
        if x["answer"] == "no" and last and last[-1]["id"] == p["id"]:
            out.append(append(ledger, turn, "decision", fid, {"for": fid, "action": "reopen", "refs": [], "reason": because, "after": gid}, by="harness"))
    return out


def look_extra(ledger, claims, parks, closes=()):
    """The parts added to the supervisor's look after a reply, and their answers' fields: the claims (--shown-by-reading on), the parks (--run-start on),
    the closes (--close-by-idea on)."""
    text, props = [], {}
    if claims:
        text.append(shown_part(ledger, claims))
        props["readings"] = SHOWN_ANSWERS
    if parks:
        text.append(parks_part(ledger, parks))
        props["parks"] = PARK_ANSWERS
    if closes:
        text.append(closes_part(ledger, closes))
        props["closes"] = CLOSE_ANSWERS
    return "\n\n".join(text), props


# ---- a finding is closed only by a tested idea (--close-by-idea on; 2026-12-13, the operator: "A finding can be closed only when the decision names an
# idea that answers it and that idea is tested (the second look says "the whole idea") or shown by a reading. A close that names only readings or runs
# is refused, with a note that says what is missing. The supervisor confirms each closing in its look, yes or no with one sentence, as it does for
# parks. On a no the finding returns as due."). A close names an idea (a Y id) the ideas list shows as confirmed (a test whose result, in the
# supervisor's look, decides the whole idea, and it held) or shown by a reading; an idea that failed, is contradicted by a reading, given up, or only
# tested does not answer a finding (the harness's reading of "tested (the second look says the whole idea)": an idea that answers a finding must hold).
# The other records it names stay with it; its reason is kept. The supervisor's next look confirms each close that still stands: on a no the harness
# opens the finding again (a decision "reopen", of: close), and an open finding is DUE at once. Needs --ideas on, and --test-look or --shown-by-reading
# on (without them no idea could close a finding).
CLOSE_BY_IDEA = {"on": False}
CLOSE_OLD = "close: refs names the evidence, checks, rulings or readings that explain it."
CLOSE_NEW = ("close: refs names the idea that answers it, one the IDEAS list shows as confirmed or shown by a reading, and reason says how (one sentence); "
             "the supervisor confirms each close in its next look, and on a no the finding is DUE again.")
CLOSE_QUALIFY = ("confirmed", "shown by a reading")
CLOSE_ASK = ("FOR EACH CLOSE ABOVE (by its id, for example A12): does the idea answer the finding, that is, does it explain the measured result the "
             "finding names, with the numbers on record? Answer yes or no, and one sentence.")
CLOSE_ANSWERS = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["close", "answer", "because"],
                                            "properties": {"close": {"type": "string"}, "answer": {"type": "string", "enum": ["yes", "no"]}, "because": {"type": "string"}}}}
CLOSE_IS = {"not tested": "is not tested", "tested": "is tested, but no look says a result decides the whole idea", "failed": "failed",
            "contradicted by a reading": "is contradicted by a reading", "given up": "is given up"}


def close_missing(ledger, refs):
    """--close-by-idea on: "" when refs name an idea the ideas list shows as confirmed or shown by a reading; else the note that says what is missing."""
    ideas = {i["id"]: i for i in idea_list(ledger)}
    ys = [x for x in refs if x in ideas]
    if any(ideas[y]["standing"] in CLOSE_QUALIFY for y in ys):
        return ""
    head = ("a finding is closed only by an idea that answers it, one the IDEAS list shows as confirmed (its test, in the supervisor's look, decides the "
            "whole idea) or shown by a reading")
    if not ys:
        return head + f": this close names {'only ' + ', '.join(refs) if refs else 'nothing'} and no idea. Missing: the idea (its Y id) in refs"
    open_ = any(ideas[y]["standing"] in ("not tested", "tested") for y in ys)
    return (head + ": " + "; ".join(f"{y} {CLOSE_IS.get(ideas[y]['standing'], 'is ' + ideas[y]['standing'])}" for y in ys)
            + (". Missing: a test of it whose result decides the whole idea, or a reading that shows it (shown_by_reading)" if open_ else ". Missing: an idea that holds"))


# ---- the trim (--trim on; item (f) of the four-principles review, 2026-12-12; the operator, 2026-12-13: make room within 10,500 characters by it,
# and say what was cut). Cuts what each turn's message or the brief says again, and what only explains how the supervisor works inside. One sentence
# is corrected, not cut: with --test-look on an idea fails only by a whole-idea look, not when every hypothesis from it was refuted.
TRIM = {"on": False}
TRIM_CUTS = [
    ("A supervisor works apart from you. It proposes nothing and never sees your notes or your reasons; it is shown your guess, your hypothesis, your decision rule, "
     "the planned simulations, the measured numbers and what the tools returned. It checks two steps:",
     "A supervisor works apart from you: it sees what you state and what was measured, not your notes or reasons. It checks two steps:"),
    ("A guess it does not accept comes back to you once, in the same turn, to restate; one that says again what an earlier guess says is joined to that guess;",
     "One it does not accept comes back to you once, in the same turn, to restate; one that repeats an earlier guess is joined to it;"),
    ("If one does not pass, it says what is wrong and you repair that test at once (three rounds at most, the first proposal counted); the other tests run afterwards.",
     "If one does not pass, you repair that test at once (three rounds at most)."),
    (" otherwise (a rule that could not be checked, or a test run while the supervisor still objected after the last round) inconclusive.", " otherwise inconclusive."),
    (" They stay in the ledger.", ""),
    ("metrics, series and measure read what a simulation you already ran recorded; probe makes a finer record of such a simulation (the brief's text of the tool probe "
     "lists every column it records) by running it again with taps that only listen. ", "The brief says what each tool reads. "),
    ("(the ids of the records it starts from, for example E0, S2, C1, V1, a reading T7, an objection of the supervisor G4, a finding F2, or the word brief: any record, old or new)",
     "(the ids of the records it starts from, any record, or the word brief)"),
    (" with their standing (not tested; tested, held or failed; given up); testing one", " with their standing; testing one"),
    (" A hypothesis is a consequence that would come out differently if your guess were wrong.", ""),
    (" The harness computes them with taps that only listen: a measurement cannot change a result.", ""),
    (" A rule the harness cannot read comes back to you as a round of that test. The harness checks it from the measured values: HELD or FAILED.", ""),
    (" Every turn says how many are left and how many new ones its experiment may run.", ""),
    ("If a part of your answer cannot be used, the harness leaves that part out, accepts the rest, and says in a note which part and why: read the note and repair that part. ", ""),
    (" (every turn says how a rule treats it)", ""),
]
TRIM_LOOK = ("A guess is refuted when every hypothesis from it was refuted: no new hypothesis comes from it, a new guess may revise it.",
             "An idea fails only when the supervisor's look says a refuting result decides the whole idea: then no new hypothesis comes from it, a new guess may revise it.")


def trimmed(system):
    """--trim on: the instructions with TRIM_CUTS applied, each found exactly once (else the session does not start)."""
    cuts = TRIM_CUTS + ([TRIM_LOOK] if TEST_LOOK["on"] else [])
    for old, new in cuts:
        if system.count(old) != 1:
            raise ValueError(f"--trim on: {system.count(old)} times in the instructions, expected once: {old[:80]}")
        system = system.replace(old, new)
    return system


def closes_pending(ledger):
    """--close-by-idea on: the researcher's closes the supervisor has not confirmed or refused yet and that still stand, asked in its next look."""
    judged = {r["body"].get("for") for r in ledger if r["type"] == "review" and r["body"].get("gate") == "close"}
    last = {r["body"].get("for"): r["id"] for r in ledger if r["type"] == "decision"}
    return [r for r in ledger if r["type"] == "decision" and r.get("by") == "model" and r["body"].get("action") == "close" and r["id"] not in judged
            and last.get(r["body"].get("for")) == r["id"]]


def closes_part(ledger, closes):
    """--close-by-idea on: the part of the supervisor's look that asks about the closes: each with its finding, the ideas it names (the result each
    explains, the idea, its standing), the other records it names and the researcher's reason; then the question."""
    fs, ideas = finding_states(ledger), {i["id"]: i for i in idea_list(ledger)}
    out = "THE RESEARCHER CLOSED THESE FINDINGS, each with an idea that answers it:\n"
    for c in closes:
        b, f = c["body"], fs.get(c["body"]["for"]) or {}
        refs = list(b.get("refs") or [])
        out += (f"== {c['id']} (turn {c['turn']}): THE CLOSE OF {b['for']} ==\nTHE FINDING {b['for']} (raised by {'the researcher' if f.get('by') == 'model' else 'you'} "
                f"in turn {f.get('turn', '?')}): {_flat(f.get('text', ''))}\n"
                + "".join(f"THE IDEA {y} (turn {ideas[y]['turn']}): the result it explains: {_flat(ideas[y]['result'])} The idea: {_flat(ideas[y]['guess'])} "
                          f"Its standing: {_cut(ideas[y]['says'], 600)}\n" for y in refs if y in ideas)
                + (f"ALSO NAMED: {', '.join(x for x in refs if x not in ideas)}\n" if any(x not in ideas for x in refs) else "")
                + f"THE RESEARCHER: {_flat(b.get('reason')) or '(no reason given)'}\n")
    return out + "\n" + CLOSE_ASK


def take_closes(ledger, turn, closes, answers, saw, log):
    """--close-by-idea on: the supervisor's answers on the closes, a review record each (gate close, parent the close). No: the finding is opened again
    (a decision "reopen" by the harness, of: close). A close it did not answer stays pending."""
    got = {}
    for x in answers or []:
        m = re.match(r"\s*(A\d+)\b", str(x.get("close") or "")) if isinstance(x, dict) else None
        if m and x.get("answer") in ("yes", "no") and str(x.get("because") or "").strip():
            got.setdefault(m.group(1), x)
    out = []
    for c in closes:
        x = got.get(c["id"])
        if x is None:
            continue
        fid, because = c["body"]["for"], " ".join(str(x["because"]).split())
        gid = append(ledger, turn, "review", c["id"], {"gate": "close", "for": c["id"], "finding": fid, "ideas": [y for y in c["body"].get("refs") or [] if re.fullmatch(r"Y\d+", y)],
                                                       "answer": x["answer"], "because": because}, by="supervisor")
        log(gid, "close", saw, x)
        out.append(gid)
        last = [r for r in ledger if r["type"] == "decision" and r["body"].get("for") == fid]
        if x["answer"] == "no" and last and last[-1]["id"] == c["id"]:
            out.append(append(ledger, turn, "decision", fid, {"for": fid, "action": "reopen", "refs": [], "reason": because, "after": gid, "of": "close"}, by="harness"))
    return out


def rule_from_checks(ledger, xid, hid, contested=None, review=None):
    """The no-rival mode (2026-12-10, the operator: "rule held = supported, rule failed = refuted", the mechanical ruling, no supervisor call after a
    run): the harness's ruling on one tested hypothesis from its checks in the experiment xid, as the body of its verdict record. Every rule HELD:
    supported; one FAILED: refuted; otherwise (a rule that could not be checked) inconclusive; a test run contested (the supervisor still objected
    after the last round): inconclusive, whatever its checks gave. A rule decided within the tolerance follows its check. The ruling keeps the
    review's Follows, which a guess's refutation through its hypotheses reads (guess_refutations); it has no fits and no competing guess. None when
    the experiment has no check for the hypothesis."""
    checks = [r for r in ledger if r["type"] == "check" and r["body"]["experiment"] == xid and r["body"]["for"] == hid]
    if not checks:
        return None
    res = [c["body"]["result"] for c in checks]
    of = lambda x: ", ".join(c["id"] for c in checks if c["body"]["result"] == x)
    if contested:
        result = "inconclusive"
        because = ("the test was run although the supervisor still objected after the last round of its review, so it decides nothing, whatever its checks gave ("
                   + ", ".join(f"{c['id']} {c['body']['result'].upper()}" for c in checks) + ")")
    elif all(x == "held" for x in res):
        result, because = "supported", f"every rule held ({of('held')})"
    elif "failed" in res:
        result, because = "refuted", f"a rule failed ({of('failed')})"
    else:
        result = "inconclusive"
        why = " ".join(str(next(c["body"]["with_numbers"] for c in checks if c["body"]["result"] == "not checked")).split())[:300]
        because = f"no rule failed, and {of('not checked')} could not be checked ({why})" + (f"; {of('held')} held" if "held" in res else "")
    return {"for": hid, "experiment": xid, "result": result, "because": because, "checks": [c["id"] for c in checks],
            **({"contested": True} if contested else {}), **({"follows": review["follows"]} if (review or {}).get("follows") else {})}


RULING3_ASK = ("Answer three questions with the result in hand, each with one sentence that cites record ids, then its box (pass, fail, or cannot tell: then the sentence says what is missing "
               "to tell): Honest: " + QUESTIONS_AFTER["honest"] + ". Consistent: " + QUESTIONS_AFTER["consistent"] + ". Correct: " + QUESTIONS_AFTER["correct"]
               + " Then your reasoning, the result (supported: every check HELD and all three pass; refuted: a check FAILED and all three pass; inconclusive: otherwise), and, for each of the "
               "two guesses the test named, whether it fits this result: each is judged by itself, from its own words above, and a result may fit both, or neither.")


def _rule3(model, ledger, user, hid, checks, review, ask_fn):
    """The ruling with the three questions (stage 5; v2): (ruling, what it was shown). fair is all three passing ("cannot tell" is not passing); the
    result must fit the checks. Each guess is said to fit, not to fit, or "cannot tell", by itself: no answer is asked for a second time (v2, B1). A
    question the review passed and the ruling does not is kept as "changed": the harness compares the two sets of boxes itself (v2, B4)."""
    flat = lambda v: " ".join(str(v).split())
    i, j = user.find("What does this test show about the hypothesis?"), user.find("\n\nTHE FINDINGS SO FAR:")
    if j < 0:   # since stage 16 the ruling's request has no findings: the paragraph runs to the end (2026-11-27: it was left in place, and the three questions' paragraph left out)
        j = len(user)
    if 0 <= i < j:   # the single-question paragraph and its defects give way to the three questions
        user = user[:i] + RULING3_ASK + user[j:]
    d = (ask_fn or supervise)(model, user, RULING3_SCHEMA)
    box = lambda v: v if v in ("pass", "fail", CANNOT) else "fail"
    qs = {q: {"why": flat(d.get(q + "_why") or ""), "box": box(d.get(q))} for q in RULING_QS}
    fair = all(v["box"] == "pass" for v in qs.values())   # a question that failed or could not be told: not a fair test, and the result is inconclusive
    res = [c["body"]["result"] for c in checks]
    fits = {"supported": all(x == "held" for x in res) and fair, "refuted": any(x == "failed" for x in res) and fair, "inconclusive": True}.get(d.get("result"), False)
    result = d.get("result") if fits else "inconclusive"
    h = next((r["body"] for r in ledger if r["type"] == "hypothesis" and r["id"] == hid), {})
    own, cw = h.get("from_why"), next((c["body"].get("competes_with") for c in checks if c["body"].get("competes_with")), None) or (review or {}).get("competes_with")
    fit = lambda v: v if v in ("fits", "does not fit", CANNOT) else None
    given = {"tested": fit(d.get("fits_tested")), "competitor": fit(d.get("fits_competitor"))}   # v2 (B1): as the supervisor says it of each guess; no answer is asked for a second time
    rev = review or {}
    changed = [q for q in RULING_QS if rev.get(q) == "pass" and qs[q]["box"] != "pass"]   # v2 (B4): a question the review passed and the ruling does not, found by comparing the two
    failed = [q for q in qs if qs[q]["box"] != "pass"]
    cannot = [q for q in qs if qs[q]["box"] == CANNOT] + [k for k, v in (("fits_tested", given["tested"]), ("fits_competitor", given["competitor"])) if v == CANNOT]
    ruling = {"shows": flat(d.get("shows")), "fair": fair, "defect": failed[0] if failed else "none", "result": result, "because": flat(d.get("because")), "retest": flat(d.get("retest") or ""),
              "checks": [c["id"] for c in checks], "questions": qs, "fits": {k: v for k, v in ((own, given["tested"]), (cw, given["competitor"])) if k and v}, "competes_with": cw,
              # v2 (item 4): whether the review found that the hypothesis follows from its guess; only then can this ruling refute the guess (guess_refutations)
              **({"follows": rev["follows"]} if rev.get("follows") else {}), **({"changed": changed} if changed else {}), **({"cannot_tell": cannot} if cannot else {}),
              "findings": list(d.get("findings") or []) if isinstance(d.get("findings"), list) else [], **({"findings_cut": True} if d.get("findings_cut") else {}),
              **({} if fits else {"changed_by_harness": f"the supervisor said {d.get('result')}, which does not fit the checks ({', '.join(res)}) or its three questions (" + ", ".join(f"{q} {qs[q]['box']}" for q in qs) + ")"})}
    return ruling, user


def answer_objection(model, brief, ledger, verdict, objection, ask_fn=None):
    """The supervisor's second look at one of its rulings, after the researcher's objection: ({stands, result, because, answer}, what it was shown)."""
    flat = lambda v: " ".join(str(v).split())
    b, hid = verdict["body"], verdict["body"]["for"]
    checks = [r for r in ledger if r["id"] in (b.get("checks") or [])]
    xid = checks[0]["body"]["experiment"] if checks else None
    lines = "\n".join(f"  [{c['id']}] {flat(c['body']['decision_rule'])}  ->  {c['body']['with_numbers']}  :  {c['body']['result'].upper()}" for c in checks)
    qs = b.get("questions") or {}   # a ruling with boxes names a box as its defect: the boxes that did not pass, in the words of the ledger's line for it (shown); the supervisor
    unfair = ("" if b.get("fair", True) else   # was shown " Defect: ." until 2026-12-11 (s078, V3)
              " Not a fair test: " + "; ".join(f"{q.capitalize()} {'could not be told' if qs[q]['box'] == CANNOT else 'failed'}: {flat(qs[q]['why']) or NO_REASON}" for q in qs if qs[q]["box"] != "pass") + "." if qs else
              f" Defect: {DEFECTS.get(b.get('defect'), b.get('defect'))}.")
    user = (_system_for_supervisor(brief) + "\n" + _case(ledger, hid, [{"decision_rule": c["body"]["decision_rule"]} for c in checks]) + f"\nTHE SIMULATIONS OF THE TEST, as measured:\n{_measured(ledger, xid)}\n\nEVERYTHING MEASURED IN THE SESSION:\n{_measured(ledger)}\n\n"
            f"EVERY READING OF THE SESSION, as the researcher's ledger holds them:\n{_looked(ledger)}\n\n"   # the readings, the rivals and the measurements, as at the ruling (the coherence audit, 2026-11-22)
            f"THE HARNESS'S CHECKS (facts):\n{lines}\n\n" + (values_before(ledger, xid, checks) + _test_terms(ledger, xid, hid) if xid else "") + f"\nYOUR RULING [{verdict['id']}]: {b['result']}. {b['because']}" + unfair
            + f"\n\nTHE RESEARCHER OBJECTS: {flat(objection)}\n\nLook at the records again. An objection is right only for what the records show, not for how sure it sounds. Does your ruling stand? "
              "First say whether the test was fair: one that could have come out the other way if the hypothesis were false (a rival that passes the rule too, or another setting that "
              "limited the result, makes it unfair). supported needs every check HELD and a fair test, refuted needs a check that FAILED and a fair test; otherwise inconclusive.")
    d = (ask_fn or supervise)(model, user, APPEAL_SCHEMA)
    res = [c["body"]["result"] for c in checks]
    fair = bool(d.get("fair", b.get("fair", True)))
    result = b["result"] if d["stands"] else d["result"]
    if (result == "supported" and not (all(x == "held" for x in res) and fair)) or (result == "refuted" and not (any(x == "failed" for x in res) and fair)):
        result = "inconclusive"
    return {"stands": result == b["result"], "result": result, "fair": fair, "because": flat(d["because"]), "answer": flat(d["answer"])}, user


ROLES = ("supports", "background", "limits")  # what a claim of a final report does: a reason for the recommendation, how the system behaves, when the recommendation would change

def check_report(rep, brief, ids, ledger=None, lean=False):
    """None if the final report can be accepted; otherwise what is wrong with it. ledger: the session's records, to know which knobs it varied."""
    text = lambda v: isinstance(v, str) and bool(v.strip())
    for k in (("goal", "explanation") if lean else ("goal", "explanation", "holds_when", "breaks_when")):   # lean: the short report of the arm "supervised"
        if not text(rep.get(k)):
            return f"report.{k} must be a text"
    # Why the result is not better, and which settings made no meaningful difference: the two parts that keep a report from naming a "best" setting
    # without saying what limits the result (s031 recommended a TCP type and a seed for differences of 0.02 % and never asked what held TCP at its limit).
    if not text(rep.get("limit")):
        return "report.limit must be a text: what limits the result at your recommendation (why it is not better) and the ledger ids that show it; if you did not find it, say so and what you would test next"
    nd = rep.get("no_difference")
    if not isinstance(nd, list) or not all(isinstance(k, str) for k in nd):
        return "report.no_difference must be a list of knob names (it may be empty): the knobs whose tested values made no meaningful difference to the goal"
    if set(nd) - set(changeable(brief)):
        return f"report.no_difference names something that is not a knob: {', '.join(sorted(set(nd) - set(changeable(brief))))}"
    if ledger is not None:
        seen = {}
        for q in ledger:
            if q["type"] == "simulation":
                for k, v in (q["body"].get("params") or {}).items():
                    seen.setdefault(k, set()).add(json.dumps(v))
        untested = [k for k in nd if len(seen.get(k, ())) < 2]
        if untested:
            return f"report.no_difference names {', '.join(untested)}, which this session never varied: a setting that was not tested cannot be said to make no difference"
    rec, exp, claims, open_q = rep.get("recommendation"), rep.get("expected"), rep.get("claims"), rep.get("open_questions")
    edits = []
    if may_change(brief):  # the structure it recommends: a list of changes to the brief's network (empty: as given)
        if not isinstance(rep.get("structure"), list):
            return "report.structure must be a list of changes to the network of the brief (an empty list: the network as given)"
        edits = edits_of(rep, brief)
        why = structure_problem(edits, brief)
        if why:
            return f"report.structure cannot be used: {why}"
    if not isinstance(rec, dict) or not rec:
        return "report.recommendation must give at least one knob and its value"
    if set(rec) & set(brief["system"]):
        return f"report.recommendation contains a setting the brief fixes, which cannot be recommended: {', '.join(sorted(set(rec) & set(brief['system'])))}"
    if set(rec) - set(brief["knobs"]):
        return f"report.recommendation names something that is not a knob: {', '.join(sorted(set(rec) - set(brief['knobs'])))}"
    if [k for k in brief["knobs"] if k not in rec]:  # the answer format requires every knob (answer_format); this is the guard, as tools.clamp(design=) is for a design
        return "report.recommendation must state a value for every knob of the brief (a knob left as it was is stated with the value it has); missing: " + ", ".join(k for k in brief["knobs"] if k not in rec)
    try:
        clamps = tools.clamp(rec)[1]
    except (ValueError, TypeError) as e:
        return f"report.recommendation has a value that cannot be read: {e}"
    if clamps:
        return "report.recommendation has a value outside its allowed range: " + ", ".join(f"{k}={asked}" for k, (asked, _) in clamps.items())
    if not isinstance(exp, dict) or set(exp) - set(outputs_of(edits, brief)) or not all(type(v) in (int, float) for v in exp.values()):
        return "report.expected must give numbers for outputs (by their names)"
    if not isinstance(claims, list) or not all(isinstance(c, dict) and text(c.get("text")) and isinstance(c.get("evidence"), list) for c in claims):
        return "report.claims must be a list of {text, role, evidence: [ledger ids]}"
    norole = [str(i + 1) for i, c in enumerate(claims) if c.get("role") not in ROLES]  # what each claim does in the argument: the page orders the report by it
    if norole:
        return f"report.claims: claim {', '.join(norole)} has no role: give each claim its role, one of {', '.join(ROLES)}"
    missing = sorted({i for c in claims for i in c["evidence"] if i not in ids})
    if missing:
        return f"report.claims cites ids that are not in the ledger: {', '.join(map(str, missing))}"
    if not isinstance(open_q, list) or not all(isinstance(q, str) for q in open_q):
        return "report.open_questions must be a list of texts (it may be empty)"
    if FIXED["on"] and rep.get("beyond_brief") not in (None, []):   # the mode: fixed settings the researcher would change, beside the recommendation, never in it
        why = beyond_problem(rep["beyond_brief"], rec, brief, ledger)
        if why:
            return f"report.beyond_brief: {why}"
    return None

def experiment_problem(ex, brief, ledger, left, st, lean=False):
    """None if the experiment can be run as designed; otherwise what is wrong with it. st: the hypotheses' states with the
    accepted parts of the same answer already applied. left None: the experiment as it was sent, before trim() (how many
    simulations it needs is counted afterwards, on what trim leaves)."""
    text = lambda v: isinstance(v, str) and bool(v.strip())
    runs, per = ex.get("runs") or [], brief["limits"]["simulations_per_experiment"]
    labels = [r.get("label") for r in runs]
    if not 1 <= len(runs) <= per:
        return f"an experiment has 1 to {per} simulations; this one has {len(runs)}"
    if len(set(labels)) != len(labels) or not all(re.fullmatch(rf"[A-Za-z0-9_]{{1,{LABEL_MOST}}}", str(l)) for l in labels):
        return label_refusal(bad_labels(runs))
    if any(set(r.get("params") or {}) - set(brief["knobs"]) - set(brief["system"]) for r in runs):
        return "a simulation's params has keys that are not settings of the brief"
    for r in runs if FIXED["on"] else ():   # the mode (--change-fixed on): each change of a fixed setting is an opened one, with its reason, within its allowed values
        bad = fixed_checked(r, brief)[1]
        if bad:
            return f"simulation `{r['label']}`: its change of a fixed setting is refused: " + "; ".join(bad)
    for r in runs:  # a brief that lets the structure be changed: each simulation's changes must give a network that can be built, within the brief's limits
        why = structure_problem(edits_of(r, brief), brief)
        if why:
            return f"simulation `{r['label']}`: its structure cannot be used: {why}"
    if tools.is_rdma(brief):   # an RDMA network (2026-12-01): settings its program refuses together (a switch's headroom against its buffer, the start spread against the measured part) are refused here, before any simulation
        for r in runs:
            try:
                clean = tools.clamp(r.get("params") or {}, brief)[0]
            except (ValueError, TypeError):
                continue   # the plan below says what is wrong with it
            fx = fixed_of(r, brief) if FIXED["on"] else {}   # the mode: the simulation with its changes of fixed settings, and what only they can make not fit together
            bad = rdma.problems({**rdma.values(brief), **clean, **fx}) + (rdma.combo_problems({**rdma.values(brief), **clean, **fx}) if fx else [])
            if bad:
                return f"simulation `{r['label']}` cannot be run with these settings: " + "; ".join(bad)
    has = {r["label"]: outputs_of(edits_of(r, brief), brief) for r in runs}   # the measures each simulation will have
    every = {k: v for o in has.values() for k, v in o.items()}
    try:
        planned = plan(ledger, runs, complete=left is not None)
        fresh = sum(1 for r in planned if not r["prior"] and not r["twin"])  # simulations already run in this session are not run again
    except (ValueError, TypeError) as e:
        return f"a simulation has a setting that cannot be read: {e}"
    if left is not None and fresh > left:
        return f"the experiment needs {fresh} new simulations but only {left} are left in the budget"
    if left is not None and fresh > spend_cap(left, per):
        return (f"the experiment needs {fresh} new simulations; with {left} left, one experiment may run at most {spend_cap(left, per)} (half of what is left), "
                "so that something remains for what its results raise. Keep the simulations that decide your hypotheses and leave the others out")
    if ex.get("control") not in (None, "", *labels) or set(ex.get("varied") or []) - set(changeable(brief)):
        return "control must be the label of one of the simulations (or null), and varied must name knobs"
    tests, rs = ex.get("tests") or [], ex.get("decision_rules") or []
    if ex.get("kind") == "test":
        if not tests or any(st.get(h) != "open" for h in tests):
            return "a test experiment needs tests: the ids of open hypotheses"
        if any(r.get("for") not in tests for r in rs) or set(tests) - {r.get("for") for r in rs}:
            return "a test experiment needs at least one decision rule for each tested hypothesis, and none for any other"
        for r in rs:
            try:
                absent = [(m, l) for m, l in decision_rules.pairs(r.get("decision_rule"), every, labels) if m not in has[l]]
            except decision_rules.DecisionRuleError as e:
                nm = re.match(r"(\w+) is not one of the outputs", str(e))   # a measurement an earlier experiment defined (part 12: s058 H12 named X8's q_full_fine)
                by_x = next((x["id"] for x in reversed(ledger) if nm and x["type"] == "experiment" and any(isinstance(m, dict) and m.get("name") == nm.group(1) for m in x["body"].get("measurements") or [])), None)
                own = [m.get("name") for m in ex.get("measurements") or [] if isinstance(m, dict) and m.get("name")]
                return (f"the decision rule for {r['for']} cannot be read: {e}. Decision rule: {r.get('decision_rule')}"
                        + (". A rule compares the simulations of its own test: to compare with one that ran before, list it among the runs with its settings "
                           "(the same settings are returned, not run again)" if "no simulation in this experiment is labelled" in str(e) else
                           f". {nm.group(1)} is a measurement experiment {by_x} defined: a measurement is taken by the experiment that defines it, so a rule may name it "
                           f"only where its own experiment defines it too (in measurements, the same definition again); the measurements of this experiment: {', '.join(own) or 'none'}" if by_x else ""))
            if absent:
                return (f"the decision rule for {r['for']} names {absent[0][0]}@{absent[0][1]}, but the network of simulation `{absent[0][1]}` has no such measure: "
                        "a decision rule may only name measures that exist in every simulation it names")
            if lean:   # the arm "supervised": each test's rival is checked on its own before the supervisor's review (rival_problem, design rounds), so that one test's slip does not stop the others
                continue
            why = rival_problem(r)
            if why:
                return why
        why = needs_problem(ex, brief, planned, full=left is not None)
        if why:
            return why
    elif ex.get("kind") == "explore":
        if not text(ex.get("question")) or tests or rs or ex.get("needs"):
            return "an explore experiment needs a question, and has no tests, no needs and no decision rules"
    else:
        return "experiment.kind must be test or explore"
    return None

def rule_size_problem(r):
    """The arm "supervised": what is wrong with the size of one decision rule, or None (at most COMPARISONS_MOST comparisons)."""
    k = decision_rules.comparisons_in(r.get("decision_rule"))
    return (f"the decision rule for {r.get('for')} makes {k} comparisons, and a rule makes at most {COMPARISONS_MOST}: keep the comparisons that decide what "
            f"{r.get('for')} claims, every part of it, and leave the rest, such as further settings, to a later test (a claim that needs more than "
            f"{COMPARISONS_MOST} comparisons is more than one claim)") if k > COMPARISONS_MOST else None


def rival_check(d, ledger, competitors):
    """The harness's own check of a decision rule's rival before any review: the guess it competes with (competitor_problem) in a session with
    competitors, the free-text rival (rival_problem) otherwise; nothing in the no-rival mode, whose rules name no rival (2026-12-10)."""
    if not COMP["rival"]:
        return None
    return competitor_problem(d, ledger) if competitors else rival_problem(d)


def rival_problem(r):
    """What is wrong with the rival of one decision rule, or None: a rival (a competing explanation, one sentence) and rival_predicts (held or failed),
    and a rival under which the rule would hold too is refused. The arm "hypotheses" since 2026-11-17; the arm "supervised" since 2026-11-22 (after
    the reviews of s047 and s050: the researcher states its own rival, and the harness refuses "held" before any call to the supervisor)."""
    text = lambda v: isinstance(v, str) and bool(v.strip())
    if not text(r.get("rival")) or r.get("rival_predicts") not in ("held", "failed"):
        return f"the decision rule for {r.get('for')} needs a rival (a competing explanation of how the system behaves) and rival_predicts (held or failed)"
    if r["rival_predicts"] == "held":
        return "this decision rule would hold under the rival too; choose simulations where the two explanations give different results"
    return None

def trim(ex, brief, ledger):
    """A plan that cannot test anything is cut back before anything is run: (what is left of the experiment, or None when
    nothing is; [(part, reason), ...]). ex has passed experiment_problem(left=None). In this order:
    a design that does not state every knob is refused (the guard behind the answer format);
    a knob listed as varied that has one value in every design: the whole experiment is refused;
    a decision rule that names two labels of one simulation (same settings and seed) is refused;
    of two designs with the same settings and seed, the later one is refused;
    a decision rule that names a refused design is refused; a design that only refused decision rules name is not run;
    a tested hypothesis left without a decision rule is no longer tested by this experiment.
    No reason says anything about the system: each speaks only of the model's own plan."""
    cuts, runs, key, clean = [], [], {}, {}
    for r in ex["runs"]:
        try:
            clean[r["label"]] = tools.clamp(r.get("params") or {}, design=r["label"])[0]
        except tools.Missing as e:
            cuts.append((f"design {r['label']}", str(e)))
            continue
        key[r["label"]] = design_key({**clean[r["label"]], **fixed_of(r)} if FIXED["on"] else clean[r["label"]], edits_of(r))
        runs.append(r)
    if not runs:
        return None, cuts + [("experiment", "no design of this experiment is left, so nothing is run")]
    for k in ex.get("varied") or []:
        if len({dict(key[r["label"]][0])[k] for r in runs}) == 1:
            return None, cuts + [("experiment", f"`{k}` is listed as varied but has the single value `{dict(key[runs[0]['label']][0])[k]}` in every design")]   # the value as compared (s090 crashed here, 2026-12-15: a fixed setting such as window is in key, not in clean)
    labels, rules, refused = [r["label"] for r in ex["runs"]], ex.get("decision_rules") or [], set()
    every = {k: v for r in ex["runs"] for k, v in outputs_of(edits_of(r)).items()}
    named = [decision_rules.names(d["decision_rule"], every, labels) for d in rules]
    for i, d in enumerate(rules):
        pair = next(((a, b) for j, a in enumerate(named[i]) for b in named[i][j + 1:] if a in key and b in key and key[a] == key[b]), None)
        if pair:
            refused.add(i)
            cuts.append((f"decision rule for {d['for']}", f"this decision rule compares `{pair[0]}` with `{pair[1]}`, which are the same simulation (same settings and seed), "
                                                          "so it cannot hold or fail for a reason; change the designs or the rule"))
    first, kept = {}, []
    for r in runs:
        if key[r["label"]] in first:
            cuts.append((f"design {r['label']}", f"design `{r['label']}` has the same settings and seed as `{first[key[r['label']]]}`; give it different settings or remove it"))
        else:
            first[key[r["label"]]] = r["label"]
            kept.append(r)
    for i, d in enumerate(rules):
        gone = [l for l in named[i] if l not in first.values()]
        if i not in refused and gone:
            refused.add(i)
            cuts.append((f"decision rule for {d['for']}", f"this decision rule names `{gone[0]}`, a design that was refused; change the designs or the rule"))
    # a decision rule all of whose simulations were already run earlier in the session can only repeat what is known: it cannot fail, so it is no test
    # (2026-11-17: 12 such rules in s026 to s041, all "held", all cited as evidence by the final report; s041 H5 and s033 H14 "tested" the limit they
    # had already measured). The design that equals an earlier simulation may still stand as the control of a rule that also names a new one.
    try:
        prior = {r["label"]: r["prior"]["id"] for r in plan(ledger, kept, complete=False) if r["prior"]}
    except (ValueError, TypeError):
        prior = {}
    for i, d in enumerate(rules):
        if i not in refused and named[i] and all(l in prior for l in named[i]) and not any(re.search(rf"(?<![A-Za-z0-9_]){re.escape(n)}@", d["decision_rule"]) for n in MEASURES):   # a measurement of its own is made only now: its result is not known
            refused.add(i)
            cuts.append((f"decision rule for {d['for']}", f"this decision rule names only results that are already in the ledger ({', '.join(f'{l} = {prior[l]}' for l in dict.fromkeys(named[i]))}), so it cannot fail and is no test. "
                                                          "What the known results show belongs in a why or in observations; a test needs a simulation whose result you do not know yet"))
    if not cuts:
        return ex, []
    still = {l for i in range(len(rules)) if i not in refused for l in named[i]}
    for r in list(kept):  # nothing is run for a refused decision rule's hypothesis
        if r["label"] not in still and any(r["label"] in named[i] for i in refused):
            kept.remove(r)
            cuts.append((f"design {r['label']}", f"design `{r['label']}` is named only by a decision rule that was refused, so it is not run"))
    rules = [d for i, d in enumerate(rules) if i not in refused]
    tests = [h for h in ex.get("tests") or [] if any(d["for"] == h for d in rules)]
    if not kept:
        return None, cuts + [("experiment", "no design of this experiment is left, so nothing is run")]
    if ex.get("kind") == "test" and not tests:
        return None, cuts + [("experiment", "no decision rule of this experiment is left, so nothing is run")]
    left_labels = {r["label"] for r in kept}   # what is left of the needs: those of the hypotheses still tested, with the designs that are still run
    needs = [{**n, "simulations": [l for l in n.get("simulations") or [] if l in left_labels]} for n in ex.get("needs") or [] if isinstance(n, dict) and n.get("for") in tests]
    return {**ex, "runs": kept, "decision_rules": rules, "tests": tests, "needs": needs, "control": ex.get("control") if ex.get("control") in left_labels else None}, cuts

def sort_out(t, brief, ledger, left, mode=None, insist=True, judge=None, supervised=False, ground=None, short=False, restate=None, second=False):
    """The parts of an answer that can be used, and the parts that cannot, each with the reason: (ok, refused).
    ok = {verdicts, drop, hypotheses, experiment, report, budget_request}; refused = [(part, reason), ...].
    A refused part is left out and the rest is accepted. mode: None for an ordinary turn; "budget" for the last turn
    after the budget is used up (no experiment); "report" for a last turn that accepts only the final report; "free" for one of the FREE_TURNS
    after the budget is used up: an ordinary turn whose experiment may use only simulations already run, and no budget_request.
    second: the turn's second attempt (a last turn's report the new form's check refuses is then accepted with a note, see LAST_TRY)."""
    free, mode = mode == "free", (None if mode == "free" else mode)
    text = lambda v: isinstance(v, str) and bool(v.strip())
    st, checked = states(ledger)
    ok, no = {"verdicts": [], "drop": [], "rethink": [], "whys": [], "hypotheses": [], "experiment": None, "report": None, "budget_request": None, "objections": [], "joined": []}, []
    only = "this last turn accepts only the final report"
    # the arm "supervised": the verdicts are the supervisor's. The researcher may object to one of them, once; the supervisor then looks at it again
    ruled = {r["id"]: r for r in ledger if r["type"] == "verdict" and r.get("by") == "supervisor"}
    objected = {r["body"]["to"] for r in ledger if r["type"] == "objection"}
    for o in (t.get("objections") or []) if supervised else []:
        to = o.get("to") if isinstance(o, dict) else None
        if not COMP["rival"]:   # the no-rival mode (2026-12-10): the rulings are the harness's, from its checks
            no.append(("objection" + (f" to {to}" if isinstance(to, str) else ""), RULED_BY_CHECKS + ": there is nothing to object to"))
        elif mode == "report":
            no.append(("objection", only))
        elif to not in ruled:
            no.append(("objection", f"an objection names a ruling of the supervisor by its id (to: for example V2): {to!r} is not one"))
        elif to in objected or any(q["to"] == to for q in ok["objections"]) or ruled[to]["body"].get("after"):
            no.append((f"objection to {to}", "a ruling is objected to once, and the supervisor's second look stands"))
        elif not text(o.get("because")):
            no.append((f"objection to {to}", "an objection says what in the records shows that the ruling is wrong (because)"))
        else:
            ok["objections"].append({"to": to, "because": o["because"]})
    for v in t.get("verdicts") or []:
        part = f"verdict for {v.get('for')}"
        if supervised:
            no.append((part, "in this session the verdicts are the supervisor's: it rules on each tested hypothesis after the checks. If you think a ruling is wrong, object to it (objections)"
                       if COMP["rival"] else RULED_BY_CHECKS + ": you do not give verdicts"))
        elif mode == "report":
            no.append((part, only))
        elif st.get(v.get("for")) != "open":
            no.append((part, f"{v.get('for')} is not an open hypothesis"))
        elif v["for"] not in checked:
            no.append((part, "no decision rule of that hypothesis has been checked yet, so there is nothing to judge it by"))
        elif v.get("result") not in ("supported", "refuted", "inconclusive") or not text(v.get("because")):
            no.append((part, "a verdict needs a result (supported, refuted or inconclusive) and a because"))
        else:
            ok["verdicts"].append(v)
            st[v["for"]] = v["result"]
    guess_ids, given_up = {r["id"] for r in ledger if r["type"] == "why"}, {y for y, w in why_states(ledger).items() if w["worth"] in ("dropped", "revised")}
    for d in t.get("drop") or []:
        part = f"drop of {d.get('id')}"
        if mode == "report":
            no.append((part, only))
        elif IDEAS["on"] and supervised and isinstance(d, dict) and d.get("id") in guess_ids:   # --ideas on (2026-12-12): a guess is given up with its reason
            if not text(d.get("why")):
                no.append((part, "a drop needs a reason: why you give it up, in one sentence"))
            elif d["id"] in given_up:
                no.append((part, f"{d['id']} was given up already"))
            else:
                ok["drop"].append(d)
                given_up.add(d["id"])
        elif d.get("id") in checked and st.get(d["id"]) == "open" and not supervised:   # the arm "supervised": only the supervisor rules; a checked hypothesis still open has no ruling, and may be dropped (the coherence audit, 2026-11-22)
            no.append((part, f"{d['id']} has a checked decision rule, so it cannot be dropped: it needs a verdict (supported, refuted or inconclusive) instead"))
        elif st.get(d.get("id")) != "open" or not text(d.get("why")):
            no.append((part, f"{d.get('id')} must be an open hypothesis, and a drop needs a reason"))
        else:
            ok["drop"].append(d)
            st[d["id"]] = "dropped"
    shown_later = []   # --shown-same-answer on: claims on a guess of this answer, (part, claim)
    if SHOWN["on"] and IDEAS["on"] and supervised:   # --shown-by-reading on (2026-12-13): a reading on record that shows a guess holds, to be asked in the supervisor's next look
        ok["shown"], kinds_now = [], {r["id"]: r["type"] for r in ledger}
        asked = {(r["body"].get("guess"), r["body"].get("reading")) for r in ledger if r["type"] == "shown_by_reading"}
        n_w0, new_w = sum(r["type"] == "why" for r in ledger), t.get("whys") if isinstance(t.get("whys"), list) else []
        new_pids = {f"Y{n_w0 + j + 1}" for j in range(len(new_w))} if SHOWN_SAME["on"] else set()   # --shown-same-answer on: the ids this answer's guesses are to get
        for c in t.get("shown_by_reading") or []:
            part = f"shown_by_reading {c.get('guess')} by {c.get('reading')}" if isinstance(c, dict) else "shown_by_reading"   # what it says (holds or wrong) is checked below
            if mode == "report":
                no.append((part, only))
            elif isinstance(c, dict) and kinds_now.get(c.get("guess")) != "why" and c.get("guess") in new_pids:   # a guess of this answer: checked once the guesses are sorted out
                shown_later.append((part, c))
            elif not isinstance(c, dict) or kinds_now.get(c.get("guess")) != "why":
                no.append((part, "guess must be one of your guesses on record, by its id (for example Y3)"))
            elif c["guess"] in given_up:
                no.append((part, f"{c['guess']} was given up"))
            elif kinds_now.get(c.get("reading")) != "result":
                no.append((part, "reading must be a reading on record, by its id (for example T5)"))
            elif c.get("shows") not in SHOWS:
                no.append((part, "shows must be holds or wrong"))
            elif not text(c.get("how")):
                no.append((part, "say in one sentence which of the reading's numbers show that the guess holds"))
            elif (c["guess"], c["reading"]) in asked:
                no.append((part, f"the reading {c['reading']} was named for {c['guess']} before"))
            else:
                ok["shown"].append({"guess": c["guess"], "reading": c["reading"], "shows": c["shows"], "how": " ".join(c["how"].split())})
                asked.add((c["guess"], c["reading"]))
    known, kinds = len([r for r in ledger if r["type"] == "hypothesis"]), {r["id"]: r["type"] for r in ledger}
    for i in range(len(ok["verdicts"])):  # a verdict given in this same answer can be cited: the id it is about to get
        kinds[f"V{sum(r['type'] == 'verdict' for r in ledger) + i + 1}"] = "verdict"
    # the chain (2026-11-17, the operator): a result, informed guesses of why it came out so, which of them are worth verifying for the goal, and
    # only from those a hypothesis. A why names records that exist; a hypothesis names a why that was chosen to be verified.
    whys = {r["id"]: r["body"] for r in ledger if r["type"] == "why"}
    n_why = len(whys)
    # what a why read in a tool's result (a series, a trace) is about that run's simulation: "series r001" or "r001" stands for the simulation of
    # run r001 (s041, 2026-11-17: three whys about a series were refused, and with them the turn's hypotheses and experiment)
    run_sim = {r["body"]["run_id"]: r["id"] for r in ledger if r["type"] == "simulation" and r["body"].get("run_id")}
    def of_run(a):
        m = RUN_REF.fullmatch(a.strip()) if isinstance(a, str) else None
        return run_sim.get(m.group(1), a) if m else a
    # what the tools returned about each run (its T records): a rethink that names a run id rests on that run's simulation and on its readings (s048, 2026-11-22)
    by_id, readings_of = {r["id"]: r for r in ledger}, {}
    for r in ledger:
        if r["type"] == "result":
            args = ((by_id.get(r.get("parent")) or {}).get("body") or {}).get("args") or {}
            if args.get("run_id") or args.get("run"):
                readings_of.setdefault(args.get("run_id") or args.get("run"), []).append(r["id"])
    run_of = lambda a: (m.group(1) if isinstance(a, str) and (m := RUN_REF.fullmatch(a.strip())) else None)
    # A why is not fixed by how it was first stated. Its standing now (stand) is what a rethink or a revising why last made it; it is fresh when no
    # result has come in since it was last settled, when this answer rethinks it, or when it is one of this answer's own. A hypothesis comes only from
    # a why that is worth verifying AND fresh: the early guesses are looked at again in the light of each new result before anything is built on them.
    ws = why_states(ledger)
    stand = {y: w["worth"] for y, w in ws.items()}
    if supervised:   # no rethink in this arm: a guess refuted by a ruling (every hypothesis from it ruled refuted, or, with competitors, a fair test it did not fit) gives nothing more unless a new why revises it
        refuted_by = guess_refutations(ledger)   # one function, also for the ledger text (stage 5 of the coherence audit, 2026-11-22)
        stand.update({y: "refuted" for y in refuted_by if stand.get(y) == "verify"})
    revised_as = {y: w["as"] for y, w in ws.items() if w.get("as")}
    later = {y: since(ledger, w["at"]) + [f"V{sum(r['type'] == 'verdict' for r in ledger) + i + 1}" for i in range(len(ok["verdicts"]))] for y, w in ws.items()}
    later_r = {y: since(ledger, w["at"], readings=True) + [f"V{sum(r['type'] == 'verdict' for r in ledger) + i + 1}" for i in range(len(ok["verdicts"]))] for y, w in ws.items()}   # and the readings since (s048)
    fresh = set(ws) if supervised else {y for y in ws if not later[y]}
    for k in (t.get("rethink") or []) if not supervised else []:
        y = k.get("id") if isinstance(k, dict) else None
        light = [of_run(a) for a in k["in_light_of"]] if isinstance(k, dict) and isinstance(k.get("in_light_of"), list) else None
        if light:   # a run id stands for its simulation and for what the tools returned about that run (s048: Y11 "in the light of r010")
            light = list(dict.fromkeys(light + [x for a in k["in_light_of"] if run_of(a) for x in readings_of.get(run_of(a), [])]))
        if mode == "report":
            no.append(("rethink", only))
        elif y not in ws:
            no.append(("rethink", f"a rethink names an earlier why of the ledger by the why's own id (Y1, Y2, ...): {y!r} is not one (the K numbers are those of rethinks; a why of this same answer needs none)"))
        elif stand[y] == "revised":
            no.append((f"rethink of {y}", f"{y} was revised as {revised_as.get(y)}: rethink that one instead"))
        elif any(q["id"] == y for q in ok["rethink"]):
            no.append((f"rethink of {y}", f"{y} is looked at once in an answer"))
        elif k.get("now") not in ("verify", "set_aside", "refuted", "supported") or not text(k.get("because")):
            no.append((f"rethink of {y}", "a rethink says what the why is now (now: verify, set_aside, refuted or supported) and because of what in the results"))
        elif not light or any(kinds.get(a) not in ("evidence", "simulation", "check", "verdict", "result") for a in light):
            no.append((f"rethink of {y}", "in_light_of must list the results you looked at it again with: ids of evidence tables, simulations, checks, verdicts or readings in the ledger (for example E2, C3, T7), or a run id for that run's simulation and what the tools returned about it (for example r010)"))
        elif later[y] and not set(light) & set(later_r[y]):   # a reading since counts as new (s048, 2026-11-22: the rethink of Y11 resting on T10 to T12)
            no.append((f"rethink of {y}", f"in_light_of must name at least one result that came in after {y} was last settled, or a reading seen since ({', '.join(later_r[y][-6:])}): a rethink looks at a why again in the light of what was measured since"))
        else:
            ok["rethink"].append({"id": y, "in_light_of": light, "now": k["now"], "because": k["because"]})
            stand[y] = k["now"]
            fresh.add(y)
    # the review of the step from one hypothesis to the next: the guesses whose hypotheses were checked since they were last settled must be rethought
    # in this answer before it goes on to a new hypothesis or an experiment (and before the report). A new why that replaces one of them settles it too.
    tested = {} if supervised else tested_whys(ledger)
    due = lambda: {y: v for y, v in tested.items() if stand.get(y) == "verify" and not any(q["id"] == y for q in ok["rethink"])}
    FIRST = ("first look again at the guesses that were just tested: {}. Give a rethink for each in this answer (id: the why's own id, for example Y4, never a K number; now: supported, "
             "refuted, verify or set_aside; because: what in those results makes it so). No new hypothesis and no experiment is accepted until then: this is the review of the step from "
             "one hypothesis to the next")
    ahead = set()   # part 8: the ids the later guesses of this answer are to get, while a guess is read
    def why_problem(w, ask=True):
        """What keeps a new why out, and by whom: (reason or None, "harness" or "supervisor", the supervisor's reading or None). ask: whether the
        supervisor is asked (gate 0); a guess restated after a refusal of the harness's is checked by the harness alone (2026-11-22)."""
        about = w.get("about") if isinstance(w, dict) else None
        if not isinstance(w, dict) or not all(text(w.get(k)) for k in (("result", "guess") if supervised else ("result", "guess", "unseen", "matters") if short else ("result", "guess", "unseen", "matters", "reason"))):
            return ("a why needs result (the result it is about, in one sentence), guess (why it came out so), unseen (what in the system, not directly visible, would make it so), "
                    + ("and matters (how it could matter for the goal)" if short else "matters (how it could matter for the goal) and reason (why it is or is not worth verifying now)")), "harness", None
        if w.get("worth") not in ("verify", "set_aside"):
            return "a why says whether it is worth verifying now: worth is verify or set_aside", "harness", None
        if not isinstance(about, list) or not about or any(a != "brief" and kinds.get(a) not in ("evidence", "simulation", "check", "verdict", "result") + (("review",) if supervised else ()) for a in about):
            bad = [a for a in about or [] if a != "brief" and a not in kinds] if isinstance(about, list) else []
            guesses = [a for a in about or [] if isinstance(a, str) and re.fullmatch(r"Y\d+", a)] if isinstance(about, list) else []   # part 13: a guess cited as a record
            if guesses:
                g, gs = ("guess", "guesses") if supervised else ("why", "whys")
                return (f"about lists the records a {g} starts from (results, readings, checks, rulings), never {gs}: {', '.join(guesses)} "
                        f"{'is a ' + g if len(guesses) == 1 else 'are ' + gs}. "
                        + (f"A {g} this one explains otherwise goes in competes_with, one it states more exactly in revises" if supervised and COMP["on"] else f"A {g} this one states more exactly goes in revises")), "harness", None
            return ((f"about names ids that are not in the ledger: {', '.join(map(str, bad))}" if bad else
                     "about must list the records whose result the why explains: ids of evidence tables, simulations, checks, verdicts or readings in the ledger (for example E2, C3, T7), "
                     "a run id for what you read in that run's series or trace (for example r001), or the word brief")), "harness", None
        rival_of = whys.get(w.get("competes_with")) if supervised and COMP["on"] and isinstance(w.get("competes_with"), str) else None   # a declared competitor may cite the records of the guess it competes with (the chain's exception)
        if supervised and not IDEAS["on"] and (new_since := learned_since(ledger)) is not None and not any(a in new_since for a in about) and not (rival_of and set(about) & set(rival_of.get("about") or [])):
            # the chain: a later guess is the fruit of what was learned since the earlier ones (s047: five guesses in four turns, each from the baseline again)
            return ("this guess starts only from records your earlier guesses already had (" + ", ".join(map(str, about)) + "). A later guess must come from something learned since: "
                    "a ruling, a check, a new result table, a reading a tool returned, or a review in which the supervisor objected. Name its id in about (for example V2, C3, E2, T7, G4) and say in "
                    "result what it showed" + (f"; made since your last guess: {', '.join(sorted(new_since, key=lambda i: (i[0], int(i[1:]))))}" if new_since else
                    "; nothing has been learned since your last guess: test what is open, or look with a request, before you guess again")
                    + (". An explanation not tried yet may be stated without a new record as the competitor of an earlier guess: name that guess in competes_with and cite a record it cites" if COMP["on"] else "")), "harness", None
        if supervised and COMP["on"] and w.get("competes_with") is not None and w["competes_with"] not in ahead and (w["competes_with"] not in stand or stand.get(w["competes_with"]) in ("revised", "refuted")):   # stand: the ledger's guesses and this answer's; ahead: a later guess of this answer (part 8)
            return (f"competes_with is null, or the id of a live guess (in the ledger or earlier in this answer) whose result this one explains by another cause: {w['competes_with']!r} is "
                    + ("not a guess" if w["competes_with"] not in stand else f"{stand[w['competes_with']]}")), "harness", None
        if w.get("revises") is not None and (w["revises"] not in ws or stand[w["revises"]] == "revised"):
            return "revises is null, or the id of an earlier why in the ledger that this one replaces with a better guess (one that has not been revised already)", "harness", None
        if ground is not None and ask:
            g = ground(w)
            if g["refuse"]:
                # gate 0 (the arm "supervised"): the supervisor read the records the guess cites. A guess that does not start from what they show, or that only
                # says an earlier one again, is refused once; stated again it is accepted, and its review says that the supervisor still objects
                return (f"the supervisor does not accept this guess as it stands: {GROUNDS_COMP.get(g['defect']) or g['defect']}. The records show: {g['records_show']} {g['because']} "
                        "State what the cited records show, and what in them is new, or leave the guess. No hypothesis can come from a guess that was not accepted"), "supervisor", g
            return None, None, g
        return None, None, None

    def made_whole(w2, w):
        """A restated guess that still fails is accepted all the same (contested): what keeps it from being a record at all is filled from its first
        statement (2026-11-22): texts, the ids of about that are records (or the first statement's, or the brief), revises only when it names an earlier why."""
        w2 = {**w2, **{k: w.get(k) for k in ("result", "guess", "unseen", "matters", "reason") if not text(w2.get(k)) and text(w.get(k))}, "worth": w2.get("worth") if w2.get("worth") in ("verify", "set_aside") else "verify"}
        good = lambda xs: [a for a in xs or [] if isinstance(a, str) and (a == "brief" or kinds.get(a) in ("evidence", "simulation", "check", "verdict", "result", "review"))]
        w2["about"] = good(w2.get("about")) or good(w.get("about")) or ["brief"]
        if w2.get("revises") is not None and (w2["revises"] not in ws or stand[w2["revises"]] == "revised"):
            w2["revises"] = None
        return w2

    why_map, h_map = {}, {}   # an id by position in this answer -> the id it was recorded with, or None (not accepted): the coherence audit, 2026-11-22
    def standing_guess(y, w):
        """--ideas on: y, when it names a guess on the list that a new guess w can be joined to: not given up or replaced, and not the one w revises."""
        return y if isinstance(y, str) and y in whys and stand.get(y) not in ("revised", "dropped") and y != w.get("revises") else None
    def said_again(w):
        """--ideas on: the guess on the list whose guess is word for word w's (the harness joins it without asking the supervisor), or None."""
        same = " ".join(str(w.get("guess")).split()).lower()
        return next((y for y, b in whys.items() if " ".join(str(b.get("guess")).split()).lower() == same and standing_guess(y, w)), None) if text(w.get("guess")) else None
    def joined_to(g, w):
        """--ideas on: the guess a new guess is joined to when the supervisor found that it repeats one (nearest_earlier: a guess, or a hypothesis for its
        guess), or None (then it stands as a guess of its own)."""
        for x in re.findall(r"\b([YH]\d+)\b", str(g.get("nearest_earlier") or "")):
            y = x if x.startswith("Y") else next((r["body"].get("from_why") for r in ledger if r["type"] == "hypothesis" and r["id"] == x), None)
            if standing_guess(y, w):
                return y
        return None
    why_list, forward, joined_pid = t.get("whys") or [], [], {}   # forward: (the id a guess got, a later guess of this answer it competes with, by the id that one was to get); joined_pid: a guess of this answer joined to another, by the id it was to get
    for k_w, w in enumerate(why_list):
        pid = f"Y{n_why + k_w + 1}"
        why_map[pid] = None
        ahead.clear()
        ahead.update(f"Y{n_why + j + 1}" for j in range(k_w + 1, len(why_list)))
        if isinstance(w, dict) and isinstance(w.get("revises"), str) and w["revises"] in why_map:   # an earlier guess of this same answer, by the id it was to get
            w["revises"] = why_map[w["revises"]]
        if isinstance(w, dict) and isinstance(w.get("competes_with"), str) and w["competes_with"] in why_map:
            w["competes_with"] = why_map[w["competes_with"]]
        if isinstance(w, dict) and w.get("competes_with") and w.get("competes_with") == w.get("revises"):   # an alternative to a guess, not its revision (s055 Y29)
            w["revises"] = None
        if isinstance(w, dict) and isinstance(w.get("about"), list):
            w["about"] = list(dict.fromkeys(of_run(a) for a in w["about"]))
        if mode == "report":
            no.append(("new why", only))
            continue
        if IDEAS["on"] and supervised and isinstance(w, dict) and (same := said_again(w)):   # --ideas on: the same words as a guess on the list
            ok["joined"].append({"to": same, "guess": w, "by": "harness"})
            why_map[pid] = joined_pid[pid] = same
            continue
        why, by, g = why_problem(w)
        if why and restate is not None and isinstance(w, dict) and text(w.get("guess")):
            # the arm "supervised" (2026-11-22, the operator, after s050 and s051: a refused guess took its hypotheses and the test down with it): the guess
            # comes back once, in this turn, to be restated; then it is accepted, contested if it still fails, and nothing built on it falls
            first = {"by": by, "reason": why, "was": {k: w.get(k) for k in ("about", "result", "guess", "revises")}}
            w2 = restate(w, why, by)
            if isinstance(w2, dict):
                w2 = {**w, **{k: v for k, v in w2.items() if k in ("about", "result", "guess", "revises") + (("competes_with",) if COMP["on"] else ())}}
                if w2.get("competes_with") and w2.get("competes_with") == w2.get("revises"):   # never both (s055 Y29)
                    w2["revises"] = None
                if isinstance(w2.get("about"), list):
                    w2["about"] = list(dict.fromkeys(of_run(a) for a in w2["about"]))
            else:
                w2, first["unread"] = dict(w), True   # a restatement that could not be read: the guess as first stated goes on, contested
            why2, by2, g2 = why_problem(w2, ask=by == "supervisor" or GROUND_RESTATED["on"])   # checked again: by the supervisor only when the supervisor refused it first; --ground-restated on: always
            still = [why2] if why2 else []
            if still:
                w2 = made_whole(w2, w)
                if not text(w2.get("result")) or not text(w2.get("guess")):
                    no.append(("new why", why))
                    continue
            w = {**w2, "restated": first, **({"contested": still} if still else {})}
            g = g2 if g2 is not None else None
        elif why:
            no.append(("new why", why))
            continue
        if IDEAS["on"] and supervised and isinstance(g, dict) and g.get("defect") == "repeats" and (to := joined_to(g, w)):   # --ideas on: said again, in other words
            ok["joined"].append({"to": to, "guess": w, "by": "supervisor", "ground": {k: g[k] for k in ("records_show", "nearest_earlier", "defect", "because")}})
            why_map[pid] = joined_pid[pid] = to
            continue
        if ground is not None and g is not None:
            w = {**w, "ground": {k: g[k] for k in ("records_show", "nearest_earlier", "defect", "because")} | {"warning": bool(g.get("warning"))} | ({"unread": True} if g.get("unread") else {})}   # kept with the guess: what the supervisor read in the records
        ok["whys"].append(w)
        new = f"Y{n_why + len(ok['whys'])}"   # the id it is about to get
        why_map[pid] = new
        whys[new], stand[new] = w, w["worth"]
        if supervised and COMP["on"] and w.get("competes_with") in ahead:
            forward.append((new, w["competes_with"]))
        fresh.add(new)
        if w.get("revises") and KEEP_OPEN["on"] and (kept := kept_open(ledger, w["revises"])):   # --keep-open on: recorded beside it, the old one stays open
            w["beside"], w["kept_open"], w["revises"] = w["revises"], kept, None
        elif w.get("revises"):
            stand[w["revises"]], revised_as[w["revises"]] = "revised", new
    ahead.clear()
    for part, c in shown_later:   # --shown-same-answer on: a claim on a guess of this answer, now that the guesses are sorted out
        got = why_map.get(c["guess"])
        if c["guess"] in joined_pid:   # the operator, 2026-12-15: refused, not redirected (it would credit the idea it was joined to)
            no.append((part, f"{c['guess']} is your new guess number {int(c['guess'][1:]) - n_why} of this answer, which was joined to {joined_pid[c['guess']]} as saying "
                             f"again what it says, so it has no id of its own: if the reading shows {joined_pid[c['guess']]}, name {joined_pid[c['guess']]} in a later answer"))
        elif not got:
            no.append((part, f"{c['guess']} is your new guess number {int(c['guess'][1:]) - n_why} of this answer, which was not accepted (its note says why): "
                             "no reading can show it in this answer"))
        elif got in given_up:
            no.append((part, f"{got} was given up"))
        elif kinds_now.get(c.get("reading")) != "result":
            no.append((part, "reading must be a reading on record, by its id (for example T5)"))
        elif c.get("shows") not in SHOWS:
            no.append((part, "shows must be holds or wrong"))
        elif not text(c.get("how")):
            no.append((part, "say in one sentence which of the reading's numbers show that the guess holds"))
        elif (got, c["reading"]) in asked:
            no.append((part, f"the reading {c['reading']} was named for {got} before"))
        else:
            ok["shown"].append({"guess": got, "reading": c["reading"], "shows": c["shows"], "how": " ".join(c["how"].split()), "_after_guesses": True})
            asked.add((got, c["reading"]))
    for new, fwd in forward:   # part 8 (s057 Y3 named Y4, the guess after it)
        got = why_map.get(fwd)
        whys[new]["competes_with"] = got if got and stand.get(got) not in ("revised", "refuted") else None
        if not whys[new]["competes_with"]:
            whys[new]["contested"] = list(whys[new].get("contested") or []) + [f"competes_with {fwd}: your new guess number {int(fwd[1:]) - n_why} of this answer was not accepted, so this guess competes with none"]
    nth = lambda pid, base: int(pid[1:]) - base   # the position of a part of this answer, from the id it was to get
    for k_h, h in enumerate(t.get("hypotheses") or []):
        pid_h = f"H{known + k_h + 1}"
        h_map[pid_h] = None
        gone_why = isinstance(h, dict) and isinstance(h.get("from_why"), str) and h["from_why"] in why_map and why_map[h["from_why"]] is None
        if isinstance(h, dict) and isinstance(h.get("from_why"), str) and why_map.get(h["from_why"]):
            h["from_why"] = why_map[h["from_why"]]   # the guess of this answer it names, by the id that guess was recorded with
        if isinstance(h, dict) and isinstance(h.get("follows_from"), list):   # a run id stands for that run's simulation, as in a why's about (s043: three hypotheses refused for "r001")
            h["follows_from"] = list(dict.fromkeys(of_run(a) for a in h["follows_from"]))
        if isinstance(h, dict) and not h.get("follows_from") and whys.get(h.get("from_why")):
            h["follows_from"] = list(whys[h["from_why"]]["about"])   # what the hypothesis follows from: what its why is about
        if gone_why:
            no.append(("new hypothesis", f"it comes from {h['from_why']}, your new guess number {nth(h['from_why'], n_why)} of this answer, which was not accepted (its note says why): "
                                         "no hypothesis can come from it in this answer"))
        elif mode == "report":
            no.append(("new hypothesis", only))
        elif supervised and (waiting := (lambda st_c: [i for i, v in st_c[0].items() if v == "open" and i not in st_c[1] and i not in {d["id"] for d in ok["drop"]}])(states(ledger))):   # one checked and waiting for its ruling keeps nothing out (s053)
            # the chain is result, guess, hypothesis, test: a hypothesis is stated to be tested, and the next one comes from what its test showed (s047: eight stated, none tested)
            no.append(("new hypothesis", f"{', '.join(waiting)} {'is' if len(waiting) == 1 else 'are'} still open and untested: test {'it' if len(waiting) == 1 else 'them'} (send the experiment), or give "
                                         f"{'it' if len(waiting) == 1 else 'them'} up in drop with what you learned, before you state another hypothesis. The next hypothesis comes from what a test showed"))
        elif supervised and len(ok["hypotheses"]) >= OPEN_MOST:
            no.append(("new hypothesis", f"at most {OPEN_MOST} new hypotheses in one answer: state the ones you will test now"))
        elif stand.get(h.get("from_why")) != "verify":
            y = h.get("from_why")
            no.append(("new hypothesis", ("a hypothesis comes from a guess: from_why must be the id of a guess, one in the ledger or one of this answer " if supervised else
                                          "a hypothesis comes from a why you chose to verify: from_why must be the id of a why whose worth is verify, one in the ledger or one of this answer ")
                                         + f"(the harness numbers new {'guesses' if supervised else 'whys'} in order: the first new one is Y{n_why + 1})"
                                         + (f"; {y} was {STANDING[stand[y]]}" + (f" as {revised_as[y]}" if stand[y] == "revised" and y in revised_as else "") if y in stand else "")))
        elif h["from_why"] in fresh and due():
            no.append(("new hypothesis", FIRST.format(look_again(due()))))
        elif h["from_why"] not in fresh:
            y = h["from_why"]
            no.append(("new hypothesis", f"{y} was stated before the results of {', '.join(later[y][:4])}: look at it again first (rethink: does it still hold in the light of them, and why?), "
                                         "or make a new why from the new results. A hypothesis comes from a why that has seen the latest results, so that the first guesses do not fix the work"))
        elif not text(h.get("text")):
            no.append(("new hypothesis", "a hypothesis needs a text"))
        elif not supervised and not text(h.get("question")):
            no.append(("new hypothesis", "a hypothesis needs a question: the hypothesis put as one plain question"))
        elif not supervised and not text(h.get("why")):
            no.append(("new hypothesis", "a hypothesis needs a why: one plain sentence saying how answering it helps reach the goal"))
        elif not isinstance(h.get("follows_from"), list) or not h["follows_from"] or any(f != "brief" and kinds.get(f) not in ("verdict", "check", "evidence", "simulation", "result") + (("review",) if supervised else ()) for f in h["follows_from"]):
            bad = [f for f in h.get("follows_from") or [] if f != "brief" and f not in kinds] if isinstance(h.get("follows_from"), list) else []
            no.append(("new hypothesis", (f"follows_from names ids that are not in the ledger: {', '.join(map(str, bad))}" if bad else
                                          "follows_from must list what the hypothesis follows from: ids of verdicts, checks, evidence tables or simulations in the ledger (for example V2, C3, E1), or the word brief")))
        else:
            # the judge (judge: a function of the why and the hypothesis, given by the loop; None: no judging): does testing this hypothesis tell whether its guess is true?
            read = None
            if judge is not None:
                try:
                    hid = pid_h   # the id the researcher gave it by its position: its test's rule in this answer names it so (a prediction the short format does not ask)
                    rules = [d.get("decision_rule") for d in ((t.get("experiment") or {}).get("decision_rules") or []) if isinstance(d, dict) and d.get("for") == hid and d.get("decision_rule")] if isinstance(t.get("experiment"), dict) else []
                    follows, because = judge(whys[h["from_why"]], {**h, "rules": rules})
                    read = {"follows": follows, "because": because}
                except Exception as e:   # the judge could not be asked: the hypothesis is taken unjudged, and the record says so
                    read = {"follows": None, "because": f"the judge could not be asked ({type(e).__name__}): accepted unjudged"}
            if read and read["follows"] is False:
                no.append(("new hypothesis", f"it does not follow from {h['from_why']}: a second reading of the guess and the hypothesis (the judge) finds that testing it would not tell whether the guess is true. "
                                             f"{read['because']} State a hypothesis whose result depends on that guess, or state the guess this hypothesis really comes from and name that one"))
                continue
            if read:
                h = {**h, "judge": read}   # a copy: the answer as it was received (answers.jsonl) stays as the model wrote it
            ok["hypotheses"].append(h)
            st[f"H{known + len(ok['hypotheses'])}"] = "open"  # the id it is about to get
            h_map[pid_h] = f"H{known + len(ok['hypotheses'])}"
    ex = t.get("experiment")
    # (c) the experiment of this answer names its hypotheses by the ids they were to get: mapped to the recorded ones; one that was not accepted is named as such
    gone_h = lambda x: f"{x} (your new hypothesis number {nth(x, known)} of this answer, not accepted)"
    to_h = lambda x: (h_map[x] or gone_h(x)) if isinstance(x, str) and x in h_map else x
    if isinstance(ex, dict):
        if isinstance(ex.get("tests"), list):
            ex["tests"] = [to_h(x) for x in ex["tests"]]
        for d in [d for d in (ex.get("decision_rules") or []) + (ex.get("needs") or []) if isinstance(d, dict)]:
            d["for"] = to_h(d.get("for"))
        for d in [d for d in ex.get("decision_rules") or [] if isinstance(d, dict) and isinstance(d.get("competes_with"), str) and d["competes_with"] in why_map]:   # a guess of this answer, by the id it was to get
            d["competes_with"] = why_map[d["competes_with"]] or f"{d['competes_with']} (your new guess number {nth(d['competes_with'], n_why)} of this answer, not accepted)"
    t["_ids"] = {**why_map, **h_map}   # for the decisions on findings of this answer (remap_refs)
    global MEASURES
    MEASURES = {}
    if isinstance(ex, dict) and mode is None:
        bad = measurement_problem(ex, brief)
        if bad:
            no.append(("experiment", bad))
            ex = None
        else:
            MEASURES = {m["name"]: m for m in ex.get("measurements") or []}
    if supervised and isinstance(ex, dict) and ex.get("kind") == "test" and mode is None and isinstance(ex.get("tests"), list) and ex["tests"]:
        # a test of something that is not an open hypothesis (one this answer stated and the harness did not accept, one already ruled on or given up) is left
        # out, and the tests of the open ones are run: one refused part must not stop the rest (the replay of s047's replies, 2026-11-18)
        shut = [h for h in ex["tests"] if st.get(h) != "open"]
        if shut and len(shut) < len(ex["tests"]):
            no.append(("tests " + ", ".join(map(str, shut)), f"{', '.join(map(str, shut))}: not an open hypothesis (not accepted in this answer, or already ruled on or given up), so its test is left out. "
                                                                  "The other tests of this experiment are taken as they are"))
            ex = without_tests(ex, shut)
    if (supervised or short) and isinstance(ex, dict) and ex.get("kind") == "test" and "needs" not in ex and mode is None and not bad_labels(ex.get("runs") or []):   # the short formats: needs from the rules (a bad label: refused below as a label, 2026-12-04)
        needs, bad, idle = lean_needs(ex, brief)
        if bad:
            no.append(("experiment", bad))
            ex = None
        else:
            if idle:   # a simulation that no decision rule names can decide nothing: it is not run, and the note says so
                no.extend((f"design {l}", f"design `{l}` is named by no decision rule of this test, so it is not run. In a test every simulation is one a rule compares; to look around without a rule, use an explore experiment") for l in idle)
                ex = still_varied({**ex, "runs": [r for r in ex["runs"] if r.get("label") not in idle]})
            ex = {**ex, "needs": needs}
    if ex is not None:
        why = only if mode == "report" else "the simulation budget is used up: no experiment is accepted in the last turn" if mode == "budget" else FIRST.format(look_again(due())) if due() else experiment_problem(ex, brief, ledger, None, st, lean=supervised)
        if not why:  # readable as sent: now cut back what cannot test anything, then count what is left against the budget
            ex, cuts = trim(ex, brief, ledger)
            no.extend(cuts)
            why = experiment_problem(ex, brief, ledger, left, st, lean=supervised) if ex is not None else None
            if free and why and why.startswith("the experiment needs"):   # a free turn (s048, 2026-11-22): only simulations already run
                why = ("the simulation budget is used up: in the turns before the report an experiment may use only simulations already run (their results are returned, "
                       "not run again; measurements you define are computed from what they recorded), and " + why)
        if ex is None:
            pass
        elif why:
            no.append(("experiment", why))
        else:
            ok["experiment"] = ex
    br = t.get("budget_request")
    if br is not None:
        if mode or free:
            no.append(("budget_request", "no more simulations can be asked for once the budget is used up" if free else "no more simulations can be asked for in a last turn"))
        elif not (isinstance(br, dict) and type(br.get("simulations")) is int and br["simulations"] >= 1 and text(br.get("why"))):
            no.append(("budget_request", "it needs simulations (a whole number of at least 1) and a one-sentence why"))
        else:
            ok["budget_request"] = br
    report = t.get("report")
    if isinstance(report, dict) and isinstance(report.get("claims"), list):   # a claim may cite a run by its id: it stands for that run's simulation (2026-11-22; readings by their T ids are ledger ids already)
        report = {**report, "claims": [{**c, "evidence": list(dict.fromkeys(of_run(a) for a in c["evidence"]))} if isinstance(c, dict) and isinstance(c.get("evidence"), list) else c for c in report["claims"]]}
    if REPORT_TREE["on"] and isinstance(report, dict) and isinstance(report.get("tree"), dict):   # --report-tree on: a leaf may name a run by its id, as a claim may
        t_ = report["tree"]
        fix = lambda b: {**b, "evidence": [{**x, "record": of_run(x["record"])} if isinstance(x, dict) and isinstance(x.get("record"), str) else x for x in b["evidence"]]} if isinstance(b, dict) and isinstance(b.get("evidence"), list) else b
        report = {**report, "tree": {**t_, **({"reasons": [fix(b) for b in t_["reasons"]]} if isinstance(t_.get("reasons"), list) else {}), **({"ruled_out": fix(t_["ruled_out"])} if "ruled_out" in t_ else {})}}
    if FIXED["on"] and isinstance(report, dict) and isinstance(report.get("beyond_brief"), list):   # the mode: and in beyond_brief's evidence
        sims_of = evidence_sims(ledger, checks=EVIDENCE_CHECKS["on"])   # s097 (2026-12-16): an evidence record (E id) names the simulations of its experiment, as the tree's leaves may; --evidence-checks on: a check (C id) too
        report = {**report, "beyond_brief": [{**x, "evidence": list(dict.fromkeys(s for a in x["evidence"] for s in sims_of.get(of_run(a), [of_run(a)])))} if isinstance(x, dict) and isinstance(x.get("evidence"), list) else x for x in report["beyond_brief"]]}
    if report is None:
        if t.get("done") and not mode:
            no.append(("done", "done needs the final report: fill report, or set done to false"))
    elif not (mode or t.get("done")):
        no.append(("report", "a report ends the session: give it together with done = true, or leave it null"))
    else:
        waiting = sorted((h for h in checked if st.get(h) == "open"), key=lambda h: int(h[1:]))  # tested, and not judged even by this answer
        if REPORT_TREE["on"] and supervised:   # the new final report (2026-12-13): its own check, and A3's three parts are gone
            ran_kept = []   # --keep-run-prediction on: the prediction rule's refusal, when it was the only fault
            why, lacks = tree_problem(report, brief, set(kinds), ledger, kept=ran_kept), []
            if why and second and mode in ("budget", "report"):   # LAST_TRY: a last turn's second attempt keeps its report, with a note
                ok["report_note"], why = why, None
            if ran_kept and not why:   # --keep-run-prediction on: kept, the refusal noted (below, where the report is accepted)
                ok["ran_note"] = ran_kept[0]
        else:
            why = check_report(report, brief, set(kinds), ledger, lean=supervised)  # the ledger's ids, and those of the verdicts accepted from this same answer
            lacks = report_lacks(report) if supervised and not why else []   # A3 (2026-12-08)
        if lacks and mode not in ("budget", "report"):
            why = (f"report.{', report.'.join(lacks)} {'is' if len(lacks) == 1 else 'are'} empty: give expected (a number for at least one output at the recommendation, "
                   "by the outputs' names), holds_when (one line: the conditions under which your answer stays valid) and breaks_when (one line: the conditions under which it would change)")
        # the guesses marked worth verifying from which no hypothesis came and which no rethink settled (s041: all 11 guesses were marked verify, none set
        # aside; two of them, one the true cause, were never taken up): choosing which guesses to verify is a link of the chain, so it is closed too
        taken = {r["body"].get("from_why") for r in ledger if r["type"] == "hypothesis"} | {h.get("from_why") for h in ok["hypotheses"]}
        hanging = sorted((y for y, s in stand.items() if s == "verify" and y not in taken), key=lambda y: int(y[1:]))
        if supervised:   # nothing is owed by the researcher: the rulings are the supervisor's, and a guess that was never taken up stays what it is, in the open
            waiting, hanging = [], []
        elif short:   # the short format asks no worth: every guess counts as worth verifying, and one never taken up does not hold back the report (2026-11-22)
            hanging = []
        if not why and insist and waiting and mode != "report":  # said once per session: the verdicts are asked for together with the report
            why = NEED + ", ".join(waiting) + ". Give their verdicts in the same answer as the report."
        if insist and due() and mode != "report" and (not why or why.startswith(NEED)):   # tested, and not looked at again: the last step is reviewed like every other
            why = (why + " Also: " if why else WAIT) + ("these guesses were tested and no rethink says what the results did to them: " + look_again(due())
                   + ". In the same answer as the report, give a rethink for each (id: the why's own id; now: supported, refuted, verify or set_aside; because of what).")
        if insist and hanging and mode != "report" and (not why or why.startswith(WAIT)):
            why = (why + " Also: " if why else WAIT) + ("these guesses are marked worth verifying, but no hypothesis came from them and no rethink says what became of them: " + ", ".join(hanging)
                   + ". In the same answer as the report, say in rethink what each is now (set_aside or refuted, and because of what), or test it first: a guess you chose to verify is not left hanging.")
        if why:
            no.append(("report", why))
        else:
            ok["report"] = report
            if lacks:   # a last turn: accepted all the same (A3); the loop writes the note
                ok["report_lacks"] = lacks
    return ok, no

def answer_format(schema, brief):
    """The answer format of a session: schema.json with the parts that depend on the brief put in. params: one property
    per knob of the brief, in the brief's order, all required, so that every design states every knob (a setting the
    brief fixes is not a property); varied: the brief's knobs; runs: at most the brief's simulations per experiment;
    the report's recommendation: the same properties, all required."""
    ex = schema["properties"]["experiment"]["anyOf"][0]["properties"]
    ex["measurements"]["items"]["properties"]["stat"]["enum"] = list(tools.MEASURE_STATS)   # the statistics a measurement may take: one list, tools.MEASURE_STATS (2026-12-12, R3)
    props = {k: {"type": "string", "enum": list(s["choices"])} if "choices" in s else {"type": tools.knob_type(k, brief)} for k, s in brief["knobs"].items()}
    ex["runs"]["items"]["properties"]["params"] = {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}
    ex["runs"]["maxItems"] = brief["limits"]["simulations_per_experiment"]
    ex["varied"]["items"] = {"type": "string", "enum": list(props)} if props else {"type": "string"}   # no empty list of choices: the model server cannot take one (2026-11-23, s060)
    if not props:   # a brief whose only change is the network's structure: no setting can differ, and none can make no difference
        ex["varied"]["maxItems"] = 0
    need = ex["needs"]["items"]["properties"]   # what a hypothesis needs: the one knob that differs between its simulations (or none; or the structure, where that may be changed), and the measure that decides it
    need["varies"] = {**need["varies"], "enum": [*props, "none", *(["structure"] if may_change(brief) else [])]}
    if not may_change(brief):   # a changed network has measures of its own, which are not known before the answer
        need["measure"] = {**need["measure"], "enum": list(tools.outputs(brief))}
    # the recommendation of the final report: every knob of the brief, all required, like a design. Until 2026-11-15 it had a fixed list of six knobs, all optional,
    # and the model server writes an object's properties in the format's order: a report that had passed over one could not name it any more, and a knob that was
    # not in the list (tcpBufBytes) could not be recommended at all (s030: ratio, TCP type, measured time and seed recorded; UDP rate, queue length and buffers lost)
    schema["properties"]["report"]["anyOf"][0]["properties"]["no_difference"]["items"] = {"type": "string", "enum": list(props)} if props else {"type": "string"}   # the brief's knobs
    if not props:
        schema["properties"]["report"]["anyOf"][0]["properties"]["no_difference"]["maxItems"] = 0
    if may_change(brief):  # a simulation may carry changes to the network, and the report recommends some: every field of a change is stated, in this order
        edit = {"type": "object", "additionalProperties": False, "required": list(network.EDIT), "properties": {
            "do": {"type": "string", "enum": list(network.DOES)}, "id": {"type": "string"}, "kind": {"type": "string", "enum": ["", "udp", "tcp", "host", "link", "flow", "queue", "scheduler", *network.QUEUE_DISCS]},
            "from": {"type": "string"}, "to": {"type": "string"}, "on": {"type": "string"}, "rate": {"type": "string"}, "type": {"type": "string"}, "app": {"type": "string", "enum": ["", "onoff", "bulk"]}}}
        item = ex["runs"]["items"]
        item["properties"]["structure"] = {"type": "array", "items": edit, "description": "the changes this simulation makes to the network of the brief, in order; an empty list: the network as it is"}
        item["required"] = [*item["required"], "structure"]
        rep = schema["properties"]["report"]["anyOf"][0]
        ordered = {}
        for k, v in rep["properties"].items():   # after the recommendation, in the order the report is written
            ordered[k] = v
            if k == "recommendation":
                ordered["structure"] = {"type": "array", "items": edit, "description": "the changes to the network of the brief that you recommend, in order; an empty list: the network as given"}
        rep["properties"] = ordered
        rep["required"] = [x for k in rep["required"] for x in ((k, "structure") if k == "recommendation" else (k,))]
    if brief.get("topology") or tools.is_rdma(brief):  # a network has measures of its own: the expected values of the report are by their names
        schema["properties"]["report"]["anyOf"][0]["properties"]["expected"]["properties"] = {k: {"type": "number"} for k in tools.outputs(brief)}
    schema["properties"]["report"]["anyOf"][0]["properties"]["recommendation"] = {"type": "object", "properties": dict(props), "required": list(props), "additionalProperties": False,
        "description": "the settings you recommend: a value for every knob of the brief, each within its range (a knob you leave as it was is stated with the value it has)"}
    return schema

def plain_format(schema):
    """The answer format of the comparison arm "plain" (--arm plain): the same answer without the hypothesis format. No
    hypotheses, no drop, no verdicts; an experiment only explores (no tests, no decision rules). Everything else, the
    final report included, is as in the ordinary arm."""
    for k in ("rethink", "whys", "hypotheses", "drop", "verdicts"):
        del schema["properties"][k]
        schema["required"].remove(k)
    ex = schema["properties"]["experiment"]["anyOf"][0]
    ex["properties"]["kind"] = {"type": "string", "enum": ["explore"]}
    for k in ("tests", "needs", "decision_rules"):
        del ex["properties"][k]
        ex["required"].remove(k)
    return schema


# ---- the researcher's reply in the arm "supervised", cut to what only the researcher can say (2026-11-18, the operator's "ok do it", after s046: the
# researcher looked at the right things and reached no test in 40 minutes; 3 of its 6 replies were cut off at 32,000 tokens and two experiments were
# refused for slips in fields that only repeated something or guarded what the supervisor now guards). The reply has six things: what it looks at
# (requests), its guesses (whys: about, result, guess), its hypotheses (from_why, text), the simulations and what to measure (experiment: runs,
# measurements), the rule that decides each test (decision_rules: for, decision_rule), and at the end the report (goal, recommendation, limit,
# explanation, claims). The harness derives the rest: what a rule's simulations differ in, the knobs that vary, when the session is done. Not asked
# for any more: a prediction beside the rule, what a hypothesis follows from, its question and its reason, a rival (the supervisor names its own),
# needs, varied, control, whether a guess is worth verifying, a request for more budget, and of the report expected, no_difference, holds_when,
# breaks_when, a claim's role and open_questions.
LEAN_PROMPT = """You are a researcher working on a system you cannot see inside. You reach it only through the tools listed in the brief and through experiments the harness runs for you.

The purpose of the work is the task's: to explain what decides the measure it names, and to say which settings give its best value. Look at the system, ask why each result came out so, guess what in the system (not directly visible in the outputs) makes it so, and test that guess. Stop when you can say both.

A supervisor works apart from you. It proposes nothing and never sees your notes or your reasons; it is shown your guess, your hypothesis, your decision rule and its rival, the planned simulations, the measured numbers and what the tools returned. It checks each step:
- a new guess: does it start from what the records show, and is it more than an earlier guess said again? A guess it does not accept comes back to you once, in the same turn, to restate;
- a test, before it runs: can it tell your guess from your rival? If not, it says what is wrong and you repair that test at once (<<REVIEW_ROUNDS>> rounds at most, the first proposal counted); the other tests run afterwards;
- after the harness has checked your rule: what the check means. Its ruling (supported, refuted, or inconclusive because the test was not a fair one) closes the hypothesis. You do not give verdicts.

The ledger is the complete record of the session. You have no other memory. Each turn you read it and answer with ONE JSON object. Keep every text short: one or two sentences. Its parts:

1. observations: what you read this turn; an unexplained result goes in findings (below), once. They stay in the ledger.
2. requests: look before you simulate. Looking costs no simulation. metrics, series and measure read what a simulation you already ran recorded; probe makes a finer record of such a simulation (the brief's text of the tool probe lists every column it records) by running it again with taps that only listen. Up to <<LOOKS>> requests in a reply; the results stay in the ledger with their ids (T1, T2, ...). Sent alone (no hypothesis, test, drop or report), they are answered and you are asked again in the same turn, at most <<CONTINUES>>; sent with a step, they are answered in the next turn. A turn ends with a step.
3. whys: your guesses of why a result came out so. Each has about (the ids of the records it starts from: evidence tables, simulations, checks or rulings, for example E0, S2, C1; a reading a tool returned, by its id, for example T7; a review in which the supervisor objected, for example G4; the word brief only when nothing is measured yet), result (that result in one sentence, with its numbers), guess (what in the system would make it so), and revises (the id of an earlier guess this one replaces, or states more exactly with new numbers or a narrower cause; or null). The harness numbers them Y1, Y2, ... The work is a chain: your first guesses start from the baseline, and every later guess is the fruit of what you learned since: its about must name at least one record made since your last guesses (a ruling, a check, a new result table, a reading, an objection of the supervisor), and its result says what that record showed. A later guess that starts from the baseline alone is refused, and the supervisor reads whether the guess really comes from the newer record or only names it. Make your several first guesses in one answer.
4. hypotheses: a hypothesis is a measurable consequence of one guess: from_why (the guess's id, one in the ledger or one of this answer) and text (one sentence that a measurement can show to be false). The harness numbers them H1, H2, ... A hypothesis is stated to be tested: state at most <<OPEN_MOST>> in one answer, with the experiment that tests them, and while one is still open and untested no further hypothesis is accepted. Test what is open, or give it up in drop saying what you learned; the next hypothesis comes from what a test showed. A value you can simply read is an observation, not a hypothesis: ask for it in requests (measure, probe) and say it in a guess's result. A hypothesis is a consequence that would come out differently if your guess were wrong and the nearest other explanation were right; a test whose outcome every explanation shares is sent back.
5. drop: open hypotheses you give up before they were tested (id, and why in one sentence).
6. experiment: at most one per turn, or null.
   - kind "test": tests lists the open hypotheses it tests; decision_rules has at least one rule for each, and a simulation no rule names is not run. kind "explore": question says what you want to find out; tests and decision_rules stay empty.
   - runs: the simulations, each with a label of its own (letters, digits and _, at most <<LABEL_MOST>> characters) and params: a value for EVERY knob of the brief (also one left as it was; a value outside its range is moved into it, as the record then says). A simulation with the same settings as an earlier one is not run again: its result is returned and costs nothing. The simulations one rule compares must differ in one setting only, so that a difference has one possible cause.
   - measurements: measurements of your own that this experiment takes of each of its simulations, beside the outputs; an empty list when the outputs are enough. Each has name (lower-case, for example <column>_max), of (a column a simulation records over time, or arithmetic over columns of one record: the columns the tools series and probe name in the brief), stat (one of the statistics the format lists), t_from and t_to (seconds; null: the measured seconds) and level (the number time_above and the like compare with; null otherwise). The harness computes them with taps that only listen: a measurement cannot change a result.
   - decision_rules: for each tested hypothesis, the comparison that decides it, fixed BEFORE the simulations: for (the hypothesis), decision_rule, rival (the strongest competing explanation, one sentence) and rival_predicts (held or failed: what the rule gives if the rival is true; held is refused). Write it exactly in this form: numbers; measure@label (an output, or a measurement this experiment defines, in this experiment's simulation with that label); + - * / and parentheses; abs(), min(), max(); exactly one of < <= > >= == in each comparison; at most <<COMPARISONS_MOST>> comparisons, joined by AND and OR. A rule the harness cannot read comes back to you as a round of that test. The harness checks it from the measured values: HELD or FAILED. A rule must be able to fail: it names at least one result you do not know yet. A rule on a measurement of your own may be about simulations you already ran (the measurement is new), and then no simulation is spent.
7. objections: if the records show that a ruling of the supervisor is wrong, object once: to (the ruling's id, for example V2) and because (the numbers it overlooked).
8. report: null until you can answer the task; then the final report, which ends the session: goal (the goal your answer is best for; if the brief's goal is open, the one you chose and why), recommendation (a value for every knob of the brief), expected (the output values you expect at the recommendation, by the outputs' names), limit (what limits the result at your recommendation, and the ledger ids that show it; if you did not find it, say so), explanation (why, in a few sentences), holds_when (one line: the conditions under which your answer stays valid), breaks_when (one line: the conditions under which it would change), claims (the statements your answer rests on, each with text and evidence: the ids of the checks, rulings, evidence tables and readings that support it), open_questions (what you could not settle: each hypothesis never tested, by its id, for example "H4: ..."; when another hypothesis that was tested states the same claim, "H4: same claim as H9").

The budget counts simulations. Every turn says how many are left and how many new ones its experiment may run. When they run out you get <<FREE_TURNS>> more turns to look and to test on simulations already run, then one last turn for the report.

If a part of your answer cannot be used, the harness leaves that part out, accepts the rest, and says in a note which part and why: read the note and repair that part. A difference inside the tolerance is not a finding (every turn says how a rule treats it)."""


def supervised_format(schema, competitors=False, rival=True):
    """The researcher's answer format in the arm "supervised": the six things only it can say (see LEAN_PROMPT). Made from the full format after
    answer_format() has fitted it to the brief, so that a design still states every knob and the recommendation every knob."""
    P = schema["properties"]
    keep = lambda obj, keys: (obj.update(properties={k: obj["properties"][k] for k in keys}, required=list(keys)), obj)[1]
    props = {"observations": {"type": "string", "description": "one or two sentences: what you read this turn (an unexplained result goes in findings)"}, "requests": P["requests"],
             "whys": {**P["whys"], "items": keep(P["whys"]["items"], ["about", "result", "guess", "revises"])},
             "hypotheses": {**P["hypotheses"], "items": keep(P["hypotheses"]["items"], ["from_why", "text"])}, "drop": P["drop"]}
    ex = P["experiment"]["anyOf"][0]
    if competitors and rival:   # stage 5: a rule names the guess it competes with; a guess may name one (in the no-rival mode, 2026-12-10, only a guess)
        CW = {"type": "string", "pattern": "^Y[0-9]+$", "description": "the id of another live guess (for example Y3): not the hypothesis's own, nor one linked to it by revises"}
        ex["properties"]["decision_rules"]["items"]["properties"]["competes_with"] = CW
        ex["properties"]["decision_rules"]["items"]["properties"]["rival_predicts"] = {**ex["properties"]["decision_rules"]["items"]["properties"]["rival_predicts"], "description": "what this rule gives if that guess is true and the tested one false (held is refused)"}
    if competitors:
        props["whys"]["items"]["properties"]["competes_with"] = {"anyOf": [{"type": "string", "pattern": "^Y[0-9]+$", "description": "the id of an earlier guess whose result this one explains by another cause"}, {"type": "null"}]}
        props["whys"]["items"]["required"] = list(props["whys"]["items"]["properties"])
    ex["properties"]["decision_rules"]["items"] = keep(ex["properties"]["decision_rules"]["items"], ["for", "decision_rule", "competes_with" if competitors else "rival", "rival_predicts"] if rival else ["for", "decision_rule"])   # the rival is the researcher's since 2026-11-22 (after the reviews of s047 and s050); a guess with competitors (stage 5)
    keep(ex, ["kind", "tests", "question", "runs", "measurements", "decision_rules"])
    props["experiment"] = P["experiment"]
    if rival:   # the no-rival mode has no ruling of the supervisor's to object to (2026-12-10)
        props["objections"] = {"type": "array", "description": "objections to rulings of the supervisor, at most one for each ruling; empty when you have none",
                               "items": {"type": "object", "additionalProperties": False, "required": ["to", "because"], "properties": {
                                   "to": {"type": "string", "description": "the id of the supervisor's ruling, for example V2"}, "because": {"type": "string", "description": "what in the records shows that the ruling is wrong"}}}}
    rp = P["report"]["anyOf"][0]
    rp["properties"]["claims"]["items"] = keep(rp["properties"]["claims"]["items"], ["text", "evidence"])
    keep(rp, [k for k in ("goal", "recommendation", "structure", "expected", "limit", "explanation", "holds_when", "breaks_when", "claims", "open_questions") if k in rp["properties"]])   # open_questions: the findings text asks for it (the coherence audit, 2026-11-22); expected, holds_when, breaks_when: back since 2026-12-08 (A3)
    for k, d in REPORT_WHEN_TEXT.items():   # A3: one line each
        rp["properties"][k] = {**rp["properties"][k], "description": d}
    if REPORT_TREE["on"]:   # the new final report (2026-12-13)
        tree_format(rp, (rp["properties"]["expected"].get("properties") or {}))
    props["report"] = P["report"]
    schema["properties"], schema["required"] = props, list(props)
    return schema


# A3 (2026-12-08; the operator's decision of 2026-12-04: "bring expected, holds_when and breaks_when back into the supervised arm, one line each; on the
# last turn accept the report with a note"): the three parts of the report the arm "supervised" had not asked for since 2026-11-18 (the short reply).
# A report without them is refused, except in a last turn (modes budget and report), where a refusal would leave the session without a report: there
# it is accepted, and a note says what it lacks.
REPORT_WHEN = ("expected", "holds_when", "breaks_when")
REPORT_WHEN_TEXT = {"expected": "the output values you expect at the recommendation, by the outputs' names (at least one)",
                    "holds_when": "one line: the conditions under which your answer stays valid", "breaks_when": "one line: the conditions under which it would change"}


def report_lacks(rep):
    """The parts of REPORT_WHEN a report leaves empty (A3): expected without a value, holds_when or breaks_when without text."""
    return [k for k in REPORT_WHEN if not (rep.get(k) if k == "expected" else isinstance(rep.get(k), str) and rep.get(k).strip())]


# ---- the new final report (--report-tree on; the operator, 2026-12-13): it replaces today's report for new sessions. The researcher writes four
# parts: the surprise (two sentences, naming its finding), the explanation as one tree (the surprise's size; two to four reasons, each an idea with its
# share in the measure's unit and the records that show it; one ruled-out branch), the prediction (one case not yet run, with a number) and the
# lesson; the recommendation and the open questions stay. The harness adds how each record is known, the sum of the shares (said, not refused),
# the best measured settings and an appendix (the other findings, every idea, the open questions). Goal, expected, limit, explanation, holds_when,
# breaks_when and claims go.
REPORT_TREE = {"on": False}
TREE_ITEM_AT = re.compile(r"7\. report: null until you can answer the task; then the final report, which ends the session: [^\n]*")
TREE_ITEM = ("7. report: null until you can answer the task; then the final report, which ends the session: surprise (two sentences: the result that "
             "surprised you most, naming its finding, for example F2), tree (its explanation: size (how large the surprise is, in its measure's unit), "
             "reasons (two to four, each an idea that explains part of it: idea (its Y id), share (the part of the size it explains, in the same unit) and "
             "evidence (the records that show it, each record (its id) and says (one sentence))), ruled_out (one idea the records ruled out: idea and evidence "
             "as above)), prediction (one case no simulation has run yet: params (a value for every knob), output (an output's name) and value (the number "
             "you expect)), lesson (one or two sentences: what this teaches beyond this system), recommendation (a value for every knob of the brief), "
             "open_questions (what you could not settle: each hypothesis never tested, by its id, for example \"H4: ...\"; when another hypothesis that was "
             "tested states the same claim, \"H4: same claim as H9\"). The harness adds how each record is known, the sum of the shares, the best measured "
             "settings, and an appendix with the other findings and every idea.")
TREE_REASONS = (2, 4)
# B1 of s088's review (--prediction-source on; the operator, 2026-12-14): s087 and s088 both predicted DCQCN's 1 km result (0.951, r002) for DCTCP at
# 1 km, measured afterwards at 0.879. The prediction now says where its number comes from: from (the idea in the tree) and how (one sentence deriving
# the number from records named by their ids), both required by the answer format and refused when empty. A predicted number within MATCH_NEAR of a
# stored simulation that differs from the predicted case in exactly one setting (all of its settings compared, params.json) is sent back once in a
# session, at the first attempt, with the reason; after that it is accepted, and if it still matches, the report carries a label for the reader that
# quotes the researcher's how (at most HOW_QUOTED characters). The case stays unrun: only the operator runs it (checks/report_tree/run_prediction.py).
PRED_SOURCE = {"on": False, "sent": False}   # sent: the matching question was asked in this session (as WAIT, once)
# --keep-run-prediction (the operator, 2027-01-01 ~22:12: "For tonight: keep a report that only this rule refuses, with the refusal noted"): a
# report of the new form whose only fault is that its prediction names a case already run (tree_fault's RAN_WORDS) is accepted, and a note
# in the ledger says what the rule said. Only this rule: the report is checked again without it (tree_fault(skip_ran=True)), and its lines
# (--report-lines) as before; a report with any other fault is refused with that fault. Off (the default): as before.
KEEP_RAN = {"on": False}
RAN_WORDS = "report.prediction: this case was already run"
MATCH_NEAR, HOW_QUOTED = 0.01, 300
MATCH_SAID = "report.prediction: your number "   # the start of the matching refusal (the loop marks it asked)
TREE_ITEM_SOURCE_OLD = "value (the number you expect)), lesson"
TREE_ITEM_SOURCE_NEW = ("value (the number you expect), from (the idea in the tree the number comes from, its Y id) and how (one sentence: how the "
                        "number follows from records you name by their ids)), lesson")


def case_settings(params, brief):
    """Every setting of the predicted case: the brief's fixed settings and knob defaults, then the prediction's knobs (the case runs on the brief's)."""
    return {**rdma.values(brief), **params} if tools.is_rdma(brief) else {**{k: s.get("default") for k, s in brief["knobs"].items()}, **params}


def run_settings(r):
    """A simulation record's settings as its run stored them (runs/<id>/params.json), else as the record holds them."""
    f = tools.SESSION / "runs" / str(r["body"].get("run_id")) / "params.json" if tools.SESSION and r["body"].get("run_id") else None
    try:
        return json.loads(f.read_text()) if f and f.is_file() else dict(r["body"].get("params") or {})
    except (OSError, ValueError):
        return dict(r["body"].get("params") or {})


def prediction_matches(p, ledger, brief):
    """The stored simulations whose result for the predicted output is within MATCH_NEAR of the predicted value and whose settings differ from the
    predicted case in exactly one: [{simulation, run, value, setting, theirs, yours}]."""
    if not isinstance(p, dict) or type(p.get("value")) not in (int, float) or not isinstance(p.get("params"), dict):
        return []
    case, out = case_settings(p["params"], brief), []
    for r in ledger:
        m = (r["body"].get("metrics") or {}) if r["type"] == "simulation" else {}
        v = m.get(p.get("output")) if isinstance(m, dict) else None
        if type(v) not in (int, float) or abs(v - p["value"]) > MATCH_NEAR + 1e-12:
            continue
        own = run_settings(r)
        diff = [k for k in sorted(set(case) | set(own)) if not same_value(case.get(k), own.get(k))]
        if len(diff) == 1:
            out.append({"simulation": r["id"], "run": r["body"].get("run_id"), "value": v, "setting": diff[0], "theirs": own.get(diff[0]), "yours": case.get(diff[0])})
    return out


def match_words(p, x):
    return (f"{MATCH_SAID}{p['value']:g} matches {x['run']}'s {x['value']:.3g} ({x['simulation']}), which differs from your predicted case only in "
            f"{x['setting']} ({x['theirs']} instead of {x['yours']}): say in how why {x['setting']} makes no difference, or change the number")


MATCH_KEPT = 0.05   # after s089 (the operator, 2026-12-15): a number moved after the send-back is still labelled if it stays this close to the matched run
SENT_RE = re.compile(r"your number \S+ matches (\S+)'s \S+ \((\w+)\), which differs from your predicted case only in (\S+) \((.*?) instead of (.*?)\):")


def sent_back_match(ledger, output):
    """The run the matching question named (the last one asked in this session), from its note: {simulation, run, value, setting, theirs,
    yours}, the value as the simulation's record holds it; None if the question was not asked or its run is not on record."""
    for r in reversed(ledger):
        if r["type"] not in ("note", "malformed"):
            continue
        m = SENT_RE.search(json.dumps(r["body"], ensure_ascii=False).replace('\\"', '"'))
        if not m or MATCH_SAID not in json.dumps(r["body"]):
            continue
        sim = next((x for x in ledger if x["type"] == "simulation" and x["id"] == m.group(2)), None)
        v = ((sim or {}).get("body", {}).get("metrics") or {}).get(output)
        return {"simulation": m.group(2), "run": m.group(1), "value": v, "setting": m.group(3), "theirs": m.group(4), "yours": m.group(5)} if type(v) in (int, float) else None
    return None


def cites_match(how, x):
    """Whether the prediction's how names the matched run: its run id, its record id, or its value (a number in the how with at least two
    decimals that the run's value rounds to)."""
    if re.search(rf"\b({re.escape(str(x['run']))}|{re.escape(str(x['simulation']))})\b", how):
        return True
    return any(round(x["value"], len(n.split(".")[1])) == float(n) for n in re.findall(r"\d+\.\d{2,}", how))


def match_asked(ledger):
    """Whether the matching question was already asked in this session: in memory, or in the ledger of a session continued (a refusal's note)."""
    return PRED_SOURCE["sent"] or any(MATCH_SAID in json.dumps(r["body"]) for r in ledger if r["type"] in ("note", "malformed"))


# --evidence-checks on (the operator's 3d of 2026-12-18): beyond_brief's evidence may also name a check (C id), read as the simulations of its
# experiment, as an evidence record is. s106's last report named C11 and C12: refused, asked again, and kept only by the safeguard (N62).
EVIDENCE_CHECKS = {"on": False}


def evidence_sims(ledger, checks=False):
    """Each evidence record's id (E...) with the ids of its experiment's simulations (S..., the simulation records whose parent is that experiment);
    checks (--evidence-checks on): each check's id (C...) too."""
    by_exp = {}
    for r in ledger or []:
        if r.get("type") == "simulation" and r.get("parent"):
            by_exp.setdefault(r["parent"], []).append(r["id"])
    return {r["id"]: by_exp[r["body"]["experiment"]] for r in ledger or [] if (r.get("type") == "evidence" or (checks and r.get("type") == "check"))
            and isinstance(r.get("body"), dict) and r["body"].get("experiment") in by_exp}


# THIRD_TRY (2026-12-20, after s128; the operator: "a third try when the last reply is cut off"). s128 ended without a report: both attempts of its
# last turn's reply were cut off by the model (blank characters inside the JSON up to the token limit, after 11,141 and 8,827 characters of the
# report). Such blank runs: 37 of the researcher's 925 replies in s089-s128, 6 of its 53 last-turn replies; each before s128 was saved by the second
# attempt. In a last turn (modes budget and report) whose second attempt was cut off (an empty answer, or one ended at the token limit), the same
# request is sent a third time: nothing new reaches either agent. A third attempt counts as a second one (LAST_TRY keeps its report with a note). An
# ordinary turn keeps its two attempts. No switch: the turn's other paths are as before.
def third_try(mode, cut):
    """THIRD_TRY: whether a turn's third attempt is made: only in a last turn (modes budget and report) whose second attempt was cut off."""
    return mode in ("budget", "report") and bool(cut)


def report_asked_again(ok, no, mode, attempt):
    """LAST_REPORT (2026-12-16, after s097; a part of LAST_TRY, so of --report-tree): whether a last turn's first attempt is asked once more
    because its report was refused, although other parts of that answer could be used. In the last turns only the report counts (the
    coherence audit, 2026-11-22), and LAST_TRY keeps the report of the second attempt; without this, an answer whose whys were accepted
    ended the session without a report at its first attempt. Not when the report waits for verdicts (WAIT): that answer is accepted as
    before, and one more last turn follows."""
    return (REPORT_TREE["on"] and mode in ("budget", "report") and attempt == 0 and ok.get("report") is None and any(part == "report" for part, _ in no)
            and not any(why.startswith(WAIT) for _, why in no))


# LAST_TRY (part of --report-tree; the operator, 2026-12-14, after s088's review): the new form's check refused a report in any turn, the last one too,
# and two refusals in a last turn (modes budget and report) left the session without a report. The operator's rule of 2026-12-04 ("on the last turn
# accept the report with a note") reached only A3's three parts. Now the first attempt of a last turn is refused as before, so the researcher sees why
# and can mend it, and its second attempt is accepted with a note saying what the check found (sort_out, second; the loop writes the note).
# B2 of s088's review (--number-context on; the operator, 2026-12-14): s088's headline set DCTCP at 1,000 km (0.9525, averaged over 0.25-0.75 s)
# against DCQCN at 1 km (0.951, over 0.1-0.3 s). Where the harness adds how each record of the tree is known, it now adds each record's runs with
# their congestion control and the time window its number covers (a reading's own window, else the run's measured part); and for the surprise, each
# number in it with the records that hold it.
NUMBER_CONTEXT = {"on": False}


def _result_of(body):
    """A result record's tool answer as a dict (it is stored as JSON text, at times twice), else None."""
    x = body.get("result")
    for _ in range(3):
        if isinstance(x, dict):
            return x
        try:
            x = json.loads(x) if isinstance(x, str) else None
        except ValueError:
            return None
    return x if isinstance(x, dict) else None


def run_context(run, window=None):
    """A run's congestion control and the window a number of it covers: the given one (a reading's), else the run's measured part."""
    try:
        own = json.loads((tools.SESSION / "runs" / str(run) / "params.json").read_text())
    except (OSError, ValueError, TypeError):
        own = {}
    part = [float(own.get("measureFromMs", rdma.SETTINGS["measureFromMs"][5])) / 1000, float(own.get("simTimeMs", rdma.SETTINGS["simTimeMs"][5])) / 1000] if own else None
    return {"run": run, "cc": own.get("ccMode"), "window": [float(window[0]), float(window[1])] if window else part, "part": "chosen" if window else "measured part"}


def record_context(r):
    """The runs a record's numbers come from, each with its congestion control and window: a simulation's own run; a reading's run and window; an
    evidence table's runs. [] for a record of no run (a ruling, a check)."""
    t, b = r.get("type"), r.get("body") or {}
    if t == "simulation" and b.get("run_id"):
        return [run_context(b["run_id"])]
    if t == "result":
        res = _result_of(b) or {}
        if res.get("run"):
            w = (res["from_s"], res["to_s"]) if type(res.get("from_s")) in (int, float) and type(res.get("to_s")) in (int, float) else None
            return [run_context(res["run"], w)]
    if t == "evidence":
        return [run_context(x) for x in dict.fromkeys(re.findall(r"\br\d{3,}\b", " ".join(map(str, b.get("lines") or []))))]
    return []


def numbers_traced(text, ledger):
    """Each number of text written with three decimals or more, with the records that hold it (a simulation's output or a reading's value, equal
    when rounded as written) and their runs' context: [{number, records: [{record, of, ...run_context}]}]."""
    out = []
    for tok in dict.fromkeys(re.findall(r"(?<![\w.])\d+\.\d{3,}(?!\w|\.\d)", text or "")):
        d, v, found, seen = len(tok.split(".")[1]), float(tok), [], set()
        for r in ledger:
            if r["type"] == "simulation":
                m = r["body"].get("metrics") or {}
                hits = [k for k, x in (m.items() if isinstance(m, dict) else []) if type(x) in (int, float) and round(x, d) == round(v, d)]
                ctx = run_context(r["body"].get("run_id")) if hits else None
            elif r["type"] == "result":
                res = _result_of(r["body"]) or {}
                hits = [str(res.get("of") or "value")] if type(res.get("value")) in (int, float) and round(res["value"], d) == round(v, d) else []
                ctx = (record_context(r) or [None])[0] if hits else None
            else:
                continue
            if hits and ctx and (ctx["run"], tuple(ctx["window"] or ())) not in seen:   # a run returned again is one source
                seen.add((ctx["run"], tuple(ctx["window"] or ())))
                found.append({"record": r["id"], "of": hits[0], **ctx})
        out.append({"number": tok, "records": found})
    return out
# B3 of s088's review (--untested-label on; the operator, 2026-12-14): s088's tree gave 81% of its shares to Y30 and 19% to Y33, and neither was
# tested. Each reason already shows its idea's standing (2026-12-13); now, when the reasons whose ideas were never tested carry more than half of the
# shares, the harness labels the report "explanation untested". A label only: the report is never refused for it.
UNTESTED_LABEL = {"on": False}
UNTESTED = ("not tested",)   # the standings of an idea never tested (a given-up idea counts too when it had no test)


def tree_format(rp, outputs):
    """The report's answer format with --report-tree on, from the format rp of the arm supervised (its recommendation, structure and beyond_brief kept)."""
    leaf = {"type": "object", "additionalProperties": False, "required": ["record", "says"], "properties": {
        "record": {"type": "string", "description": "a record's id"}, "says": {"type": "string", "description": "what it shows, one sentence"}}}
    branch = lambda share: {"type": "object", "additionalProperties": False, "required": ["idea"] + (["share"] if share else []) + ["evidence"], "properties": {
        "idea": {"type": "string", "pattern": "^Y[0-9]+$"}, **({"share": {"type": "number"}} if share else {}), "evidence": {"type": "array", "items": leaf}}}
    props = rp["properties"]
    new = {"surprise": {"type": "string", "description": "two sentences: the result that surprised you most, naming its finding"},
           "tree": {"type": "object", "additionalProperties": False, "required": ["size", "reasons", "ruled_out"], "properties": {
               "size": {"type": "number"}, "reasons": {"type": "array", "minItems": TREE_REASONS[0], "maxItems": TREE_REASONS[1], "items": branch(True)},
               "ruled_out": branch(False)}},
           "prediction": {"type": "object", "additionalProperties": False, "required": ["params", "output", "value"], "properties": {
               "params": json.loads(json.dumps(props["recommendation"])), "output": {"type": "string", "enum": list(outputs)}, "value": {"type": "number"}}},
           "lesson": {"type": "string", "description": "one or two sentences: what this teaches beyond this system"},
           **({"compared": json.loads(json.dumps(LINES_FORMAT))} if REPORT_LINES["on"] else {}),   # --report-lines on: a line for each setting compared
           "recommendation": props["recommendation"]}
    if PRED_SOURCE["on"]:   # B1 (--prediction-source on): where the number comes from, required while the model writes
        pr = new["prediction"]
        pr["properties"]["from"] = {"type": "string", "pattern": "^Y[0-9]+$", "description": "the idea in the tree the number comes from, by its Y id"}
        pr["properties"]["how"] = {"type": "string", "description": "one sentence: how the number follows from records you name by their ids"}
        pr["required"] = pr["required"] + ["from", "how"]
    for k in ("structure", "beyond_brief"):
        if k in props:
            new[k] = props[k]
    new["open_questions"] = props["open_questions"]
    rp["properties"], rp["required"] = new, list(new)
    return rp


def tree_problem(rep, brief, ids, ledger, of_run=lambda x: x, kept=None):
    """None if a report of the new form can be accepted; otherwise what is wrong with it (tree_fault; with --report-lines on, a fault of its compared
    lines too, said in the same reason, so that one more attempt can mend both). kept (a list), with --keep-run-prediction on: the prediction
    rule's refusal is put there instead of refusing, when it is the report's only fault in tree_fault."""
    why = tree_fault(rep, brief, ids, ledger, of_run)
    if why and KEEP_RAN["on"] and kept is not None and why.startswith(RAN_WORDS):   # --keep-run-prediction on: this rule alone does not refuse the report
        rest = tree_fault(rep, brief, ids, ledger, of_run, skip_ran=True)
        if rest is None:
            kept.append(why)
        why = rest
    if REPORT_LINES["on"]:
        try:
            lw = lines_problem(rep, ledger, brief)
        except Exception:   # a fault of the harness's list never costs the report: it is taken, and the loop fills in what it can
            lw = None
        if lw:
            return f"{why.rstrip().rstrip('.')}. Also: {lw}" if why else lw
    return why


def tree_fault(rep, brief, ids, ledger, of_run=lambda x: x, skip_ran=False):
    """None if a report of the new form can be accepted; otherwise what is wrong with it. The recommendation, structure, open questions and changes of
    fixed settings are checked as in every report (check_report)."""
    text = lambda v: isinstance(v, str) and bool(v.strip())
    why = check_report({**rep, "goal": "-", "explanation": "-", "limit": "-", "no_difference": [], "expected": {}, "claims": []}, brief, ids, ledger, lean=True)
    if why:
        return why
    by = {r["id"]: r for r in ledger}
    if SHARED_PICTURE["on"]:   # --shared-picture on (the operator, 2027-01-01 ~23:00, 4): no finding record is made; the surprise names a finding of the shared picture
        pic = picture_state(ledger)   # (on the board, set aside, or dropped), which stands here as one (only "finding" records have ids F1, F2, ...)
        by = {**by, **{f: {"type": "finding"} for f in [*pic["findings"], *(d["finding"] for d in pic["dropped"])] if f not in by}}
    if not text(rep.get("surprise")) or not [f for f in re.findall(r"\bF\d+\b", rep["surprise"]) if (by.get(f) or {}).get("type") == "finding"]:
        return "report.surprise must be two sentences that name its finding by its id (for example F2)"
    if not text(rep.get("lesson")):
        return "report.lesson must be one or two sentences"
    t = rep.get("tree")
    rs = t.get("reasons") if isinstance(t, dict) else None
    if not isinstance(t, dict) or type(t.get("size")) not in (int, float) or not isinstance(rs, list) or not TREE_REASONS[0] <= len(rs) <= TREE_REASONS[1] or not isinstance(t.get("ruled_out"), dict):
        return f"report.tree must give size (a number), reasons ({TREE_REASONS[0]} to {TREE_REASONS[1]}) and ruled_out"
    branches = [(f"reason {i + 1}", b) for i, b in enumerate(rs)] + [("ruled_out", t["ruled_out"])]
    for name, b in branches:
        if not isinstance(b, dict) or (by.get(b.get("idea")) or {}).get("type") != "why":
            return f"report.tree: {name} must name an idea by its Y id (one in the ledger)"
        if name != "ruled_out" and type(b.get("share")) not in (int, float):
            return f"report.tree: {name} must give its share (a number, in the unit of the size)"
        if not isinstance(b.get("evidence"), list) or not all(isinstance(x, dict) and isinstance(x.get("record"), str) and text(x.get("says")) for x in b["evidence"]):
            return f"report.tree: {name}'s evidence must be a list of records, each with its id and what it says"
    missing = sorted({of_run(x["record"]) for _, b in branches for x in b["evidence"]} - set(ids))
    if missing:
        return f"report.tree names records that are not in the ledger: {', '.join(missing)}"
    p = rep.get("prediction")
    if not isinstance(p, dict) or not isinstance(p.get("params"), dict) or p.get("output") not in tools.outputs(brief) or type(p.get("value")) not in (int, float):
        return "report.prediction must give params (a value for every knob), output (an output's name) and value (a number)"
    lack = [k for k in brief["knobs"] if k not in p["params"]]
    if lack or set(p["params"]) - set(brief["knobs"]):
        return "report.prediction.params must give a value for every knob of the brief and nothing else" + (f"; missing: {', '.join(lack)}" if lack else "")
    try:
        if tools.clamp(p["params"])[1]:
            return "report.prediction.params has a value outside its allowed range"
    except (ValueError, TypeError) as e:
        return f"report.prediction.params has a value that cannot be read: {e}"
    # a simulation that changed a fixed setting is not the predicted case, which runs on the brief's fixed settings (checks/report_tree/run_prediction.py):
    # the knobs alone took one for it (B6 of s088's review, the operator, 2026-12-14; the same as compare.py's in 56ef123 and the practical answer's in 7fea150)
    ran = next((r["id"] for r in ledger if r["type"] == "simulation" and not r["body"].get("fixed_changed")
                and all(same_value(v, (r["body"].get("params") or {}).get(k)) for k, v in p["params"].items())), None)
    if ran and not skip_ran:   # skip_ran: the rest of the checks, for --keep-run-prediction on (tree_problem)
        return f"{RAN_WORDS} ({ran}): choose one no simulation has run yet"
    if PRED_SOURCE["on"]:   # B1 (--prediction-source on): where the number comes from
        named = {b.get("idea") for _, b in branches}
        if p.get("from") not in named:
            return f"report.prediction.from must name the idea in the tree its number comes from, by its Y id (one of {', '.join(sorted(x for x in named if x))})"
        run_ids = {r["body"].get("run_id") for r in ledger if r["type"] == "simulation"}   # a run may be named by its run id (r002) as by its record's (S1)
        cited = [x for x in re.findall(r"\b[A-Za-z]+\d+\b", p.get("how") or "") if x in ids or of_run(x) in ids or x in run_ids]
        if not text(p.get("how")) or not cited:
            return "report.prediction.how must be one sentence saying how the number follows from records you name by their ids (for example S1, T4)"
        near = prediction_matches(p, ledger, brief)
        if near and not match_asked(ledger):   # asked once in a session, at the first attempt; after that the report is taken, with the label
            return match_words(p, near[0])
    return None


def same_value(a, b):
    """Two values of one setting as the same: equal, or the same number however written (2Gbps and 2000000000)."""
    if a == b or str(a) == str(b):
        return True
    try:
        return abs(float(tools._rate_bps(a) if str(a).endswith("bps") else a) - float(tools._rate_bps(b) if str(b).endswith("bps") else b)) < 1e-9
    except (TypeError, ValueError):
        return False


TREE_LOOK = {"the whole idea": "the supervisor's second look: it decides the whole idea", "only the prediction": "the supervisor's second look: it decides only the prediction",
             "a part": "the supervisor's second look: it decides a part"}


def tree_in_report(report, ledger, brief):
    """--report-tree on: the report with what the harness adds ("added"): for each branch the idea's standing and, for each record, how it is known;
    a branch with no record "not supported"; the sum of the shares against the size; the best measured settings; the appendix."""
    by = {r["id"]: r for r in ledger}
    ideas = {i["id"]: i for i in idea_list(ledger, final=True)}

    def look_words(vid):
        lk = look_of(ledger, vid) if TEST_LOOK["on"] and vid else None
        return f"; {TREE_LOOK.get(lk.get('decides'), 'the supervisor: ' + str(lk.get('decides')))}" if lk else ""

    def known(rid, y):
        r = by.get(rid) or {"type": None, "body": {}}
        t, b = r["type"], r["body"]
        if t == "result":
            c = next((c for c in shown_claims(ledger, y, True) if c["reading"] == rid), None) if SHOWN["on"] else None
            if c:
                return f"shown by a reading: it shows that {y} {SHOWS.get(c['shows'], 'holds')}, " + ("the supervisor agreed" if c["status"] == "agreed" else c["status"])
            return "a reading"
        if t == "verdict":
            return {"supported": "tested, held", "refuted": "tested, failed"}.get(b.get("result"), "tested, " + str(b.get("result"))) + look_words(rid)
        if t == "check":
            v = next((q["id"] for q in ledger[ledger.index(r):] if q["type"] == "verdict" and q["body"].get("for") == b.get("for")), None)
            return f"tested: its rule {b.get('result', '?')}" + look_words(v)
        if t in ("evidence", "simulation"):
            return "a measurement"
        return "not tested"

    def branch(b):
        i = ideas.get(b["idea"]) or {}
        ev = [{"record": x["record"], "known": known(x["record"], b["idea"]), **({"runs": record_context(by.get(x["record"]) or {})} if NUMBER_CONTEXT["on"] else {})}
              for x in b.get("evidence") or []]   # B2 (--number-context on): each record's runs, congestion control and window
        return {"idea": b["idea"], "standing": i.get("standing", "not tested"), "says": i.get("says", ""), "supported": bool(ev), "evidence": ev}

    t = report["tree"]
    total = sum(r["share"] for r in t["reasons"])
    g = (brief.get("goal") or {}).get("target") or {}
    m, d = g.get("measure"), g.get("direction")
    sims = [r for r in ledger if r["type"] == "simulation" and type((r["body"].get("metrics") or {}).get(m)) in (int, float)]
    rec = report.get("recommendation") or {}
    at_rec = [s for s in sims if not s["body"].get("fixed_changed") and all(same_value(v, (s["body"].get("params") or {}).get(k)) for k, v in rec.items())]   # the recommendation is on the brief's fixed settings (s087: S20 changed kmaxKb)
    best, cases = [], set()   # the three best distinct cases (a case run again counts once)
    for s_ in sorted(sims, key=lambda s: s["body"]["metrics"][m], reverse=d != "min") if m else []:
        case = json.dumps({k: float(v) if type(v) in (int, float) else v for k, v in (s_["body"].get("params") or {}).items()}, sort_keys=True)
        if case not in cases and len(best) < 3:
            cases.add(case)
            best.append(s_)
    named = set(re.findall(r"\bF\d+\b", report.get("surprise") or ""))
    fs = finding_states(ledger)
    added = {"reasons": [branch(b) for b in t["reasons"]], "ruled_out": branch(t["ruled_out"]),
             "sum": {"shares": round(total, 6), "size": t["size"], "per_cent": round(100 * total / t["size"]) if t["size"] else None},
             "practical": {"measure": m, "direction": d,
                           "at_recommendation": {"simulation": at_rec[-1]["id"], "value": at_rec[-1]["body"]["metrics"][m]} if at_rec else None,
                           "best": [{"simulation": s["id"], "value": s["body"]["metrics"][m],
                                     "differs": {k: (s["body"].get("params") or {}).get(k) for k in brief["knobs"] if not same_value(rec.get(k), (s["body"].get("params") or {}).get(k))},
                                     **({"fixed_changed": {k: v[1] for k, v in s["body"]["fixed_changed"].items()}} if s["body"].get("fixed_changed") else {})}
                                    for s in best]},
             "appendix": {"findings": [{"id": f, "text": s.get("name") or s.get("text"), "status": s["status"]} for f, s in fs.items() if f not in named],
                          "open_questions": list(report.get("open_questions") or [])}}
    p = report.get("prediction")
    if PRED_SOURCE["on"] and isinstance(p, dict):   # B1 (--prediction-source on): where the number comes from, and the label when it still matches
        near = prediction_matches(p, ledger, brief)
        how = " ".join(str(p.get("how") or "").split())
        quoted = how if len(how) <= HOW_QUOTED else how[:HOW_QUOTED - 1].rstrip() + "…"
        label = (f"{p['value']:g} matches {near[0]['run']}'s {near[0]['value']:.3g} ({near[0]['simulation']}), which differs from the predicted "
                 f"case only in {near[0]['setting']} ({near[0]['theirs']} instead of {near[0]['yours']}). The researcher's how: “{quoted}”") if near else None
        sent = sent_back_match(ledger, p.get("output")) if type(p.get("value")) in (int, float) else None
        kept = None
        if sent and not near:   # after s089 (the operator, 2026-12-15): the number was moved after the send-back; it keeps a label if its how still names
            cites, close = cites_match(how, sent), abs(p["value"] - sent["value"]) <= MATCH_KEPT + 1e-12   # the matched run, or it stays within 0.05 of it
            kept = {**sent, "cites": cites, "within": close}
            if cites or close:
                why = " and ".join(x for x in ("its how names that run" if cites else "", f"it is within {MATCH_KEPT:g} of it" if close else "") if x)
                label = (f"{p['value']:g} was given after the number was sent back for matching {sent['run']}'s {sent['value']:.3g} ({sent['simulation']}), "
                         f"which differs from the predicted case only in {sent['setting']} ({sent['theirs']} instead of {sent['yours']}); {why}. "
                         f"The researcher's how: “{quoted}”")
        added["prediction"] = {"from": p.get("from"), "how": how, "matches": near, **({"sent_back": kept} if kept else {}), "label": label}
    if NUMBER_CONTEXT["on"]:   # B2 (--number-context on): the surprise's numbers with the records that hold them
        added["surprise_numbers"] = numbers_traced(report.get("surprise"), ledger)
    if UNTESTED_LABEL["on"]:   # B3 (--untested-label on): how much of the explanation rests on ideas never tested
        untested = [b for b in added["reasons"] if b["standing"] in UNTESTED or (b["standing"] == "given up" and not (ideas.get(b["idea"]) or {}).get("tests"))]
        part = round(sum(r["share"] for r in t["reasons"] if r["idea"] in {b["idea"] for b in untested}), 6)
        added["explanation"] = {"untested": [b["idea"] for b in untested], "untested_share": part, "shares": round(total, 6),
                                "per_cent": round(100 * part / total) if total else None,
                                "label": "explanation untested" if total and part > total / 2 else None}
    return {**report, "added": added}


# ---- one line per setting compared (--report-lines on, needs --report-tree on; the operator's decision 3a of 2026-12-18, after the review of
# s101-s116, F2 and F3: "the report gets one line per setting the session compared: what it gave and why, with its record"). The report explains
# one surprise; in s101-s116 always the default at 1,000 km against 1 km, and what a session learned of its other settings reached the report only
# by chance. The harness works out the settings from the session's simulations and lists them from the turn the budget is used up (COMPARED, before
# the budget); the report's compared gives a line for each: the setting as listed and why (one sentence). The harness then writes what each gave
# (the brief's measure) and its records (S ids) from the records, so they cannot be wrong. A line missing, unknown, doubled or without why, or a gave
# or records the researcher wrote that its runs do not hold, refuses the report like its other faults (a last turn asks once more, LAST_REPORT, and
# keeps the second attempt with LAST_TRY's note). Off (the default): no list, no field, every text as before.
REPORT_LINES = {"on": False}
LINES_MOST = 12   # lines at most; past it the last line takes the rest
LENGTH_KNOB, LENGTH_UNIT = "crossSiteKm", "km"   # the knob whose runs a line gives at each length
LINES_OTHER = "other changes"
LINES_ITEM_OLD = "lesson (one or two sentences: what this teaches beyond this system), recommendation"
LINES_ITEM_NEW = ("lesson (one or two sentences: what this teaches beyond this system), compared (a line for each setting under COMPARED: setting as "
                  "written there and why it gave that, one sentence), recommendation")
LINES_HEAD = ("COMPARED (report.compared: a line for each setting below, its setting as written before the colon and why it gave that, in one sentence; "
              "the harness adds what it gave and its records):\n")
LINES_NONE = "COMPARED: no simulation differs from the brief's defaults, so report.compared stays empty.\n\n"
LINES_FORMAT = {"type": "array", "description": "a line for each setting under COMPARED", "items": {
    "type": "object", "additionalProperties": False, "required": ["setting", "why"], "properties": {
        "setting": {"type": "string", "description": "the setting as written before the colon"}, "why": {"type": "string", "description": "one sentence: why it gave that"},
        "gave": {"type": "string", "description": "may be left out: the harness writes it"},
        "records": {"type": "array", "items": {"type": "string"}, "description": "may be left out: the harness writes them"}}}}


def lines_refused(tree_on, brief):
    """Why a new session cannot take --report-lines on, or None."""
    if not tree_on:
        return "--report-lines on needs --report-tree on (its compared is a part of the new final report)"
    if not tools.is_rdma(brief):
        return "--report-lines on is for a brief of an RDMA network only (its lines read each run's knobs and changed fixed settings)"
    return None


def _set_text(v):
    """A setting's value as a line writes it: 20000, 0.0039, short."""
    if isinstance(v, bool):
        return str(v)
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    return str(int(f)) if f == f and f.is_integer() and abs(f) < 1e15 else f"{f:g}"


def lines_measure(brief):
    """The measure a line gives: the goal's, else the first output the task names, else the first output."""
    m = ((brief.get("goal") or {}).get("target") or {}).get("measure")
    if m:
        return m
    outs = list(tools.outputs(brief))
    said = [o for o in outs if re.search(rf"(?<!\w){re.escape(o)}(?!\w)", str(brief.get("task") or ""))]
    return (said or outs or [None])[0]


def compared_list(ledger, brief):
    """--report-lines on: the settings the session compared, from its simulations (a run returned again counts once): [{setting, gave, records,
    runs, values}]. A value of a choice knob (routing=ecmp) or a number knob by its name, each combination its own line, with its runs at each
    length; the brief's defaults at other lengths are the length knob's line; a run that changed fixed settings goes to the line of those settings
    by name (one that changed several joins the line of one of them changed alone, if there is one), its other differences beside its value.
    At most LINES_MOST lines: past it the last line takes the rest."""
    m = lines_measure(brief)
    knobs = brief.get("knobs") or {}
    km = LENGTH_KNOB if LENGTH_KNOB in knobs else None
    base = (knobs.get(km) or {}).get("default") if km else None
    runs, seen = [], set()
    for r in ledger or []:
        b = r.get("body") if r.get("type") == "simulation" else None
        if not isinstance(b, dict):
            continue
        v = b["metrics"].get(m) if isinstance(b.get("metrics"), dict) else None
        rid = b.get("run_id") or r.get("id")
        if type(v) not in (int, float) or rid in seen:
            continue
        seen.add(rid)
        p = b["params"] if isinstance(b.get("params"), dict) else {}
        fc = b["fixed_changed"] if isinstance(b.get("fixed_changed"), dict) else {}
        runs.append({"i": len(runs), "sim": r.get("id"), "run": rid, "value": v, "length": p.get(km, base) if km else None,
                     "knob": [(k, p[k]) for k in knobs if k != km and k in p and not same_value(p[k], knobs[k].get("default"))],
                     "fixed": [(k, x[1]) for k, x in fc.items() if isinstance(x, (list, tuple)) and len(x) == 2]})
    groups = {}
    for x in runs:   # no fixed setting changed: by its knob values, the length apart
        if not x["fixed"]:
            groups.setdefault(("knob", tuple(f"{k}={_set_text(v)}" if "choices" in knobs[k] else k for k, v in x["knob"])), []).append(x)
    for x in runs:   # one fixed setting changed: by its name
        if len(x["fixed"]) == 1:
            groups.setdefault(("fixed", (x["fixed"][0][0],)), []).append(x)
    for x in runs:   # several: the line of one of them changed alone (the one with most runs, then the first), else by their names
        if len(x["fixed"]) > 1:
            joins = [("fixed", (k,)) for k, _ in x["fixed"] if ("fixed", (k,)) in groups]
            g = max(joins, key=lambda g: (len(groups[g]), -min(y["i"] for y in groups[g]))) if joins else ("fixed", tuple(k for k, _ in x["fixed"]))
            groups.setdefault(g, []).append(x)
    def num(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return float("inf")

    def entry(x, kind, own):
        vals = {**dict(x["knob"]), **dict(x["fixed"])}
        parts = [_set_text(vals[n]) if len(own) == 1 else f"{n} {_set_text(vals[n])}" for n in own if n in vals]
        parts += [f"{k} {_set_text(v)}" for k, v in x["knob"] if kind != "knob" and k not in own]
        parts += [f"{k} {_set_text(v)}" for k, v in x["fixed"] if k not in own]
        if km and (kind == "knob" or not same_value(x["length"], base)):
            parts.append(f"{_set_text(x['length'])} {LENGTH_UNIT}")
        return f"{x['value']:.3g}" + (f" at {', '.join(parts)}" if parts else "") + f" ({x['sim']})"

    def line(setting, kind, own, xs):
        xs = sorted(xs, key=(lambda x: (num(x["length"]), x["i"])) if kind == "knob" else (lambda x: x["i"]))
        return {"setting": setting, "gave": f"{m} " + "; ".join(entry(x, kind, own) for x in xs), "records": [x["sim"] for x in xs],
                "runs": [x["run"] for x in xs], "values": [x["value"] for x in xs], "_xs": xs}

    first = lambda g: min(x["i"] for x in groups[g])
    out = []
    if km and len({_set_text(x["length"]) for x in groups.get(("knob", ()), [])}) > 1:   # the brief's defaults at more than one length
        out.append(line(km, "knob", (), groups[("knob", ())]))
    out += [line(", ".join(g[1]), "knob", tuple(p for p in g[1] if "=" not in p), groups[g]) for g in sorted((g for g in groups if g[0] == "knob" and g[1]), key=first)]
    out += [line(", ".join(g[1]), "fixed", g[1], groups[g]) for g in sorted((g for g in groups if g[0] == "fixed"), key=first)]
    if len(out) > LINES_MOST:
        out = out[:LINES_MOST - 1] + [line(LINES_OTHER, "other", (), [x for L in out[LINES_MOST - 1:] for x in L["_xs"]])]
    return [{k: v for k, v in L.items() if k != "_xs"} for L in out]


def lines_key(s):
    """A line's setting as matched with the list's: without numbering, brackets, case, spaces and the order of its parts."""
    s = re.sub(r"^\s*\d+\s*[.):]\s*", "", re.sub(r"\([^)]*\)", " ", str(s or "")))
    return tuple(sorted(p for p in (re.sub(r"[^0-9a-z_.\-]", "", x.lower()) for x in re.split(r"[,;+&]| and ", s)) if p))


def line_of(x, listed):
    """The line of listed a line of the report is about: its setting as written, or what stands before a colon in it; else the one line whose
    every part begins one of its parts (a value written beside the setting: minRateMbps=20000); else None."""
    s = x.get("setting") if isinstance(x, dict) else None
    if not isinstance(s, str):
        return None
    keys = {lines_key(L["setting"]): L for L in listed}
    k = lines_key(s.split(":")[0])
    near = [L for q, L in keys.items() if len(q) == len(k) and all(any(p.startswith(w) for p in k) for w in q)]
    return keys.get(lines_key(s)) or keys.get(k) or (near[0] if len(near) == 1 else None)


def lines_part(ledger, brief, mode):
    """--report-lines on: the list before the budget from the turn the budget is used up (its free turns and the last), else ""."""
    if not REPORT_LINES["on"] or mode not in ("free", "budget", "report"):
        return ""
    try:
        ls = compared_list(ledger, brief)
    except Exception:   # a fault of the list never stops a turn: the report's check then takes the report (lines_problem in tree_problem)
        return ""
    return LINES_HEAD + "".join(f"{i}. {L['setting']}: {L['gave']}\n" for i, L in enumerate(ls, 1)) + "\n" if ls else LINES_NONE


def lines_problem(rep, ledger, brief):
    """--report-lines on: None if the report's compared gives one line for each setting of compared_list, each with its why; else what is wrong.
    A gave or records the researcher wrote must be what the line's runs hold: records their S ids (or run ids), each number with decimals a
    value they gave or one the list's line shows (give or take one in its last decimal); an S id its why names must be on record."""
    listed = compared_list(ledger, brief)
    names = "; ".join(L["setting"] for L in listed) or "none"
    got = rep.get("compared")
    if not isinstance(got, list):
        return f"report.compared must be a list with a line for each setting under COMPARED ({names}): setting as written there and why (one sentence)"
    of_sim = {r["id"]: (r.get("body") or {}).get("run_id") for r in ledger if r.get("type") == "simulation"}
    ids = {r["id"] for r in ledger}
    dec = r"(?<![\w.])\d*\.\d+(?![\w.])"
    faults, done = [], set()
    for x in got:
        L = line_of(x, listed)
        if L is None:
            faults.append(f"{(x.get('setting') if isinstance(x, dict) else x)!r} is not a setting under COMPARED")
            continue
        if L["setting"] in done:
            faults.append(f"{L['setting']} has more than one line")
            continue
        done.add(L["setting"])
        if not (isinstance(x.get("why"), str) and x["why"].strip()):
            faults.append(f"{L['setting']} needs its why (one sentence)")
        recs = x.get("records") if isinstance(x.get("records"), list) else [x["records"]] if x.get("records") not in (None, "") else []
        bad = [str(s) for s in recs if not (isinstance(s, str) and (of_sim.get(s) in L["runs"] or s in L["runs"]))]
        if bad:
            faults.append(f"{L['setting']}: its records are {', '.join(L['records'])}, not {', '.join(bad)}")
        shown = [float(n) for n in re.findall(dec, L["gave"])] + [float(v) for v in L["values"]]   # its values and the settings beside them
        wrong = [n for n in re.findall(dec, str(x.get("gave") or ""))   # at the decimals written, give or take one in the last
                 if not any(abs(v - float(n)) <= 10 ** -len(n.split(".")[1]) + 1e-12 for v in shown)]
        if wrong:
            faults.append(f"{L['setting']} gave {L['gave']}, not {', '.join(wrong)}")
        unknown = [s for s in dict.fromkeys(re.findall(r"\bS\d+\b", str(x.get("why") or ""))) if s not in ids]
        if unknown:
            faults.append(f"{L['setting']}: its why names {', '.join(unknown)}, not on record")
    missing = [L["setting"] for L in listed if L["setting"] not in done]
    if missing:
        faults.insert(0, f"no line for {', '.join(missing)}")
    return (f"report.compared: {'; '.join(faults)}. Give a line for each setting under COMPARED ({names}): setting as written there and why "
            "(one sentence)") if faults else None


def lines_in_report(report, ledger, brief):
    """--report-lines on: the report's compared as the harness writes it: a line for each setting of compared_list, in its order, with what it
    gave and its records from the records and the researcher's why ("" where a report kept at a last turn's second attempt has none; a second
    line for one setting adds its words); a line of the report that is no setting of the list stays at the end with the researcher's words only."""
    listed = compared_list(ledger, brief)
    why, extra = {}, []
    for x in report.get("compared") if isinstance(report.get("compared"), list) else []:
        L = line_of(x, listed)
        words = " ".join(str((x.get("why") if isinstance(x, dict) else x) or "").split())
        if L is not None:
            why[L["setting"]] = " ".join(w for w in (why.get(L["setting"]), words) if w)
        else:
            extra.append({"setting": str(x.get("setting") if isinstance(x, dict) else ""), "gave": "", "why": words, "records": []})
    return {**report, "compared": [{"setting": L["setting"], "gave": L["gave"], "why": why.get(L["setting"], ""), "records": L["records"]} for L in listed] + extra}


RULED_BY_CHECKS = ("in this session the harness rules on each tested hypothesis from its checks (every rule HELD: supported; one FAILED: refuted; "   # the no-rival mode (2026-12-10)
                   "otherwise inconclusive)")
OPEN_MOST = 3   # the arm "supervised": the most new hypotheses in one answer
LEARNED = ("evidence", "check", "verdict", "result", "review")   # the kinds of record a later guess can have learned from


def learned_since(ledger, turn=None):
    """The chain (the arm "supervised"): the ids of the records a new guess of this turn can have learned from since the researcher's earlier guesses:
    a result table, a check, a ruling, what a tool returned, a review in which the supervisor objected, made in or after the turn of the newest
    earlier guess (what a turn's requests returned and what its experiment gave is seen only in the next turn). None when there is no earlier guess:
    the first guesses start from the baseline."""
    turn = max((r["turn"] for r in ledger), default=0) if turn is None else turn
    earlier = [r["turn"] for r in ledger if r["type"] == "why" and r["turn"] < turn]
    if not earlier:
        return None
    k = max(earlier)
    return {r["id"] for r in ledger if (r["type"] in LEARNED or r["type"] == "simulation") and r["turn"] >= k and not (r["type"] == "review" and (r["body"].get("decision") == "approved" or r.get("by") == "harness"))}   # a harness's round is no objection of the supervisor's; a simulation is a result (the coherence audit, 2026-11-22)


def still_varied(ex):
    """The experiment with its list of varied knobs cut to those that still take more than one value in its designs: after the harness has removed
    designs, a knob it left with one value is no longer varied, and the experiment is not refused for it (the coherence audit, 2026-11-22)."""
    if not isinstance(ex, dict) or not isinstance(ex.get("varied"), list):
        return ex
    runs = [r for r in ex.get("runs") or [] if isinstance(r, dict)]
    takes = lambda k: len({json.dumps((r.get("params") or {}).get(k), sort_keys=True) for r in runs})
    in_params = {q for r in runs for q in (r.get("params") or {})}
    def keep(k):
        if not isinstance(k, str):
            return True
        if k in in_params:
            return takes(k) > 1
        if FIXED["on"] and k in FIXED["open"]:   # --change-fixed on: a fixed setting is changed in a design's fixed list, not in params; compared as trim
            return len({json.dumps(as_run(r).get(k), sort_keys=True, default=str) for r in runs}) > 1   # compares it (s090 stopped, 2026-12-15: the
        return True                                                                                    # design that changed window was removed)
    return {**ex, "varied": [k for k in ex["varied"] if keep(k)]}


def without_tests(ex, gone):
    """A test experiment without the tests of the hypotheses in gone (sent back by the supervisor): their rules and needs leave, and so does a simulation
    that only they named. None when no test is left."""
    tests = [h for h in ex.get("tests") or [] if h not in gone]
    if not tests:
        return None
    rules = [d for d in ex.get("decision_rules") or [] if d.get("for") in tests]
    needs = [n for n in ex.get("needs") or [] if n.get("for") in tests]
    named = {l for n in needs for l in n.get("simulations") or []} | {l for d in rules for l in re.findall(r"@([A-Za-z0-9_]+)", d.get("decision_rule") or "")}
    runs = [r for r in ex.get("runs") or [] if r.get("label") in named] or list(ex.get("runs") or [])
    used = " ".join(d.get("decision_rule") or "" for d in rules)
    out = {**ex, "tests": tests, "decision_rules": rules, "runs": runs, "measurements": [m for m in ex.get("measurements") or [] if re.search(rf"\b{re.escape(str(m.get('name')))}@", used)]}
    if "needs" in ex:
        out["needs"] = needs
    if ex.get("control") and ex["control"] not in {r.get("label") for r in runs}:
        out["control"] = None
    return still_varied(out)


def as_run(r):
    """A design's settings as trim compares them: clamped and normalised (tools.same of tools.options), so that 100 and 100.4 packets, or 2Gbps and
    2000Mbps, are one value (2026-11-22). A design that cannot be clamped stays as written."""
    try:
        return dict(tools.same(tools.options({**tools.clamp(r.get("params") or {}, design=r.get("label"))[0], **(fixed_of(r) if FIXED["on"] else {})})))
    except Exception:
        return dict(r.get("params") or {})

def varied_of(runs, brief):
    """The knobs whose values differ between the designs, compared as trim compares them (as_run), not as written (2026-11-22, the operator's
    decision for both arms: written values that differ only before rounding listed a knob that trim then found single-valued, or made a test's
    designs differ in "more than one setting", and the whole experiment was refused)."""
    vals = {}
    for r in runs:
        d = as_run(r)
        for k in changeable(brief):
            if k in d:
                vals.setdefault(k, set()).add(json.dumps(d[k], sort_keys=True, default=str))
    return [k for k in changeable(brief) if len(vals.get(k, ())) > 1]

def lean_fill(t, brief):
    """A reply in the short format of the arm "supervised", made whole for the loop: every part the researcher is no longer asked for gets what the
    harness derives or an empty value, so that one loop serves both formats. Returns the reply (changed in place)."""
    for w in t.get("whys") or []:
        if isinstance(w, dict):
            w.update({k: w.get(k, v) for k, v in (("unseen", ""), ("matters", ""), ("reason", ""), ("worth", "verify"), ("competes_with", None))})
    for h in t.get("hypotheses") or []:
        if isinstance(h, dict):
            h.update({k: h.get(k, v) for k, v in (("question", ""), ("why", ""), ("prediction", None), ("follows_from", []))})
    ex = t.get("experiment")
    if isinstance(ex, dict):
        runs = [r for r in ex.get("runs") or [] if isinstance(r, dict)]
        ex.setdefault("varied", varied_of(runs, brief))
        ex.setdefault("control", None)
        ex.setdefault("question", "")
        ex.setdefault("measurements", [])
    rep = t.get("report")
    if isinstance(rep, dict):
        rep.update({k: rep.get(k, v) for k, v in (("expected", {}), ("no_difference", []), ("holds_when", ""), ("breaks_when", ""), ("open_questions", []))})
        for c in rep.get("claims") or []:
            if isinstance(c, dict):
                c.setdefault("role", "supports")
    t.update({k: t.get(k, v) for k, v in (("verdicts", []), ("rethink", []), ("budget_request", None))})
    t["done"] = t.get("report") is not None
    return t


def lean_needs(ex, brief):
    """What the harness derives where the researcher states no needs: for each tested hypothesis the simulations its rules name, the one setting those
    differ in and the first measure its rules name: (needs, what is wrong or None, the designs no rule names). The simulations one hypothesis's rules
    compare must differ in one setting only: a difference in the measure then has one possible cause."""
    runs = {r["label"]: r for r in ex.get("runs") or [] if isinstance(r, dict) and isinstance(r.get("label"), str)}
    needs, seen = [], set()
    for h in ex.get("tests") or []:
        rules = [str(d.get("decision_rule") or "") for d in ex.get("decision_rules") or [] if isinstance(d, dict) and d.get("for") == h]
        labs = [l for l in dict.fromkeys(l for r in rules for l in re.findall(r"@([A-Za-z0-9_]+)", r)) if l in runs]
        seen |= set(labs)
        m = re.search(r"([A-Za-z_][A-Za-z0-9_.]*)@", " ".join(rules))
        stated = {l: {**(runs[l].get("params") or {}), **(fixed_of(runs[l]) if FIXED["on"] else {})} for l in labs}   # the mode: its changes of fixed settings are settings it states
        got = {l: {**stated[l], **{k: v for k, v in as_run(runs[l]).items() if k in stated[l]}} for l in labs}   # the settings it states, compared as trim compares them (2026-11-22)
        differ = sorted({k for a in labs for b in labs for k in set(got[a]) | set(got[b]) if got[a].get(k) != got[b].get(k)})
        other = len({json.dumps(runs[l].get("structure") or [], sort_keys=True) for l in labs}) > 1
        if len(differ) + other > 1:
            return None, (f"the simulations the rule for {h} compares ({', '.join(labs)}) differ in more than one setting ({', '.join(differ + (['the structure'] if other else []))}): a difference in the measure then has more than "
                          "one possible cause. Make them differ in one setting only, or test the settings in separate hypotheses"), []
        needs.append({"for": h, "to_know": "", "varies": "structure" if other else differ[0] if differ else "none", "measure": m.group(1) if m else "", "simulations": labs, "derived": True})
    return needs, None, [l for l in runs if l not in seen]


# The arm "hypotheses" asks for a shorter answer since 2026-11-22 (the operator, after a review of every answers.jsonl: fields that repeat something
# else or carry almost no information cost tokens and got experiments refused over slips), the way the arm "supervised" was trimmed on 2026-11-18:
# hypothesis.prediction (repeats the decision rule: 43 of 288 word for word), follows_from (taken from the guess's about), experiment.varied,
# control and needs (derived from the runs and the rules), why.worth and why.reason (78 of 91 whys were "verify"), budget_request (used 0 times in
# 166 answers). Kept: a hypothesis's question and why (the page shows them on a click: the operator), why.unseen and matters, each rule's rival,
# rethinks, verdicts and the whole report. short_fill makes each answer whole for the loop with what the harness derives or a fixed default.
SHORT_FORMAT = False   # the short format of the arm "hypotheses" is under review and not deployed (2026-11-22, the operator: deploy A, B and D, nothing else)
SHORT_DROP = {"whys": ("worth", "reason"), "hypotheses": ("prediction", "follows_from"), "experiment": ("varied", "control", "needs"), "": ("budget_request",)}

def short_format(schema):
    """The answer format of the arm "hypotheses": the full one (after answer_format) without the fields of SHORT_DROP."""
    P = schema["properties"]
    def drop(obj, keys):
        for k in keys:
            obj["properties"].pop(k, None)
        obj["required"] = [k for k in obj.get("required", []) if k not in keys]
    drop(P["whys"]["items"], SHORT_DROP["whys"])
    drop(P["hypotheses"]["items"], SHORT_DROP["hypotheses"])
    for ex in P["experiment"].get("anyOf", [P["experiment"]]):
        if ex.get("type") == "object":
            drop(ex, SHORT_DROP["experiment"])
    drop(schema, SHORT_DROP[""])
    return schema

def short_fill(t, brief):
    """An answer in the short format of the arm "hypotheses", made whole for the loop (as lean_fill does for the arm "supervised"): worth "verify",
    reason "", prediction None, follows_from [] (sort_out takes it from the guess's about), varied derived from the runs (varied_of), control None,
    budget_request None; needs are derived in sort_out from the rules (lean_needs). A field the answer does give is kept. Returns the answer."""
    for w in t.get("whys") or []:
        if isinstance(w, dict):
            w.update({k: w.get(k, v) for k, v in (("worth", "verify"), ("reason", ""))})
    for h in t.get("hypotheses") or []:
        if isinstance(h, dict):
            h.update({k: h.get(k, v) for k, v in (("prediction", None), ("follows_from", []))})
    ex = t.get("experiment")
    if isinstance(ex, dict):
        ex.setdefault("varied", varied_of([r for r in ex.get("runs") or [] if isinstance(r, dict)], brief))
        ex.setdefault("control", None)
    t.setdefault("budget_request", None)
    return t

# prompt.txt -> the instructions of the arm "hypotheses" in its short format: (text as it stands in prompt.txt, what replaces it), each found exactly once
SHORT = (
    (" Then choose: worth is verify if verifying it now serves the goal, set_aside if not, with the reason either way (reason). Make more than one guess for a result that matters: the first explanation that comes to mind is often not the one that holds. Choosing is part of the work: mark verify only the guesses you will test now, and set the others aside (you can take one up later). Before the final report every guess you marked verify must have led to a hypothesis, or a rethink must say what became of it.",
     " Make more than one guess for a result that matters: the first explanation that comes to mind is often not the one that holds. A guess you do not take up stays as it is; a rethink can set it aside or say it is refuted."),
    ("each from a why you chose to verify (from_why: its id, one in the ledger or one of this answer) and each with a falsifiable prediction (a number, a range, or a direction).",
     "each from a why (from_why: its id, one in the ledger or one of this answer); what it predicts is said by the decision rule of its test."),
    ("the chain is result, why, what is worth verifying, hypothesis, what you need to know, simulations.", "the chain is result, why, hypothesis, its decision rule, simulations."),
    (" follows_from may be left empty: the harness takes it from the why's about.", ""),
    ("tests, needs and decision_rules stay empty", "tests and decision_rules stay empty"),
    ("   - needs: for a test, decide first what you need to know, and only then which simulations give it.", "   - what a test compares: decide first what you need to know, and only then which simulations give it; the harness reads it from your decision rules."),
    (" One entry for each hypothesis the experiment tests: to_know (one plain sentence: what you must know to decide the hypothesis), varies (the one knob whose value differs between the simulations made for it; none when a single simulation against a number you state decides it), measure (what decides it: an output, or a measurement of your own that this experiment defines, by its name), simulations (the labels of the simulations made for it). The simulations of one need differ in that one knob and in nothing else,",
     " The simulations the rules of one hypothesis name differ in one knob and in nothing else,"),
    ("The decision rules of the hypothesis name only those simulations, and that measure. Every simulation of a test is made for at least one hypothesis: a simulation that no need lists is not run, and the experiment is refused.",
     "Every simulation of a test is named by a decision rule: a simulation that no rule names is not run."),
    ("   - varied: the knobs that differ between the simulations. control: the label of the simulation the others are compared with, or null.\n", ""),
    ("is a comparison that decides whether its prediction held.", "is a comparison that decides it: it says what the hypothesis predicts."),
    ("\n9. budget_request: the budget counts simulations,", "\nThe budget counts simulations,"),
    (" If the simulations left will not be enough to answer the task, say how many more you need and why, in a turn that also does something else. The harness grants it only up to the limit of the brief (limits.simulations) and records the grant. Otherwise leave it null.", ""),
    ("\n10. done and report:", "\n9. done and report:"),
)

def short_prompt(text):
    """The instructions of the arm "hypotheses" in its short format, made from prompt.txt: no worth or reason, no prediction or follows_from, no
    needs, varied or control, no budget_request. A sentence of SHORT that no longer stands exactly once in prompt.txt stops the session."""
    for a, b in SHORT:
        if text.count(a) != 1:
            raise ValueError(f"prompt.txt: {a[:50]!r}... stands {text.count(a)} times; the short format of the arm 'hypotheses' expects once")
        text = text.replace(a, b)
    return text

# ======================================================================================================
# Findings (2026-11-22, the operator, after a review of s047 to s049: the researcher often noticed something unexplained and then never worked on
# it; in s048 and s049 six guesses were set aside and none was taken up again, and threads that ask "why" were parked as "less urgent for the goal"
# while threads pointing to a setting were followed: "Nothing is lost from view any more; it is parked and forgotten").
# A finding (F1, F2, ...) is one thing the results do not explain: text (one sentence, with its numbers) and about (the records it rests on). The
# researcher raises findings in every arm; the supervisor of the arm "supervised" raises them when it rules on a test and after the baseline and
# each explore experiment: what is unexplained, never why. Every finding keeps who raised it. Its status changes only by the researcher's
# decisions (A1, A2, ...): work (refs: the why, hypothesis, experiment or reading that works on it), park (a reason), close (refs: the evidence,
# checks, verdicts or readings that explain it) or same_as (refs: the other finding). Every finding is listed at the top of each turn's text; an
# open one needs a decision each turn; a parked one, and a working one with nothing new linked to it, come back after PARK_TURNS turns. A report
# offered while the researcher can still work is held back while a finding was never looked at (no reading or check reaches it), at most
# FINDING_HOLDS times (the operator: "make the researcher work on it instead of abandoning it"); in the last turn a finding the report leaves out
# of its open questions is added there by the harness. At the end the harness records, for each finding, what looked at it.
# Nothing about findings refuses any other part of the answer (s049, turn 2: one refused citation cascaded until the whole turn was lost): a
# finding or a decision the harness cannot use is left out with a note.
# ======================================================================================================
NAME_WORDS, NAME_CHARS = 5, 48   # a finding's name: a longer one is cut to this (v2, C11: the texts said 5 words and the cut was at 6; both are this constant now)
PARK_TURNS = 2        # a parked finding, and a working one with nothing new linked to it, comes back for a decision after this many turns
FINDING_HOLDS = 2     # the most times in a session a report is held back for findings never looked at
SUP_FINDINGS = 2      # the most findings of the supervisor in one call
ACTIONS = {"work": "working", "park": "parked", "close": "closed", "same_as": "same_as"}
RESTS = ("evidence", "simulation", "check", "verdict", "result", "review")             # what a finding may rest on (about)
WORKS = ("why", "hypothesis", "experiment", "result", "check", "evidence", "rethink")  # what a "work" decision may name
CLOSES = ("evidence", "check", "verdict", "result", "simulation", "review")           # what a "close" decision may name
FINDING_ITEM = {"type": "object", "additionalProperties": False, "required": ["about", "text", "name"], "properties": {
    "about": {"type": "array", "items": {"type": "string"}, "description": "the ids of the records it rests on: evidence tables, simulations, checks, verdicts or readings (for example E2, C3, T7)"},
    "text": {"type": "string", "description": "one sentence: what the results do not explain, with its numbers"},
    "name": {"type": "string", "description": f"at most {NAME_WORDS} words, to show it by"}}}   # the name (2026-11-22, the operator: the page shows it on the finding's bar)
RULING_SCHEMA["properties"].get("findings", {})["items"] = FINDING_ITEM
if LOOK_AFTER_REPLY:   # the ruling's answer has no findings
    for _s in (RULING_SCHEMA, RULING3_SCHEMA):
        _s["properties"].pop("findings", None)
        _s["required"] = [k for k in _s["required"] if k != "findings"]
RULING3_SCHEMA["properties"].get("findings", {})["items"] = FINDING_ITEM   # the ruling's findings in the finding's format, name included (the coherence audit, 2026-11-22: the ruling asked for a name its schema forbade)


def finding_name(f):
    """{"name": ...} of a finding as it was stated, cut to NAME_WORDS words and NAME_CHARS characters; {} without one (a finding is never refused for it)."""
    n = " ".join(str(f.get("name") or "").split()[:NAME_WORDS])[:NAME_CHARS].strip(" .,;:") if isinstance(f, dict) and isinstance(f.get("name"), str) else ""
    return {"name": n} if n else {}
DECISION_ITEM = {"type": "object", "additionalProperties": False, "required": ["id", "action", "refs", "reason"], "properties": {
    "id": {"type": "string", "description": "the finding, for example F2"}, "action": {"type": "string", "enum": list(ACTIONS)},
    "refs": {"type": "array", "items": {"type": "string"}, "description": "work: what works on it; close: what explains it; same_as: the other finding; park: empty"},
    "reason": {"type": "string", "description": "park: why not now; otherwise empty"}}}

def _flat(v):
    return " ".join(str(v or "").split())

def finding_states(ledger):
    """Every finding's standing now: {F: {id, by, turn, about, text, status (open | working | parked | closed | same_as), since (the turn of the
    decision that set it, or of the finding), refs and reason (of that decision), links (every id a decision on it ever named)}}."""
    out = {}
    for r in ledger:
        b = r.get("body") or {}
        if r["type"] == "finding":
            out[r["id"]] = {"id": r["id"], "by": r.get("by"), "turn": r["turn"], "about": list(b.get("about") or []), "text": b.get("text") or "", "status": "open",
                            "since": r["turn"], "refs": [], "reason": "", "links": []}
        elif r["type"] == "decision" and b.get("for") in out and b.get("action") in ACTIONS:
            f = out[b["for"]]
            f.update(status=ACTIONS[b["action"]], since=r["turn"], refs=list(b.get("refs") or []), reason=b.get("reason") or "")
            f.pop("reopened", None)
            f["links"] = list(dict.fromkeys(f["links"] + [x for x in f["refs"] if x not in out]))
        elif r["type"] == "decision" and b.get("for") in out and b.get("action") == "reopen" and r.get("by") == "harness":   # --run-start on: a park that did not stand
            out[b["for"]].update(status="open", since=r["turn"], refs=[], reason="", reopened={"review": b.get("after"), "because": b.get("reason") or "", "of": b.get("of") or "park"})
    return out

def finding_reach(ledger, links):
    """The records that ids linked to a finding reach: the records themselves; the hypotheses of a linked why, with their checks and verdicts; the
    checks and verdicts of a linked hypothesis; the evidence and checks of a linked experiment; the rethinks of a linked why."""
    links = set(links)
    hyps = {r["id"] for r in ledger if r["type"] == "hypothesis" and (r["id"] in links or (r.get("body") or {}).get("from_why") in links)}
    out = []
    for r in ledger:
        b = r.get("body") or {}
        if (r["id"] in links or r["id"] in hyps or (r["type"] in ("check", "verdict") and b.get("for") in hyps)
                or (r["type"] in ("evidence", "check") and b.get("experiment") in links) or (r["type"] == "rethink" and b.get("for") in links)):
            out.append(r)
    return out

def finding_looked(f, ledger):
    """What looked at a finding: the readings, checks and evidence its links reach (the ids, in ledger order)."""
    return [r["id"] for r in finding_reach(ledger, f["links"]) if r["type"] in ("result", "check", "evidence")]

def finding_due(f, ledger, turn):
    """Whether the finding needs a decision in this turn: an open one always; a parked one PARK_TURNS turns after it was parked; a working one
    PARK_TURNS turns after the last record linked to it (its decision, or what its refs reach); a closed one never."""
    if f["status"] == "open":
        return True
    if f["status"] == "parked":
        return turn >= f["since"] + PARK_TURNS
    if f["status"] == "working":
        return turn >= max([f["since"]] + [r["turn"] for r in finding_reach(ledger, f["refs"])]) + PARK_TURNS
    return False

def _cut(v, n):
    v = " ".join(str(v or "").split())
    return v if len(v) <= n else v[:n - 1].rstrip() + "…"


def idea_list(ledger, final=False):
    """final: as the final report shows it (--shown-by-reading on: a claim never answered is "claimed, not checked").
    --ideas on (2026-12-12, the operator: "The harness shows the standing ideas at the top of every turn, like the findings: each with the result it explains
    and its standing (not tested; tested, held or failed; given up, with the reason)"). Every guess of the researcher, in order: id, turn, about, result, guess,
    standing (not tested | tested | given up), says (the standing in words), tests (each hypothesis from it: its ruling and whether its rules held or failed),
    joined (the guesses said again and joined to it)."""
    ws, drops, refuted_by = why_states(ledger), {r["body"]["for"]: r for r in ledger if r["type"] == "drop"}, guess_refutations(ledger)
    decided = idea_decided(ledger) if TEST_LOOK["on"] else {}
    by_reading = shown_by(ledger) if SHOWN["on"] else {}   # --shown-by-reading on: the guesses a reading shows hold or wrong, as the supervisor agreed
    # with both on, the latest of the two decides: a whole-idea look (where its review stands in the ledger) or an agreed reading (its review)
    at = {r["id"]: i for i, r in enumerate(ledger)}
    look_at = {r["body"].get("verdict"): i for i, r in enumerate(ledger) if r["type"] == "review" and r["body"].get("gate") == "test_look"} if by_reading else {}
    hyps = [r for r in ledger if r["type"] == "hypothesis"]
    joined = {}
    for r in ledger:
        if r["type"] == "note" and isinstance((r.get("body") or {}).get("joined"), dict):
            j = r["body"]["joined"]
            joined.setdefault(j.get("to"), []).append({"turn": r["turn"], "by": j.get("by"), "guess": j.get("guess"), "note": r["id"]})
    out = []
    for r in ledger:
        if r["type"] != "why":
            continue
        y, b, w = r["id"], r["body"], ws.get(r["id"]) or {}
        tests = []
        for h in hyps:
            if h["body"].get("from_why") != y:
                continue
            v = standing_ruling(ledger, h["id"])
            if v is not None:
                res = v["body"].get("result")
                tests.append({"hypothesis": h["id"], "ruling": v["id"], "result": res, "outcome": {"supported": "held", "refuted": "failed"}.get(res, "not decided")})
                if TEST_LOOK["on"] and res in ("supported", "refuted"):   # --test-look on: the supervisor's answer beside the ruling
                    lk = look_of(ledger, v["id"])
                    tests[-1].update({"decides": lk["decides"], "part": lk.get("part") or "", "look": next(q["id"] for q in reversed(ledger) if q["type"] == "review" and q["body"] is lk)}
                                     if lk else {"decides": None})
            elif h["id"] in drops:
                tests.append({"hypothesis": h["id"], "ruling": None, "result": "dropped", "outcome": "given up before its test"})
            else:
                tests.append({"hypothesis": h["id"], "ruling": None, "result": "open", "outcome": "not tested yet"})
        ruled = [x for x in tests if x["ruling"]]
        tested = "; ".join(f"{x['hypothesis']} {x['outcome']} ({x['ruling']}: {x['result']}{look_said(x)})" for x in ruled)
        v_out = refuted_by.get(y)
        if v_out and v_out not in [x["ruling"] for x in ruled]:   # tested as the competing guess of another hypothesis's test, whose result it does not fit (a session with rivals)
            h_out = next((q["body"].get("for") for q in ledger if q["id"] == v_out), None)
            tests.append({"hypothesis": h_out, "ruling": v_out, "result": "does not fit", "outcome": "failed", "as": "the competing guess"})
            ruled.append(tests[-1])
            tested = "; ".join(x for x in (tested, f"failed as the competing guess in the test of {h_out} ({v_out}: it does not fit the result)") if x)
        if w.get("worth") == "dropped":
            standing, says = "given up", f"given up in turn {drops[y]['turn']}: {_cut(drops[y]['body'].get('why'), 200)}" + (f" (it was tested: {tested})" if tested else "")
        elif w.get("worth") == "revised":
            standing, says = "given up", f"given up: replaced by {w.get('as')}, which revises it" + (f" (it was tested: {tested})" if tested else "")
        elif TEST_LOOK["on"] and y in decided and not (y in by_reading and at[by_reading[y]["review"]] > look_at.get(decided[y][0], -1)):
            # --test-look on: confirmed or failed only by a result that, in the supervisor's look, decides the whole idea
            standing, says = decided[y][1], f"{decided[y][1]}: " + tested
        elif y in by_reading:   # --shown-by-reading on: a reading on record shows it holds or wrong, as the supervisor agreed (its hypotheses given up as already readable no longer leave it not tested)
            sb = by_reading[y]
            word = "shown by a reading" if sb["shows"] == "holds" else "contradicted by a reading"
            standing, says = word, f"{word}: {sb['reading']} ({sb['claim']}; the supervisor: yes, {_cut(sb['because'], 160)})" + (f"; tested: {tested}" if tested else "")
        elif ruled:
            standing, says = "tested", "tested: " + tested
        else:
            rest = "; ".join(f"{x['hypothesis']} {x['outcome']}" for x in tests)
            standing, says = "not tested", "not tested" + (f" ({rest})" if rest else "")
        if SHOWN["on"] and (more := shown_said(ledger, y, final)):   # --shown-by-reading on: a reading named that the supervisor did not agree with, or has not answered on
            says += f"; {more}"
        named = shown_claims(ledger, y, final) if SHOWN["on"] else []
        out.append({"id": y, "turn": r["turn"], "about": list(b.get("about") or []), "result": b.get("result"), "guess": b.get("guess"), "standing": standing, "says": says,
                    "tests": tests, "joined": joined.get(y, []), **({"shown_by": by_reading[y]} if y in by_reading else {}), **({"readings": named} if named else {})})
    return out


def look_said(x):
    """--test-look on: the supervisor's answer beside a ruling in the ideas list ("; the supervisor: it decides only the prediction"), or nothing."""
    if not TEST_LOOK["on"] or x.get("result") not in ("supported", "refuted") or "decides" not in x:
        return ""
    if x["decides"] is None:
        return "; the supervisor's look: none"
    return "; the supervisor: " + DECIDES_SAYS[x["decides"]] + (f" ({x['part']})" if x["decides"] == "part" and x.get("part") else "")


# B4 of s088's review (--untested-list on; the operator, 2026-12-14): Y12 and Y17 were never tested although simulations were left, and the guess
# joined to Y34 in turn 11 (N41) lost its own wording. With the switch on, each turn's message lists, before the budget, the open findings
# (open or being worked on) whose ideas, as the decisions on them name them, have no test yet; and the ideas list shows each joined guess's own
# words under the idea it joined ("also stated as"). Only in turns that still take tests (not the last).
UNTESTED_LIST = {"on": False}


def untested_behind(ledger):
    """The open findings whose ideas have no test: [(finding id, its name, [the untested ideas the decisions on it named])]."""
    ideas = {i["id"]: i for i in idea_list(ledger)}
    names = {r["id"]: (r.get("body") or {}).get("name") or "" for r in ledger if r["type"] == "finding"}
    out = []
    for f in finding_states(ledger).values():
        ys = [y for y in f["links"] if (ideas.get(y) or {}).get("standing") == "not tested"] if f["status"] in ("open", "working") else []
        if ys:
            out.append((f["id"], names.get(f["id"], ""), ys))
    return out


def untested_part(ledger, mode):
    """B4 (a): the line before the budget, or "" (switch off, none, or a last turn)."""
    rows = untested_behind(ledger) if UNTESTED_LIST["on"] and mode in (None, "free") else []
    if not rows:
        return ""
    return ("UNTESTED IDEAS BEHIND OPEN FINDINGS (named by your decisions on the findings; no hypothesis has tested them yet; testing one is your choice): "
            + "; ".join(f"{f}{f' ({_cut(n, 60)})' if n else ''}: {', '.join(ys)}" for f, n, ys in rows) + ".\n\n")


# --not-yet-run (the operator's decision 3b of 2026-12-18; F3 of the review of s101-s116): in eighteen sessions of long-cable-compare-3 none ran
# ecmp or dctcp at 1 km, though the task compares 1 km with 1,000 km, and 55 % of the simulations changed fixed settings. With the switch on, each
# turn that may still run simulations lists, before the budget, the brief's own settings no simulation of the session has run: the defaults and each
# choice of each choice knob on its own (the other knobs at their defaults), at each value the brief names for a range knob (named_values: crossSiteKm
# at 1 and 1000, from the task's "1 km" and "1,000 km"). A range knob the brief names no value of is left out (held at its default); a range is never
# stepped through. A simulation with a fixed setting changed, a changed network or no result runs no brief setting. Nothing when all have run.
NOT_RUN = {"on": False}


def _same(a, b):
    """Two values of a setting alike: numbers within rounding (1.0 and 1), else as texts."""
    return abs(a - b) <= 1e-9 * max(1.0, abs(b)) if _num(a) and _num(b) else str(a) == str(b)


def _val(v):
    return str(int(v)) if _num(v) and float(v).is_integer() else str(v)


def named_values(brief, k):
    """The values the brief names for its range knob k: the numbers its task or the knob's meaning writes in the knob's unit (the unit of
    rdma.SETTINGS' label, "cable between sites (km)": "1 km", "1,000 km"), within the knob's range, ascending. [] when it names none."""
    s, m = brief["knobs"][k], re.search(r"\(([^()]+)\)\s*$", str((rdma.SETTINGS.get(k) or ("", "", ""))[2]))
    if not m or not (_num(s.get("min")) and _num(s.get("max"))):
        return []
    text = f"{brief.get('task') or ''} {s.get('meaning') or ''}"
    got = {float(n.replace(",", "")) for n in re.findall(r"(?<![\w.,])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)\s*" + re.escape(m.group(1)) + r"\b", text)}
    return sorted(v for v in got if s["min"] <= v <= s["max"])


def brief_settings(brief):
    """The brief's own settings: [(point, [(name, {knob: value})])], a point ("crossSiteKm=1") for each combination of the values named for range
    knobs ("" when none is named), under it the defaults and each other choice of each choice knob, the other knobs at their defaults."""
    kn = brief.get("knobs") or {}
    axes = {k: v for k, v in ((k, named_values(brief, k)) for k, s in kn.items() if "choices" not in s) if v}
    points = [{}]
    for k, vs in axes.items():
        points = [{**p, k: v} for p in points for v in vs]
    out = []
    for p in points:
        at = {**{k: s["default"] for k, s in kn.items()}, **p}
        out.append((", ".join(f"{k}={_val(v)}" for k, v in p.items()), [("the defaults", at)] + [(f"{k}={c}", {**at, k: c}) for k, s in kn.items() if "choices" in s
                                                                                               for c in s["choices"] if not _same(c, s["default"])]))
    return out


def brief_setting_of(sim, brief):
    """The knobs of a simulation that ran on the brief's own fixed settings, {knob: value}; None for one with a fixed setting changed (its params
    against the brief's system), a changed network or no result."""
    b = sim.get("body") or {}
    p = b.get("params") or {}
    if "metrics" not in b or b.get("structure") or b.get("fixed_changed") or any(k in p and not _same(p[k], v) for k, v in (brief.get("system") or {}).items()):
        return None
    return {k: p.get(k) for k in brief.get("knobs") or {}}


def not_run(ledger, brief):
    """[(point, [the names of its settings no simulation has run yet])], the points with any left."""
    ran = [x for x in (brief_setting_of(r, brief) for r in ledger if r["type"] == "simulation") if x is not None]
    out = []
    for point, rows in brief_settings(brief):
        left = [name for name, want in rows if not any(all(_same(x.get(k), v) for k, v in want.items()) for x in ran)]
        if left:
            out.append((point, left))
    return out


def not_run_part(ledger, brief, mode):
    """--not-yet-run on: the line before the budget, or "" (off, all run, or a turn that runs no new simulation)."""
    rows = not_run(ledger, brief) if NOT_RUN["on"] and mode is None else []
    if not rows:
        return ""
    return (f"BRIEF SETTINGS NOT RUN YET (the other knobs at their defaults{', no fixed setting changed' if FIXED['on'] else ''}; running one is your choice): "
            + "; ".join(f"{p}: {', '.join(left)}" if p else ", ".join(left) for p, left in rows) + ".\n\n")


def ideas_block(ledger):
    """--ideas on: the list at the top of every turn, under the findings: each guess with the result it explains and its standing."""
    ideas = idea_list(ledger)
    if not ideas:
        return "IDEAS: none so far. A guess of why (whys) may be written in any turn, from any record or the brief.\n\n"
    lines = [f"[{i['id']}] {i['says']}." + (f" The guess: {_cut(i['guess'], 120)}" if i["standing"] == "given up" else   # given up: in brief (each guess stands in full in the ledger)
                                            f" The result it explains: {_cut(i['result'], 160)} (about {', '.join(i['about']) or 'the brief'}). The guess: {_cut(i['guess'], 200)}")
             + ((" Also stated as: " + "; ".join(f"“{_cut(j['guess'], 200)}” (turn {j['turn']}, joined to it)" for j in i["joined"]) + ".") if i["joined"] and UNTESTED_LIST["on"] else   # B4 (b)
                f" Said again and joined to it in turn {', '.join(str(j['turn']) for j in i['joined'])}." if i["joined"] else "") for i in ideas]
    shown_ = " shown or contradicted by a reading (a reading on record that, as the supervisor agreed, shows it holds or is wrong);" if SHOWN["on"] else ""   # --shown-by-reading on
    if TEST_LOOK["on"]:   # --test-look on: the standings as the supervisor's looks decide them
        return ("IDEAS (your guesses of why, each with its standing: not tested; tested (each ruling with the supervisor's answer: whether its result decides the whole "
                f"idea, only the prediction, or only a part of it); confirmed or failed (only by a result that decides the whole idea);{shown_} given up. Testing one is your choice):\n"
                + "\n".join(lines) + "\n\n")
    return f"IDEAS (your guesses of why, each with its standing: not tested; tested, held or failed;{shown_} given up. Testing one is your choice):\n" + "\n".join(lines) + "\n\n"


def ideas_in_report(report, ledger):
    """--ideas on (2026-12-12, the operator: "The harness adds, computed from the ledger: a. beside each claim, for every ruling it cites, the hypothesis and
    the rule that held or failed; b. the list of ideas with their standing"): the report with each claim's rulings (from the ledger, not from the report's
    words) and the ideas."""
    by = {r["id"]: r for r in ledger}
    def ruling(vid):
        v = by[vid]
        hid, i = v["body"].get("for"), ledger.index(v)
        h = by.get(hid) or {"body": {}}
        before = max((k for k, q in enumerate(ledger[:i]) if q["type"] == "verdict" and q["body"].get("for") == hid), default=-1)
        checks = [q for q in ledger[before + 1:i] if q["type"] == "check" and q["body"].get("for") == hid] or [q for q in ledger[:i] if q["type"] == "check" and q["body"].get("for") == hid]
        lk = look_of(ledger, vid) if TEST_LOOK["on"] and v["body"].get("result") in ("supported", "refuted") else None   # --test-look on: the supervisor's answer beside the ruling
        return {"ruling": vid, "by": v.get("by"), "result": v["body"].get("result"), "hypothesis": hid, "text": h["body"].get("text"), "guess": h["body"].get("from_why"),
                "rules": [{"check": c["id"], "rule": c["body"].get("decision_rule"), "with_numbers": c["body"].get("with_numbers"), "outcome": c["body"].get("result")} for c in checks],
                **({"decides": lk.get("decides"), "part": lk.get("part") or ""} if lk else {})}
    claims = []
    for c in report.get("claims") or []:
        if isinstance(c, dict):
            vids = [x for x in dict.fromkeys(c.get("evidence") or []) if isinstance(x, str) and (by.get(x) or {}).get("type") == "verdict"]
            c = {**c, "rulings": [ruling(x) for x in vids]}
        claims.append(c)
    return {**report, "claims": claims, "ideas": [{k: i[k] for k in ("id", "turn", "about", "result", "guess", "standing", "says", "tests", "joined", "shown_by", "readings") if k in i} for i in idea_list(ledger, final=True)]}


def findings_block(ledger, turn, mode):
    """The list at the top of each turn's text: every finding not closed in full (who raised it, its status, DUE when it needs a decision now),
    the closed ones in brief, and what is asked."""
    fs = finding_states(ledger)
    if not fs:
        return "FINDINGS: none so far. When a result is not explained, state it in findings (about, text).\n\n"
    who = lambda f: "you" if f["by"] == "model" else "the supervisor"
    live = [f for f in fs.values() if f["status"] in ("open", "working", "parked")]
    done = [f for f in fs.values() if f["status"] in ("closed", "same_as")]
    due = [f["id"] for f in live if finding_due(f, ledger, turn)]
    never = [f["id"] for f in live if f["status"] != "parked" and not finding_looked(f, ledger)]
    state = lambda f: {"open": (f"open again: {'the supervisor did not confirm its close' if f['reopened'].get('of') == 'close' else 'its park did not stand'} ({f['reopened']['review']}: "
                                  f"{_flat(f['reopened']['because'])[:200]})") if f.get("reopened") else "open", "working": f"working on it since turn {f['since']} ({', '.join(f['refs'])})", "parked": f"parked in turn {f['since']} ({_flat(f['reason'])[:200]})"}[f["status"]]
    lines = [f"[{f['id']}] raised by {who(f)} in turn {f['turn']}; {state(f)}{'; DUE' if f['id'] in due else ''}: {_flat(f['text'])[:400]} (about {', '.join(f['about'])})" for f in live]
    if done:
        last = {r["body"].get("for"): r for r in ledger if r["type"] == "decision"}
        how = lambda f: (f"in turn {f['since']} by the harness: {f['refs'][0]} held and the look {f['refs'][1]} says its part explains it"   # --close-part on: part_close
                         if last[f["id"]].get("by") == "harness" and len(f["refs"]) == 2 else f"in turn {f['since']} by {', '.join(f['refs'])}")
        lines.append("Closed: " + "; ".join(f"{f['id']} " + (f"same as {(f['refs'] or ['?'])[0]}" if f["status"] == "same_as" else how(f)) + f" ({_flat(f['text'])[:80]})" for f in done))
    if mode in ("budget", "report"):
        ask = ("THIS IS THE LAST TURN: in the report, name each finding that is not closed in open_questions with its id (for example \"F2: ...\"). " if live else "") + "A decision may still close a finding."
    else:
        ask = ("A result that is not explained and not on this list: state it in findings (about, text). "   # 2026-11-27 (A2): it stood only above an empty list
               + (f"Give one decision (decisions) for each finding marked DUE: {', '.join(due)}. " if due else "No finding needs a decision this turn. ")
               + (f"Never looked at yet (no reading or test reaches it): {', '.join(never)}. " + ("Look at them in these turns: a reading or a measurement on simulations already run costs no simulation. " if mode == "free" else "")
                  + "A final report is held back while one of these was never looked at." if never else ""))
    return "FINDINGS (what the results do not yet explain; each stays on this list until you close it):\n" + "\n".join(lines) + "\n" + ask.strip() + "\n\n"

def findings_in_whys(t, ledger):
    """A why whose about names a finding works on it (the operator, 2026-11-22: one decision less to write). Before sort_out: each finding id in a
    why's about is put back as the records the finding rests on, and kept aside in the why (_findings) for the decision the harness then writes.
    An id that is not a finding is left as it is (sort_out reads it as before)."""
    fs = finding_states(ledger)
    for w in t.get("whys") or []:
        if isinstance(w, dict) and isinstance(w.get("about"), list):
            named = [a for a in w["about"] if a in fs]
            if named:
                rest = [a for a in w["about"] if a not in fs]
                w["about"] = list(dict.fromkeys(rest + [x for a in named for x in fs[a]["about"]]))
                w["_findings"] = named
    return t

def remap_refs(t):
    """The refs of an answer's decisions on findings, mapped from the ids of its new guesses and hypotheses by position to the ids they were recorded
    with (sort_out leaves the map in t["_ids"]); a ref to a part that was not accepted stays as written, and settle_findings leaves it out with a note."""
    ids = t.get("_ids") or {}
    for d in t.get("decisions") or []:
        if isinstance(d, dict) and isinstance(d.get("refs"), list):
            d["refs"] = [ids.get(r) or r if isinstance(r, str) else r for r in d["refs"]]
    return t


def findings_fill(t):
    """An answer without findings or decisions has none (every arm; an older script, or a model that leaves them out)."""
    t.setdefault("findings", [])
    t.setdefault("decisions", [])
    for d in t["decisions"] if isinstance(t["decisions"], list) else []:
        if isinstance(d, dict):
            d.setdefault("refs", [])
            d.setdefault("reason", "")
    return t

def with_findings(schema):
    """The answer format with findings (after observations) and decisions (before the report): every arm."""
    P = schema["properties"]
    out = {}
    for k, v in P.items():
        if k == "report":
            out["decisions"] = {"type": "array", "items": DECISION_ITEM, "description": "one decision for each finding marked DUE, and for any other you act on"}
        out[k] = v
        if k == "observations":
            out["findings"] = {"type": "array", "items": FINDING_ITEM, "description": "each new thing the results do not explain, once; empty when there is none"}
    out.setdefault("findings", {"type": "array", "items": FINDING_ITEM})
    out.setdefault("decisions", {"type": "array", "items": DECISION_ITEM})
    schema["properties"], schema["required"] = out, list(out)
    return schema

def _ref_kinds(ledger):
    kinds = {r["id"]: r["type"] for r in ledger}
    run_sim = {r["body"]["run_id"]: r["id"] for r in ledger if r["type"] == "simulation" and (r.get("body") or {}).get("run_id")}
    def of_run(a):   # a run id stands for its simulation, as in a why's about
        m = RUN_REF.fullmatch(a.strip()) if isinstance(a, str) else None
        return run_sim.get(m.group(1), a) if m else a
    return kinds, of_run

def _note(ledger, turn, part, why, refused=True):
    text = f"refused part of the answer: {part}. Reason: {why.rstrip('.')}. The other parts of that answer were accepted." if refused else f"{part}: {why}"
    return append(ledger, turn, "note", None, {"text": text, "part": part, "reason": why, **({} if refused else {"refused": False})})   # refused False: a note on a part that was accepted (the page told them apart by nothing; the coherence audit, 2026-11-22)

# ---- two fixes after s087's turn 1 (2026-12-14, the operator: "Record a reply's findings before its ideas, so an idea can name a finding from the
# same reply"; and an idea restated after a refusal of the harness's had no reading of the supervisor's). Each a switch of its own, off by default; a new
# session of the arm supervised gets both from control.py. With both off, nothing changes.
GROUND_RESTATED = {"on": False}   # --ground-restated on: a restated idea is read by the supervisor (gate 0), whoever refused its first statement
FINDINGS_FIRST = {"on": False}    # --findings-first on: an answer's findings are recorded before its ideas (findings_first)

def record_findings(t, ledger, turn):
    """The findings of one answer, each recorded or left out with a note, in order: the id each one got, or None."""
    text = lambda v: isinstance(v, str) and bool(v.strip())
    kinds, of_run = _ref_kinds(ledger)
    got = []
    for f in t.get("findings") or []:
        about = [of_run(a) for a in f["about"] if isinstance(a, str)] if isinstance(f, dict) and isinstance(f.get("about"), list) else []
        bad = [a for a in about if kinds.get(a) not in RESTS]
        if not isinstance(f, dict) or not text(f.get("text")):
            _note(ledger, turn, "finding", "a finding needs text: one sentence, what the results do not explain, with its numbers")
            got.append(None)
        elif not about or bad:
            _note(ledger, turn, "finding", "about must name the records it rests on: ids of evidence tables, simulations, checks, verdicts or readings in the ledger (for example E2, C3, T7)"
                  + (f"; not such a record: {', '.join(map(str, bad))}" if bad else ""))
            got.append(None)
        else:
            got.append(append(ledger, turn, "finding", None, {"about": list(dict.fromkeys(about)), "text": _flat(f["text"]), **finding_name(f)}))
    return got

def findings_first(t, ledger, turn):
    """--findings-first on: the answer's findings are recorded before its ideas, so that an idea can name one (findings_in_whys then reads it as
    the records it rests on). The answer names a new finding by the id it will get, in order (F4, F5 after F3). When one is left out with a note,
    the ids after it are mapped to the ids they got, and an idea or a decision that names the one left out is told so. An answer with a finding that
    rests on a record it has not made yet (a reading it asks for) keeps all its findings for the end of the turn, as before."""
    kinds, of_run = _ref_kinds(ledger)
    if any(isinstance(a, str) and a != "brief" and of_run(a) not in kinds for f in t.get("findings") or [] if isinstance(f, dict) and isinstance(f.get("about"), list) for a in f["about"]):
        return t   # a finding rests on a record this answer has not made yet (a reading it asks for): its findings at the end of the turn, as before
    n0 = sum(r["type"] == "finding" for r in ledger)
    got = record_findings(t, ledger, turn)
    t["_findings_done"] = True
    m = {f"F{n0 + k + 1}": g or f"F{n0 + k + 1} (a finding of this answer that was left out)" for k, g in enumerate(got)}
    if any(k != v for k, v in m.items()):
        for w in t.get("whys") or []:
            if isinstance(w, dict) and isinstance(w.get("about"), list):
                w["about"] = [m.get(a, a) if isinstance(a, str) else a for a in w["about"]]
        for d in t.get("decisions") or []:
            if isinstance(d, dict) and isinstance(d.get("id"), str):
                d["id"] = m.get(d["id"], d["id"])
    return t

def settle_findings(t, ledger, turn, due_before, made, whys_made, goes_on=False):
    """The researcher's findings and decisions of one answer, after its other parts made their records (so that a decision can name a why,
    hypothesis, experiment or reading of this same answer). Each one the harness cannot use is left out with a note; nothing else is refused.
    due_before: the findings that needed a decision this turn; made: the readings and the experiment this answer produced (not used since a work
    decision without refs counts as worked on, not as looked at, 2026-11-22); whys_made: [(why id, the findings its about named)]."""
    text = lambda v: isinstance(v, str) and bool(v.strip())
    if not t.get("_findings_done"):   # --findings-first on: already recorded, before the answer's ideas (findings_first)
        record_findings(t, ledger, turn)
    kinds, of_run = _ref_kinds(ledger)
    fs, done = finding_states(ledger), set()
    allowed = {"work": WORKS, "close": CLOSES + (("why",) if CLOSE_BY_IDEA["on"] else ()), "same_as": ("finding",)}   # --close-by-idea on: a close names an idea
    for d in t.get("decisions") or []:
        fid = d.get("id") if isinstance(d, dict) else None
        part, act = f"decision for {fid}", d.get("action") if isinstance(d, dict) else None
        refs = [of_run(x) for x in d.get("refs") or [] if isinstance(x, str)] if isinstance(d, dict) and isinstance(d.get("refs"), list) else []
        if fid not in fs:
            _note(ledger, turn, "decision", f"a decision names a finding by its id (F1, F2, ...): {fid!r} is not one")
            continue
        if fid in done:
            _note(ledger, turn, part, "a finding gets one decision in an answer")
            continue
        if fs[fid]["status"] in ("closed", "same_as"):
            _note(ledger, turn, part, f"{fid} is closed already: if it is unexplained again, state it as a new finding")
            continue
        if act not in ACTIONS:
            _note(ledger, turn, part, "action is work, park, close or same_as")
            continue
        good = [x for x in dict.fromkeys(refs) if kinds.get(x) in allowed.get(act, ()) and x != fid]
        left = [x for x in dict.fromkeys(refs) if x not in good]
        if act == "close" and CLOSE_BY_IDEA["on"] and (miss := close_missing(ledger, good)):   # --close-by-idea on (2026-12-13): only by a tested idea that answers it
            _note(ledger, turn, part, miss + (f"; not usable here: {', '.join(left)}" if left else ""))
            continue
        if act == "park":
            if not text(d.get("reason")):
                _note(ledger, turn, part, "park needs a reason: why not now")
                continue
            if RUN_START["on"] and before_window(d.get("reason")):   # --run-start on (2026-12-13): "before the measured window" is no reason to park
                _note(ledger, turn, part, RUN_START_REFUSED)
                continue
            good, left = [], []
        elif act == "work" and not refs:   # no refs: it counts as worked on, not as looked at (the operator's change after the review of the findings design, 2026-11-22)
            good = []
        elif not good:
            _note(ledger, turn, part, {"work": "work needs refs: the why, hypothesis, experiment or reading that works on it (one of this answer by the id it gets), or requests or an experiment in this same answer",
                                       "close": "close needs refs: the evidence, checks, verdicts or readings in the ledger that explain it",
                                       "same_as": "same_as needs refs: the id of the other finding"}[act] + (f"; not usable here: {', '.join(left)}" if left else ""))
            continue
        if left:
            _note(ledger, turn, part, f"left out of its refs, not records a {act} decision can name: {', '.join(left)}; the decision stands with {', '.join(good)}", refused=False)
        done.add(fid)
        append(ledger, turn, "decision", fid, {"for": fid, "action": act, "refs": good[:1] if act == "same_as" else good, "reason": _flat(d.get("reason")) if act == "park" or (act == "close" and CLOSE_BY_IDEA["on"]) else ""})
    for y, named in whys_made:   # a why about a finding works on it, unless this answer decided on that finding itself
        for fid in named:
            if fid in fs and fid not in done and fs[fid]["status"] not in ("closed", "same_as"):
                done.add(fid)
                append(ledger, turn, "decision", fid, {"for": fid, "action": "work", "refs": [y], "reason": "", "auto": f"the guess {y} is about {fid}"})
    for fid in due_before:
        if fid not in done and fid in fs and fs[fid]["status"] not in ("closed", "same_as"):
            _note(ledger, turn, f"decision for {fid}", f"no decision for {fid}, which was due this turn: it stays {fs[fid]['status']} and is asked for again in " + ("your next reply, in this same turn" if goes_on else "the next turn"))

def findings_unseen(ledger):
    """The findings not closed that nothing has looked at yet (no reading, check or evidence reaches them)."""
    return [f["id"] for f in finding_states(ledger).values() if f["status"] in ("open", "working") and not finding_looked(f, ledger)]   # v2 (A5): a parked finding holds no report back

def findings_in_report(report, ledger):
    """The report accounts for every finding: each one not closed stands in open_questions by its id. One it leaves out is added there by the
    harness, marked so. Returns (report, the ids added)."""
    live = [f for f in finding_states(ledger).values() if f["status"] in ("open", "working", "parked")]
    oq = [q for q in report.get("open_questions") or [] if isinstance(q, str)] if isinstance(report.get("open_questions"), list) else []
    missing = [f for f in live if not any(re.search(rf"\b{f['id']}\b", q) for q in oq)]
    if missing:
        report = {**report, "open_questions": list(report.get("open_questions") or []) + [f"{f['id']}: {_flat(f['text'])} (not resolved; added by the harness: the report did not name it)" for f in missing]}
    return report, [f["id"] for f in missing]

SAME_CLAIM = re.compile(r"\bsame claim as (H\d+)\b", re.I)   # in a line of open_questions: "H10: same claim as H13" (2026-12-04, after s076)

def untested_in_report(report, ledger):
    """The report names every hypothesis never tested (2026-12-04, the operator, after s075, whose report left out H13 and H15, both given up
    untested: "a hypothesis never tested must appear under open_questions"). Never tested: no check of its rule came out held or failed (given up
    in drop, its test refused by the supervisor, or still open). One the report leaves out is added to open_questions by the harness, marked so.
    A line that names such a hypothesis may say that another one, which was tested, states the same claim ("H10: same claim as H13"; s076,
    where H13 tested in turn 8 what H3 and H10, both given up, claimed, and the report showed H3 and H10 as open): beside that line the
    harness writes how the one named was ruled, or that it was not tested either. Returns (report, the ids added, the ids so linked)."""
    st, checked = states(ledger)
    hyps = {r["id"]: r for r in ledger if r["type"] == "hypothesis"}
    gone = {r["body"]["for"]: r for r in ledger if r["type"] == "drop"}
    ruling = {r["body"]["for"]: r for r in ledger if r["type"] == "verdict"}   # the last ruling of each hypothesis
    oq = [q for q in report.get("open_questions") or [] if isinstance(q, str)] if isinstance(report.get("open_questions"), list) else []
    missing = [h for h in hyps if h not in checked and not any(re.search(rf"\b{h}\b", q) for q in oq)]
    how = lambda h: ("its test refused by the supervisor" if gone[h]["by"] == "harness" else f"given up in turn {gone[h]['turn']}") if h in gone else "still open at the end"
    linked, lines = [], []
    for q in report.get("open_questions") if isinstance(report.get("open_questions"), list) else []:
        m = SAME_CLAIM.search(q) if isinstance(q, str) else None
        own = [h for h in dict.fromkeys(re.findall(r"\bH\d+\b", q[:m.start()])) if h in hyps and h not in checked] if m else []
        k = m.group(1).upper() if m else None
        if own and k not in own:
            v = ruling.get(k)
            said = (f"{k} is no hypothesis of this session" if k not in hyps else f"{k}, named as the same claim, was tested: {v['body'].get('result')} ({v['id']}, turn {v['turn']})" if v
                    else f"{k}, named as the same claim, was tested (a check of its rule held or failed) and has no ruling" if k in checked else f"{k}, named as the same claim, was not tested either")
            q = q.rstrip() + f" (the harness: {', '.join(own)} never tested {'itself' if len(own) == 1 else 'themselves'}; {said})"
            linked += own
        lines.append(q)
    if linked:
        report = {**report, "open_questions": lines}
    if missing:
        report = {**report, "open_questions": list(report.get("open_questions") or []) + [f"{h}: {_flat(hyps[h]['body'].get('text', ''))} (never tested: {how(h)}; added by the harness: the report did not name it)" for h in missing]}
    return report, missing, linked

# A4 (2026-12-08; the operator's decision of 2026-12-04: "a list 'settled by another test', the supervisor confirms each pair"): a line of open_questions
# that names hypotheses never tested as the same claim as one a ruling settled (supported or refuted) leaves open_questions for the report's list
# settled_by_another_test once the supervisor has confirmed each pair; a pair it does not confirm keeps the line in open_questions, with its reading.
# So the AI cannot take an untested hypothesis out of the open questions by naming the wrong one. The arm "supervised" only.
SAME_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["never_tested_claims", "tested_decided", "same", "because"], "properties": {
    "never_tested_claims": {"type": "string", "description": "one sentence: what the hypothesis never tested claims (which settings, which measure, which direction)"},
    "tested_decided": {"type": "string", "description": "one sentence: what the test of the tested hypothesis decided (which settings, which measure, which direction)"},
    "same": {"type": "boolean", "description": "true only if the ruling on the tested hypothesis decides the one never tested; false if they differ in a setting, the measure or the direction, or if you cannot tell"},
    "because": {"type": "string", "description": "one or two sentences"}}}


def same_claim_request(h, k, ledger):
    """The supervisor's request for one pair (A4): h, never tested, written in the report as the same claim as k, which a ruling settled."""
    rec = {r["id"]: r for r in ledger}
    gone = {r["body"]["for"]: r for r in ledger if r["type"] == "drop"}
    v = [r for r in ledger if r["type"] == "verdict" and r["body"].get("for") == k][-1]
    how = (("its test was refused by the supervisor" if gone[h].get("by") == "harness" else f"given up in turn {gone[h]['turn']}: {_flat(gone[h]['body'].get('why'))}")
           if h in gone else "still open at the end")
    checks = [r for r in ledger if r["type"] == "check" and r["body"].get("for") == k]
    return "\n".join([
        "THE FINAL REPORT writes a hypothesis that was never tested as the same claim as one that was tested and ruled on. If the two state the same claim, "
        "the ruling on the tested one settles the other as well, and the report lists it as settled by another test; if not, it stays among the open questions, never tested.",
        "",
        f"NEVER TESTED: {h} (turn {rec[h]['turn']}): {_flat(rec[h]['body'].get('text'))} ({how})",
        f"TESTED: {k} (turn {rec[k]['turn']}): {_flat(rec[k]['body'].get('text'))}",
        *[f"  its check {c['id']}: {_flat(c['body'].get('decision_rule'))}: {c['body'].get('result')} ({_flat(c['body'].get('with_numbers'))})" for c in checks],
        f"  the ruling {v['id']} (turn {v['turn']}): {v['body'].get('result')}. {_flat(v['body'].get('because'))}",
        "",
        f"Does the ruling on {k} decide {h}? Only if {h} claims what the test of {k} decided: the same settings (or settings its simulations ran), the same "
        f"measure, the same direction. A claim that is only related, broader, narrower, or about another setting or measure is not the same claim. "
        f"When you cannot tell, answer false: {h} then stays open."])


def settled_by_another(report, ledger, ask):
    """A4: the report with each line of open_questions that the supervisor confirmed moved to settled_by_another_test (a list, empty when none), and
    the pairs it was asked about: [(h, k, the request, its answer or None, an error or None)]. ask(h, k, request) -> the answer (SAME_SCHEMA).
    A line is moved when every hypothesis it names as never tested is confirmed; otherwise it stays, with the supervisor's reading beside it."""
    st, checked = states(ledger)
    hyps = {r["id"] for r in ledger if r["type"] == "hypothesis"}
    ruling = {r["body"]["for"]: r for r in ledger if r["type"] == "verdict"}   # the last ruling of each hypothesis
    if not isinstance(report.get("open_questions"), list):
        return report, []
    keep, settled, asked = [], [], []
    for q in report["open_questions"]:
        m = SAME_CLAIM.search(q) if isinstance(q, str) else None
        own = [h for h in dict.fromkeys(re.findall(r"\bH\d+\b", q[:m.start()])) if h in hyps and h not in checked] if m else []
        k = m.group(1).upper() if m else None
        v = ruling.get(k)
        if not own or k in own or v is None or v["body"].get("result") not in ("supported", "refuted"):
            keep.append(q)
            continue
        reads = []
        for h in own:
            user = same_claim_request(h, k, ledger)
            try:
                d = ask(h, k, user)
                reads.append((h, d.get("same") is True, _flat(d.get("because")), None))
                asked.append((h, k, user, d, None))
            except Exception as e:   # the supervisor could not be asked: the line stays open
                reads.append((h, False, "", f"{type(e).__name__}"))
                asked.append((h, k, user, None, f"{type(e).__name__}: {' '.join(str(e).split())[:200]}"))
        if all(same for _, same, _, _ in reads):
            settled.append({"line": q, "hypotheses": own, "same_claim_as": k, "ruling": v["body"]["result"], "verdict": v["id"], "turn": v["turn"],
                            "supervisor": [{"hypothesis": h, "because": b} for h, _, b, _ in reads]})
        else:
            keep.append(q.rstrip() + " (the supervisor, on the same claim: " + "; ".join(
                f"{h}: could not be asked ({err}), kept open" if err else f"{h}: {'the same claim' if same else 'not the same claim'}, {b}" for h, same, b, err in reads) + ")")
    return {**report, "open_questions": keep, "settled_by_another_test": settled}, asked


def findings_end(ledger, turn):
    """At the end of a session: for each finding, who raised it, how it ended, how many turns it stayed open and what looked at it."""
    fs = finding_states(ledger)
    if not fs:
        return None
    rows = []
    for f in fs.values():
        looked = finding_looked(f, ledger)
        ended = f["status"] in ("closed", "same_as")
        rows.append({"id": f["id"], "by": f["by"], "raised": f["turn"], "status": f["status"] if ended or f["status"] == "parked" else "unresolved" if f["status"] == "open" else "working",
                     "turns_open": (f["since"] if ended else turn) - f["turn"], "looked_at": looked, "never_looked_at": not looked})
    return append(ledger, turn, "findings_end", None, {"findings": rows})

# ---- --both-agree (the operator, 2026-12-30 ~23:15, build 3: "The 'both agree' ending, behind a new switch that is off by default. With it off,
# every text the agents read stays byte for byte, for all briefs"; the professor's direction of 12-23: keep exploring until both agents agree they
# know enough). With it on (a new session of the arm supervised with --ideas on and an RDMA brief):
#   a. in the first turn that begins with AGREE_LEFT (4) or fewer simulations left, at least one, the supervisor is asked once, with the harness's
#      own four lists (agree_lists), what is still missing: at most five lines, the most important first. The researcher reads that list in that
#      turn's message, before the budget (missing_part), in each of its replies of the turn.
#   b. when the researcher gives a final report the harness would accept, the supervisor is asked whether it agrees to end (yes or no, and if no,
#      what is missing). A no while simulations are left, in an ordinary turn, holds the report back with that list, at most AGREE_REFUSALS (2)
#      times a session. Otherwise (none left, a last turn, after the second refusal, or an answer that cannot be used) the report is accepted and
#      says that it ended without the supervisor's agreement, with its list.
#   c. the report ("agreement") and session.json ("agreement": both agreed | not agreed) record how it ended.
# The lists come from what the harness records during the session (checks/explore_counts/count_conditions.py counts the same from the stored files):
# the findings still open (finding_states: open, or being worked on), the ideas not tested (idea_list), the readings of one part's own record (the
# probe, a series of the probe, an instrument built, a reading named as showing an idea) and the numeric settings the session may change that its
# simulations ran at fewer than three values or not at both ends of their allowed range (runs/index.json; the brief's knobs with a range and, with
# --change-fixed on, the fixed settings it opens that have one, with rdma.SAFE's ranges). Both questions go to the supervisor (supervise: its own
# instructions, temperature 0) and are kept as records of their own (still_missing, agreement), which the researcher's ledger text leaves out.
BOTH_AGREE = {"on": False}
AGREE_LEFT = 4        # (a): asked in the first turn that begins with at most this many simulations left (and at least one)
AGREE_LINES = 5       # what is missing: at most five lines, the most important first
AGREE_REFUSALS = 2    # (b): the most times a session's report is held back for the supervisor's no
AGREE_TOKENS = 9000   # each question's most tokens, as the supervisor's look after a test
AGREE_REPORT_CHARS = 24000   # the report as the supervisor reads it in (b), cut beyond this (a report runs to about 9,000 characters)
MISSING_ITEMS = {"type": "array", "maxItems": AGREE_LINES, "items": {"type": "string"},
                 "description": "what is still missing, the most important first: at most five lines, each one thing in one plain sentence, with the record ids or settings it concerns; empty when nothing is missing"}
STILL_MISSING_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["missing"], "properties": {"missing": MISSING_ITEMS}}
AGREE_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["missing", "agree"], "properties": {
    "missing": {**MISSING_ITEMS, "description": "if you do not agree: what is still missing, the most important first, at most five lines, each one thing in one plain sentence "
                                                "with the record ids or settings it concerns; if you agree: empty"},
    "agree": {"type": "string", "enum": ["yes", "no"], "description": "yes: you agree that the session ends with this report; no: something is still missing"}}}
MISSING_ASK = ("ONE QUESTION, ASKED ONCE IN THIS SESSION: {left} of its {budget} simulations are left. From the lists above and what has been measured, "
               "what is still missing? Name at most five things (missing), the most important first, each in one plain sentence with the record ids or "
               "settings it concerns. Leave the list empty if nothing is missing.")
AGREE_ASK = ("ONE QUESTION: the researcher has given its final report (above), and the session would end with it; {left}. Do you agree that the session "
             "ends now (agree: yes or no)? If no, name what is still missing (missing): at most five things, the most important first, each in one plain "
             "sentence with the record ids or settings it concerns. If yes, leave missing empty.")


def detail_readings(ledger):
    """--both-agree on, list 3: the readings of one part's own record so far, each as a short "id what": the probe, a series of the probe (probe
    true, or the record "probe"), an instrument built (its outcome: build ok) and a reading named as showing an idea (shown_by_reading)."""
    out = {"probe": [], "series_probe": [], "instrument": [], "shown_by_reading": []}
    for r in ledger:
        b = r.get("body") or {}
        a = b.get("args") if isinstance(b.get("args"), dict) else {}
        if r["type"] == "request" and b.get("tool") == "probe":
            out["probe"].append(f"{r['id']} of {a.get('run_id')}")
        elif r["type"] == "request" and b.get("tool") == "series" and (a.get("probe") is True or a.get("record") == "probe"):
            cols = a.get("columns")
            cols = ", ".join(map(str, cols)) if isinstance(cols, list) else str(cols or "")
            out["series_probe"].append(f"{r['id']} of {a.get('run_id')}" + (f" ({_cut(cols, 120)})" if cols else ""))
        elif r["type"] == "result" and b.get("tool") == "instrument" and isinstance(b.get("outcome"), dict) and b["outcome"].get("build") == "ok":
            kept = [str(x.get("run")) for x in b["outcome"].get("runs") or [] if isinstance(x, dict) and x.get("kept")]
            out["instrument"].append(f"{b.get('instrument')} built, " + (f"its record kept on {', '.join(kept)}" if kept else "no record kept"))
        elif r["type"] == "shown_by_reading":
            out["shown_by_reading"].append(f"{r['id']}: the reading {b.get('reading')} for {b.get('guess')}")
    return out


def _dial_num(v):
    """A value of a knob of choices that are all numbers, as a number ("8" -> 8, "2.5" -> 2.5); None if it is not one."""
    if _num(v):
        return v
    if isinstance(v, str):
        for f in (int, float):
            try:
                return f(v.strip())
            except ValueError:
                continue
    return None


def settings_short(brief):
    """--both-agree on, list 4: [{setting, values (as first run), lo, hi, low_end, high_end, range}] for each numeric setting the session may change
    (the brief's knobs with a range; a knob of choices that are all numbers, as the dial crossSiteReceivers of long-cable-multi-flow ("8", "4", "2",
    "1"), with its smallest and largest choice as its ends (the operator, 2026-12-30 ~23:57: "the both-agree list counts the dial
    (crossSiteReceivers) as numeric, with ends 8 and 1"); with --change-fixed on, the fixed settings it opens that have a range) that its
    simulations so far (runs/index.json, the first one included) ran at fewer than three values or not at both ends of its allowed range. A bound
    worked out from a simulation's own values (rdma.SAFE_BOUND: kmaxKb up to bufferMb x 1024, ...) is each simulation's own, as
    count_conditions.py takes it."""
    runs = [r for r in tools.list_runs() if isinstance(r.get("params"), dict)]
    knobs = brief.get("knobs") or {}
    names = [k for k, s in knobs.items() if isinstance(s, dict) and "choices" not in s and _num(s.get("min")) and _num(s.get("max"))]
    dials = {k: [_dial_num(c) for c in s["choices"]] for k, s in knobs.items() if isinstance(s, dict) and isinstance(s.get("choices"), list)
             and len(s["choices"]) >= 2 and all(not isinstance(c, bool) and _dial_num(c) is not None for c in s["choices"])}
    names += [k for k in dials if k not in names]
    if FIXED["on"]:
        names += [k for k in FIXED["open"] or {} if k not in names and isinstance(rdma.SAFE.get(k), tuple)]
    out = []
    for k in names:
        dial = dials.get(k)
        rule = (min(dial), max(dial)) if dial else (knobs[k]["min"], knobs[k]["max"]) if k in knobs else rdma.SAFE[k]
        vals, low, high = [], False, False
        for r in runs:
            v = _dial_num(r["params"].get(k)) if dial else r["params"].get(k)
            if not _num(v):
                continue
            if not any(_same(v, x) for x in vals):
                vals.append(v)
            try:
                lo, hi = (rdma.SAFE_BOUND[x](r["params"]) if isinstance(x, str) else x for x in rule)
            except (KeyError, TypeError, ValueError):
                continue
            low, high = low or _same(v, lo), high or _same(v, hi)
        if len(vals) < 3 or not (low and high):
            said = (f"one of {', '.join(str(c) for c in knobs[k]['choices'])} (its ends {rdma.num_text(rule[0])} and {rdma.num_text(rule[1])})" if dial else
                    rdma.safe_text(k) if k not in knobs else f"{rdma.num_text(rule[0])} to {rdma.num_text(rule[1])}")
            out.append({"setting": k, "values": vals, "lo": rule[0], "hi": rule[1], "low_end": low, "high_end": high, "range": said})
    return out


def agree_lists(ledger, brief):
    """--both-agree on: the harness's four lists from the session's records so far, as the supervisor reads them: (text, data)."""
    fs = [f for f in finding_states(ledger).values() if f["status"] in ("open", "working")]
    ideas = [i for i in idea_list(ledger) if i["standing"] == "not tested"]
    reads, sets, n_runs = detail_readings(ledger), settings_short(brief), len(tools.list_runs())
    who = lambda f: "the researcher" if f["by"] == "model" else "you"
    parts = [("the probe", reads["probe"]), ("a series of the probe", reads["series_probe"]), ("an instrument built", reads["instrument"]),
             ("a reading named as showing an idea", reads["shown_by_reading"])]
    ends = lambda s: "both ends run" if s["low_end"] and s["high_end"] else "not at its low end" if s["high_end"] else "not at its high end" if s["low_end"] else "at neither end"
    text = ("THE HARNESS'S LISTS, from the records of this session so far:\n"
            "1. FINDINGS STILL OPEN (results not yet explained: open, or being worked on; those closed, the same as another or parked are left out):\n"
            + ("\n".join(f"  [{f['id']}] ({f['status']}; raised by {who(f)} in turn {f['turn']}) {_cut(f['text'], 300)}" for f in fs) or "  none")
            + "\n2. IDEAS NOT TESTED (no ruling on any hypothesis from them; those given up are left out):\n"
            + ("\n".join(f"  [{i['id']}] (turn {i['turn']}; {_cut(i['says'], 120)}) the result it explains: {_cut(i['result'], 160)}; the idea: {_cut(i['guess'], 200)}" for i in ideas) or "  none")
            + "\n3. READINGS OF ONE PART'S OWN RECORD (whether a single port or server has been read in detail): "
            + ("; ".join(f"{name}: {len(v)}" + (f" ({'; '.join(v[:6])}{'; ...' if len(v) > 6 else ''})" if v else "") for name, v in parts) if any(v for _n, v in parts)
               else "none: no probe, no series of the probe, no instrument built, no reading named as showing an idea")
            + f"\n4. NUMERIC SETTINGS RUN AT FEWER THAN THREE VALUES OR NOT AT BOTH ENDS OF THEIR ALLOWED RANGE (over the {n_runs} simulations run so far, the first one included):\n"
            + ("\n".join(f"  {s['setting']}: run at {', '.join(rdma.num_text(v) for v in sorted(s['values']))} ({len(s['values'])} value{'' if len(s['values']) == 1 else 's'}); "
                         f"allowed {s['range']}; {ends(s)}" for s in sets) or "  none"))
    data = {"findings_open": [f["id"] for f in fs], "ideas_not_tested": [i["id"] for i in ideas], "readings": reads, "settings": sets, "simulations_run": n_runs}
    return text, data


def _agree_context(ledger, brief):
    """What both questions show the supervisor: the system, what has been measured, the ideas with their standing, the harness's four lists."""
    lists, data = agree_lists(ledger, brief)
    return (_system_for_supervisor(brief) + f"\nWHAT HAS BEEN MEASURED:\n{_measured(ledger)}\n\nTHE IDEAS SO FAR, with their standing:\n"
            + ("\n".join(f"  [{i['id']}] {_cut(i['says'], 300)}" for i in idea_list(ledger)) or "  none") + "\n\n" + lists), data


def missing_request(ledger, brief, left, budget):
    """--both-agree on (a): (the request, the lists' data)."""
    ctx, data = _agree_context(ledger, brief)
    return ctx + "\n\n" + MISSING_ASK.format(left=left, budget=budget), data


def agree_request(ledger, brief, report, left, budget):
    """--both-agree on (b): (the request, the lists' data). report: the final report as the researcher wrote it (before the harness's additions)."""
    ctx, data = (picture_context(ledger, brief), {"picture": True}) if SHARED_PICTURE["on"] else _agree_context(ledger, brief)   # --shared-picture on: the picture, not the four lists
    rep = json.dumps(report, ensure_ascii=False)
    rep = rep if len(rep) <= AGREE_REPORT_CHARS else rep[:AGREE_REPORT_CHARS] + " ... (cut here: the report goes on)"
    said = f"{left} of its {budget} simulations are left" if left else f"no simulation is left (all {budget} have run)"
    return ctx + f"\n\nTHE RESEARCHER'S FINAL REPORT, as it wrote it:\n{rep}\n\n" + (AGREE_ASK_PICTURE if SHARED_PICTURE["on"] else AGREE_ASK).format(left=said), data


def missing_lines(d):
    """The lines of an answer's missing: at most AGREE_LINES, each in one line; ValueError when the field is not a list of texts."""
    m = d.get("missing") if isinstance(d, dict) else None
    if not isinstance(m, list) or not all(isinstance(x, str) for x in m):
        raise ValueError("missing is not a list of texts")
    return [x for x in (_flat(x) for x in m) if x][:AGREE_LINES]


def agree_of(d):
    """(yes | no, the lines) of the supervisor's answer to (b); ValueError when agree is neither, or a no names nothing missing."""
    a = _flat(d.get("agree") if isinstance(d, dict) else "").lower()
    if a not in ("yes", "no"):
        raise ValueError(f"agree is {a[:40]!r}, neither yes nor no")
    try:
        lines = missing_lines(d)
    except ValueError:
        if a == "no":
            raise
        lines = []   # a yes stands whatever its list
    if a == "no" and not lines:
        raise ValueError("a no that names nothing missing")
    return a, lines


def missing_part(ledger, turn):
    """--both-agree on (a): the supervisor's answer in each reply of the turn it was asked in, before the budget; "" otherwise (and with it off)."""
    if not BOTH_AGREE["on"]:
        return ""
    r = next((r for r in ledger if r["type"] == "still_missing" and r["turn"] == turn), None)
    if r is None or "lines" not in r["body"]:
        return ""
    b = r["body"]
    return (f"STILL MISSING, IN THE SUPERVISOR'S VIEW (asked by the harness at the start of this turn, with {b['left']} of {b['of']} simulations left, from its "
            "lists of the findings still open, the ideas not tested, the readings of one part's own record and the numeric settings not yet run at three "
            "values and at both ends of their range; the most important first):\n"
            + ("\n".join(f"  {k}. {x}" for k, x in enumerate(b["lines"], 1)) if b["lines"] else "  nothing: the supervisor names nothing still missing")
            + "\nWhen you give the final report, the supervisor is asked whether it agrees to end; while simulations are left, a report it does not agree "
            "to may be held back, with what it says is missing.\n\n")


def agreement_of_report(ledger):
    """--both-agree on (c): (both agreed | not agreed, why not, the reports held back before, the record that accepted the report): from the
    last agreement record that accepted a report, which (b) makes for the report about to be recorded."""
    held = sum(1 for r in ledger if r["type"] == "agreement" and r["body"].get("outcome") == "refused")
    last = next((r for r in reversed(ledger) if r["type"] == "agreement" and r["body"].get("outcome") == "accepted"), None)
    if last is None:
        return "not agreed", "the supervisor was not asked", held, None
    if last["body"].get("agree") == "yes" and last["body"].get("usable", True):
        return "both agreed", "", held, last["id"]
    return "not agreed", last["body"].get("why") or "", held, last["id"]


def agreement_end(ledger):
    """--both-agree on (c): how the session ended, for session.json: as its report says, or not agreed when no report was accepted."""
    if not any(r["type"] == "report" for r in ledger):
        return "not agreed", "no report was accepted", sum(1 for r in ledger if r["type"] == "agreement" and r["body"].get("outcome") == "refused"), None
    return agreement_of_report(ledger)


def agreement_in_report(ledger):
    """--both-agree on (c): the report's "agreement", from the record that accepted it."""
    ended, why, held, rid = agreement_of_report(ledger)
    lines = next((r["body"].get("missing") or [] for r in ledger if r["id"] == rid), []) if rid else []
    if ended == "both agreed":
        return {"ended": ended, "says": f"The supervisor agreed to end with this report ({rid}).", "held_back_before": held, "record": rid}
    return {"ended": ended, "says": f"The session ended without the supervisor's agreement: {why}." + (" What it said was still missing: " + " ".join(f"{k}. {x}" for k, x in enumerate(lines, 1)) if lines else ""),
            "missing": lines, "held_back_before": held, "record": rid}

# ---- --shared-picture (the operator, 2027-01-01 ~21:35 and ~21:36, and ~21:50: "the look in which the supervisor raises findings after new
# results becomes the look in which it proposes changes to the shared picture"; "limit the review's thinking to about 6,000 tokens"). With it on
# (a new session with --both-agree on), the findings are no longer a list on each of which the researcher owes a decision: both agents keep one
# picture of what the results do not yet explain, findings grouped into themes, and a change of it takes effect only when both agree.
#   1. A theme is a group of findings that both agents believe are the same underlying thing; every finding belongs to one theme; no fixed rule
#      decides the grouping. Themes are ranked by how much of the result each concerns; the top ones, at most PICTURE_BOARD (5), are the board.
#   2. Either agent may propose a change (PICTURE_KINDS): raise a new finding, drop one, change a finding's title or description, move a finding to
#      another theme, merge or split themes, change a theme's title or its tie line, change the ranking, and for a theme the obvious case not yet
#      tried (case) or that it is done (done). Every proposal and every refusal carries its reason and its evidence: the records it rests on, with
#      the numbers that matter; the harness keeps one only if every record it cites is in the ledger and one of its lines holds a number. A change
#      takes effect when the other agent agrees (a proposal_answer applies it); one not agreed leaves things as they were and may be proposed
#      again. Every proposal and answer is a record (hidden from the ledger text: the picture's block shows them).
#   3. The supervisor's look after new results (LOOK_AFTER_REPLY) is its review of the whole picture: it answers the researcher's proposals and
#      proposes its own, in place of raw findings; a look runs also after a reply that leaves proposals and brings no new results. Its thinking
#      runs to PICTURE_DRAFT (6,000) tokens. The researcher reads the picture at the start of each turn (shared_block, in the findings' place),
#      answers each of the supervisor's proposals in its reply, may propose its own and owes decisions only for the board's themes not done.
#   4. When both agree that every theme on the board is done, the researcher is asked for its final report; the agreement question (--both-agree,
#      b) follows, showing the shared picture and the report, not the four lists; the single question of (a) is not asked.
#   5. While simulations are left, no report is accepted without the supervisor's agreement. Its no says which kind it is: "a case still to try"
#      (the next report waits for a new simulation) or "the report itself" (a corrected report may be given without one, at most REPORT_FIX_MOST
#      (2) times in a row; then the next one waits for a new simulation). An answer of the supervisor that cannot be used counts as the latter.
#   6. The final report gets "picture" (the board, the themes set aside) and, at its end, "dropped_findings".
# Off (the default): nothing of this; every text and record as before.
SHARED_PICTURE = {"on": False}
PICTURE_BOARD = 5            # the board: the top themes
PICTURE_DRAFT = 6000         # the look's thinking, with the switch on (the operator, ~21:50: "about 6,000 tokens")
PICTURE_PROPOSALS_MOST = 8   # proposals in one answer, either agent's
PICTURE_NEW_THEME = "A theme is made only together with its first finding; to make one, raise that finding with theme new."   # (the operator, 2027-01-01 ~23:18, 3b) where proposals are asked for
REPORT_FIX_MOST = 2          # corrected reports without a new simulation, in a row, after refusals for the report itself
PICTURE_KINDS = ("raise", "drop", "edit_finding", "move", "merge", "split", "edit_theme", "rank", "case", "done")
REFUSAL_KINDS = ("a case still to try", "the report itself")
SUP_ROOM = {"draft": None}   # the thinking limit of one supervisor request, set around that request only (room()); None: as before
EVIDENCE_ITEMS = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["record", "numbers"], "properties": {
    "record": {"type": "string", "description": "the id of a record of the ledger it rests on: a simulation (S4) or its run (r012), an evidence table (E3), a reading (T7), a check (C2), a ruling (V5)"},
    "numbers": {"type": "string", "description": "the numbers of that record that matter here, in one line"}}},
    "description": "the records it rests on, each with the numbers that matter (at least one)"}
# (the operator, 2027-01-01 ~23:18, 3a) one form per kind (anyOf, as experiment and report have), each with only its own fields, all required; in a
# raise its title and text, in a case its text, never empty (minLength)
_P_FINDING = {"type": "string", "description": "the finding, by the id the picture shows (F3)"}
_P_THEME = {"type": "string", "description": "the theme, by the id the picture shows (TH2)"}
_P_NEW_TITLE = {"type": "string", "description": "with theme new: the new theme's title; else empty"}
_P_NEW_TIE = {"type": "string", "description": "with theme new: the line on what ties its findings together; else empty"}
_P_SAME = ("; or a new theme that an earlier proposal of this same answer makes, by that theme's title (this one then takes effect only if that proposal "
           "is agreed). Never make up an id")
PROPOSAL_KINDS = {   # kind: (what it proposes, its own fields)
    "raise": ("a new finding: a measured result that nothing in the picture explains yet (what, never why)", {
        "title": {"type": "string", "minLength": 1, "description": "the finding's title, a few words; never empty"},
        "text": {"type": "string", "minLength": 1, "description": "the finding, one sentence: what the results do not yet explain, with its numbers (what, never why); never empty"},
        "theme": {"type": "string", "description": "the theme it goes into: an id the picture shows (TH2); new, to make a new theme with it (then new_theme_title "
                  "and new_theme_tie)" + _P_SAME},
        "new_theme_title": _P_NEW_TITLE, "new_theme_tie": _P_NEW_TIE}),
    "drop": ("a finding dropped (it stays on record and is listed at the end of the report)", {"finding": _P_FINDING}),
    "edit_finding": ("a finding's title or text changed", {
        "finding": _P_FINDING,
        "title": {"type": "string", "description": "the new title, or empty to keep it"},
        "text": {"type": "string", "description": "the new text (one sentence, with its numbers), or empty to keep it"}}),
    "move": ("a finding moved into another theme", {
        "finding": _P_FINDING,
        "theme": {"type": "string", "description": "the theme it goes into: an id the picture shows (TH2), or new, to make a new theme with it (then new_theme_title "
                  "and new_theme_tie). Never make up an id"},
        "new_theme_title": _P_NEW_TITLE, "new_theme_tie": _P_NEW_TIE}),
    "merge": ("two themes or more merged into one", {
        "themes": {"type": "array", "items": {"type": "string"}, "description": "the themes merged, by their ids"},
        "title": {"type": "string", "description": "the merged theme's title"},
        "tie": {"type": "string", "description": "the merged theme's line on what ties its findings together"}}),
    "split": ("a theme split into parts", {"theme": _P_THEME, "parts": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["findings", "title", "tie"], "properties": {
        "findings": {"type": "array", "items": {"type": "string"}}, "title": {"type": "string"}, "tie": {"type": "string"}}},
        "description": "the parts, each with its findings (every finding of the theme in exactly one part), its title and its tie line"}}),
    "edit_theme": ("a theme's title or tie line changed", {
        "theme": _P_THEME,
        "title": {"type": "string", "description": "the new title, or empty to keep it"},
        "tie": {"type": "string", "description": "the new line on what ties its findings together, or empty to keep it"}}),
    "rank": ("the themes' order, the most important first", {
        "themes": {"type": "array", "items": {"type": "string"}, "description": "the themes in their new order from the top, by their ids (those not named keep "
                   "their order after them)"}}),
    "case": ("for a theme, the obvious case not yet tried", {
        "theme": {"type": "string", "description": "the theme: an id the picture shows (TH2)" + _P_SAME},
        "text": {"type": "string", "minLength": 1, "description": "the obvious case not yet tried, from a common-sense view (other values of the setting involved, its "
                 "extremes, the obvious other cause); never empty"}}),
    "done": ("a theme is done", {"theme": _P_THEME})}
assert tuple(PROPOSAL_KINDS) == PICTURE_KINDS
PROPOSAL_ITEM = {"anyOf": [{"type": "object", "additionalProperties": False, "required": ["kind", *f, "reason", "evidence"],
                            "properties": {"kind": {"type": "string", "enum": [k], "description": says}, **f,
                                           "reason": {"type": "string", "description": "why, in one or two sentences"}, "evidence": EVIDENCE_ITEMS}}
                           for k, (says, f) in PROPOSAL_KINDS.items()]}
PROPOSAL_FIELDS = list(dict.fromkeys(x for _, f in PROPOSAL_KINDS.values() for x in ("kind", *f)))   # every kind's fields: what a proposal's record keeps
ANSWER_ITEM = {"type": "object", "additionalProperties": False, "required": ["proposal", "agree", "reason", "evidence"], "properties": {
    "proposal": {"type": "string", "description": "the proposal answered, by its id (PP4)"},
    "agree": {"type": "string", "enum": ["yes", "no"]},
    "reason": {"type": "string", "description": "no: why not, in one or two sentences; yes: may be empty"},
    "evidence": {**EVIDENCE_ITEMS, "description": "no: the records it rests on, each with the numbers that matter (at least one); yes: may be empty"}}}
THEME_DECISION_ITEM = {"type": "object", "additionalProperties": False, "required": ["theme", "action", "reason"], "properties": {
    "theme": {"type": "string", "description": "a theme on the board that is not done (TH2)"},
    "action": {"type": "string", "enum": ["now", "later"], "description": "now: this reply's experiment tries its agreed case (with none agreed yet: what you propose for it); later: not in this reply"},
    "reason": {"type": "string", "description": "later: why not now; now: may be empty"}}}
PICTURE_FIELDS = {
    "picture_answers": {"type": "array", "items": ANSWER_ITEM, "description": "one answer for each of the supervisor's proposals that the picture lists for you to answer; empty when none"},
    "picture_proposals": {"type": "array", "maxItems": PICTURE_PROPOSALS_MOST, "items": PROPOSAL_ITEM, "description": "the changes to the shared picture you propose, at most 8; empty when none"},
    "board_decisions": {"type": "array", "items": THEME_DECISION_ITEM, "description": "one decision for each theme on the board that is not done; empty when none"}}
PICTURE_LOOK_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["answers", "proposals"], "properties": {
    "answers": {"type": "array", "items": ANSWER_ITEM, "description": "one answer for each of the researcher's proposals listed for you to answer; empty when none"},
    "proposals": {"type": "array", "maxItems": PICTURE_PROPOSALS_MOST, "items": PROPOSAL_ITEM, "description": "the changes you propose to the shared picture, at most 8; empty when it stands"}}}
PICTURE_TEXT = """

THE SHARED PICTURE. You and the supervisor keep one picture together: findings, grouped into themes. A finding is one thing the results do not yet explain. A theme is a group of findings that both of you believe are the same underlying thing; every finding belongs to one theme; no fixed rule decides the grouping. Themes are ranked by how much of the result each concerns; the top ones, at most five, are the board; the others are set aside. For each theme on the board the two of you agree on the obvious case not yet tried, from a common-sense view, or agree that it is done.
- A change takes effect only when both of you agree. Either of you may propose one (picture_proposals): raise, drop or edit a finding, move one into another theme, merge or split themes, edit a theme's title or tie line, change the ranking, and for a theme its case not yet tried (case) or that it is done (done). Every proposal carries its reason and its evidence: the records it rests on, by their ids, with the numbers that matter. A proposal that cites a record not in the ledger is not kept. A proposal not agreed leaves things as they were; it may be proposed again with more evidence.
- The supervisor reviews the whole picture in its look after new results: it answers your proposals and makes its own. Answer each of its proposals in your reply (picture_answers: agree yes or no; a no with its reason and its evidence).
- You owe decisions only for the themes on the board that are not done (board_decisions): now (this reply's experiment tries the theme's agreed case) or later (with the reason).
- When both of you agree that every theme on the board is done, you are asked for your final report, and the supervisor is then asked whether it agrees to end. While simulations are left, no report is accepted without its agreement: after a refusal that names a case still to try, the next report needs a new simulation first; after a refusal about the report itself, a corrected report may be given without one, at most twice in a row.
- Dropped findings stay on record and are listed at the end of the report.
"""
PICTURE_LOOK_ASK = ("YOUR REVIEW OF THE SHARED PICTURE (in this look, in place of findings). The picture belongs to you and the researcher together: a theme is a group of "
                    "findings that both of you believe are the same underlying thing; every finding belongs to one theme; no fixed rule decides the grouping. Themes are ranked "
                    "by how much of the result each concerns; the top ones, at most five, are the board. For each theme on the board the two of you agree on the obvious case "
                    "not yet tried, from a common-sense view (other values of the setting involved, its extremes, the obvious other cause), or agree that it is done. A change "
                    "takes effect only when the other agrees. 1. answers: one for each of the researcher's proposals listed above, by its id: agree yes or no; a no gives its "
                    "reason and its evidence (the records it rests on, by their ids, with the numbers that matter). 2. proposals: the changes you propose now, from what is known "
                    "(the results you are asked about included), at most 8: raise a new finding (a measured result that nothing on record explains yet: what, never why), drop "
                    "one, change a finding's title or text, move a finding into another theme, merge or split themes, change a theme's title or its tie line, change the "
                    "ranking, and for a theme its case not yet tried (case) or that it is done (done). Each with its reason and its evidence (the records it rests on, by their "
                    "ids, with the numbers that matter); one that cites a record not in the ledger is not kept. Propose only what changes the picture; leave proposals empty "
                    "when it stands. " + PICTURE_NEW_THEME)
AGREE_SCHEMA_PICTURE = {"type": "object", "additionalProperties": False, "required": ["missing", "agree", "refusal"], "properties": {
    **AGREE_SCHEMA["properties"],
    "refusal": {"type": "string", "enum": [*REFUSAL_KINDS, "none"], "description": "no: \"a case still to try\" when something must still be run, or \"the report itself\" when every "
                "theme on the board is done but the report claims something the records do not support; yes: none"}}}
AGREE_ASK_PICTURE = ("ONE QUESTION: the researcher has given its final report (above), and the session would end with it; {left}. Do you agree that the session ends now "
                     "(agree: yes or no)? If no, name what is still missing (missing): at most five things, the most important first, each in one plain sentence with the record "
                     "ids or settings it concerns; and say which kind of no it is (refusal): \"a case still to try\" if something must still be run, or \"the report itself\" if "
                     "every theme on the board is done but the report claims something the records do not support. If yes, leave missing empty and refusal none.")


def _p_new_theme(st, title, tie, at=None):
    st["nt"] += 1
    tid = f"TH{st['nt']}"
    st["themes"][tid] = {"title": _flat(title), "tie": _flat(tie), "findings": [], "case": None, "case_turn": None, "done": False, "done_turn": None, "cases": []}
    if at is None:
        st["ranking"].append(tid)
    else:
        st["ranking"].insert(at, tid)
    return tid


def _p_reopen(st, tid, turn, fid):
    """(the operator, 2027-01-01 ~22:27, 3b) a finding raised or moved into a theme that is done makes that theme not done again. Whether it did."""
    x = st["themes"][tid]
    if not x["done"]:
        return False
    x.update({"done": False, "done_turn": None, "case": None, "case_turn": None, "reopened": {"turn": turn, "finding": fid}})   # its case: one agreed before
    return True


def _p_gone_if_empty(st, tid):
    if tid in st["themes"] and not st["themes"][tid]["findings"]:
        del st["themes"][tid]
        st["ranking"].remove(tid)


def picture_fault(st, c, kinds_of=None):
    """--shared-picture on: why change c cannot be applied to the picture st, or None. kinds_of (_ref_kinds of the ledger): its evidence is
    checked too (every record it cites in the ledger, at least one, and a number in one of its lines)."""
    if not isinstance(c, dict):
        return "it is not an object"
    k, T, F = c.get("kind"), st["themes"], st["findings"]
    g = lambda x: _flat(c.get(x))
    f, t = g("finding"), g("theme")
    gone = lambda: f"theme {t} is not in the picture: name a new theme by its title" if re.fullmatch(r"TH\d+", t) else None   # fix 1 (1): a made-up id
    into = lambda: (None if g("new_theme_title") and g("new_theme_tie") else "a new theme needs new_theme_title and new_theme_tie") if t == "new" else \
        (None if t in T else gone() or f"theme {t or '(none)'} is not in the picture (name one of its themes, or new)")
    lst = lambda x: [_flat(y) for y in c.get(x) or [] if isinstance(y, str)] if isinstance(c.get(x), list) else []
    if k not in PICTURE_KINDS:
        return f"its kind {str(k)[:30]!r} is none of {', '.join(PICTURE_KINDS)}"
    if k == "raise":
        empty = [x for x in ("title", "text") if not g(x)]   # 3c: the field that was empty, named
        why = None if not empty else f"a new finding needs its title and its text: {' and '.join(empty)} {'was' if len(empty) == 1 else 'were'} empty"
        why = why or into()
    elif k in ("drop", "edit_finding", "move"):
        why = None if f in F else f"finding {f or '(none)'} is not in the picture"
        if why is None and k == "edit_finding" and not (g("title") or g("text")):
            why = "it changes nothing (no new title, no new text)"
        if why is None and k == "move":
            why = into() or (f"{f} is in {t} already" if F[f]["theme"] == t else None)
    elif k == "merge":
        ths = list(dict.fromkeys(lst("themes")))
        why = ("a merge needs two themes or more" if len(ths) < 2 else
               f"not in the picture: {', '.join(x for x in ths if x not in T)}" if any(x not in T for x in ths) else
               None if g("title") and g("tie") else "the merged theme needs its title and its tie line")
    elif k == "split":
        parts = [p for p in c.get("parts") or [] if isinstance(p, dict)] if isinstance(c.get("parts"), list) else []
        got = [_flat(x) for p in parts for x in (p.get("findings") or []) if isinstance(x, str)]
        why = (f"theme {t or '(none)'} is not in the picture" if t not in T else
               "a split needs two parts or more" if len(parts) < 2 else
               f"its parts must hold each finding of {t} exactly once ({', '.join(T[t]['findings'])})" if sorted(got) != sorted(T[t]["findings"]) else
               None if all(_flat(p.get("title")) and _flat(p.get("tie")) and p.get("findings") for p in parts) else "each part needs its findings, its title and its tie line")
    elif k == "edit_theme":
        why = f"theme {t or '(none)'} is not in the picture" if t not in T else None if g("title") or g("tie") else "it changes nothing (no new title, no new tie line)"
    elif k == "rank":
        ths = lst("themes")
        why = ("a ranking names the themes in their new order, each once" if not ths or len(set(ths)) != len(ths) else
               f"not in the picture: {', '.join(x for x in ths if x not in T)}" if any(x not in T for x in ths) else None)
    else:   # case, done
        why = (gone() or f"theme {t or '(none)'} is not in the picture") if t not in T else "a case needs the case not yet tried (text)" if k == "case" and not g("text") else None
    if why is None and kinds_of is not None:
        why = evidence_fault(c.get("evidence"), kinds_of)
    return why


def evidence_fault(ev, kinds_of):
    """Why evidence (a list of {record, numbers}) is not kept, or None: at least one record, each in the ledger, a number in one of its lines."""
    kinds, of_run = kinds_of
    ev = [e for e in ev if isinstance(e, dict)] if isinstance(ev, list) else []
    recs = [of_run(_flat(e.get("record"))) for e in ev]
    if not recs:
        return "it cites no record (evidence: the records it rests on, with the numbers that matter)"
    if bad := [x or "(empty)" for x in recs if x not in kinds]:
        return f"it cites records that are not in the ledger: {', '.join(bad)}"
    if not any(re.search(r"\d", _flat(e.get("numbers"))) for e in ev):
        return "its evidence states no number"
    return None


def picture_apply(st, c, turn, pid):
    """--shared-picture on: the agreed change c (proposal pid, agreed in turn) applied to st, which picture_fault has passed: the ids it made."""
    k, T, F = c["kind"], st["themes"], st["findings"]
    g = lambda x: _flat(c.get(x))
    f, t = g("finding"), g("theme")
    if k == "raise":
        tid = _p_new_theme(st, c.get("new_theme_title"), c.get("new_theme_tie")) if t == "new" else t
        st["nf"] += 1
        fid = f"F{st['nf']}"
        F[fid] = {"title": g("title"), "text": g("text"), "theme": tid, "turn": turn, "proposal": pid}
        T[tid]["findings"].append(fid)
        return {"finding": fid, "theme": tid, **({"reopened": tid} if _p_reopen(st, tid, turn, fid) else {})}
    if k == "drop":
        old = F.pop(f)
        T[old["theme"]]["findings"].remove(f)
        st["dropped"].append({"finding": f, "title": old["title"], "text": old["text"], "theme": old["theme"], "turn": turn, "proposal": pid})
        _p_gone_if_empty(st, old["theme"])
        return {}
    if k == "edit_finding":
        F[f].update({x: g(x) for x in ("title", "text") if g(x)})
        return {}
    if k == "move":
        old = F[f]["theme"]
        tid = _p_new_theme(st, c.get("new_theme_title"), c.get("new_theme_tie")) if t == "new" else t
        T[old]["findings"].remove(f)
        T[tid]["findings"].append(f)
        F[f]["theme"] = tid
        _p_gone_if_empty(st, old)
        return {"theme": tid, **({"reopened": tid} if _p_reopen(st, tid, turn, f) else {})}
    if k == "merge":
        order = sorted(dict.fromkeys(_flat(x) for x in c["themes"]), key=st["ranking"].index)
        tid = _p_new_theme(st, c.get("title"), c.get("tie"), st["ranking"].index(order[0]))
        for x in order:
            for y in T[x]["findings"]:
                F[y]["theme"] = tid
            T[tid]["findings"] += T[x]["findings"]
            del T[x]
            st["ranking"].remove(x)
        return {"theme": tid}
    if k == "split":
        at, made = st["ranking"].index(t), []
        for i, p in enumerate(c["parts"]):
            made.append(_p_new_theme(st, p.get("title"), p.get("tie"), at + 1 + i))
            for y in [_flat(x) for x in p["findings"]]:
                F[y]["theme"] = made[-1]
                T[made[-1]]["findings"].append(y)
        del T[t]
        st["ranking"].remove(t)
        return {"themes": made}
    if k == "edit_theme":
        T[t].update({x: g(x) for x in ("title", "tie") if g(x)})
        return {}
    if k == "rank":
        first = list(dict.fromkeys(_flat(x) for x in c["themes"]))
        st["ranking"] = first + [x for x in st["ranking"] if x not in first]
        return {}
    if k == "case":
        T[t].update({"case": g("text"), "case_turn": turn, "done": False, "done_turn": None})
        T[t]["cases"].append({"case": g("text"), "turn": turn})
        return {}
    T[t].update({"done": True, "done_turn": turn})   # done
    return {}


def picture_state(ledger):
    """--shared-picture on: the picture as both agents have agreed it: each agreed proposal applied, in the order of the answers that agreed."""
    st = {"findings": {}, "themes": {}, "ranking": [], "dropped": [], "nf": 0, "nt": 0}
    props = {}
    for r in ledger:
        if r["type"] == "proposal":
            props[r["id"]] = r
        elif r["type"] == "proposal_answer" and r["body"].get("applied") and r["body"].get("for") in props:
            c = props[r["body"]["for"]]["body"]["change"]
            picture_apply(st, {**c, "theme": r["body"]["resolved_theme"]} if r["body"].get("resolved_theme") else c, r["turn"], r["body"]["for"])   # fix 1: as it was applied
    return st


def open_proposals(ledger):
    """--shared-picture on: the proposals no answer has been kept for yet, in their order."""
    answered = {r["body"].get("for") for r in ledger if r["type"] == "proposal_answer"}
    return [r for r in ledger if r["type"] == "proposal" and r["id"] not in answered]


def picture_board(st):
    return [t for t in st["ranking"] if t in st["themes"]][:PICTURE_BOARD]


def picture_all_done(st):
    """Every theme on the board done, as both agreed (an empty board is not: it ends nothing)."""
    board = picture_board(st)
    return bool(board) and all(st["themes"][t]["done"] for t in board)


def change_text(c):
    """A change in words, for both agents' texts and the records."""
    g = lambda x: _flat(c.get(x))
    names = lambda x: ", ".join(_flat(y) for y in c.get(x) or [] if isinstance(y, str)) if isinstance(c.get(x), list) else ""
    into = lambda: f"a new theme \"{g('new_theme_title')}\" ({g('new_theme_tie')})" if g("theme") == "new" else g("theme")
    k = c.get("kind")
    if k == "raise":
        return f"raise a finding \"{g('title')}\": {g('text')}; into {into()}"
    if k == "drop":
        return f"drop {g('finding')}"
    if k in ("edit_finding", "edit_theme"):
        what = g("finding") if k == "edit_finding" else g("theme")
        parts = [f"title \"{g('title')}\""] if g("title") else []
        parts += [f"text: {g('text')}"] if k == "edit_finding" and g("text") else [f"tie: {g('tie')}"] if k == "edit_theme" and g("tie") else []
        return f"change {what}: " + "; ".join(parts)
    if k == "move":
        return f"move {g('finding')} into {into()}"
    if k == "merge":
        return f"merge {names('themes')} into \"{g('title')}\" ({g('tie')})"
    if k == "split":
        ps = [p for p in c.get("parts") or [] if isinstance(p, dict)] if isinstance(c.get("parts"), list) else []
        return f"split {g('theme')} into " + "; ".join(f"\"{_flat(p.get('title'))}\" ({', '.join(_flat(x) for x in p.get('findings') or [] if isinstance(x, str))})" for p in ps)
    if k == "rank":
        return f"rank the themes: {names('themes')} first, in that order"
    if k == "case":
        return f"for {g('theme')}, the case not yet tried: {g('text')}"
    if k == "done":
        return f"{g('theme')} is done"
    return str(k)


def evidence_text(ev):
    return "; ".join(f"{_flat(e.get('record'))}: {_flat(e.get('numbers'))}" for e in ev or [] if isinstance(e, dict)) or "none"


def picture_text(st):
    """The shared picture in words: the board (each theme with its findings, its agreed case or done mark, the cases agreed before), the themes set
    aside, the dropped findings."""
    T, F = st["themes"], st["findings"]
    board = picture_board(st)
    rest = [t for t in st["ranking"] if t in T and t not in board]

    def theme(t, i):
        x = T[t]
        state = (f"DONE (agreed in turn {x['done_turn']})" if x["done"] else
                 f"the case not yet tried (agreed in turn {x['case_turn']}): {x['case']}" if x["case"] else "no case agreed yet")
        if x.get("reopened") and not x["done"]:   # 3b: done before, not done again since a finding came in
            state += f" (it was done; not done again since turn {x['reopened']['turn']}, when {x['reopened']['finding']} came in)"
        before = [c["case"] for c in x["cases"]] if x["done"] or not x["case"] else [c["case"] for c in x["cases"][:-1]]
        return (f"  {i}. [{t}] {x['title']}: {x['tie']}\n" + "\n".join(f"     {y} {F[y]['title']}: {F[y]['text']}" for y in x["findings"])
                + f"\n     {state}" + (f"\n     cases agreed before: {'; '.join(before)}" if before else ""))
    lines = ["BOARD (the top themes, at most five, by how much of the result each concerns):"] + ([theme(t, i) for i, t in enumerate(board, 1)] or ["  (empty: no finding agreed yet)"])
    if rest:
        lines += ["SET ASIDE (by rank; each may come onto the board later):"] + [f"  [{t}] {T[t]['title']}: " + ", ".join(y + " " + F[y]["title"] for y in T[t]["findings"]) for t in rest]
    if st["dropped"]:
        lines += ["DROPPED FINDINGS (on record; listed at the end of the report):"] + [f"  {d['finding']} {d['title']} (dropped in turn {d['turn']})" for d in st["dropped"]]
    return "\n".join(lines)


def shared_block(ledger, turn, mode):
    """--shared-picture on: what stands at the top of each turn's text in the findings' place: the picture, the supervisor's proposals to answer,
    its answers to the researcher's proposals from its last look, the researcher's proposals it has not answered yet, and what is asked."""
    st = picture_state(ledger)
    opn = open_proposals(ledger)
    theirs, mine = [r for r in opn if r.get("by") == "supervisor"], [r for r in opn if r.get("by") == "model"]
    last = max((r["turn"] for r in ledger if r["type"] == "picture_look"), default=None)
    got = [r for r in ledger if r["type"] == "proposal_answer" and r.get("by") == "supervisor" and r["turn"] == last] if last is not None else []
    text = ("THE SHARED PICTURE (yours and the supervisor's: what the results do not yet explain, findings grouped into themes; a change takes effect only when both "
            "of you agree):\n" + picture_text(st) + "\n")
    if theirs:
        text += ("THE SUPERVISOR'S PROPOSALS, FOR YOU TO ANSWER (picture_answers: one for each, by its id; agree yes or no, a no with its reason and its evidence):\n"
                 + "\n".join(f"  [{r['id']}] {r['body']['text']}. Reason: {r['body']['reason']} Evidence: {evidence_text(r['body']['evidence'])}" for r in theirs) + "\n")
    if got:
        text += "THE SUPERVISOR'S ANSWERS TO YOUR PROPOSALS, in its last look:\n" + "\n".join(f"  [{r['body']['for']}] {r['body']['text']}" for r in got) + "\n"
    if mine:
        text += "YOUR PROPOSALS WAITING FOR THE SUPERVISOR'S ANSWER: " + ", ".join(r["id"] for r in mine) + "\n"
    owed = [t for t in picture_board(st) if not st["themes"][t]["done"]]
    decide = ((f"Give one decision (board_decisions) for each theme on the board that is not done: {', '.join(owed)}. " if owed else "")
              + "A result that is not explained and not in the picture: propose it (picture_proposals, kind raise). " + PICTURE_NEW_THEME)
    sims = sum(1 for r in ledger if r["type"] == "simulation" and r["turn"] >= 1 and "same_as" not in r["body"])   # the loop's count (as for a continued session)
    wait = [r for r in ledger if r["type"] == "agreement" and r["body"].get("outcome") == "refused" and r["body"].get("sims_at") == sims
            and r["body"].get("refusal") == REFUSAL_KINDS[0]]   # report_waits' first rule
    if mode in ("budget", "report"):
        ask = "THIS IS THE LAST TURN: only the final report is asked."
    elif wait:   # (the operator, 2027-01-01 ~23:00, 5): the report waits for a new simulation, so the turn asks for that simulation, not for the report
        m = wait[-1]["body"].get("missing") or []
        ask = (f"YOUR REPORT WAITS FOR A NEW SIMULATION: the supervisor refused it ({wait[-1]['id']}) because a case is still to try"
               + (": " + " ".join(f"{k}. {x}" for k, x in enumerate(m, 1)) if m else "")
               + ". In this turn run that simulation (experiment), not the report; the report is asked for again once it has run."
               + ("" if picture_all_done(st) else " " + decide))
    elif picture_all_done(st):
        ask = ("EVERY THEME ON THE BOARD IS DONE, as both of you agreed: give your final report (report) in this turn. The supervisor is then asked whether it agrees "
               "to end with it.")
    else:
        ask = decide
    if mode not in ("budget", "report"):   # (the operator, 2027-01-01 ~23:00, 3): what its picture fields hold, as the supervisor is shown its form (fields_text)
        text += "YOUR PICTURE FIELDS, what each holds:\n" + fields_text({"properties": PICTURE_FIELDS}) + "\n"
    return text + ask + "\n\n"


def take_answers(ledger, turn, items, by):
    """--shared-picture on: answers (by: model, the researcher's; supervisor) to the other agent's open proposals. A yes applies the change (when it
    still can be applied); a no is kept with its reason and its evidence. An answer to no open proposal of the other agent, or a no without its
    reason or evidence in the ledger, is left out with a note (the proposal stays open). The ids of the records made."""
    other = "supervisor" if by == "model" else "model"
    who = "the researcher" if by == "model" else "the supervisor"
    opn = {r["id"]: r for r in open_proposals(ledger) if r.get("by") == other}
    kinds_of, out = _ref_kinds(ledger), []
    builds = lambda a: bool(isinstance(a, dict) and ((opn.get(_flat(a.get("proposal"))) or {}).get("body") or {}).get("builds_on"))
    for a in sorted(items, key=builds) if isinstance(items, list) else []:   # fix 1 (c): within one answer, the proposals built on are answered first
        if not isinstance(a, dict):
            continue
        pid, agree = _flat(a.get("proposal")), _flat(a.get("agree")).lower()
        base = opn[pid]["body"].get("builds_on") if pid in opn else None   # fix 1: the proposal it builds on, agreed and applied (else this one was closed with it)
        bpa = next((r for r in ledger if r["type"] == "proposal_answer" and r["body"].get("for") == base), None) if base else None
        ev = [{"record": _flat(e.get("record")), "numbers": _flat(e.get("numbers"))} for e in a.get("evidence") or [] if isinstance(e, dict)] if isinstance(a.get("evidence"), list) else []
        why = (f"{pid or '(no id)'} is not an open proposal of the {'supervisor' if by == 'model' else 'researcher'}" if pid not in opn else
               f"{pid} builds on {base}, which has no answer yet: a yes to {pid} waits until {base} is agreed" if base and bpa is None and agree == "yes" else
               "agree is neither yes nor no" if agree not in ("yes", "no") else
               "a no gives its reason" if agree == "no" and not _flat(a.get("reason")) else
               evidence_fault(ev, kinds_of) if agree == "no" else None)
        if why:
            append(ledger, turn, "note", pid if pid in opn else None, {"text": f"an answer of {who} to a proposal was left out: {why}" + (" (the proposal stays open)" if pid in opn else "")})
            continue
        body = {"for": pid, "agree": agree, "reason": _flat(a.get("reason")), "evidence": ev}
        if agree == "yes":
            st = picture_state(ledger)
            change = opn[pid]["body"]["change"]
            if base:   # fix 1: into the new theme its base made, as that base's agreement recorded it (kept with this agreement, for picture_state)
                change = {**change, "theme": ((bpa["body"].get("made") or {}).get("theme") or "")}
                body["resolved_theme"] = change["theme"]
            fault = picture_fault(st, change)
            if fault:
                body.update({"applied": False, "not_applied": fault, "text": f"agreed, but it could not be applied any more: {fault}"})
            else:
                made = picture_apply(st, change, turn, pid)
                body.update({"applied": True, "made": made, "text": "agreed" + (": " + ", ".join(f"{k} {v if isinstance(v, str) else ', '.join(v)}" for k, v in made.items()) if made else "")})
        else:
            body.update({"applied": False, "text": f"refused. Reason: {body['reason']} Evidence: {evidence_text(ev)}"})
        out.append(append(ledger, turn, "proposal_answer", pid, body, by=by))
        del opn[pid]
        if not body["applied"]:   # fix 1 (b): a proposal built on this one can never take effect: closed unapplied, with a note to both agents
            for dep in [r for r in open_proposals(ledger) if r["body"].get("builds_on") == pid]:
                why_c = f"the proposal it builds on ({pid}) was {'refused' if agree == 'no' else 'agreed but could not be applied'}"
                append(ledger, turn, "proposal_answer", dep["id"], {"for": dep["id"], "agree": "closed", "applied": False, "text": f"closed unapplied: {why_c}"}, by="harness")
                append(ledger, turn, "note", dep["id"], {"text": f"a proposal of {'the researcher' if dep.get('by') == 'model' else 'the supervisor'} was closed unapplied "
                                                                 f"({dep['id']}: {_cut(dep['body']['text'], 200)}): {why_c}"})
                opn.pop(dep["id"], None)
    return out


def take_proposals(ledger, turn, items, by):
    """--shared-picture on: proposals (by: model, supervisor) kept when they can be applied to the picture as it stands and their evidence holds;
    each other one is left out with a note. The ids of the records made."""
    who = "the researcher" if by == "model" else "the supervisor"
    items = [c for c in items if isinstance(c, dict)] if isinstance(items, list) else []
    st, kinds_of, out = picture_state(ledger), _ref_kinds(ledger), []
    made = {}   # fix 1: the new themes this answer's kept proposals make, by their new_theme_title: (the proposal, its title, its tie line)
    if len(items) > PICTURE_PROPOSALS_MOST:
        append(ledger, turn, "note", None, {"text": f"{who} made {len(items)} proposals; the first {PICTURE_PROPOSALS_MOST} were taken"})
    for c in items[:PICTURE_PROPOSALS_MOST]:
        base = made.get(_flat(c.get("theme")).casefold()) if c.get("kind") in ("raise", "case") and _flat(c.get("theme")) not in st["themes"] else None
        if base:   # (the operator, 2027-01-01 ~23:10, fix 1): it builds on an earlier proposal of this answer, checked against the picture with that one's new theme in it
            st2 = json.loads(json.dumps(st))
            why = picture_fault(st2, {**c, "theme": _p_new_theme(st2, base[1], base[2])}, kinds_of)
        else:
            why = picture_fault(st, c, kinds_of)
        change = {k: c[k] for k in PROPOSAL_FIELDS if c.get(k) not in (None, "", [])}
        if why:
            append(ledger, turn, "note", None, {"text": f"a proposal of {who} was not kept ({_cut(change_text(change), 200)}): {why}"})
            continue
        ev = [{"record": _flat(e.get("record")), "numbers": _flat(e.get("numbers"))} for e in c.get("evidence") if isinstance(e, dict)]
        pid = append(ledger, turn, "proposal", None, {"change": change, "reason": _flat(c.get("reason")), "evidence": ev,
                                                       "text": change_text(change) + (f" (it builds on {base[0]}, which makes this new theme: it takes effect only if {base[0]} is agreed)" if base else ""),
                                                       **({"builds_on": base[0]} if base else {})}, by=by)
        out.append(pid)
        if c.get("kind") in ("raise", "move") and _flat(c.get("theme")) == "new" and _flat(c.get("new_theme_title")):
            made.setdefault(_flat(c.get("new_theme_title")).casefold(), (pid, c.get("new_theme_title"), c.get("new_theme_tie")))
    return out


def settle_picture(got, ledger, turn, goes_on=False):
    """--shared-picture on: the researcher's part of the picture in one reply: its answers to the supervisor's proposals (a yes applies the change), its
    own proposals (the supervisor answers them in its next look) and its decisions for the board's themes not done (as the board stood when the turn
    began); one owed and not given is asked for again in the next turn, with a note."""
    if not (SHARED_PICTURE["on"] and isinstance(got, dict)):
        return
    st0 = picture_state([r for r in ledger if r["turn"] < turn or r["type"] not in ("proposal_answer", "proposal")])
    owed = [t for t in picture_board(st0) if not st0["themes"][t]["done"]]
    take_answers(ledger, turn, got.get("picture_answers"), "model")
    take_proposals(ledger, turn, got.get("picture_proposals"), "model")
    done = {r["body"]["theme"] for r in ledger if r["type"] == "theme_decision" and r["turn"] == turn}
    for d in got.get("board_decisions") or [] if isinstance(got.get("board_decisions"), list) else []:
        if not isinstance(d, dict):
            continue
        t, act = _flat(d.get("theme")), _flat(d.get("action")).lower()
        why = (f"{t or '(no id)'} is not a theme on the board that is not done ({', '.join(owed) or 'none'})" if t not in owed else f"{t} has its decision in this turn already" if t in done else
               "its action is neither now nor later" if act not in ("now", "later") else "later needs its reason" if act == "later" and not _flat(d.get("reason")) else None)
        if why:
            _note(ledger, turn, "board_decisions", why)
            continue
        done.add(t)
        append(ledger, turn, "theme_decision", None, {"theme": t, "action": act, "reason": _flat(d.get("reason"))})
    if not goes_on and (left := [t for t in owed if t not in done]):   # goes_on: the same turn goes on, and its next reply may still give them
        _note(ledger, turn, "board_decisions", f"no decision for {', '.join(left)}, on the board and not done: asked for again in the next turn", refused=False)


def picture_look(model, brief, then, xids, ledger, also=None, ask_fn=None):
    """--shared-picture on: the supervisor's look after new results (xids: the experiments it is asked about; none: a look after a reply that left
    proposals and brought no new results), as its review of the shared picture, its thinking to PICTURE_DRAFT tokens: (its answer, what it was shown).
    then: the ledger as the look shows it (sup_findings_of's); ledger: the whole one, for the picture's records."""
    seen = set()
    st, opn = picture_state(ledger), open_proposals(ledger)
    theirs, mine = [r for r in opn if r.get("by") == "model"], [r for r in opn if r.get("by") == "supervisor"]
    last = max((r["turn"] for r in ledger if r["type"] == "picture_look"), default=-1)
    props = {r["id"]: r for r in ledger if r["type"] == "proposal"}
    answered = [r for r in ledger if r["type"] == "proposal_answer" and r.get("by") == "model" and r["turn"] > last]
    pls = [i for i, r in enumerate(ledger) if r["type"] == "picture_look"]   # (the operator, 2027-01-01 ~23:00, 2): the notes its last look left, as the researcher sees them
    lo, hi = (pls[-2] if len(pls) > 1 else -1), (pls[-1] if pls else -1)
    not_kept = [str(r["body"].get("text")) for i, r in enumerate(ledger) if lo < i and r["type"] == "note"
                and str(r["body"].get("text") or "").startswith(("a proposal of the supervisor was not kept", "the supervisor made ", "a proposal of the supervisor was closed unapplied",
                                                                 "a proposal of the researcher was closed unapplied"))]
    results = ((f"THE RESULTS YOU ARE ASKED ABOUT ({', '.join(xids)}); the researcher has seen them and has replied:\n" + "\n".join(_measured(then, x, pictures=True, seen=seen) for x in xids)
                + f"\n\nWHAT ELSE HAD BEEN MEASURED:\n{_measured([r for r in then if not (r['type'] == 'evidence' and r['body']['experiment'] in xids)])}") if xids else
               f"WHAT HAS BEEN MEASURED (no new results since your last look):\n{_measured(then)}")
    user = (_system_for_supervisor(brief) + "\n" + results + f"\n\nEVERY READING OF THE SESSION:\n{_looked(then)}\n\n"
            + guesses_text(then).replace(" (a competing cause may already be one of them)", "")
            + "THE SHARED PICTURE, as you and the researcher have agreed it so far:\n" + picture_text(st) + "\n\n"
            + ("THE RESEARCHER'S PROPOSALS, FOR YOU TO ANSWER (answers: one for each, by its id):\n" + "\n".join(
                f"  [{r['id']}] {r['body']['text']}. Reason: {r['body']['reason']} Evidence: {evidence_text(r['body']['evidence'])}" for r in theirs) + "\n\n" if theirs else
               "THE RESEARCHER'S PROPOSALS: none to answer.\n\n")
            + ("YOUR PROPOSALS, AS THE RESEARCHER ANSWERED THEM since your last look:\n" + "\n".join(
                f"  [{r['body']['for']}] {props[r['body']['for']]['body']['text'] if r['body']['for'] in props else ''}: {r['body']['text']}" for r in answered) + "\n\n" if answered else "")
            + ("YOUR PROPOSALS NOT ANSWERED YET: " + "; ".join(f"[{r['id']}] {r['body']['text']}" for r in mine) + "\n\n" if mine else "")
            + ("PROPOSALS NOT KEPT IN YOUR LAST REVIEW (not in the picture; the researcher was not asked about them), AND PROPOSALS CLOSED SINCE, with the harness's reason for each:\n"
               + "\n".join(f"  {t}" for t in not_kept) + "\n\n" if not_kept else "")
            + PICTURE_LOOK_ASK)
    schema = PICTURE_LOOK_SCHEMA
    if also is not None:   # --shown-by-reading or --run-start on: the claims (and the parks), in this same call, as sup_findings_of asks them
        text, extra = also
        user += "\n\n" + text
        schema = {**schema, "required": [*schema["required"], *extra], "properties": {**schema["properties"], **extra}}
    SUP_ROOM["draft"] = PICTURE_DRAFT
    try:
        d = (ask_fn or supervise)(model, user, schema)
    finally:
        SUP_ROOM["draft"] = None
    return d, user


def take_picture_look(ledger, turn, d, parent):
    """--shared-picture on: the look's answers and proposals taken; a record of the look (picture_look) with what it made. Its id."""
    a = take_answers(ledger, turn, d.get("answers") if isinstance(d, dict) else None, "supervisor")
    p = take_proposals(ledger, turn, d.get("proposals") if isinstance(d, dict) else None, "supervisor")
    left = [r["id"] for r in open_proposals(ledger) if r.get("by") == "model"]
    return append(ledger, turn, "picture_look", parent, {"answers": a, "proposals": p, "unanswered": left}, by="supervisor")


def picture_in_report(ledger):
    """--shared-picture on: what the final report gets: the picture (the board, the themes set aside, whether every board theme was agreed done) and,
    at its end, the dropped findings."""
    st = picture_state(ledger)
    T, F = st["themes"], st["findings"]
    board = picture_board(st)
    theme = lambda t: {"theme": t, "title": T[t]["title"], "tie": T[t]["tie"], "findings": [{"finding": y, "title": F[y]["title"], "text": F[y]["text"]} for y in T[t]["findings"]],
                       "done": T[t]["done"], "case": T[t]["case"], "cases_agreed": [c["case"] for c in T[t]["cases"]]}
    return {"picture": {"board": [theme(t) for t in board], "set_aside": [theme(t) for t in st["ranking"] if t in T and t not in board], "all_done": picture_all_done(st)},
            "dropped_findings": [{k: d[k] for k in ("finding", "title", "text", "turn")} for d in st["dropped"]]}


def board_not_done(ledger):
    """--shared-picture on (the operator, 2027-01-01 ~22:27, 3a): while simulations are left and it is not a last turn, why a report given now is not
    sent to the supervisor, or None: the board is empty, or themes on it are not done (named)."""
    st = picture_state(ledger)
    board = picture_board(st)
    rule = "while simulations are left, a report goes to the supervisor only when every theme on the board is done, as both of you agreed"
    if not board:
        return f"the report is not sent to the supervisor: the board is empty (no finding agreed yet), and {rule}"
    left = [t for t in board if not st["themes"][t]["done"]]
    if left:
        return (f"the report is not sent to the supervisor: not done on the board: " + "; ".join(f"{t} {st['themes'][t]['title']}" for t in left)
                + f". {rule[0].upper() + rule[1:]}")
    return None


def report_waits(ledger, sims):
    """--shared-picture on, while simulations are left: why the next report must wait for a new simulation, or None. After a refusal that names a
    case still to try: until one has run. After refusals for the report itself only: REPORT_FIX_MOST corrected reports without one, in a row."""
    since = [r for r in ledger if r["type"] == "agreement" and r["body"].get("outcome") == "refused" and r["body"].get("sims_at") == sims]
    case = [r["id"] for r in since if r["body"].get("refusal") == REFUSAL_KINDS[0]]
    if case:
        return (f"the report is held back: the supervisor's refusal ({case[-1]}) names a case still to try, and no simulation has run since. Run at least one new "
                "simulation before giving the report again")
    if len(since) > REPORT_FIX_MOST:
        return (f"the report is held back: it was refused {len(since)} times in a row for the report itself, with no new simulation between. Run at least one new "
                "simulation before giving it again")
    return None


def refusal_of(d, said):
    """--shared-picture on: the kind of a no (REFUSAL_KINDS); ValueError for a no that names none; None for a yes."""
    if said != "no":
        return None
    k = _flat(d.get("refusal") if isinstance(d, dict) else "").lower()
    if k not in REFUSAL_KINDS:
        raise ValueError(f"a no whose refusal is {k[:40]!r}, neither {REFUSAL_KINDS[0]!r} nor {REFUSAL_KINDS[1]!r}")
    return k


def picture_context(ledger, brief):
    """--shared-picture on: what the agreement question shows the supervisor in place of the four lists: the system, what has been measured, the
    ideas with their standing, and the shared picture (its themes, the cases agreed, the done marks)."""
    return (_system_for_supervisor(brief) + f"\nWHAT HAS BEEN MEASURED:\n{_measured(ledger)}\n\nTHE IDEAS SO FAR, with their standing:\n"
            + ("\n".join(f"  [{i['id']}] {_cut(i['says'], 300)}" for i in idea_list(ledger)) or "  none")
            + "\n\nTHE SHARED PICTURE, as you and the researcher agreed it:\n" + picture_text(picture_state(ledger)))


def picture_texts(system, schema):
    """--shared-picture on: the instructions with the picture's section in place of the findings' one, and the answer format with the picture's fields
    in place of findings and decisions (before the report). Last, on the assembled texts; a session does not start when the section is not found once."""
    head, tail = "\n\nFINDINGS. A finding is one thing the results do not yet explain.", "with its id (F3: ...).\n"
    a, b = system.find(head), system.find(tail)
    if system.count(head) != 1 or system.count(tail) != 1 or b < a:
        raise ValueError("--shared-picture on: the findings' section of the instructions is not found once")
    system = system[:a] + PICTURE_TEXT + system[b + len(tail):]
    old1 = "an unexplained result goes in findings (below), once"   # (the operator, 2027-01-01 ~23:00, 6): part 1 of the instructions
    if system.count(old1) != 1:
        raise ValueError("--shared-picture on: part 1 of the instructions is not found once")
    system = system.replace(old1, "an unexplained result is proposed for the shared picture (picture_proposals, raise)")
    old7 = "then the final report, which ends the session"   # (the operator, 2027-01-01 ~23:10): part 7, as 3a and the agreement now have it
    if system.count(old7) != 1:
        raise ValueError("--shared-picture on: part 7 of the instructions is not found once")
    system = system.replace(old7, old7 + " (while simulations are left, only once every board theme is done and the supervisor agrees)")
    out = {}
    for k, v in schema["properties"].items():
        if k in ("findings", "decisions"):
            continue
        if k == "report":
            out.update(PICTURE_FIELDS)
        out[k] = v
    for k, v in PICTURE_FIELDS.items():
        out.setdefault(k, v)
    req = [k for k in schema.get("required") or [] if k not in ("findings", "decisions")]
    return system, {**schema, "properties": out, "required": req + [k for k in PICTURE_FIELDS if k not in req]}


# The supervisor's findings (the arm "supervised"): when it rules on a test, and after the baseline and each explore experiment, where results come in
# without a ruling. What is unexplained, never why. One is kept only if every id it cites is in the ledger and its text holds a measured number.
SUP_FINDINGS_ASK = ("FINDINGS (findings, at most 2, or none): a measured result in what you are shown that nothing on record explains yet. State WHAT is "
                    "unexplained, never why: no cause, no guess, no test to run. Each with its numbers (text), a name of at most " + str(NAME_WORDS) + " words to show it by (name) and the ids of the records it rests on (about). "
                    "Do not raise again one of the findings so far.")
SUP_FINDINGS_ITEMS = {"type": "array", "maxItems": SUP_FINDINGS, "items": FINDING_ITEM, "description": "what the measured results leave unexplained (what, never why), at most 2; empty when nothing"}
FINDINGS_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["findings"], "properties": {"findings": SUP_FINDINGS_ITEMS}}
# ---- the supervisor's findings without a cap (--findings-all on; 2026-12-13, the operator: "Remove the limit of two findings per look for the
# supervisor (SUP_FINDINGS). It may raise as many as it sees. Ask it to list them with the most important first: the one that concerns the largest
# part of the result on top. Show them to the researcher in that order. Keep everything else about findings as it is."). Its looks ask for as many as
# it sees, the most important first; the answer format has no cap and none is cut. They are recorded in the order it gives, and the researcher's
# FINDINGS list and ledger show them in record order: that order.
FINDINGS_ALL = {"on": False}
SUP_FINDINGS_ASK_ALL = SUP_FINDINGS_ASK.replace("FINDINGS (findings, at most 2, or none): ", "FINDINGS (findings, as many as you see, or none; list them with the most important "
                                                "first: the one that concerns the largest part of the result on top): ")
assert SUP_FINDINGS_ASK_ALL != SUP_FINDINGS_ASK
FINDINGS_SCHEMA_ALL = {**FINDINGS_SCHEMA, "properties": {"findings": {**{k: v for k, v in SUP_FINDINGS_ITEMS.items() if k != "maxItems"},
                                                                      "description": "what the measured results leave unexplained (what, never why), the most important first; empty when nothing"}}}


def sup_findings_now():
    """The asking text, the answer format and the cap of the supervisor's findings in a look: as before, or (--findings-all on) without a cap."""
    return (SUP_FINDINGS_ASK_ALL, FINDINGS_SCHEMA_ALL, None) if FINDINGS_ALL["on"] else (SUP_FINDINGS_ASK, FINDINGS_SCHEMA, SUP_FINDINGS)


def findings_for_supervisor(ledger):
    """The findings so far as the supervisor is shown them: id, who raised it, its text and its status; not the researcher's reasons."""
    fs = finding_states(ledger)
    return "\n".join(f"  [{f['id']}] ({'the researcher' if f['by'] == 'model' else 'you'}, {f['status']}) {_flat(f['text'])[:300]}" for f in fs.values()) or "  (none yet)"

def sup_findings_of(model, brief, ledger, xid, ask_fn=None, also=None):
    """The supervisor's look at the results of an experiment no ruling covers (the baseline, an explore experiment): (findings, what it was shown).
    also (--shown-by-reading or --run-start on): (text, fields) of look_extra, the text added at the end and the fields to its answer; then (findings,
    shown, the whole answer)."""
    xids = list(xid) if isinstance(xid, (list, tuple)) else [xid]
    ask, schema, cap = sup_findings_now()   # --findings-all on: as many as it sees, the most important first
    seen = set()   # --picture on: the results asked about come with their pictures, each once
    if LOOK_AFTER_REPLY:   # the experiments of earlier turns, after the researcher's reply to them; ledger: what stood when that reply was given, and what the reply itself stated
        user = (_system_for_supervisor(brief) + f"\nTHE RESULTS YOU ARE ASKED ABOUT ({', '.join(xids)}); the researcher has seen them and has replied:\n" + "\n".join(_measured(ledger, x, pictures=True, seen=seen) for x in xids)
                + f"\n\nWHAT ELSE HAD BEEN MEASURED:\n{_measured([r for r in ledger if not (r['type'] == 'evidence' and r['body']['experiment'] in xids)])}\n\nEVERY READING OF THE SESSION:\n{_looked(ledger)}\n\n"
                + guesses_text(ledger).replace(" (a competing cause may already be one of them)", "")
                + f"THE FINDINGS SO FAR:\n{findings_for_supervisor(ledger)}\n\n" + ask
                + " Only about the results you are asked about. A result that one of the guesses above is about is not unexplained in this sense, whether or not that guess has been tested.")
        if also is not None:   # --shown-by-reading or --run-start on: the claims and the parks, in this same call
            text, props = also
            user += "\n\n" + text
            d = (ask_fn or supervise)(model, user, {**schema, "required": ["findings", *props], "properties": {**schema["properties"], **props}})
            return list(d.get("findings") or [])[:cap], user, d
        d = (ask_fn or supervise)(model, user, schema)
        return list(d.get("findings") or [])[:cap], user
    user = (_system_for_supervisor(brief) + f"\nWHAT HAS JUST BEEN MEASURED ({xid}):\n{_measured(ledger, xid, pictures=True)}\n\nWHAT WAS MEASURED BEFORE:\n"
            f"{_measured([r for r in ledger if not (r['type'] == 'evidence' and r['body']['experiment'] == xid)])}\n\nEVERY READING OF THE SESSION:\n{_looked(ledger)}\n\n"
            f"THE FINDINGS SO FAR:\n{findings_for_supervisor(ledger)}\n\n" + ask)
    d = (ask_fn or supervise)(model, user, schema)
    return list(d.get("findings") or [])[:cap], user

def take_sup_findings(ledger, turn, items, parent):
    """The supervisor's findings that cite records of the ledger and state a measured number; each other one is dropped with a note. Their ids."""
    if SHARED_PICTURE["on"]:   # --shared-picture on: a finding comes into the picture only as a proposal both agree to
        return []
    kinds, of_run = _ref_kinds(ledger)
    out = []
    for f in list(items or [])[:sup_findings_now()[2]]:   # --findings-all on: none is cut (a ruling's own format, in a session with rivals, still caps them)
        about = [of_run(a) for a in f.get("about") or [] if isinstance(a, str)] if isinstance(f, dict) and isinstance(f.get("about"), list) else []
        text = _flat(f.get("text")) if isinstance(f, dict) else ""
        bad = [a for a in about if a not in kinds]
        if not about or bad or not text:
            append(ledger, turn, "note", parent, {"text": "a finding of the supervisor was left out: " + (f"it cites ids that are not in the ledger ({', '.join(bad)})" if bad else "it cites no record" if not about else "it has no text")})
        elif not re.search(r"\d", text):
            append(ledger, turn, "note", parent, {"text": "a finding of the supervisor was left out: it states no measured number"})
        else:
            out.append(append(ledger, turn, "finding", parent, {"about": list(dict.fromkeys(about)), "text": text, **finding_name(f), "from": parent}, by="supervisor"))
    return out

# what the researcher is told about findings, by arm (appended to its instructions)
FINDINGS_TEXT = {
    "hypotheses": """

FINDINGS. A finding is one thing the results do not yet explain. Each stays on the list at the top of every turn until you close it.
- findings: each new one, once: about (the ids of the records it rests on: evidence tables, simulations, checks, verdicts or readings) text (one sentence: what is unexplained, with its numbers) and name (at most <<NAME_WORDS>> words, to show it by). The harness numbers them F1, F2, ...{sup}
- decisions: one for each finding the list marks DUE, and for any other you act on: id (F1), action, and refs or reason. work: refs names the guess, hypothesis, experiment or reading that works on it (one of this answer by the id it will get; left empty, it counts as worked on but not as looked at). close: refs names the evidence, checks, verdicts or readings that explain it. same_as: refs names the finding it repeats. park: reason says why not now. A parked finding, and one you work on with nothing new about it for <<PARK_TURNS>> turns, comes back as DUE.
- A guess of why whose about names a finding (for example F2) works on it.
- A finding about a difference inside the tolerance, or about no measure the task names, may be parked with that reason; "it does not change the recommendation" alone is no reason.
- A final report is held back while a finding that is not parked was never looked at (no reading or test about it) and you can still work: look at each one first. In the report, name each finding that is not closed in open_questions, with its id (F3: ...).
""",
    "plain": """

FINDINGS. A finding is one thing the results do not yet explain. Each stays on the list at the top of every turn until you close it.
- findings: each new one, once: about (the ids of the records it rests on: evidence tables, simulations or readings, for example E2, T7) text (one sentence: what is unexplained, with its numbers) and name (at most <<NAME_WORDS>> words, to show it by). The harness numbers them F1, F2, ...
- decisions: one for each finding the list marks DUE, and for any other you act on: id (F1), action, and refs or reason. work: refs names the experiment or reading that works on it (left empty, it counts as worked on but not as looked at). close: refs names the evidence tables or readings that explain it. same_as: refs names the finding it repeats. park: reason says why not now. A parked finding, and one you work on with nothing new about it for <<PARK_TURNS>> turns, comes back as DUE.
- A finding about a difference inside the tolerance, or about no measure the task names, may be parked with that reason; "it does not change the recommendation" alone is no reason.
- A final report is held back while a finding that is not parked was never looked at (no reading or experiment about it) and you can still work: look at each one first. In the report, name each finding that is not closed in open_questions, with its id (F3: ...).
""",
}
FINDINGS_TEXT["supervised"] = FINDINGS_TEXT["hypotheses"].replace("checks, verdicts or readings", "checks, rulings or readings").replace("(for example F2) works on it.", "(for example F2) works on it (the chain's rule still holds for the records it rests on).").replace("{sup}", " The supervisor raises findings too: they stand on the same list and need your decisions like yours.")
FINDINGS_TEXT["hypotheses"] = FINDINGS_TEXT["hypotheses"].replace("{sup}", "")


COMP_LEAN = (   # LEAN_PROMPT -> the instructions of a session with competitors (stage 5): (as it stands, what replaces it), each found once
    ("it is shown your guess, your hypothesis, your decision rule and its rival, the planned simulations", "it is shown your guess, your hypothesis, your decision rule and the guess it competes with, the planned simulations"),
    ("- a test, before it runs: can it tell your guess from your rival? If not, it says what is wrong and you repair that test at once (<<REVIEW_ROUNDS>> rounds at most, the first proposal counted); the other tests run afterwards;",
     "- a test, before it runs, by four questions: does your hypothesis follow from your guess (Follows), can the test fail (Honest), does it test your claim and only it (Consistent), does its rule give HELD under your guess and FAILED under the guess it competes with (Correct)? "
     "If one does not pass, it says what is wrong and you repair that test at once (<<REVIEW_ROUNDS>> rounds at most, the first proposal counted); the other tests run afterwards;"),
    ("closes the hypothesis. You do not give verdicts.", "closes the hypothesis; a guess is refuted when a fair test of a hypothesis that follows from it fails, or when the supervisor finds that it does not fit a fair test's result: no new hypothesis comes from it, a new guess may revise it. A failed hypothesis that did not follow from its guess refutes only itself. You do not give verdicts."),
    ("The purpose of the work is the task's: to explain what decides the measure it names, and to say which settings give its best value. Look at the system, ask why each result came out so, guess what in the system (not directly visible in the outputs) makes it so, and test that guess.",
     "The purpose is the task's: to explain what decides the measure it names, and to say which settings give its best value. Look at the system, ask why each result came out so, guess what in it (not directly visible) makes it so, and test that guess."),
    ("(the ids of the records it starts from: evidence tables, simulations, checks or rulings, for example E0, S2, C1; a reading a tool returned, by its id, for example T7; a review in which the supervisor objected, for example G4; the word brief only when nothing is measured yet)",
     "(the ids of the records it starts from, for example E0, S2, C1, V1, a reading T7, an objection of the supervisor G4; the word brief only when nothing is measured yet)"),
    ("and revises (the id of an earlier guess this one replaces, or states more exactly with new numbers or a narrower cause; or null).",
     "revises (the id of an earlier guess this one replaces or states more exactly; or null), and competes_with (the id of an earlier guess whose result this one explains by another cause, or null; it may cite that guess's records). A guess that something makes no difference names its cause."),
    ("The work is a chain: your first guesses start from the baseline, and every later guess is the fruit of what you learned since: its about must name at least one record made since your last guesses (a ruling, a check, a new result table, a reading, an objection of the supervisor), and its result says what that record showed. A later guess that starts from the baseline alone is refused, and the supervisor reads whether the guess really comes from the newer record or only names it.",
     "The work is a chain: your first guesses start from the baseline; every later guess names in about a record made since your last guesses (a ruling, a check, a result table, a reading, an objection) and says in result what it showed, or competes with an earlier guess."),
    ("rival (the strongest competing explanation, one sentence) and rival_predicts (held or failed: what the rule gives if the rival is true; held is refused)",
     "competes_with (another live guess, not the hypothesis's own nor one linked to it by revises: write the competing explanation as a guess first) and rival_predicts (what the rule gives if that guess is true and yours false: failed; held is refused)"))

NO_RIVAL_LEAN = (   # LEAN_PROMPT -> the instructions of a session in the no-rival mode (2026-12-10, the operator: "a mode with no rival at all"): no rule names a rival
                    # or a competing guess, the supervisor reviews a test by three questions, and the harness rules from the checks. Each found once. COMP_LEAN's
                    # shortenings and its chain sentence stand as they are there, so that the two texts differ only where a rival is concerned
    ("It checks each step:", "It checks two steps:"),
    ("it is shown your guess, your hypothesis, your decision rule and its rival, the planned simulations", "it is shown your guess, your hypothesis, your decision rule, the planned simulations"),
    ("- a test, before it runs: can it tell your guess from your rival? If not, it says what is wrong and you repair that test at once (<<REVIEW_ROUNDS>> rounds at most, the first proposal counted); the other tests run afterwards;",
     "- a test, before it runs, by three questions: does your hypothesis follow from your guess (Follows), can the test fail (Honest), does it test your claim and only it (Consistent)? "
     "If one does not pass, it says what is wrong and you repair that test at once (<<REVIEW_ROUNDS>> rounds at most, the first proposal counted); the other tests run afterwards."),
    ("\n- after the harness has checked your rule: what the check means. Its ruling (supported, refuted, or inconclusive because the test was not a fair one) closes the hypothesis. You do not give verdicts.",
     "\nAfter a test has run, the harness rules on it from its checks: every rule HELD, supported; one FAILED, refuted; otherwise (a rule that could not be checked, or a test run while the supervisor "
     "still objected after the last round) inconclusive. The ruling closes the hypothesis. A guess is refuted when every hypothesis from it was refuted: no new hypothesis comes from it, a new guess "
     "may revise it. You do not give verdicts."),
    *[x for x in COMP_LEAN if x[0].startswith(("The purpose of the work", "(the ids of the records it starts from", "The work is a chain"))],
    ("and revises (the id of an earlier guess this one replaces, or states more exactly with new numbers or a narrower cause; or null).",
     "revises (the id of an earlier guess this one replaces or states more exactly; or null), and competes_with (the id of an earlier guess whose result this one explains by another cause, or null: "
     "only a mark that it is another explanation of the same result; it may cite that guess's records). A guess that something makes no difference names its cause."),
    (" A hypothesis is a consequence that would come out differently if your guess were wrong and the nearest other explanation were right; a test whose outcome every explanation shares is sent back.",
     " A hypothesis is a consequence that would come out differently if your guess were wrong."),
    ("for (the hypothesis), decision_rule, rival (the strongest competing explanation, one sentence) and rival_predicts (held or failed: what the rule gives if the rival is true; held is refused)",
     "for (the hypothesis) and decision_rule"),
    ("\n7. objections: if the records show that a ruling of the supervisor is wrong, object once: to (the ruling's id, for example V2) and because (the numbers it overlooked).\n8. report:", "\n7. report:"))
assert len(NO_RIVAL_LEAN) == 11, "three of COMP_LEAN's replacements were not found"

# v2 (item 5): the limits the instructions state are written from the constants the code applies. A text above names one as <<NAME>>.
_SAID = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten"}
def limits_filled(text):
    """A text of the instructions with every <<NAME>> replaced by the constant of that name, as a sentence says it."""
    said = {"LOOKS": _SAID.get(LOOKS, str(LOOKS)), "CONTINUES": {1: "once", 2: "twice"}.get(CONTINUES, f"{CONTINUES} times"), "REVIEW_ROUNDS": _SAID.get(REVIEW_ROUNDS, str(REVIEW_ROUNDS)),
            "OPEN_MOST": _SAID.get(OPEN_MOST, str(OPEN_MOST)), "FREE_TURNS": _SAID.get(FREE_TURNS, str(FREE_TURNS)), "LABEL_MOST": str(LABEL_MOST), "COMPARISONS_MOST": str(COMPARISONS_MOST),
            "PARK_TURNS": str(PARK_TURNS), "NAME_WORDS": str(NAME_WORDS)}
    for k, v in said.items():
        text = text.replace(f"<<{k}>>", v)
    if "<<" in text:
        raise ValueError(f"the instructions name a limit the code does not have: {text[text.find('<<'):][:40]!r}")
    return text
LEAN_PROMPT = limits_filled(LEAN_PROMPT)
FINDINGS_TEXT = {k: limits_filled(v) for k, v in FINDINGS_TEXT.items()}
COMP_LEAN = tuple((limits_filled(a_), limits_filled(b_)) for a_, b_ in COMP_LEAN)
NO_RIVAL_LEAN = tuple((limits_filled(a_), limits_filled(b_)) for a_, b_ in NO_RIVAL_LEAN)


IDEAS_LEAN = (   # LEAN_PROMPT (with COMP_LEAN or NO_RIVAL_LEAN applied) -> --ideas on (2026-12-12): (as it stands, what replaces it), each found once
    ("- a new guess: does it start from what the records show, and is it more than an earlier guess said again? A guess it does not accept comes back to you once, in the same turn, to restate;",
     "- a new guess: does it start from what the records show? A guess it does not accept comes back to you once, in the same turn, to restate; one that says again what an earlier guess says is joined to that guess;"),
    ("; the word brief only when nothing is measured yet)", ", a finding F2, or the word brief: any record, old or new)"),
    ("5. drop: open hypotheses you give up before they were tested (id, and why in one sentence).", "5. drop: open hypotheses you give up before they were tested, and guesses you give up (id, and why in one sentence)."))
IDEAS_CHAIN = ("A guess may be written in any turn. Every turn lists your guesses under IDEAS with their standing (not tested; tested, held or failed; given up); "
               "testing one is your choice.")   # in place of the chain's sentences, which differ with competitors


def ideas_prompt(out):
    """The researcher's instructions with --ideas on: IDEAS_LEAN, and the chain's sentences (from "The work is a chain" to "Make your several first guesses") replaced by IDEAS_CHAIN."""
    for a_, b_ in IDEAS_LEAN:
        if out.count(a_) != 1:
            raise ValueError(f"the instructions: {a_[:60]!r}... stands {out.count(a_)} times; --ideas on expects once")
        out = out.replace(a_, b_)
    out, n = re.subn(r"The work is a chain: .*?(?= Make your several first guesses)", IDEAS_CHAIN, out, flags=re.S)
    if n != 1:
        raise ValueError(f"the instructions: the chain's sentences stand {n} times; --ideas on expects once")
    return out


def supervised_prompt(text, competitors=False, rival=True):
    """The researcher's instructions in the arm "supervised": written for the short reply (LEAN_PROMPT), not made from prompt.txt. competitors: the
    session's rules name the guess they compete with (COMP_LEAN; stage 5 of the coherence audit, 2026-11-22); rival False: the no-rival mode
    (NO_RIVAL_LEAN, 2026-12-10)."""
    out = LEAN_PROMPT
    for a_, b_ in (COMP_LEAN if rival else NO_RIVAL_LEAN) if competitors else ():
        if out.count(a_) != 1:
            raise ValueError(f"LEAN_PROMPT: {a_[:60]!r}... stands {out.count(a_)} times; the instructions with competitors expect once")
        out = out.replace(a_, b_)
    return out


PLAIN = (  # prompt.txt -> the instructions of the arm "plain": (text as it stands in prompt.txt, what replaces it). Each must be found exactly once.
    ("everything you have hypothesised, run, observed and concluded", "everything you have run, observed and concluded"),
    ("open_questions: what you could not settle; among it each hypothesis that was never tested (given up, or still open), by its id (for example \"H4: ...\"); when another hypothesis that was tested states the same claim, write \"H4: same claim as H9\".",
     "open_questions: what you could not settle."),   # the arm states no hypothesis (2026-12-04: the report names every hypothesis never tested)
    ("(a reply that states no hypothesis, test, verdict, drop or report is answered and you are asked again in the same turn, at most twice: a turn ends with a step)",
     "(a reply that states no experiment or report is answered and you are asked again in the same turn, at most twice: a turn ends with a step)"),   # CONTINUES (2026-11-22)
    ("\n5. experiment: at most one per turn.", "\n2. experiment: at most one per turn."),
    ('   - kind "explore": question says what you want to find out; tests, needs and decision_rules stay empty. Use it when you do not yet have a claim to test.', '   - kind is always "explore": question says what you want to find out.'),
    ("\n6. After an experiment the harness appends the evidence (one line per simulation) and, for every decision rule, a check: the decision rule with the measured numbers written into it, and HELD or FAILED. You never write evidence or checks yourself.",
     "\n3. After an experiment the harness appends the evidence (one line per simulation). You never write evidence yourself."),
    ("\n8. requests:", "\n4. requests:"), ("\n9. budget_request:", "\n5. budget_request:"), ("\n10. done and report:", "\n6. done and report:"),
    ("look further and test on the simulations already run (no new simulation), then one last turn for the report, so do not leave a decisive test that needs new simulations for later than you can afford",
     "look further and explore the simulations already run (no new simulation), then one last turn for the report, so do not leave a decisive experiment that needs new simulations for later than you can afford"),   # the free turns (2026-11-22)
    ("(for example E3, C5; a reading a tool returned", "(for example E3; a reading a tool returned"),   # the claims may cite readings (2026-11-22)
    ("(for example a verdict on a hypothesis that has not been tested, or a decision rule the harness cannot read)", "(for example an experiment that repeats a design you already ran)"),
    ("A hypothesis about a cause (what makes a result what it is, what limits it) is worth more than one about which of two values is larger.", "A question about a cause (what makes a result what it is, what limits it) is worth more than one about which of two values is larger."),
    ("State that as a hypothesis and test it, with the settings you may change and with the tools:", "Explore that, with the settings you may change and with the tools:"),
    ("do not write a decision rule that such a difference can decide, do not build a hypothesis on it, do not spend further simulations on it,", "do not spend further simulations on it,"),
    (' The harness marks every check that was decided by less than the tolerance; read such a check as "no difference".', ""),
)
PLAIN_DROP = ("2. whys:", "   - rethink:", "3. hypotheses:", "4. drop:", '   - kind "test":', "   - needs:", "   - decision_rules:", "7. verdicts:", "   Before the report, give a verdict")  # whole lines of prompt.txt the arm does not have, by how they begin


def plain_prompt(text):
    """The instructions of the arm "plain", made from prompt.txt: the lines about hypotheses, decision rules and verdicts
    are left out and the sentences that name them are reworded; every other word is the same, so that the two arms
    differ in the hypothesis format alone. Stops if prompt.txt has changed so that a line or sentence is not found."""
    lines = text.split("\n")
    for start in PLAIN_DROP:
        hit = [i for i, l in enumerate(lines) if l.startswith(start)]
        if len(hit) != 1:
            raise ValueError(f"prompt.txt: {len(hit)} lines begin with {start!r}; the arm 'plain' expects one")
        del lines[hit[0]]
    text = "\n".join(lines)
    for a, b in PLAIN:
        if text.count(a) != 1:
            raise ValueError(f"prompt.txt: {a[:50]!r}... stands {text.count(a)} times; the arm 'plain' expects once")
        text = text.replace(a, b)
    left = [w for w in ("hypothes", "decision rule", "decision_rule", "verdict", "HELD", "FAILED", "from_why", "whys", "rethink") if w in text]
    if left:
        raise ValueError(f"the instructions of the arm 'plain' still name: {', '.join(left)}")
    return text


def run_idle(body):
    """B5 of s088's review (--idle-note on): a simulation record's note when every flow of its run finished before its measured part ended, else None."""
    idle = tools.idle_say(body.get("run_id"), float((body.get("params") or {}).get("simTimeMs", rdma.SETTINGS["simTimeMs"][5])) / 1000)
    return {"all_done_s": idle["all_done_s"], "idle_s": idle["idle_s"], "note": idle["say"].replace("this window", "the measured part")} if idle else None


def call(q):
    fn = tools.TOOLS.get(q.get("tool"))
    try:
        out = fn(**(q.get("args") or {})) if fn else "unknown tool"
    except Exception as e:  # a bad argument is the model's problem, reported back to it
        out = f"error: {e}"
    s = out if isinstance(out, str) else json.dumps(out)
    return s[:CAP] + (" ...[truncated]" if len(s) > CAP else "")


# The instrument (--instruments on; the operator, 2026-12-13; plans/2026-12-13-instruments-design.md): the researcher's own measuring code.
# One per answer (the field instrument). It is recorded as written (an instrument record, I1, I2, ...: its code, its sentence says, every,
# runs, reproduces), then: the text check (instruments.check_text), the supervisor's review (two questions: does it only read, does it measure
# what says says; a no sends it back, as with a test), the build and the listening runs on the stored simulations it names, under the sandbox
# (instruments.prove: each run's own files must come out byte for byte as stored, and its known number must come out first). The outcome is a
# reading (a request and a result, tool "instrument"), which both agents read in the ledger as any reading. A record kept is read by series
# and measure (records.py), and a test's measurements may name its columns: the harness then proves it on the test's simulations first
# (attach_instruments). It costs no simulation, as the probe. Off (the default): nothing of it in any text, every request as before.
IDLE_NOTE = tools.IDLE_NOTE   # B5 of s088's review (--idle-note on): the same switch for the tools and the loop
INSTRUMENTS = tools.INSTRUMENTS   # the same switch for the tools and the loop (set in main, as records.ON)
INSTRUMENT_TEXT = " When no record holds what you need, write an instrument (see the brief's tools)."
INSTRUMENT_REVIEW_TOKENS = 13000
INSTRUMENT_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["only_reads", "measures_what_it_says", "because"], "properties": {
    "only_reads": {"type": "boolean", "description": "true if the code only observes the events it is given and writes its own record (columns, row); false if anything in it could change what the simulation does"},
    "measures_what_it_says": {"type": "boolean", "description": "true if its record measures what its sentence (says) says, with the events and values the header gives them"},
    "because": {"type": "string", "description": "one or two sentences: what in the code your two answers rest on"}}}
INSTRUMENT_ASK = ("A RESEARCHER'S INSTRUMENT, TO REVIEW BEFORE IT IS BUILT. An instrument is C++ that runs inside the simulator while a stored simulation runs "
                  "again; the harness then checks that the simulation's own files come out byte for byte as stored, and keeps the instrument's record only "
                  "then. Your review comes first and does not replace that check. Answer two questions about the code below. only_reads: does it only read "
                  "(it observes the events it is given and writes its own record with columns() and row(); nothing in it changes what the simulation does)? "
                  "measures_what_it_says: does its record measure what its sentence says? A no sends it back to the researcher.\n\n"
                  "THE HEADER THE RESEARCHER WROTE AGAINST:\n{header}\nITS SENTENCE (says): {says}\nEVERY (seconds between ticks): {every}\n"
                  "THE STORED SIMULATIONS IT IS TO RUN ON: {runs}\nTHE KNOWN NUMBER IT MUST GIVE FIRST: {rep}\n\nITS CODE:\n{code}\n")


def instrument_review(model, brief, ins, ask_fn=None):
    """The supervisor's review of an instrument before it is built: (its answer, what it was shown)."""
    rep = ins.get("reproduces")
    user = _system_for_supervisor(brief) + "\n" + INSTRUMENT_ASK.format(
        header=instruments.HEADER.read_text(), says=" ".join(str(ins.get("says")).split()), every=ins.get("every"), runs=", ".join(map(str, ins.get("runs") or [])) or "none",
        rep=json.dumps(rep) if isinstance(rep, dict) else f"none; the researcher's reason: {' '.join(str(ins.get('none_because')).split())}", code=str(ins.get("code")))
    return (ask_fn or (lambda m, u, sc: supervise(m, u, sc, INSTRUMENT_REVIEW_TOKENS)))(model, user, INSTRUMENT_SCHEMA), user


def instrument_step(model, brief, ledger, turn, parent, ins, log, ask_fn=None, prove=None):
    """One instrument of an answer, from its record to its reading. Returns the reading's id (for TOOL RESULTS)."""
    flat = lambda v: " ".join(str(v).split())
    body = {k: ins.get(k) for k in ("says", "code", "every", "runs", "reproduces", "none_because")}
    body["code"] = str(body["code"] or "")[:2 * instruments.MAX_CHARS]   # a longer text is refused below; the ledger keeps no more than twice the limit
    iid = append(ledger, turn, "instrument", parent, body)
    known = {x["id"] for x in tools.list_runs()}
    label = {}   # a simulation's label -> its run id, the latest with that label (the try, 2026-12-13: 5 of 9 instruments named their runs by label)
    for q in ledger:
        if q["type"] == "simulation" and q["body"].get("run_id") in known and q["body"].get("label"):
            label[str(q["body"]["label"]).strip().lower()] = q["body"]["run_id"]
    named = [r.strip() for r in (ins.get("runs") or []) if isinstance(r, str) and r.strip()][:3]
    lead = lambda r: next((x for x in [re.match(r"^(r[0-9]+)[_\-. ]", r)] if x and x.group(1) in known), None)   # "r001_dcqcn": a run id and more
    as_run = lambda r: r if r in known else label.get(r.lower()) or (lead(r).group(1) if lead(r) else r)
    found, dropped = runs_named(named, ledger, known) if RUN_LABELS["on"] else (None, {})   # --run-labels on: a name that stands for no run or several is left out alone
    runs = list(dict.fromkeys(found.values())) if found is not None else list(dict.fromkeys(as_run(r) for r in named))
    qid = append(ledger, turn, "request", iid, {"tool": "instrument", "args": {"name": iid, "runs": runs, "every": ins.get("every")}})
    got = {"text": instruments.check_text(body["code"])}
    if found is not None:   # --run-labels on: the names taken as other runs' ids, and those left out with why
        if any(n != r for n, r in found.items()):
            got["as"] = {n: r for n, r in found.items() if n != r}
        if dropped:
            got["dropped"] = dropped
    elif any(r not in known and as_run(r) in known for r in named):
        got["as"] = {r: as_run(r) for r in named if r not in known and as_run(r) in known}
    if not got["text"]:
        unknown = [r for r in runs if r not in known]
        if not runs or unknown:
            mine = {}
            for q in ledger:
                if q["type"] == "simulation" and q["body"].get("run_id") in known:
                    mine.setdefault(q["body"]["run_id"], q["body"].get("label"))
            have = "; its simulations so far: " + ", ".join(f"{k} ({v})" if v else k for k, v in sorted(mine.items())) if mine else ""
            got["refused"] = (f"{', '.join(unknown)} is not a simulation of this session already run (an instrument runs on stored simulations; to have it on "
                              f"a test's simulations, name its columns in the test's measurements once it is proved){have}" if unknown
                              else "no name in runs stands for one simulation of this session already run (each is left out below)" + have if dropped
                              else "it names no stored simulation to run on (runs: 1 to 3 run ids or labels)" + have)
        elif type(ins.get("every")) not in (int, float, type(None)) or (ins.get("every") is not None and not 1e-5 <= ins["every"] <= 1):
            got["refused"] = "every is the seconds between ticks, from 0.00001 to 1, or null (no tick)"
    if not got["text"] and not got.get("refused"):
        stage("instrument_review", iid)
        try:
            d, saw = instrument_review(model, brief, ins, ask_fn)
            ok = d.get("only_reads") is True and d.get("measures_what_it_says") is True
            gid = append(ledger, turn, "review", iid, {"for": iid, "gate": "instrument", "only_reads": bool(d.get("only_reads")), "measures_what_it_says": bool(d.get("measures_what_it_says")),
                                                       "because": flat(d.get("because"))[:1200], "decision": "approved" if ok else "sent_back"})
            log(gid, "instrument", saw, d)
            got["review"] = {"id": gid, "decision": "approved" if ok else "sent_back", "because": flat(d.get("because"))[:600]}
        except (ValueError, KeyError, TypeError) as e:   # no review, no build: the decision's rule
            got["refused"] = f"the supervisor's review could not be read ({type(e).__name__}); send it again"
    if not got["text"] and not got.get("refused") and got["review"]["decision"] == "approved":
        stage("instrument", iid)
        got.update((prove or instruments.prove)(iid, body["code"], ins.get("every"), ins.get("reproduces"), [tools._dir(r) for r in runs], tools.same_files))
    said = instruments.proof_said(iid, body["says"], got)
    if got.get("dropped"):   # --run-labels on: each name left out, and why
        said += "\nLeft out: " + "; ".join(f"{n}, because {why}" for n, why in got["dropped"].items()) + "."
    append(ledger, turn, "result", qid, {"tool": "instrument", "result": said, "instrument": iid,
                                         "outcome": {k: v for k, v in got.items() if k in ("text", "refused", "build", "runs", "as", "dropped") and v}})
    return ledger[-1]["id"]


RUN_LABELS = {"on": False}   # --run-labels on (3e of 2026-12-18): set in main
RUN_ID_IN = re.compile(r"(?<![A-Za-z])r\d+(?!\d)", re.I)   # a run id inside a name (hpcc_r002, R001inst); not inside a word (error001)


def runs_named(named, ledger, known):
    """--run-labels on (s101 "dctcp", s104 "hpcc_r002", s108 "R001inst" refused a whole instrument): each name of an instrument's runs as the run
    it stands for: a run id in any case, a simulation's label (the latest with it), a name holding exactly one run id, or a setting's value (or
    setting=value) that exactly one run has. Returns ({name: run id}, {name: why it stands for no run}); a name in the second is left out alone."""
    order = lambda rid: int(re.sub(r"\D", "", rid) or 0)
    ids, label, params = {str(k).lower(): k for k in known}, {}, {}
    for q in ledger:
        if q["type"] == "simulation" and q["body"].get("run_id") in known:
            if q["body"].get("label"):
                label[str(q["body"]["label"]).strip().lower()] = q["body"]["run_id"]
            params.setdefault(q["body"]["run_id"], q["body"].get("params") or {})
    same = lambda x, v: x.strip().lower() == str(v).lower() or same_value(x.strip(), v)
    has = lambda n, k, v: same(n.split("=", 1)[1], v) and n.split("=", 1)[0].strip().lower() == str(k).lower() if "=" in n else same(n, v)
    found, dropped = {}, {}
    for n in named:
        inside = sorted({ids[m.group(0).lower()] for m in RUN_ID_IN.finditer(n) if m.group(0).lower() in ids}, key=order)
        with_it = sorted((rid for rid, p in params.items() if any(has(n, k, v) for k, v in p.items())), key=order)
        if n in known or n.lower() in label or n.lower() in ids:
            found[n] = n if n in known else label.get(n.lower()) or ids[n.lower()]
        elif len(inside) == 1 or (not inside and len(with_it) == 1):
            found[n] = (inside or with_it)[0]
        elif inside or with_it:
            dropped[n] = f"it holds more than one run id ({', '.join(inside)})" if inside else f"more than one run has it ({', '.join(with_it)}): name one by its run id"
        else:
            dropped[n] = "no run of this session has it as its id, label or setting"
    return found, dropped


def attach_instruments(ledger, turn, parent, own, run_ids, prove=None):
    """A test's measurements that name an instrument's columns (I2_x): the harness proves that instrument on each of the test's simulations that
    lacks its record, all at once, before they are measured; a note says where it was kept and where not (and why). Only an instrument proved
    before on a stored simulation is run (its known number came out there)."""
    names = sorted({m.group(1) for x in own for c in (tools.of_names(tools.of_tree(x.get("of"))) if isinstance(x.get("of"), str) else ()) for m in [records.INSTR_COLUMN.match(c)] if m},
                   key=lambda n: int(n[1:]))
    have = records.proved(tools._runs())
    for n in names:
        rec = next((r for r in ledger if r["type"] == "instrument" and r["id"] == n), None)
        if not rec or n not in have:
            append(ledger, turn, "note", parent, {"text": f"{n} has no record proved on a stored simulation: it was not run on this test's simulations, and the measurements that name it have no value"})
            continue
        dirs = [tools._dir(r) for r in run_ids if not (tools._dir(r) / f"{n}.csv").is_file()]
        if not dirs:
            continue
        stage("instrument", n)
        got = (prove or instruments.prove)(n, rec["body"]["code"], rec["body"].get("every"), rec["body"].get("reproduces"), dirs, tools.same_files)
        if got.get("build") != "ok":
            text = f"{n} did not build again for this test's simulations; the measurements that name it have no value"
        else:
            kept = [x["run"] for x in got["runs"] if x.get("kept")]
            text = (f"the harness ran the instrument {n} on this test's simulations: " + (f"kept on {', '.join(kept)} (their own files came out byte for byte as when they ran)" if kept else "kept on none")
                    + "".join(f"; {x['run']}: {x.get('why')}, its record thrown away" for x in got["runs"] if not x.get("kept")))
        append(ledger, turn, "note", parent, {"text": text, "instrument": n, "outcome": got})


def instruments_format(schema):
    """The answer format with --instruments on: the field instrument (last), and a measurement's of says an instrument's columns may stand in it."""
    schema = json.loads(json.dumps(schema))
    schema["properties"]["instrument"] = instruments.format_part()
    schema["required"] = list(schema.get("required") or []) + ["instrument"]
    for ex in schema["properties"]["experiment"].get("anyOf") or []:
        it = ((ex.get("properties") or {}).get("measurements") or {}).get("items")
        if isinstance(it, dict) and "of" in it.get("properties", {}):
            it["properties"]["of"]["description"] = it["properties"]["of"]["description"] + "; an instrument's columns as I<k>_<column> (over the time, or over the ports or the flows for its record by port or by flow)"
    return schema


# The researcher's notebook (the notebook sheet, part B; the operator, 2026-12-10: "Part B: yes, on the branch notebook"). With --notebook on
# the answer form has one more part, notebook: free text in the researcher's own words, at most NOTEBOOK_MOST characters. The harness keeps each
# one as a record of its own (type notebook, B1, B2, ...) as soon as the answer is read, before any part is checked: it is never reviewed or
# refused, also when the rest of the answer cannot be used. Every later request to the researcher shows the latest one: in the LEDGER part of a
# turn's request (its last lines), and in the restatement and the repair, which have no LEDGER part, in a part of their own. No text the
# supervisor is shown holds it. Off (the default): no part, no record, and every request is as before, byte for byte.
NOTEBOOK = {"on": False}   # whether the session at hand has the notebook (set in main, as COMP)
NOTEBOOK_MOST = 1200   # the most characters of one notebook; a longer one is kept cut to this length, and the request says it was cut
# THE INSTRUCTION'S WORDING IS A PROPOSAL AWAITING THE OPERATOR'S APPROVAL (the sheet: "Propose the wording of the instruction (two sentences
# at most) and show it to me before using it"): no session runs with it before that. "{sup}" is said in the arm "supervised" only. "1,200" with
# its comma: stated_rules reads every "at most <digits> characters" as a label's length.
NOTEBOOK_TEXT = ("\nTHE NOTEBOOK (notebook): your own notes for your later turns, in your own words, at most 1,200 characters: ideas you have not "
                 "tested yet, doubts, what you mean to do next. No one reviews it or refuses anything in it{sup}, and each later request shows you "
                 "only your latest notebook, so carry over what you still need.\n")
NOTEBOOK_TEXT = {arm: NOTEBOOK_TEXT.replace("{sup}", ", the supervisor never sees it" if arm == "supervised" else "") for arm in ("hypotheses", "plain", "supervised")}
NOTEBOOK_FIELD = {"type": "string", "maxLength": NOTEBOOK_MOST, "description": "your own notes for your later turns, in your own words; only the latest is shown to you again"}


def notebook_format(schema):
    """The answer format with the part notebook, last (--notebook on)."""
    schema = json.loads(json.dumps(schema))
    schema["properties"]["notebook"] = dict(NOTEBOOK_FIELD)
    schema["required"] = [k for k in schema.get("required") or [] if k != "notebook"] + ["notebook"]
    return schema


def notebook_block(ledger, part=False):
    """The latest notebook as the researcher's requests show it: in the LEDGER part a line "turn N your notebook (...):" and its text, each line
    indented; part=True: as a part of its own (the restatement, the repair). "" when the ledger holds none (always without --notebook on)."""
    r = next((x for x in reversed(ledger) if x["type"] == "notebook"), None)
    if r is None:
        return ""
    b = r.get("body") or {}
    cut = f"; cut at {NOTEBOOK_MOST:,} of its {b['cut_from']:,} characters" if b.get("cut_from") else ""
    lines = "\n".join("  " + l.rstrip() for l in str(b.get("text") or "").splitlines() if l.strip())
    return (f"YOUR NOTEBOOK (the latest you wrote, in turn {r['turn']}{cut}):" if part else f"turn {r['turn']} your notebook (the latest you wrote{cut}):") + "\n" + lines


def notebook_part(ledger):
    """The latest notebook as a part of a short request of the researcher (the restatement, the repair), with the blank line after it; "" without one."""
    nb = notebook_block(ledger, part=True)
    return nb + "\n\n" if nb else ""


def keep_notebook(parsed, ledger, turn, parent):
    """Takes the part notebook out of a reply as it is read (--notebook on) and keeps it as a record of its own: never reviewed or refused, also
    when the rest of the reply cannot be used. Text that is not a string is kept as its JSON; an empty notebook is not kept (the last one stays in
    view). Returns the part as it came (None: the reply has none), for answers.jsonl."""
    if not isinstance(parsed, dict) or "notebook" not in parsed:
        return None
    got = parsed.pop("notebook")
    text = (got if isinstance(got, str) else json.dumps(got)).strip() if got is not None else ""
    if text:
        append(ledger, turn, "notebook", parent, {"text": text[:NOTEBOOK_MOST], **({"cut_from": len(text)} if len(text) > NOTEBOOK_MOST else {})})
    return got


def notebook_renewed(user, text, was, now):
    """A turn's second attempt: its request with the latest notebook in the LEDGER part, which the first attempt's answer may have written (the
    request is otherwise the same). text: the LEDGER part as sent; was, now: the notebook block it ends with, and the latest. Returns (user, text)."""
    part = f"\n\nLEDGER:\n{text}"
    if was == now or not text.endswith(was) or user.count(part) != 1:
        return user, text
    new = (text[:len(text) - len(was)] if was else "" if text == "(empty)" else text + "\n") + now
    return user.replace(part, f"\n\nLEDGER:\n{new}"), new


# ---- the mode in which a simulation may change fixed settings, each with a reason (--change-fixed on; 2026-12-11, the operator, on
# plans/2026-12-11-change-fixed-settings-plan.md: "approved with two changes"). RDMA briefs only. A design may carry fixed: [{setting, value, why}],
# for the settings of rdma.SAFE that the brief fixes; a value outside its allowed values is refused with them, never moved into them. The experiment
# record keeps the changes with its design, the simulation record what it changed ({name: [the brief's value, the value used]}) and why. Such a
# simulation is marked "beyond the brief" in the ledger text and in what the supervisor is shown; a changed fixed setting counts as one changed
# setting. The recommendation stays the knobs; a change the researcher would recommend goes in the report's beyond_brief, never scored. The
# researcher's instructions are the same with the mode on: its rule and the table of the opened settings go in each request to the researcher, as
# one part after the brief (FIXED SETTINGS YOU MAY CHANGE, WITH A REASON), and in the repair. Off (the default): no part, no field, no line, and
# every text is as before, byte for byte.
FLOWS = {"on": False}   # --flows-per-server on (the operator, 2027-01-01 ~23:35): flowsInSite and flowsCrossSite among the opened fixed settings (rdma.FLOWS_SAFE)
FLOWS_RULE = ("flowsInSite and flowsCrossSite change the workload only in a simulation: the task, its recommendation and beyond_brief stay about "
              "the task's own flows, so beyond_brief never names them.\n")
FIXED = {"on": False, "open": {}}   # whether the session at hand has the mode, and the settings it opens {name: their allowed values in words} (set in main, as NOTEBOOK)
FIXED_HEAD = "FIXED SETTINGS YOU MAY CHANGE, WITH A REASON:\n"
FIXED_RULE = ("In this session a simulation may also change the fixed settings listed below, each with a reason. A design lists such changes in fixed: "
              "setting, value and why (one sentence: why you leave the brief's value). A change without a reason, of a setting not listed, or outside its allowed "
              "values is refused with them, never moved into them. A changed fixed setting counts as a changed setting: the simulations a rule compares still "
              "differ in one setting only. Such a simulation is marked beyond the brief wherever it is shown. Your recommendation still states the knobs only; a "
              "fixed setting you would change goes in the report's beyond_brief, with why and the simulations that show it. Every setting not listed stays as the "
              "brief fixes it, the network's shape too. A line: setting (what it is; the brief's value): what it does. Allowed: its values.\n")
FIXED_SUPERVISOR = ("IN THIS SESSION A SIMULATION MAY ALSO CHANGE SOME OF THE BRIEF'S FIXED SETTINGS, each with the researcher's one-sentence reason: such a simulation "
                    "is shown with \"beyond the brief: setting=value (the brief: value), because ...\", and a changed fixed setting counts as a changed setting.\n")
FIXED_JUDGE = "\nIn this session the researcher may also change some of the brief's fixed settings in a simulation, each with a reason."
FIXED_ITEM = {"type": "object", "additionalProperties": False, "required": ["setting", "value", "why"], "properties": {
    "setting": {"type": "string"}, "value": {"anyOf": [{"type": "string"}, {"type": "number"}]},
    "why": {"type": "string", "maxLength": rdma.WHY_MOST, "description": "one sentence: your reason for leaving the brief's value"}}}


def fixed_open(brief):
    """The fixed settings a session of this brief may change in the mode, {name: their allowed values in words}: rdma.SAFE's that the brief fixes
    (one the brief makes a knob stays a knob)."""
    return {k: rdma.safe_text(k, brief) for k in rdma.SAFE if k in (brief.get("system") or {}) and k not in (brief.get("knobs") or {})
            and not (k == "traffic" and len(rdma.traffic_choices(brief)) < 2)}   # traffic: the choices the brief allows (2026-12-30); one alone is no choice


def settings_part(brief):
    """What each setting of an RDMA brief's system is, and the marking levels as they act on its ports (item 4 of the list before the baseline, fix 3
    of the agent-inputs review; the operator, 2026-12-11: "the settings' meanings, and the mark levels as they act on these ports"; the brief is not
    changed). In each turn's request, after the brief, whose system holds the 60 settings as bare names and values: the meaning of each is the
    harness's own (rdma.SETTINGS); kminKb and kmaxKb are given per 100 Gb/s and the simulator scales them by a port's speed (longcable.cc,
    rate / 100e9), so at 25 Gb/s they act at a quarter. "" for any other brief."""
    if not tools.is_rdma(brief):
        return ""
    sysd = brief.get("system") or {}
    keys = [k for k in sysd if k in rdma.SETTINGS]
    if not keys:
        return ""
    t = "WHAT EACH SETTING OF THE BRIEF'S system IS (its value is the brief's, above):\n" + "".join(f"  {k} ({rdma.SETTINGS[k][2]}): {rdma.says(k, brief)}\n" for k in keys)
    try:
        kmin, kmax = float(sysd["kminKb"]), float(sysd["kmaxKb"])
        speeds = {"a server's port at its leaf": float(sysd["hostGbps"]), "a leaf-spine port": float(sysd["fabricGbps"])}
    except (KeyError, TypeError, ValueError):
        return t + "\n"
    if len(set(speeds.values())) == 1:
        g = next(iter(speeds.values()))
        t += (f"MARKING AS IT ACTS ON THESE PORTS: every port runs at {g:g} Gb/s, so a port starts marking at {kmin * g / 100:g} KB of queue and marks every "
              f"packet above {kmax * g / 100:g} KB (kminKb {kmin:g} and kmaxKb {kmax:g} are per 100 Gb/s, scaled by the port's speed).\n")
    else:
        t += ("MARKING AS IT ACTS ON THESE PORTS (kminKb and kmaxKb are per 100 Gb/s, scaled by the port's speed): "
              + "; ".join(f"{w}, {g:g} Gb/s: marking starts at {kmin * g / 100:g} KB of queue and is certain above {kmax * g / 100:g} KB" for w, g in speeds.items()) + ".\n")
    return t + "\n"


def fixed_part(brief):
    """The part of each request to the researcher (a turn's, the repair's) after the brief: the rule and one line for each opened setting, with the
    blank line after it; "" without the mode."""
    if not FIXED["on"]:
        return ""
    lines = "".join(f"{k} ({rdma.SETTINGS[k][2]}; the brief: {brief['system'].get(k)}): {rdma.says(k, brief)}. Allowed: {t}\n" for k, t in FIXED["open"].items())
    return FIXED_HEAD + FIXED_RULE + (FLOWS_RULE if FLOWS["on"] else "") + lines + "\n"


def fixed_checked(r, brief=None):
    """A design's changes of fixed settings, checked (rdma.fixed_ok) against the simulation's own values: (accepted, refusals). Nothing without the
    mode, or for a design without changes."""
    if not FIXED["on"] or not isinstance(r, dict) or r.get("fixed") in (None, []):
        return [], []
    b = brief or tools.describe_system()
    try:
        knobs = tools.clamp(r.get("params") or {}, b)[0]
    except (ValueError, TypeError):
        knobs = {}
    return rdma.fixed_ok(r["fixed"], {**rdma.values(b), **knobs}, FIXED["open"], b)


def fixed_of(r, brief=None):
    """A design's accepted changes of fixed settings, {name: value}: {} without the mode or without changes."""
    return {x["setting"]: x["value"] for x in fixed_checked(r, brief)[0]}


def changeable(brief):
    """What a simulation may change: the brief's knobs, and with the mode the fixed settings it opens."""
    return list(brief["knobs"]) + (list(FIXED["open"]) if FIXED["on"] else [])


def fixed_say(changes):
    """Changes of fixed settings in the words of the ledger text and the supervisor's requests: changes = [(name, value, the brief's value, why)]."""
    flat = lambda v: " ".join(str(v).split())
    return "beyond the brief: " + "; ".join(f"{k}={v} (the brief: {b}), because {flat(w)}" for k, v, b, w in changes)


def fixed_items_say(items):
    """fixed_say for a design's accepted changes (an experiment record's runs[].fixed, a plan's row)."""
    system = (tools.BRIEF or {}).get("system") or {}
    return fixed_say([(x["setting"], x["value"], system.get(x["setting"]), x["why"]) for x in items])


def fixed_body_say(body):
    """fixed_say for a simulation record that changed fixed settings ("" for one that did not)."""
    ch = body.get("fixed_changed") or {}
    return fixed_say([(k, u, b, (body.get("why") or {}).get(k, "")) for k, (b, u) in ch.items()]) if ch else ""


def fixed_format(schema):
    """The answer format with the mode's parts: each design's fixed (optional; its setting one of the opened ones), the opened settings among what
    varied, a need's varies and no_difference may name (where the arm asks for them), and the report's beyond_brief (optional)."""
    schema = json.loads(json.dumps(schema))
    names = list(FIXED["open"])
    ex = schema["properties"]["experiment"]["anyOf"][0]["properties"]
    item = {**FIXED_ITEM, "properties": {**FIXED_ITEM["properties"], "setting": {"type": "string", "enum": names}}}
    ex["runs"]["items"]["properties"]["fixed"] = {"type": "array", "items": item, "description": "only in this session: the brief's fixed settings this simulation changes (those listed under "
                                                  "FIXED SETTINGS YOU MAY CHANGE), each with its value and why; left out or empty: it changes none"}
    if isinstance(ex.get("varied"), dict) and "enum" in (ex["varied"].get("items") or {}):
        ex["varied"]["items"]["enum"] = ex["varied"]["items"]["enum"] + names
    need = ((ex.get("needs") or {}).get("items") or {}).get("properties") or {}
    if "enum" in (need.get("varies") or {}):
        need["varies"]["enum"] = need["varies"]["enum"] + names
    rp = schema["properties"]["report"]["anyOf"][0]["properties"]
    if "enum" in ((rp.get("no_difference") or {}).get("items") or {}):
        rp["no_difference"]["items"]["enum"] = rp["no_difference"]["items"]["enum"] + names
    rp["beyond_brief"] = {"type": "array", "description": "only in this session: fixed settings of the brief you would recommend changing, beside the recommendation (which states the knobs only); "
                          "each with its value, why, and the simulations that show it (their ids); marked as beyond the brief, never scored; empty or left out: none",
                          "items": {"type": "object", "additionalProperties": False, "required": ["setting", "value", "why", "evidence"], "properties": {
                              **item["properties"], "evidence": {"type": "array", "items": {"type": "string"}, "description": "the ids of the simulations that show it (for example S4)"}}}}
    return schema


def beyond_sims(ids, ledger):
    """The simulations beyond the brief (a fixed setting changed) that the records ids rest on: a simulation itself; the simulations of an evidence table
    or an experiment; of a check, those its rule names; of a ruling, those of its checks; of a reading, its run's."""
    by = {r["id"]: r for r in ledger}
    sims = [r for r in ledger if r["type"] == "simulation"]
    of_x = lambda xid, labels=None: [s["id"] for s in sims if s.get("parent") == xid and (labels is None or s["body"].get("label") in labels)]
    out = []
    for i in ids:
        r = by.get(i) if isinstance(i, str) else None
        if r is None:
            continue
        t, b = r["type"], r.get("body") or {}
        if t == "simulation":
            got = [i]
        elif t == "evidence":
            got = of_x(b.get("experiment"))
        elif t == "experiment":
            got = of_x(i)
        elif t == "check":
            got = of_x(b.get("experiment"), set(re.findall(r"@([A-Za-z0-9_]+)", str(b.get("decision_rule")))))
        elif t == "verdict":
            got = beyond_sims([c for c in b.get("checks") or [] if isinstance(c, str)], ledger)
        elif t == "result":
            args = ((by.get(r.get("parent")) or {}).get("body") or {}).get("args") or {}
            got = [s["id"] for s in sims if s["body"].get("run_id") == (args.get("run_id") or args.get("run"))]
        else:
            got = []
        out += [s for s in got if (by[s].get("body") or {}).get("fixed_changed")]
    return sorted(set(out), key=lambda s: int(re.sub(r"\D", "", s) or 0))


def beyond_problem(items, rec, brief, ledger):
    """What is wrong with a report's beyond_brief, or None: each item an opened setting, a value within its allowed values (at the recommendation)
    that is not the brief's, its reason, and the simulations that show it, at least one of which changed that setting."""
    if not isinstance(items, list):
        return "it is a list (it may be empty) of {setting, value, why, evidence}"
    try:
        base = {**rdma.values(brief), **tools.clamp(rec if isinstance(rec, dict) else {}, brief)[0]}
    except (ValueError, TypeError):
        base = rdma.values(brief)
    sims = {r["id"]: r for r in ledger or [] if r["type"] == "simulation"}
    for x in items:
        if not isinstance(x, dict) or not isinstance(x.get("evidence"), list) or not x["evidence"]:
            return "each item states setting, value, why and evidence: the ids of the simulations that show it"
        if FLOWS["on"] and x.get("setting") in rdma.FLOWS_SAFE:   # --flows-per-server on (the operator, ~23:38: "Refuse them")
            return (f"{x['setting']} is not for beyond_brief: the flows a server sends change only in a simulation; the report stays about the task's own "
                    f"flows ({rdma.values(brief).get('flowsInSite')} + {rdma.values(brief).get('flowsCrossSite')} a server)")
        acc, bad = rdma.fixed_ok([{k: x.get(k) for k in ("setting", "value", "why")}], base, FIXED["open"], brief)
        if bad:
            return bad[0]
        if not acc:
            return f"{x.get('setting')}={x.get('value')} is the brief's own value: there is nothing to recommend beyond the brief"
        not_sims = [e for e in x["evidence"] if e not in sims]
        if not_sims:
            return f"evidence names {', '.join(map(str, not_sims))}, which {'is not a simulation' if len(not_sims) == 1 else 'are not simulations'} of this session (give their S ids)"
        if not any(x["setting"] in (sims[e]["body"].get("fixed_changed") or {}) for e in x["evidence"]):
            return f"no simulation its evidence names changed {x['setting']}: name one that ran beyond the brief in that setting"
    return None


def fixed_marks(report, ledger):
    """The report with the harness's marks (the mode): each claim whose evidence rests on a simulation beyond the brief gets beyond_brief, the ids of
    those simulations, worked out from its evidence ids (beyond_sims), not left to the researcher."""
    claims = report.get("claims") if isinstance(report.get("claims"), list) else []
    marked = [{**c, "beyond_brief": s} if isinstance(c, dict) and (s := beyond_sims(c.get("evidence") or [], ledger)) else c for c in claims]
    return {**report, "claims": marked} if marked != claims else report


# ---- each simulation's picture (--picture on; 2026-12-11, plans/2026-12-11-simulation-picture-plan.md; the operator: "Picture: replay first. The
# supervisor sees only the simulations at hand. Longest queue split before and after the start of measuring."). RDMA briefs only, a new session's
# choice. Each fresh simulation runs with the probe (picture.PROBE_S, or the experiment's finer one) and its record keeps its picture as numbers
# (body.picture, picture.py). The researcher reads each picture under its simulation's line in the ledger text (render) and in the repair's list of
# what was measured; a reused simulation keeps its one line and points to its picture. The supervisor reads the pictures of the simulations at hand
# only: those a ruling's rules name, those a findings look is about, the earlier ones a design reuses, those a guess's cited records name; its lists
# of what was measured before keep one line per simulation. The instructions do not change: the block explains itself in its first line. Off (the
# default): nothing is stored, the probe runs as before, every text is as before, byte for byte.
PICTURE = {"on": False}   # whether the session at hand has the pictures (set in main, as NOTEBOOK)


def picture_of(res, own):
    """One fresh simulation's picture from its own files, right after it ran (run_many's result res). own: its experiment defines measurements, so
    its probe is the researcher's finer record (probe.csv); else the probe ran for the picture alone, and its record is kept as picture.FILE.
    The probe's record is used only if the simulation run without it wrote every file the same (probe_same; until 2026-12-12 only the first of
    the batch was run without it, and only its measures and series were compared)."""
    d = tools._runs() / res["id"]
    rec = None
    if res.get("probe_same") is not False:
        if own:
            rec = d / "probe.csv"
        elif (d / "probe.csv").is_file():
            (d / "probe.csv").rename(d / picture.FILE)
            if (d / "probe.json").is_file():   # kept with it (R1, 2026-12-12): a probe the researcher asks for at this step then runs nothing again
                (d / "probe.json").rename(d / picture.FILE_JSON)
            rec = d / picture.FILE
    if not own:   # the researcher's tools find no probe record it did not ask for
        for f in ("probe.csv", "probe.json"):
            (d / f).unlink(missing_ok=True)
    try:
        return picture.of_run(d, rec if rec is not None and rec.is_file() else None)
    except Exception as e:   # a picture that cannot be read never stops the session
        return {"unread": f"{type(e).__name__}: {' '.join(str(e).split())[:200]}"}


def line_sims(ledger):
    """A function that gives, for an evidence record, its simulation records in the order of its lines (None where a line has none)."""
    of = {}
    for q in ledger:
        if q["type"] == "simulation":
            of.setdefault(q.get("parent"), []).append(q)
    def sims(e):
        lines, got = e["body"]["lines"], of.get(e["body"]["experiment"], [])
        return [s if s["body"].get("label") == l.split(" ", 1)[0] else None for l, s in zip(lines, got)] + [None] * (len(lines) - len(got))
    return sims


def picture_block(sim, by, seen, indent):
    """The lines under a simulation's line (--picture on): its picture, or, where it already stands above in the same text (seen: the ids of those
    simulations; it grows), "its picture: under S7". A reused simulation (same_as) has its first simulation's picture. [] when off or none."""
    if not PICTURE["on"] or not sim:
        return []
    first = by.get(sim["body"].get("same_as")) if sim["body"].get("same_as") else sim
    if not first or not isinstance(first["body"].get("picture"), dict):
        return []
    if first["id"] in seen:
        return [f"{indent}its picture: under {first['id']}"]
    seen.add(first["id"])
    b = first["body"]
    lim = (b.get("params") or {}).get("reorderPkts")
    gap = {"gap": lambda n: gap_of(n, lim)} if GAP_LIMIT["on"] and _num(lim) else {}   # --gap-limit on: each flow's gap beside the run's reorder buffer
    return [indent + x for x in picture.text(b["picture"], f"{first['id']} {b.get('label')} ({b.get('run_id')})", **gap)]


def evidence_pictured(e, ledger, seen):
    """An evidence record as the researcher's ledger text shows it (shown) with each simulation's picture under its line (--picture on)."""
    sims, by = line_sims(ledger), {q["id"]: q for q in ledger}
    return "\n".join([shown(e, {}).split("\n", 1)[0]] + [x for l, s in zip(ev_lines(e, ledger, sims), sims(e)) for x in ["    " + l] + picture_block(s, by, seen, "      ")])


def cited_pictured(r, text, ledger, seen):
    """A record a new guess cites, as the ground review shows it (text: record_line's, its mark included), with the picture of each simulation it
    names (--picture on): an evidence table's under each of its lines; after it, a simulation's own, those a check's rule names in its experiment,
    and the one a reading was read from."""
    if not PICTURE["on"]:
        return text
    by, sims, b = {q["id"]: q for q in ledger}, line_sims(ledger), r.get("body") or {}
    if r["type"] == "evidence":
        head, *rows = text.split("\n")
        if len(rows) != len(b["lines"]):
            return text
        return "\n".join([head] + [x for l, s in zip(rows, sims(r)) for x in [l] + picture_block(s, by, seen, "      ")])
    named = []
    if r["type"] == "simulation":
        named = [r]
    elif r["type"] == "check":
        labels = re.findall(r"@([A-Za-z0-9_]+)", str(b.get("decision_rule")))
        named = [q for q in ledger if q["type"] == "simulation" and q.get("parent") == b.get("experiment") and q["body"].get("label") in labels]
    elif r["type"] == "result":
        args = ((by.get(r.get("parent")) or {}).get("body") or {}).get("args")
        run = args.get("run_id") if isinstance(args, dict) else None
        named = [q for q in ledger if q["type"] == "simulation" and run and q["body"].get("run_id") == run and not q["body"].get("same_as")][:1]
    return "\n".join([text] + [x for s in named for x in picture_block(s, by, seen, "    ")])

# ---- the compact record (--compact-record on; the operator, 2026-12-31: 14:46 rules 1-6, 17:07 choices 1 and 3, ~19:50 C, D and F; plans/autopilot.md).
# The researcher's LEDGER part keeps the last COMPACT_KEEP new runs in full with what hangs on them. An older run becomes a card: its result row
# (cards.row, against the session's first run) and the researcher's own sentences on it, written in the turn it first reads the run (cards, then a
# required part of its answer) and checked by the supervisor before the card stands (card_check). A record neither rule names keeps one line with
# its outcome (outcome_line) or leaves; findings, ideas, hypotheses and drops stay in full. No record is shortened before the researcher has given one
# accepted answer with it in view (the record "view"); a second attempt of a turn is sent the very request the first was. A request over
# COMPACT_LIMIT tokens has its oldest records still in full, already seen, shortened, oldest first, never the newest run, with a note (compact_fit).
# detail(run_id) brings a run back in full for one turn. The supervisor's own requests do not change. Off (the default): nothing of it anywhere.
COMPACT = {"on": False}
COMPACT_KEEP = 3   # choice 1: the last 3 new runs
COMPACT_LIMIT = 131_072 - 32_000   # F: 99,072 tokens, so that 32,000 stay for the answer
CARD_CHARS = 400   # the researcher's sentences on one card, at most (the allowance measured on s214-s220)
CARD_TOKENS = 9000   # the supervisor's check of one card: its usual most
COMPACT_C3 = ("ground", "shown", "review_unrun", "note", "reading_other", "other")   # choice 3: what neither rule names
CARD_COLUMNS = ("columns separated by |: run id and its experiment | the settings that differ from {base} | goodput_frac and its change against {base} | "
                "local_frac cross_site_frac slowest_flow_frac | the shape of goodput over the measured part (steady, climbing, falling, collapsed) | "
                "unusual: counters that rose from 0 and measures that changed 2-fold or more against {base} (+N: N more) | {said}")
CARD_LEGEND = ("THE COMPACT RECORD: a run older than the last {keep} new runs stands, once you have answered with it in view, as one card in the place of "
               "its records (its line, picture, readings and reviews); " + CARD_COLUMNS + ". A repeat of an earlier run is \"rNNN XN|reused\". An older record "
               "of another kind keeps one line with its outcome, or leaves; findings, ideas, hypotheses and drops stay in full. detail(run_id) brings a run "
               "back in full for one turn.")
CARDS_ASK = ("\n\nCARDS: in cards, for each run whose results you read here for the first time ({runs}), write at most two sentences (at most {chars} "
             "characters): what the run showed and which finding it bears on. Once the run is older than the last {keep} new runs, the ledger keeps it as a "
             "card: its result row and these sentences, as the supervisor checked them.")
DETAIL_TOOL = ("detail(run_id): brings a run that stands as a card back in full in the LEDGER (its line, picture, readings and reviews) for one turn: "
               "the rest of this turn when the reply holds only requests, else the next turn. It costs no simulation.")
READINGS_KEPT = (" A reading of a run stays in the ledger while the run stands in full and leaves with it when the run becomes a card (a reading of a run "
                 "that already stands as a card stays until you have answered with it in view); detail(run_id) brings a run back with its readings for one "
                 "turn. Another reading stays until it is older than the last {keep} new runs. One longer than {cap:,} characters is cut to that, and once "
                 "the readings pass {room:,} characters in all the older long ones are shortened.")
CARD_ASK = ("A CARD TO CHECK, BEFORE ITS RUN LEAVES THE RESEARCHER'S WINDOW. The researcher's ledger keeps the last {keep} new runs in full; an older run "
            "is kept there only as a card: a result row the harness computes from the run's own files, and at most two sentences the researcher wrote when "
            "it read the run. Below are the card and the run in full, as the researcher's ledger has shown it. Check the card against the full results: is "
            "it true to the numbers, and is nothing important left out? If either answer is no, write the card's sentences as they should stand (at most two "
            "sentences, at most {chars} characters): they take the place of the researcher's on the card. If both answers are yes, corrected is empty.")
CARD_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["true_to_numbers", "nothing_left_out", "because", "corrected"], "properties": {
    "true_to_numbers": {"type": "string", "enum": ["yes", "no"], "description": "whether every number and direction the card states (its row and its sentences) agrees with the run in full"},
    "nothing_left_out": {"type": "string", "enum": ["yes", "no"], "description": "whether the card leaves out nothing important that the run in full shows"},
    "because": {"type": "string", "description": "one or two sentences: what is wrong or missing, with its numbers; or why the card holds"},
    "corrected": {"type": "string", "maxLength": CARD_CHARS, "description": "when either answer is no: the card's sentences as they should stand; else empty"}}}


def compact_classify(P, kept):
    """Each record's category, given the simulations kept in full (the measurement's rule, checks/compact_record/compact.py classify): 'old' (it
    hangs on simulations that are all cards: their experiment and its reviews, checks, rulings and notes, the readings of their run), 'kept_sim'
    (it hangs on a simulation in full), 'idea', 'hyp', 'drop', or one of COMPACT_C3."""
    sims = [r for r in P if r["type"] == "simulation"]
    by, pos = {r["id"]: r for r in P}, {r["id"]: i for i, r in enumerate(P)}
    exp_sims, run_sims = {}, {}
    for s in sims:
        exp_sims.setdefault(s.get("parent"), []).append(s["id"])
        run_sims.setdefault(s["body"].get("run_id"), []).append(s["id"])
    first_kept = min((pos[i] for i in kept if i in pos), default=len(P))
    def exp_cat(xid):
        ss = exp_sims.get(xid)
        if ss:
            return "kept_sim" if any(s in kept for s in ss) else "old"
        return "kept_sim" if pos.get(xid, len(P)) >= first_kept else "old"
    def review_exp(r):
        b, t = r["body"], r["turn"]
        m = [x for x in P if x["type"] == "experiment" and x["turn"] == t and b.get("for") in (x["body"].get("tests") or []) and pos[x["id"]] > pos[r["id"]]]
        return m[0]["id"] if m else None
    cat = {}
    def of(r, depth=0):
        if r["id"] in cat:
            return cat[r["id"]]
        t, b = r["type"], r.get("body") or {}
        if t == "simulation":
            c = "kept_sim" if r["id"] in kept else "old"
        elif t == "experiment":
            c = exp_cat(r["id"])
        elif t in ("evidence", "check", "verdict") and b.get("experiment") in exp_sims:
            c = exp_cat(b["experiment"])
        elif t == "review" and b.get("gate") == "test_look":
            v = by.get(b.get("verdict"))
            c = exp_cat(v["body"].get("experiment")) if v and v["body"].get("experiment") else "other"
        elif (t == "review" and b.get("round")) or t == "repair":
            rv = r if t == "review" else by.get(r.get("parent"))
            x = review_exp(rv) if rv else None
            c = exp_cat(x) if x else "review_unrun"
        elif t == "review" and b.get("gate") == "ground":
            c = "ground"
        elif (t == "review" and b.get("gate") == "shown_by_reading") or t == "shown_by_reading":
            c = "shown"
        elif t == "result":
            run = reading_run(r, by)
            c = ("kept_sim" if any(s in kept for s in run_sims[run]) else "old") if run and run in run_sims else "reading_other"
        elif t == "why":
            c = "idea"
        elif t == "hypothesis":
            c = "hyp"
        elif t == "drop":
            c = "drop"
        elif t == "note":
            p, c = by.get(r.get("parent")), "note"
            if p is not None and r.get("by") == "harness" and depth < 6 and p["type"] in ("simulation", "experiment", "evidence", "check", "verdict", "review", "repair"):
                pc = of(p, depth + 1)
                c = pc if pc in ("old", "kept_sim") else "note"
        else:
            c = "other"
        cat[r["id"]] = c
        return c
    for r in P:
        of(r)
    return cat


def reading_run(r, by):
    """The run a reading was asked about (its request's run_id), or None."""
    a = ((by.get(r.get("parent")) or {}).get("body") or {}).get("args")
    return a.get("run_id") if isinstance(a, dict) else None


def compact_seen(P):
    """C: how many records stood in the request of the researcher's latest accepted answer (its view record); records from there on are not yet seen."""
    return max((r["body"].get("upto", 0) for r in P if r["type"] == "view"), default=0)


def compact_plan(P, turn, extra=()):
    """What the researcher's request in this turn shows: kept (simulations in full), cat (compact_classify, then 'fresh' for a record not yet seen
    that would hang on a card, 'older' for a record of COMPACT_C3 that leaves), cut (where the last new runs begin), seen, newest, detail (runs
    brought back for this turn), short and short_obs (what F shortened; extra: units it is about to)."""
    pos = {r["id"]: i for i, r in enumerate(P)}
    seen_n = compact_seen(P)
    sims = [r for r in P if r["type"] == "simulation"]
    new = [s for s in sims if not s["body"].get("same_as")]
    cut = min((pos[s["id"]] for s in new[-COMPACT_KEEP:]), default=0)
    newest = new[-1]["id"] if new else None
    views = [(i, r["turn"]) for i, r in enumerate(P) if r["type"] == "view"]
    detail = set()   # rule 4 with C: a run brought back stays in full until an accepted answer has had it in view, and for the rest of that turn
    for i, r in enumerate(P):
        if r["type"] == "result" and r["body"].get("tool") == "detail" and r["body"].get("run"):
            first = next((t for j, t in views if j > i), None)
            if first is None or first == turn:
                detail.add(r["body"]["run"])
    short, short_obs = set(), set()
    for r in P:
        c = (r.get("body") or {}).get("compact") if r["type"] == "note" and r.get("by") == "harness" else None
        if isinstance(c, dict):
            short.update(c.get("shortened") or ())
            short_obs.update(c.get("observations") or ())
    for k, i in extra:
        (short_obs if k == "obs" else short).add(i)
    def card(s):
        return pos[s["id"]] < seen_n and s["id"] != newest and s["body"].get("run_id") not in detail and (pos[s["id"]] < cut or s["id"] in short)
    kept = {s["id"] for s in sims if not card(s)}
    cat = compact_classify(P, kept)
    for r in P:
        c = cat[r["id"]]
        if pos[r["id"]] >= seen_n:
            if c == "old":
                cat[r["id"]] = "fresh"
        elif c in COMPACT_C3 and (pos[r["id"]] < cut or r["id"] in short):
            cat[r["id"]] = "older"
    return {"kept": kept, "cat": cat, "cut": cut, "seen": seen_n, "newest": newest, "detail": detail, "short": short, "short_obs": short_obs, "pos": pos}


def obs_shown(plan, r):
    """Whether a record's observations ("turn N your observations") stand in full: not yet seen, or after the cut and not shortened by F."""
    i = plan["pos"][r["id"]]
    return i >= plan["seen"] or (i >= plan["cut"] and r["id"] not in plan["short_obs"])


def compact_base(P):
    """The run the cards are computed against: the session's first run (the harness's X0), else its first new run."""
    sims = [s for s in P if s["type"] == "simulation" and not s["body"].get("same_as")]
    return next((s["body"].get("run_id") for s in sims if s["id"] == "S0"), None) or next((s["body"].get("run_id") for s in sims), "r001")


CARD_ROWS = {}
def card_row(run, base):
    """cards.row for a run of this session against base (the files do not change: kept once computed)."""
    k = (str(tools.SESSION), run, base)
    if k not in CARD_ROWS:
        try:
            CARD_ROWS[k] = cards.row(tools._runs() / base, tools._runs() / run, base)
        except Exception as e:   # a row that cannot be computed never stops the session
            return f"|(its result row could not be computed: {type(e).__name__})"
    return CARD_ROWS[k]


def card_says(P, run):
    """A card's last column: the researcher's sentences, or the supervisor's in their place where it corrected them, with a mark when needed."""
    said = next((r["body"].get("says") for r in reversed(P) if r["type"] == "card" and r["body"].get("run") == run), None)
    chk = next((r["body"] for r in reversed(P) if r["type"] == "card_check" and r["body"].get("run") == run), None)
    if chk and chk.get("corrected"):
        return f"{chk['corrected']} (corrected by the supervisor)"
    text = said or "(no sentences of yours)"
    if chk and chk.get("unread"):
        return text + " (not checked: the supervisor's answer could not be read)"
    if chk and "no" in (chk.get("true_to_numbers"), chk.get("nothing_left_out")):
        return text + f" (the supervisor: {_flat(chk.get('because'))[:CARD_CHARS]})"
    return text


def card_text(P, s, xid):
    """One card: run id and experiment, the row, the sentences; a reused simulation "rNNN XN|reused"."""
    b = s["body"]
    if b.get("same_as"):
        return f"{b.get('run_id')} {xid}|reused"
    return f"{b.get('run_id')} {xid}" + card_row(b.get("run_id"), compact_base(P)) + "|" + card_says(P, b.get("run_id"))


def outcome_line(r):
    """D (the operator, ~19:50: the measurement's choice): the one line an older record neither rule names keeps, where it has an outcome; None:
    it leaves (checks/compact_record/compact_r2.py outcome)."""
    t, b, rid = r["type"], r.get("body") or {}, r["id"]
    if t == "review" and b.get("gate") == "ground":
        if b.get("decision") == "sent_back":
            ab = [str(x) for x in (b.get("about") or [])]
            about = f" about {', '.join(ab[:3])}{', ...' if len(ab) > 3 else ''}" if ab else ""
            return f"[{rid}] review of a guess{about}: not accepted ({b.get('defect')})"
        out = ("accepted unread" if b.get("unread") else "sound" if b.get("defect") == "none" else f"accepted with a warning ({b.get('defect')})" if b.get("warning")
               else f"accepted, still objected ({b.get('defect')})")
        return f"[{rid}] review of {b.get('for')}: {out}"
    if t == "review" and b.get("gate") == "shown_by_reading":
        return f"[{rid}] review of {b.get('for')} ({b.get('reading')} shows {b.get('guess')} {SHOWS.get(b.get('shows'), 'holds')}): {b.get('answer')}"
    if t == "review" and b.get("round"):
        return f"[{rid}] review of the test of {b.get('for')}: {str(b.get('decision')).replace('_', ' ')}"
    if t == "review" and b.get("gate") in ("close", "park"):
        return f"[{rid}] review of the {b['gate']} {b.get('for')} of {b.get('finding')}: {b.get('answer')}"
    if t == "review" and b.get("gate") == "instrument":
        return f"[{rid}] review of {b.get('for')}: {'approved' if b.get('decision') == 'approved' else 'sent back'}"
    if t == "result" and b.get("tool") == "instrument":   # an instrument's reading (another reading that names no single run leaves)
        o = b.get("outcome") if isinstance(b.get("outcome"), dict) else {}
        if str(o.get("build", "")).startswith("ok"):
            runs = [x for x in o.get("runs") or [] if isinstance(x, dict)]
            kept = [str(x.get("run")) for x in runs if x.get("kept")]
            gone = [str(x.get("run")) for x in runs if not x.get("kept")]
            out = "built" + (f", kept for {', '.join(kept)}" if kept else "") + (f", thrown away for {', '.join(gone)}" if gone else "")
        elif o.get("build"):
            out = "build failed"
        elif o.get("dropped") or o.get("as"):
            out = "not run"
        else:
            out = "not built"
        return f"[{rid}] instrument {b.get('instrument')}: {out}"
    if t == "malformed":
        return f"[{rid}] answer not used"
    if t == "note" and r.get("by") != "model":
        text = str(b.get("text", ""))
        m = re.match(r"refused part of the answer: (.*?)\. Reason:", text, re.S)
        if m:
            return f"[{rid}] refused: {' '.join(m.group(1).split(' (')[0].split())[:40]}"
        m = re.match(r"the test of (H\d+) is not run and (H\d+) stays open", text)
        if m:
            return f"[{rid}] the test of {m.group(1)}: not run, {m.group(2)} stays open"
        m = re.match(r"the test of (H\d+) is not run", text)
        if m:
            return f"[{rid}] the test of {m.group(1)}: not run"
        m = re.match(r"([HY]\d+) stays open", text)
        if m:
            return f"[{rid}] {m.group(1)}: stays open"
        m = re.match(r"simulation (\S+) of (X\d+) has the same settings and seed as (S\d+) \(run (r\d+)\)", text)
        if m:
            return f"[{rid}] {m.group(1)} of {m.group(2)}: same as {m.group(3)} ({m.group(4)})"
        if text.startswith("a finding of the supervisor was left out"):
            return f"[{rid}] a finding of the supervisor: left out"
        m = re.match(r"decision for (F\d+): left out", text)
        if m:
            return f"[{rid}] decision for {m.group(1)}: not recorded"
        m = re.search(r"says again what (Y\d+) says", text)
        if text.startswith("your guess") and m:
            return f"[{rid}] a guess joined to {m.group(1)}"
        if text.startswith("report: open_questions did not name"):
            return f"[{rid}] report: open questions added"
    return None


def compact_states(P):
    """The standings render gives the guesses in the arm supervised (rethinks off)."""
    st = dict(states(P)[0])
    for y, w in why_states(P).items():
        st[y] = {**w, "stale": [], "idle": w["worth"] == "verify" and not any(r["type"] == "hypothesis" and r["body"].get("from_why") == y for r in P)}
    for y, v in guess_refutations(P).items():
        if isinstance(st.get(y), dict) and st[y].get("worth") == "verify":
            hid = next((r["body"].get("for") for r in P if r["id"] == v), None)
            own = any(r["type"] == "hypothesis" and r["id"] == hid and r["body"].get("from_why") == y for r in P)
            st[y] = {**st[y], "worth": "refuted", "by": v, "through": "own" if own else "fit", "idle": False}
    return st


def compact_render(P, turn, extra=(), plan=None):
    """The LEDGER part of the researcher's request (the arm supervised) under the compact record: render's text with the plan applied. Nothing
    compacted (no view yet, or every record not yet seen): render's text byte for byte."""
    plan = plan or compact_plan(P, turn, extra)
    st, by, kept, cat = compact_states(P), {r["id"]: r for r in P}, plan["kept"], plan["cat"]
    out, forms, seen, sims_of, base = [], reading_forms(P), set(), line_sims(P), compact_base(P)
    newest_ins = next((q["id"] for q in reversed(P) if q["type"] == "instrument"), None)
    any_short = False
    for r in P:
        b = r.get("body") or {}
        if r["type"] == "notebook":
            continue
        if r.get("by") == "model" and b.get("observations"):
            if obs_shown(plan, r):
                out.append(f"turn {r['turn']} your observations: " + " ".join(str(b["observations"]).split())[:CAP])
            else:
                any_short = True
        if r["type"] == "note" and r.get("by") == "model" and not b.get("requests"):
            continue
        if r["type"] == "evidence" and PICTURE["on"]:
            ls = list(zip(ev_lines(r, P, sims_of), sims_of(r)))
            if ls and all(s is not None and s["id"] not in kept for _, s in ls):
                out += [card_text(P, s, b.get("experiment")) for _, s in ls]
                any_short = True
                continue
            lines = [f"[{r['id']}] turn {r['turn']} evidence " + shown(r, {}).split("\n", 1)[0]]
            for l, s in ls:
                if s is not None and s["id"] not in kept:
                    lines.append("    " + card_text(P, s, b.get("experiment")))
                    any_short = True
                else:
                    lines += ["    " + l] + picture_block(s, by, seen, "      ")
            out.append("\n".join(lines))
            continue
        if r["type"] in HIDDEN and r["type"] != "result":
            continue
        c = cat.get(r["id"], "other")
        if c == "old":
            any_short = True
            continue
        if c == "older":
            line = outcome_line(r)
            if line:
                out.append(line)
            any_short = True
            continue
        if r["type"] == "result":
            out.append(forms[r["id"]])
        elif r["type"] == "instrument":
            out.append(instrument_line(r, newest=r["id"] == newest_ins))
        else:
            out.append(f"[{r['id']}] turn {r['turn']} {r['type']} " + shown(ev_shown(r, P), st)[:CAP])
    nb = notebook_block(P)
    if nb:
        out.append(nb)
    if any_short:
        out.insert(0, CARD_LEGEND.format(keep=COMPACT_KEEP, base=base, said="your sentences on it, as the supervisor checked them"))
    return "\n".join(out) or "(empty)"


def run_full(P, run):
    """One run as the researcher's ledger shows it in full: its line and picture under its evidence record's head, the records of the experiment
    it was made in (the experiment, the reviews of its tests, its checks and rulings, the looks at them, the harness's notes on them; not those of
    later experiments that repeated it) and every reading of this run."""
    sims = [s for s in P if s["type"] == "simulation"]
    exps = {s.get("parent") for s in sims if s["body"].get("run_id") == run and not s["body"].get("same_as")}
    cat = compact_classify(P, {s["id"] for s in sims if s.get("parent") not in exps})
    st, by, sims_of, seen, forms, out = compact_states(P), {r["id"]: r for r in P}, line_sims(P), set(), reading_forms(P), []
    for r in P:
        if r["type"] == "result" and reading_run(r, by) == run:
            out.append(forms[r["id"]])
            continue
        if cat.get(r["id"]) != "old":
            continue
        if r["type"] == "evidence":
            lines = [f"[{r['id']}] turn {r['turn']} evidence " + shown(r, {}).split("\n", 1)[0]]
            for l, s in zip(ev_lines(r, P, sims_of), sims_of(r)):
                if s is not None and s["body"].get("run_id") == run:
                    lines += ["    " + l] + picture_block(s, by, seen, "      ")
            out.append("\n".join(lines))
        elif r["type"] not in HIDDEN:
            out.append(f"[{r['id']}] turn {r['turn']} {r['type']} " + shown(ev_shown(r, P), st)[:CAP])
    return "\n".join(out) or "(nothing)"


def base_line(P, base):
    """The base run's line as its evidence record shows it (no picture), or ""."""
    sims = line_sims(P)
    for e in P:
        if e["type"] == "evidence":
            for l, s in zip(ev_lines(e, P, sims), sims(e)):
                if s is not None and s["body"].get("run_id") == base and not s["body"].get("same_as"):
                    return f"  [{e['id']}] {l}"
    return ""


def cards_due(P, upto, mode):
    """Rule 2: the runs whose results the researcher reads for the first time in a request that shows the first upto records: new runs not yet
    seen and without a card. Only in an ordinary or a free turn (a last turn takes the report alone)."""
    if mode not in (None, "free"):
        return []
    seen_n, have = compact_seen(P), {r["body"].get("run") for r in P if r["type"] == "card"}
    return [s["body"]["run_id"] for i, s in enumerate(P[:upto]) if s["type"] == "simulation" and not s["body"].get("same_as") and i >= seen_n
            and s["body"].get("run_id") and s["body"]["run_id"] not in have]


def cards_format(schema, due):
    """The answer format of a request with runs due: the part cards (a text for each of those runs, all required) after observations."""
    if not due:
        return schema
    s = json.loads(json.dumps(schema))
    part = {"type": "object", "additionalProperties": False, "required": list(due), "properties": {r: {"type": "string", "maxLength": CARD_CHARS} for r in due},
            "description": "for each run you read here for the first time: at most two sentences, what it showed and which finding it bears on"}
    props = {}
    for k, v in s["properties"].items():
        props[k] = v
        if k == "observations":
            props["cards"] = part
    s["properties"] = props if "cards" in props else {"cards": part, **props}
    req = [x for x in s.get("required") or [] if x != "cards"]
    i = req.index("observations") + 1 if "observations" in req else 0
    s["required"] = req[:i] + ["cards"] + req[i:]
    return s


def take_cards(ledger, turn, due, got):
    """An accepted answer's cards: a card record for each run due, its text as written (cut to CARD_CHARS; empty where it wrote none)."""
    got = got if isinstance(got, dict) else {}
    sims = {s["body"].get("run_id"): s["id"] for s in ledger if s["type"] == "simulation" and not s["body"].get("same_as")}
    for run in due:
        append(ledger, turn, "card", sims.get(run), {"run": run, "sim": sims.get(run), "says": " ".join(str(got.get(run) or "").split())[:CARD_CHARS]})


def cards_leaving(P, turn, extra=()):
    """Rule 3: the new runs that stand as cards in this request (extra: F's units about to be shortened) and whose card the supervisor has not checked."""
    plan, done = compact_plan(P, turn, extra), {r["body"].get("run") for r in P if r["type"] == "card_check"}
    return [s for s in P if s["type"] == "simulation" and not s["body"].get("same_as") and s["id"] not in plan["kept"] and s["body"].get("run_id") not in done]


def card_request(P, brief, s):
    """The supervisor's check of one card: (the request, the card as checked)."""
    run, base = s["body"].get("run_id"), compact_base(P)
    card, bl, cols = card_text(P, s, s.get("parent")), base_line(P, base), CARD_COLUMNS.format(base=base, said="the researcher's sentences")
    user = (_system_for_supervisor(brief) + "\n" + CARD_ASK.format(keep=COMPACT_KEEP, chars=CARD_CHARS)
            + f"\n\nTHE CARD ({cols}):\n  {card}"
            + f"\n\nTHE RUN IN FULL, as the researcher's ledger has shown it:\n{run_full(P, run)}"
            + (f"\n\nTHE BASE RUN {base}, against which the row is computed:\n{bl}" if bl and run != base else ""))
    return user, card


def card_answer(d):
    """The supervisor's check of a card as the harness takes it; ValueError when it cannot be used."""
    if not isinstance(d, dict):
        raise ValueError("the answer is not a JSON object")
    a, b = _flat(d.get("true_to_numbers")).lower(), _flat(d.get("nothing_left_out")).lower()
    if a not in ("yes", "no") or b not in ("yes", "no"):
        raise ValueError("true_to_numbers or nothing_left_out is neither yes nor no")
    return {"true_to_numbers": a, "nothing_left_out": b, "because": _flat(d.get("because"))[:1000],
            "corrected": " ".join(str(d.get("corrected") or "").split())[:CARD_CHARS] if "no" in (a, b) else ""}


def check_cards(model, brief, ledger, turn, sims, log, ask_fn=None):
    """Rule 3: the supervisor checks each card against its run in full before the run leaves the window (several are sent together). A record
    card_check each: the supervisor's answer, or, when it cannot be read, the harness's mark (the card then stands as written, marked so)."""
    reqs = [(s, *card_request(ledger, brief, s)) for s in sims if not s["body"].get("same_as")]
    if len(reqs) > 1 and ask_fn is None:
        supervise_ahead(model, [(u, CARD_SCHEMA, CARD_TOKENS, {"step": "card", "about": s["body"].get("run_id"), "round": None, "by": None}) for s, u, _c in reqs])
    for s, u, card in reqs:
        run = s["body"].get("run_id")
        try:
            stage("card", run)
            d = card_answer((ask_fn or supervise)(model, u, CARD_SCHEMA, CARD_TOKENS))
        except Exception as e:   # the card is not needed to go on: it stands as written, marked
            append(ledger, turn, "card_check", s["id"], {"run": run, "sim": s["id"], "card": card, "unread": True, "error": f"{type(e).__name__}: {_flat(e)[:200]}"}, by="harness")
            continue
        log(append(ledger, turn, "card_check", s["id"], {"run": run, "sim": s["id"], "card": card, **d}, by="supervisor"), "card", u, d)
    AHEAD.clear()


def compact_units(P, turn, extra=()):
    """F: what may still be shortened, oldest first: a run in full (to its card), a record neither rule names in full (to its outcome line or
    nothing), a turn's observations; only records the researcher has already seen, never the newest run, never a run brought back for this turn."""
    plan = compact_plan(P, turn, extra)
    units = []
    for i, r in enumerate(P[:plan["seen"]]):
        b = r.get("body") or {}
        if r["type"] == "simulation":
            if r["id"] in plan["kept"] and r["id"] != plan["newest"] and b.get("run_id") not in plan["detail"]:
                units.append(("sim", r["id"]))
            continue
        if r.get("by") == "model" and b.get("observations") and obs_shown(plan, r):
            units.append(("obs", r["id"]))
        if (r["type"] in HIDDEN and r["type"] != "result") or (r["type"] == "note" and r.get("by") == "model" and not b.get("requests")):
            continue
        if plan["cat"].get(r["id"]) in COMPACT_C3:
            units.append(("rec", r["id"]))
    return units


def sent_tokens(model, system, user, schema, draft, max_tokens):
    """F: a researcher request's tokens as it is sent (called(): its room line, one name), by the model server's tokenizer with the chat template;
    two fifths of its characters when the model server cannot count (s220's requests ran to 2.5-3.7 characters a token)."""
    s, u, _sent = named_call(system, user + room_text(model, system, draft, max_tokens), schema)
    m = model if model in SERVED else LOCAL["model"]   # S3: the researcher's own server and tokenizer; else the model server's, as before
    body = {"model": m, "messages": [{"role": "system", "content": s}, {"role": "user", "content": u}], "add_generation_prompt": True}
    if not draft:
        body["chat_template_kwargs"] = {"enable_thinking": False}
    try:
        return int(post(api_of(m).removesuffix("/v1") + "/tokenize", body, 300)["count"])
    except Exception:
        return (len(s) + len(u)) * 2 // 5


def compact_fit(model, brief, ledger, turn, user, text, count, log, ask_fn=None):
    """F (the operator, ~19:50): before a researcher request is sent, count it (count(user)); over COMPACT_LIMIT, shorten the oldest records still
    in full that the researcher has already seen (compact_units), oldest first, never the newest run, until it fits, and write a note that this
    happened (its body keeps what was shortened, for every later request). A run's card is checked by the supervisor first. Returns (user, text,
    tokens); user's LEDGER part is text."""
    n, rounds = count(user), 0
    while n > COMPACT_LIMIT and rounds < 3:
        units = compact_units(ledger, turn)
        if not units:
            break
        ratio, chosen = len(user) / max(1, n), []
        for u in units:
            chosen.append(u)
            if n + (len(compact_render(ledger, turn, chosen)) - len(text)) / ratio <= COMPACT_LIMIT - 400:   # 400: about the note's own tokens
                break
        check_cards(model, brief, ledger, turn, cards_leaving(ledger, turn, chosen), log, ask_fn)
        by = {r["id"]: r for r in ledger}
        names = [f"{by[i]['body'].get('run_id')} ({i})" if k == "sim" else f"your observations of turn {by[i]['turn']}" if k == "obs" else i for k, i in chosen]
        append(ledger, turn, "note", None, {"text": f"the compact record: this request came to {n:,} tokens, over the limit of {COMPACT_LIMIT:,} (131,072 less 32,000 for "
                                                    f"the answer), so the harness shortened the oldest records still in full that you had already read: {', '.join(names)}. "
                                                    "A run stands as its card; another record keeps one line with its outcome, or leaves. detail(run_id) brings a run "
                                                    "back in full for one turn.",
                                            "compact": {"tokens": n, "limit": COMPACT_LIMIT, "shortened": [i for k, i in chosen if k != "obs"], "observations": [i for k, i in chosen if k == "obs"]}})
        new = compact_render(ledger, turn)
        user, text, rounds = user.replace(f"\n\nLEDGER:\n{text}", f"\n\nLEDGER:\n{new}", 1), new, rounds + 1
        n = count(user)
    return user, text, n


def detail_answer(ledger, q):
    """A detail request: (what it returned, the run or None). A run of this session that stands as a card or in full."""
    a = q.get("args") if isinstance(q.get("args"), dict) else {}
    run = str(a.get("run_id") or "").strip()
    if not any(s["type"] == "simulation" and not s["body"].get("same_as") and s["body"].get("run_id") == run for s in ledger):
        return f"error: no run {run or '(none named)'} in this session (run ids are in the evidence lines and on the cards, e.g. r003)", None
    return f"{run} stands in full in the LEDGER, in its place, for one turn; then it stands as its card again.", run


def compact_format(schema):
    """The answer format with the compact record on: detail among the tools a request may name."""
    s = json.loads(json.dumps(schema))
    tool = ((((s["properties"].get("requests") or {}).get("items") or {}).get("properties") or {}).get("tool") or {})
    if isinstance(tool.get("enum"), list) and "detail" not in tool["enum"]:
        tool["enum"] = tool["enum"] + ["detail"]
    return s

FINDING_ABOUT = {"plain": "the ids of the records it rests on: evidence tables, simulations or readings (for example E2, T7)",
                 "supervised": "the ids of the records it rests on: evidence tables, simulations, checks, rulings or readings (for example E2, C3, T7)"}


def built_texts(schema, system, brief, arm, competitors, short, rival=True):
    """The instructions and the answer format of a session as the loop sends them: main calls it, and harness/text_audit.py to write the texts out
    without a session. schema: answer_format(schema.json, the brief); system: prompt.txt. COMP["on"] is set by the caller (competitors), and COMP["rival"] (rival)."""
    if arm == "plain":
        schema, system = plain_format(schema), plain_prompt(system)
    if arm == "supervised":
        schema, system = supervised_format(schema, competitors, rival), supervised_prompt(system, competitors, rival)
    if short:
        schema, system = short_format(schema), short_prompt(system)
    if may_change(brief):  # only a session that may change the structure is told how
        plain_s = structure_text(brief)
        for a_, b_ in STRUCTURE_PLAIN if arm == "plain" else ():
            assert plain_s.count(a_) == 1, a_
            plain_s = plain_s.replace(a_, b_)
        system += plain_s
    schema, system = with_findings(schema), system + FINDINGS_TEXT[arm]   # findings, in every arm (2026-11-22)
    if IDEAS["on"] and arm == "supervised":   # --ideas on (2026-12-12): no chain; a guess may be given up in drop
        system = ideas_prompt(system)
        if system.count(" (the chain's rule still holds for the records it rests on)") != 1:
            raise ValueError("the findings' text: the chain's remark is not there once")
        system = system.replace(" (the chain's rule still holds for the records it rests on)", "")
        schema["properties"]["drop"] = {**schema["properties"]["drop"], "description": "open hypotheses you give up without a verdict, and guesses you give up (by their id, for example Y3); may be empty"}
    if records.ON["on"] and tools.is_rdma(brief):   # --records on (2026-12-13): one sentence on over and where, after the measurement's fields
        if system.count(RECORDS_AFTER) != 1:
            raise ValueError(f"the instructions: the measurement's fields stand {system.count(RECORDS_AFTER)} times; --records on expects once")
        system = system.replace(RECORDS_AFTER, RECORDS_AFTER + RECORDS_TEXT)
        schema = records_format(schema)
        if INSTRUMENTS["on"] and arm == "supervised":   # --instruments on (2026-12-13): one sentence after the records' one, and the answer's field
            system = system.replace(RECORDS_AFTER + RECORDS_TEXT, RECORDS_AFTER + RECORDS_TEXT + INSTRUMENT_TEXT)
            schema = instruments_format(schema)
    if CLOSE_BY_IDEA["on"] and IDEAS["on"] and arm == "supervised":   # --close-by-idea on (2026-12-13): the close clause of the findings' decisions
        if system.count(CLOSE_OLD) != 1:
            raise ValueError(f"the instructions: the close clause stands {system.count(CLOSE_OLD)} times; --close-by-idea on expects once")
        system = system.replace(CLOSE_OLD, CLOSE_NEW)
    if SHOWN["on"] and IDEAS["on"] and arm == "supervised":   # --shown-by-reading on (2026-12-13): a reading may show a guess holds; one sentence after the ideas' sentences
        if system.count(SHOWN_AFTER) != 1:
            raise ValueError(f"the instructions: the ideas' sentence ends {system.count(SHOWN_AFTER)} times; --shown-by-reading on expects once")
        system = system.replace(SHOWN_AFTER, SHOWN_AFTER + SHOWN_TEXT)
        schema = shown_format(schema)
    if LOOK_FOR["on"] and arm == "supervised":   # --look-for on (2026-12-13): what to look at in each run, a paragraph after the work's purpose
        if system.count(LOOK_FOR_AFTER) != 1:
            raise ValueError(f"the instructions: the end of the purpose's paragraph stands {system.count(LOOK_FOR_AFTER)} times; --look-for on expects once")
        system = system.replace(LOOK_FOR_AFTER, LOOK_FOR_AFTER + LOOK_FOR_TEXT + "\n\n")
    if arm in FINDING_ABOUT:   # v2: the format's line on a finding's records names what this arm has, as the arm's own text on findings does
        item = json.loads(json.dumps(schema["properties"]["findings"]["items"]))
        item["properties"]["about"]["description"] = FINDING_ABOUT[arm]
        schema["properties"]["findings"] = {**schema["properties"]["findings"], "items": item}
    if NOTEBOOK["on"]:   # the researcher's notebook (--notebook on): one more part, last, and its instruction, last
        schema, system = notebook_format(schema), system + NOTEBOOK_TEXT[arm]
    if FIXED["on"]:   # the mode in which fixed settings may change (--change-fixed on): the format's parts only; the rule goes in each request
        schema = fixed_format(schema)
    if COMPACT["on"] and arm == "supervised":   # --compact-record on: detail among the tools a request names; cards come per request (cards_format)
        schema = compact_format(schema)
    stated_rules(system, arm)
    stated_new_link(system, brief)
    if arm == "plain" and [w for w in PLAIN_WORDS if w in system.lower()]:   # the plain arm is told nothing of hypotheses (the coherence audit, 2026-11-22: STRUCTURE was added after plain_prompt's check)
        raise ValueError(f"the instructions of the arm 'plain' name: {', '.join(w for w in PLAIN_WORDS if w in system.lower())}")
    try:   # a label's length, in the answer format too
        schema["properties"]["experiment"]["anyOf"][0]["properties"]["runs"]["items"]["properties"]["label"]["maxLength"] = LABEL_MOST
    except (KeyError, IndexError, TypeError):
        pass
    if isinstance(schema["properties"].get("requests"), dict):   # the most requests a reply may hold, in the answer format too (the coherence audit, 2026-11-22)
        schema["properties"]["requests"]["maxItems"] = LOOKS if arm == "supervised" else REQUESTS_MOST
    if REPORT_TREE["on"] and arm == "supervised" and not rival:   # --report-tree on (2026-12-13): item 7 in the new form
        if len(TREE_ITEM_AT.findall(system)) != 1:
            raise ValueError("--report-tree on: item 7 of the instructions is not found once")
        item = TREE_ITEM.replace(TREE_ITEM_SOURCE_OLD, TREE_ITEM_SOURCE_NEW) if PRED_SOURCE["on"] else TREE_ITEM   # B1 (--prediction-source on)
        if PRED_SOURCE["on"] and TREE_ITEM.count(TREE_ITEM_SOURCE_OLD) != 1:
            raise ValueError("--prediction-source on: the prediction's part of item 7 is not found once")
        if REPORT_LINES["on"]:   # --report-lines on: compared, after the lesson
            if item.count(LINES_ITEM_OLD) != 1:
                raise ValueError("--report-lines on: the lesson's part of item 7 is not found once")
            item = item.replace(LINES_ITEM_OLD, LINES_ITEM_NEW)
        system = TREE_ITEM_AT.sub(lambda _m: item, system)
    if TRIM["on"] and arm == "supervised" and not rival:   # --trim on (2026-12-13): last, on the assembled instructions
        system = trimmed(system)
    if SHARED_PICTURE["on"] and arm == "supervised":   # --shared-picture on: the picture's section and fields in place of the findings' ones
        system, schema = picture_texts(system, schema)
    return schema, system


def needs_local(a):
    """Whether an agent of this run is on the model server: a continued session's agents as it recorded them (before 2026-12-01 its researcher always
    was), a new session's as chosen."""
    p = tools.SESSIONS / a.session / "session.json" if a.session else None
    if p is not None and p.is_file():
        f = json.loads(p.read_text()).get("flags", {})
        return (f.get("researcher") or {}).get("server_id", "local") == "local" or (f.get("arm") == "supervised" and (f.get("supervisor") or {}).get("server_id", "local") == "local")
    return a.researcher_model == "local" or (a.arm == "supervised" and a.supervisor_model == "local")


def s3_servers(a, ap):
    """S3: each local agent's own model server: a new session's --researcher-server and --supervisor-server, a continued session's own
    (session.json flags.<agent>.server_url; a different option is refused); {} without them, as before."""
    p = tools.SESSIONS / a.session / "session.json" if a.session else None
    if p is not None and p.is_file():
        f = json.loads(p.read_text()).get("flags", {})
        own = {w: f[w]["server_url"] for w in ("researcher", "supervisor") if isinstance(f.get(w), dict) and f[w].get("server_url")}
        for w, given in (("researcher", a.researcher_server), ("supervisor", a.supervisor_server)):
            if given and given != own.get(w):
                ap.error(f"session {a.session} keeps its own {w}'s model server ({own.get(w) or 'the model server, as before'}), not --{w}-server {given}")
        return own
    return {w: u for w, u in (("researcher", a.researcher_server), ("supervisor", a.supervisor_server)) if u}


def s3_check(s3, ap):
    """S3, part 4 (the start check): every server named for an agent answers with a model and the 131,072 window, or the session does not start
    (before its folder is made). Returns {agent: the model its server serves}."""
    got = {}
    for who, url in s3.items():
        try:
            d = requests.get(url + "/models", timeout=30).json()["data"][0]
        except Exception as e:
            ap.error(f"the {who}'s model server ({url}) does not answer ({type(e).__name__}): the session does not start")
        if d.get("max_model_len") != WINDOW:
            ap.error(f"the {who}'s model server ({url}) serves {d.get('id')} with a window of {d.get('max_model_len')}, not {WINDOW:,}: the session does not start")
        got[who] = d["id"]
    return got


def s3_record(s3, refuse):
    """S3: an agent with a server of its own is on it (not on OpenRouter) and its model is the one that server serves (a continued session: the
    model named for it); each agent's model then has its server in SERVED. One model on two servers in one session: refused."""
    if not s3:
        return
    for who, D in (("researcher", RES), ("supervisor", SUP)):
        if D["model"] is None:   # no supervisor in this arm
            continue
        if who in s3 and D["server"] != "local":
            refuse(f"--{who}-server names a model server, and the {who}'s model {D['model']} is on OpenRouter: give --{who}-model local")
        if D["server"] != "local":
            continue
        url = s3.get(who) or API
        try:
            served = requests.get(url + "/models", timeout=30).json()["data"][0]["id"]
        except Exception as e:
            refuse(f"the {who}'s model server ({url}) does not answer ({type(e).__name__}): the session does not start")
        if served != D["model"]:
            refuse(f"the {who}'s model server ({url}) serves {served}, not the {who}'s model {D['model']}: the session does not start")
        if SERVED.get(D["model"], url) != url:
            refuse(f"{D['model']} would be asked at two model servers ({SERVED[D['model']]}, {url}) in one session: give both agents the same server")
        SERVED[D["model"]] = url


def main():
    global API   # S3: the researcher's own server becomes this session's model server
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", help="session id: its folder is sessions/<id>/ (ledger.jsonl and runs/). Default: a new id sNNN. An existing id continues that session")
    ap.add_argument("--brief", help=f"brief id (briefs/<id>.json) of a new session; default {tools.DEFAULT_BRIEF}. An existing session keeps its own")
    ap.add_argument("--budget", type=int, help=f"simulations granted at the start; default: the brief's limits.simulations (never more than that limit; when it is lower, a budget_request can raise it up to the limit)")
    ap.add_argument("--draft", choices=["on", "off"], default="on", help="on: the model may write a draft before its JSON answer and the draft is kept in the ledger; off: answer only")
    ap.add_argument("--max-tokens", type=int, help="most tokens of one answer, draft included; default 32000 with the draft (the default), 3000 without. The draft may use at most half of them")
    ap.add_argument("--policy", "--mode", dest="policy", choices=["share", "cap", "prio"], default="share", help="the scheduling policy: how the scheduler divides the link (prio: only for a brief with a network). The operator's choice, never shown to the model (--mode is its earlier name)")
    ap.add_argument("--temperature", type=float, default=0.3)
    ap.add_argument("--judge", choices=["on", "off"], default="on", help="on (the default): a second model call judges whether each new hypothesis follows from the guess of why it names, and a hypothesis that does not is refused; off: no such call")
    ap.add_argument("--arm", choices=["hypotheses", "plain", "supervised"], help="supervised: two agents. The researcher proposes and does not rule on its own tests; a supervisor, asked apart from it, reviews each test before "
                    "its simulations are run and rules on what its checks mean (no judge, no rethink, no verdicts by the researcher). hypotheses (the default): the loop as it is. plain: the same loop, model, brief, budget and final report without the hypothesis format "
                    "(no hypotheses, decision rules or verdicts; experiments only explore), for the comparison that asks whether the format helps. An existing session keeps its own")
    ap.add_argument("--researcher-model", default="local", help="the researcher's model, the judge's too (the arm hypotheses): local (the default): the model server's own model on this machine; "
                    "or a model id on OpenRouter (the key from the environment variable OPENROUTER_API_KEY). A session that is continued keeps the researcher it started with")
    ap.add_argument("--researcher-providers", help="the providers on OpenRouter that may answer the researcher, as --supervisor-providers")
    ap.add_argument("--supervisor-model", default=SUP_MODEL, help=f"the arm supervised: the supervisor's model on OpenRouter (default {SUP_MODEL}; the key from the environment variable OPENROUTER_API_KEY); "
                    "local: the model server's own model on this machine. A session that is continued keeps the supervisor it started with")
    ap.add_argument("--researcher-server", choices=SERVER_URLS, help="S3, the trial branch (the operator, 2027-01-02): the researcher's own model server "
                    "(GPU 6: port 18000, GPU 7: port 18001), with --researcher-model local: its model is the researcher's (and the judge's), and it is this "
                    "session's model server. Default: the model server (LOOP_API, else port 18000), as before. A session that is continued keeps its own")
    ap.add_argument("--supervisor-server", choices=SERVER_URLS, help="S3, the trial branch: the supervisor's own model server, with --supervisor-model "
                    "local: its model is the supervisor's. Default: the session's model server, as before. A session that is continued keeps its own")
    ap.add_argument("--supervisor-providers", help=f"the providers on OpenRouter that may answer the supervisor: any (OpenRouter's choice), fp8 (any provider that runs the model at fp8 or finer), or provider tags "
                    f"in order, comma-separated, no others. Default: {SUP_PROVIDERS} for {SUP_MODEL}; for another model fp8, or any where none of its providers says its precision (a model only its maker serves)")
    ap.add_argument("--baseline", choices=["on", "off"], default="on", help="on an empty ledger, first run the harness's own default experiment X0")
    ap.add_argument("--notebook", choices=["on", "off"], help="on: the researcher's answer has one more part, notebook (its own notes, at most 1,200 characters), kept as a record "
                    "of its own and shown in every later request to the researcher, never to the supervisor, never reviewed or refused. Default off. A session that is "
                    "continued keeps what it started with")
    ap.add_argument("--no-rival", choices=["on", "off"], help="the arm supervised, a new session (the operator, 2026-12-10): on: no test names a rival or a competing guess; the supervisor reviews a test by Follows, Honest "
                    "and Consistent, and the harness rules from the checks (every rule held: supported; one failed: refuted). Default off. A session that is continued keeps its own")
    ap.add_argument("--ideas", choices=["on", "off"], help="the arm supervised, a new session (the operator, 2026-12-12, \"IDEAS ARE FREE AND TRACKED\"): on: a guess may be written in any turn "
                    "from any record (no chain rule, no defect not_from_what_was_learned); a guess said again is joined to the one it repeats; a guess may be given up in drop; every turn "
                    "lists the ideas with their standing, and the final report gets them and, beside each claim, the rulings it cites. Default off. A session that is continued keeps its own")
    ap.add_argument("--change-fixed", choices=["on", "off"], help="a new session of an RDMA brief (the operator, 2026-12-11): on: a simulation may also change the fixed settings rdma.SAFE opens, "
                    "each within its allowed values and with a one-sentence reason; such a simulation is marked beyond the brief, and the recommendation stays the knobs. Default off. "
                    "A session that is continued keeps its own")
    ap.add_argument("--evidence-checks", choices=["on", "off"], help="a new session with --change-fixed on (3d of 2026-12-18, after s106): on: the report's beyond_brief "
                    "may name a check (C id) as its evidence, read as the simulations of its experiment, as an evidence record (E id) is; off: refused, as before. "
                    "Default off. A session that is continued keeps its own")
    ap.add_argument("--idle-note", choices=["on", "off"], help="a new session of an RDMA brief (B5 of s088's review, the operator, 2026-12-14): on: a "
                    "simulation's line and record, and each of measure's readings over time, say when every flow had finished, when that is before the end "
                    "of their window. Default off. A session that is continued keeps its own")
    ap.add_argument("--picture", choices=["on", "off"], help="a new session of an RDMA brief (the operator, 2026-12-11): on: each simulation runs with the probe (every 1 ms unless its "
                    "experiment asks for a finer one) and its record keeps its picture (goodput over time, drops and the longest queues before and after measuring, each flow), "
                    "which both agents read under its line without asking; the supervisor only for the simulations at hand. Default off. A session that is continued keeps its own")
    ap.add_argument("--records", choices=["on", "off"], help="a new session of an RDMA brief (the operator, 2026-12-13: A + B of plans/2026-12-12-measurement-design.md): on: "
                    "series and measure also read what every simulation writes (flow_rate, flows, ports; records.py), measure takes a statistic over the flows or the ports with a "
                    "filter, and the probe has each switch port's own columns (the program's --probePorts) and answers from a record kept at the step asked or a finer one. "
                    "Default off. A session that is continued keeps its own")
    ap.add_argument("--shown-by-reading", choices=["on", "off"], help="a new session with --ideas on (the operator, 2026-12-13: \"A DIRECT MEASUREMENT COUNTS AS A TEST\"): "
                    "on: the researcher may name a reading on record that shows a guess holds; the supervisor answers in its next look; yes: the guess is shown by that reading")
    ap.add_argument("--ground-restated", choices=["on", "off"], help="a new session (the operator, 2026-12-14, after s087): on: an idea restated after a refusal of the "
                    "harness's is read by the supervisor too (gate 0), as every other idea; off: by the harness alone, as before. Default off. A session that is continued keeps its own")
    ap.add_argument("--findings-first", choices=["on", "off"], help="a new session (the operator, 2026-12-14, after s087): on: an answer's findings are recorded before its "
                    "ideas, so an idea can name a finding of the same answer; off: at the end of the turn, as before. Default off. A session that is continued keeps its own")
    ap.add_argument("--shown-same-answer", choices=["on", "off"], help="a new session with --shown-by-reading on (after s089, 2026-12-15): on: a claim that a reading shows "
                    "a guess may name a guess of the same answer, by the id it is to get; it is checked once the answer's guesses are sorted out and recorded after "
                    "its guess; off: only guesses already on record, as before. Default off. A session that is continued keeps its own")
    ap.add_argument("--keep-open", choices=["on", "off"], help="a new session with --test-look on (after s089, 2026-12-15): on: a guess that revises an idea "
                    "whose only failed tests decided only the prediction (the supervisor's look) is recorded beside it, and the idea stays open, with a note; off: "
                    "a revision closes the idea it revises, as before. Default off. A session that is continued keeps its own")
    ap.add_argument("--not-yet-run", choices=["on", "off"], help="a new session of an RDMA brief (3b of the operator's decisions of 2026-12-18): on: each turn "
                    "that may still run simulations lists, before the budget, the brief's own settings no simulation has run yet (the defaults and each choice of a "
                    "choice knob, the other knobs at their defaults, at each value the brief names for a range knob; a simulation with a fixed setting changed does "
                    "not count). Default off. A session that is continued keeps its own")
    ap.add_argument("--gap-limit", choices=["on", "off"], help="a new session of an RDMA brief (3c of the operator's decisions of 2026-12-18, queue item 3): "
                    "on: every reorder gap in packets the agents are shown (evidence lines, pictures, readings) stands beside its run's reorder buffer, "
                    "\"29609 of 262144 (11%%)\"; the records keep their numbers. Default off. A session that is continued keeps its own")
    ap.add_argument("--close-part", choices=["on", "off"], help="a new session with --test-look on (the operator's decision 3f of 2026-12-18): on: the look at a held "
                    "test is also shown the idea's open findings and names the one its part explains, and when it says only a part, the harness closes that "
                    "finding; off: as before. Default off. A session that is continued keeps its own")
    ap.add_argument("--both-agree", choices=["on", "off"], help="a new session of the arm supervised with --ideas on and an RDMA brief (the operator, "
                    "2026-12-30, build 3): on: with 4 or fewer simulations left the supervisor says once what is still missing, and the researcher reads it; while "
                    "simulations are left, a final report the supervisor does not agree to end with is held back with what it says is missing (at most twice); "
                    "the report and session.json say whether both agreed; off: as before. Default off. A session that is continued keeps its own")
    ap.add_argument("--compact-record", choices=["on", "off"], help="a new session of the arm supervised with --picture on and an RDMA brief (the operator, 2026-12-31): "
                    "on: the researcher's ledger keeps the last 3 new runs in full; an older run stands as a card (its result row and the researcher's own sentences on "
                    "it, checked by the supervisor), another older record as one line with its outcome or nothing; findings, ideas, hypotheses and drops stay in full; "
                    "nothing is shortened before the researcher has answered with it in view; a request over 99,072 tokens has its oldest records shortened, with a "
                    "note; detail(run_id) brings a run back in full for one turn. Default off. A session that is continued keeps its own")
    ap.add_argument("--shared-picture", choices=["on", "off"], help="a new session with --both-agree on (the operator, 2027-01-01): on: both agents keep one picture "
                    "of what the results do not yet explain, findings grouped into themes, the top five the board; either may propose a change, with its reason and "
                    "its evidence, and it takes effect only when the other agrees; the supervisor's look after new results is its review of the picture (thinking "
                    "to 6,000 tokens); the researcher owes decisions only for the board's themes; when both agree every board theme is done it is asked for its "
                    "report; while simulations are left no report is accepted without the supervisor's agreement. Default off. A session that is continued keeps its own")
    ap.add_argument("--findings-all", choices=["on", "off"], help="a new session (the operator, 2026-12-13): on: the supervisor's looks raise as many findings as it "
                    "sees, the most important first (the one that concerns the largest part of the result on top), and the researcher is shown them in that order; "
                    "off: at most 2 a look, as before. Default off. A session that is continued keeps its own")
    ap.add_argument("--close-by-idea", choices=["on", "off"], help="a new session with --ideas on and --test-look or --shown-by-reading on (the operator, 2026-12-13): "
                    "on: a finding is closed only by a decision that names an idea the ideas list shows as confirmed or shown by a reading (else refused with a note that "
                    "says what is missing), and the supervisor confirms each close in its next look; on a no the finding is DUE again. Default off. A session that is continued keeps its own")
    ap.add_argument("--report-tree", choices=["on", "off"], help="a new session of the arm supervised with --no-rival and --ideas on (2026-12-13): on: "
                    "the new final report (the surprise, the explanation as a tree of ideas with their shares and records, a prediction, the lesson; the "
                    "harness adds how each record is known, the sum, the best measured settings and an appendix). Default off. A session that is continued keeps its own")
    ap.add_argument("--prediction-source", choices=["on", "off"], help="a new session with --report-tree on (B1 of s088's review, the operator, 2026-12-14): on: "
                    "the prediction also gives from (the idea in the tree) and how (one sentence from named records); a number within 0.01 of a stored simulation "
                    "one setting away is sent back once, then labeled for the reader. Default off. A session that is continued keeps its own")
    ap.add_argument("--flows-per-server", choices=["on", "off"], help="a new session with --change-fixed on, of a task whose traffic is multi_flow (the operator, "
                    "2027-01-01 ~23:35): on: flowsInSite and flowsCrossSite join the fixed settings it opens, each 1 to 8; the task's text stays as it is, and "
                    "beyond_brief never names them. Default off. A session that is continued keeps its own")
    ap.add_argument("--keep-run-prediction", choices=["on", "off"], help="a new session with --report-tree on (the operator, 2027-01-01 ~22:12): on: a "
                    "final report whose only fault is that its prediction names a case already run is accepted, with the refusal noted in the ledger. "
                    "Default off. A session that is continued keeps its own")
    ap.add_argument("--number-context", choices=["on", "off"], help="a new session with --report-tree on (B2 of s088's review, the operator, 2026-12-14): on: "
                    "the harness adds to each record of the report's tree its runs' congestion control and time window, and traces the surprise's numbers "
                    "to the records that hold them. Default off. A session that is continued keeps its own")
    ap.add_argument("--untested-label", choices=["on", "off"], help="a new session with --report-tree on (B3 of s088's review, the operator, 2026-12-14): on: "
                    "when the reasons whose ideas were never tested carry more than half of the tree's shares, the report is labeled \"explanation untested\" "
                    "(a label, never a refusal). Default off. A session that is continued keeps its own")
    ap.add_argument("--report-lines", choices=["on", "off"], help="a new session of an RDMA brief with --report-tree on (decision 3a of 2026-12-18): on: "
                    "from the turn the budget is used up each turn lists the settings the session compared (COMPARED), and the report's compared gives a "
                    "line for each with why; the harness writes what each gave and its records. Default off. A session that is continued keeps its own")
    ap.add_argument("--untested-list", choices=["on", "off"], help="a new session with --ideas on (B4 of s088's review, the operator, 2026-12-14): on: each "
                    "turn's message lists, before the budget, the open findings whose ideas have no test, and the ideas list shows each joined guess's own "
                    "words. Default off. A session that is continued keeps its own")
    ap.add_argument("--one-name", choices=["on", "off"], help="a new session with --ideas on (2026-12-13): on: the agents are sent \"idea\" wherever "
                    "they were sent \"guess\", \"guess of why\" or \"whys\" (texts and the answer format's fields; the answers come back under the old names). "
                    "Default off. A session that is continued keeps its own")
    ap.add_argument("--trim", choices=["on", "off"], help="a new session of the arm supervised with --no-rival on (item (f) of the four-principles review, "
                    "2026-12-13): on: the instructions without what each turn or the brief says again, or what only explains how the supervisor works inside "
                    "(TRIM_CUTS). Default off. A session that is continued keeps its own")
    ap.add_argument("--run-start", choices=["on", "off"], help="a new session (the operator, 2026-12-13: \"THE START OF A RUN IS PART OF THE EXPERIMENT\"): on: the brief's "
                    "description says that what happens before measuring begins belongs to the explanation, and a park whose reason puts a finding before the measured window is refused")
    ap.add_argument("--test-look", choices=["on", "off"], help="a new session with --no-rival on and --ideas on (the operator, 2026-12-13): on: after the harness rules on each test, "
                    "the supervisor answers one question with the result in hand: does it decide the whole idea, only the prediction, or only a part of the idea (which part)? "
                    "The ideas list shows its answer beside the ruling, and an idea counts as failed or confirmed only when the answer is the whole idea. Default off. "
                    "A session that is continued keeps its own")
    ap.add_argument("--instrument-example", choices=["on", "off"], help="a new session with --instruments on (B7 of s088's review, the operator, 2026-12-14): "
                    "on: the instrument's line says plainly that it is the answer's own field, naming stored runs and costing no simulation, and ends with a "
                    "short worked example. Default off. A session that is continued keeps its own")
    ap.add_argument("--instruments", choices=["on", "off"], help="a new session of an RDMA brief with --records on, the arm supervised (the operator, 2026-12-13: "
                    "plans/2026-12-13-instruments-design.md): on: the researcher may write its own measuring code (the answer's field instrument), which the supervisor reviews and "
                    "the harness builds and proves under the sandbox (instruments.py, sandbox.py) before its record is kept and read by series and measure. Default off. "
                    "A session that is continued keeps its own")
    ap.add_argument("--run-labels", choices=["on", "off"], help="a new session with --instruments on (3e of 2026-12-18, after s101, s104, s108): on: an instrument's "
                    "run may also be named by its id in any case (R001), by a name holding exactly one run id (hpcc_r002), or by a setting exactly one run has (dctcp); "
                    "a name that stands for no run or for several is left out alone, with its reason, and the instrument runs on the others; off: one such name "
                    "refuses the whole instrument, as before. Default off. A session that is continued keeps its own")
    ap.add_argument("--look-for", choices=["on", "off"], help="the arm supervised, a new session (the operator, 2026-12-13): on: the researcher's instructions say, after the work's purpose, "
                    "what to look at in each run before explaining a result (LOOK_FOR_TEXT: over time from its start, by group, by single flow or server, bad events and when; "
                    "the rows over time, not one number). The supervisor's texts do not change. Default off. A session that is continued keeps its own")
    a = ap.parse_args()
    global LEDGER, SID, TOLERANCE
    tools.POLICY = a.policy
    schema, system = json.loads((H / "schema.json").read_text()), (H / "prompt.txt").read_text()
    s3 = s3_servers(a, ap)   # S3: each agent's own model server ({} without the options, as before)
    if s3.get("researcher"):
        API = s3["researcher"]
    s3_model = s3_check(s3, ap)   # S3, part 4: before the session's folder is made
    try:   # the model server's own model: an agent's model where it is chosen, and the tokenizer that counts drafts and the ledger
        model = requests.get(API + "/models", timeout=30).json()["data"][0]["id"]
    except Exception as e:   # needed only when an agent is on it (2026-12-01: both agents may be on OpenRouter)
        model = None
        if needs_local(a):
            ap.error(f"the model server ({API}) does not answer ({type(e).__name__}), and an agent's model is the model server's")
    LOCAL["model"] = model
    try:
        SID = tools.open_session(a.session, a.brief)  # after the model server answered, so a failed start leaves no empty session folder
    except ValueError as e:
        ap.error(str(e))
    brief = tools.describe_system()  # the brief, with the descriptions of the outputs and the tools
    if a.policy not in tools.policies(brief):
        ap.error(f"the scheduling policy {a.policy} exists only for a brief that has a network")
    # the mode in which a simulation may change fixed settings (2026-12-11): a new session of an RDMA brief takes --change-fixed; a continued one keeps its own
    cf_flags = json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}) if (tools.SESSION / "session.json").is_file() else None
    change_fixed = bool(cf_flags.get("change_fixed")) if cf_flags is not None else a.change_fixed == "on"
    if cf_flags is not None and a.change_fixed and (a.change_fixed == "on") != change_fixed:
        ap.error(f"session {SID} works {'with' if change_fixed else 'without'} the mode in which fixed settings may change, so --change-fixed {a.change_fixed} does not apply to it")
    if change_fixed and not tools.is_rdma(brief):
        if cf_flags is None:   # a new session that cannot start leaves no empty folder behind
            (tools.SESSION / "runs").rmdir()
            tools.SESSION.rmdir()
        ap.error("--change-fixed on is for a brief of an RDMA network only")
    # each simulation's picture (2026-12-11): a new session of an RDMA brief takes --picture; a continued one keeps its own
    pictures = bool(cf_flags.get("picture")) if cf_flags is not None else a.picture == "on"
    if cf_flags is not None and a.picture and (a.picture == "on") != pictures:
        ap.error(f"session {SID} works {'with' if pictures else 'without'} the pictures of its simulations, so --picture {a.picture} does not apply to it")
    if pictures and not tools.is_rdma(brief):
        if cf_flags is None:   # a new session that cannot start leaves no empty folder behind
            (tools.SESSION / "runs").rmdir()
            tools.SESSION.rmdir()
        ap.error("--picture on is for a brief of an RDMA network only")
    PICTURE["on"] = pictures
    # B5 of s088's review (2026-12-14): a new session of an RDMA brief takes --idle-note; a continued one keeps its own
    idle_on = bool(cf_flags.get("idle_note")) if cf_flags is not None else a.idle_note == "on"
    if cf_flags is not None and a.idle_note and (a.idle_note == "on") != idle_on:
        ap.error(f"session {SID} works {'with' if idle_on else 'without'} the idle note, so --idle-note {a.idle_note} does not apply to it")
    if idle_on and not tools.is_rdma(brief):
        if cf_flags is None:   # a new session that cannot start leaves no empty folder behind
            (tools.SESSION / "runs").rmdir()
            tools.SESSION.rmdir()
        ap.error("--idle-note on is for a brief of an RDMA network only (it reads each flow's finish time)")
    IDLE_NOTE["on"] = idle_on
    # --flows-per-server (the operator, 2027-01-01 ~23:35): a new session takes it; a continued one keeps its own
    flows_on = bool(cf_flags.get("flows_per_server")) if cf_flags is not None else a.flows_per_server == "on"
    if cf_flags is not None and a.flows_per_server and (a.flows_per_server == "on") != flows_on:
        ap.error(f"session {SID} works with --flows-per-server {'on' if flows_on else 'off'}, not {a.flows_per_server}")
    if flows_on and not (change_fixed and tools.is_rdma(brief) and (brief.get("system") or {}).get("traffic") == "multi_flow"):
        if cf_flags is None:   # a new session that cannot start leaves no empty folder behind
            (tools.SESSION / "runs").rmdir()
            tools.SESSION.rmdir()
        ap.error("--flows-per-server on needs --change-fixed on and a task whose traffic is multi_flow")
    FLOWS["on"] = flows_on
    if flows_on:
        rdma.SAFE.update(rdma.FLOWS_SAFE)   # before fixed_open: they join the opened settings
    if change_fixed:
        FIXED.update(on=True, open=dict(cf_flags["fixed_open"]) if cf_flags is not None and isinstance(cf_flags.get("fixed_open"), dict) else fixed_open(brief))
        tools.OPEN = tuple(FIXED["open"])
        if cf_flags is None:   # a new session: its measures over every value an opened setting can take (pfc), and its task's clause where the harness writes the task
            brief["outputs"] = rdma.outputs(brief, tools.OPEN)
            if brief.get("task") == tools.task_text(brief):
                brief["task"] = tools.task_text(brief, [k for k in FIXED["open"] if k not in rdma.FLOWS_SAFE])   # --flows-per-server: no word of the task changes
    # 3d of 2026-12-18 (after s106): a new session with --change-fixed on takes --evidence-checks; a continued one keeps its own
    ec_on = bool(cf_flags.get("evidence_checks")) if cf_flags is not None else a.evidence_checks == "on"
    if cf_flags is not None and a.evidence_checks and (a.evidence_checks == "on") != ec_on:
        ap.error(f"session {SID} works with --evidence-checks {'on' if ec_on else 'off'}, not {a.evidence_checks}")
    if ec_on and not change_fixed:
        if cf_flags is None:   # a new session that cannot start leaves no empty folder behind
            (tools.SESSION / "runs").rmdir()
            tools.SESSION.rmdir()
        ap.error("--evidence-checks on needs --change-fixed on (beyond_brief, whose evidence it reads, is that mode's)")
    EVIDENCE_CHECKS["on"] = ec_on
    per = brief["limits"]["simulations_per_experiment"]
    schema = answer_format(schema, brief)
    was = json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("arm", "hypotheses") if (tools.SESSION / "session.json").is_file() else None
    if was and a.arm and a.arm != was:
        ap.error(f"session {SID} works in the arm {was}, not {a.arm}")
    arm = was or a.arm or "hypotheses"
    # the no-rival mode (2026-12-10, the operator): a new session of the arm "supervised" takes --no-rival; a continued one keeps what it started with
    kept_nr = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("no_rival", False)) if was else None
    if was and a.no_rival and (a.no_rival == "on") != kept_nr:
        ap.error(f"session {SID} works {'in' if kept_nr else 'without'} the no-rival mode, so --no-rival {a.no_rival} does not apply to it")
    no_rival = kept_nr if was else a.no_rival == "on"
    if no_rival and arm != "supervised":   # a new session: no empty folder is left behind, as refuse() below
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--no-rival on is for the arm supervised only: in the other arms no supervisor reviews a test")
    # ideas free and tracked (2026-12-12, the operator): a new session of the arm "supervised" takes --ideas; a continued one keeps what it started with
    kept_id = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("ideas", False)) if was else None
    if was and a.ideas and (a.ideas == "on") != kept_id:
        ap.error(f"session {SID} works {'with' if kept_id else 'without'} the ideas tracked, so --ideas {a.ideas} does not apply to it")
    ideas = kept_id if was else a.ideas == "on"
    if ideas and arm != "supervised":   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--ideas on is for the arm supervised only: in the other arms no supervisor reads a guess")
    IDEAS["on"] = ideas
    # what to look for (2026-12-13, the operator): a new session of the arm "supervised" takes --look-for; a continued one keeps what it started with
    kept_lf = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("look_for", False)) if was else None
    if was and a.look_for and (a.look_for == "on") != kept_lf:
        ap.error(f"session {SID} works {'with' if kept_lf else 'without'} what to look for, so --look-for {a.look_for} does not apply to it")
    look_for = kept_lf if was else a.look_for == "on"
    if look_for and arm != "supervised":   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--look-for on is for the arm supervised only: its sentences stand in that arm's instructions")
    LOOK_FOR["on"] = look_for
    # the supervisor's look after each test (2026-12-13, the operator): a new session with --no-rival on and --ideas on takes --test-look; a continued one keeps its own
    kept_tl = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("test_look", False)) if was else None
    if was and a.test_look and (a.test_look == "on") != kept_tl:
        ap.error(f"session {SID} works {'with' if kept_tl else 'without'} the supervisor's look after each test, so --test-look {a.test_look} does not apply to it")
    test_look_on = kept_tl if was else a.test_look == "on"
    if test_look_on and not (no_rival and ideas):   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--test-look on needs --no-rival on (the harness rules on each test) and --ideas on (the ideas list shows the supervisor's answer)")
    TEST_LOOK["on"] = test_look_on
    # a reading on record may show a guess holds (2026-12-13): a new session takes --shown-by-reading; a continued one keeps its own
    kept_sr = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("shown_by_reading", False)) if was else None
    if was and a.shown_by_reading and (a.shown_by_reading == "on") != kept_sr:
        ap.error(f"session {SID} works {'with' if kept_sr else 'without'} readings that may show a guess holds, so --shown-by-reading {a.shown_by_reading} does not apply to it")
    shown_on = kept_sr if was else a.shown_by_reading == "on"
    if shown_on and not ideas:   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--shown-by-reading on needs --ideas on (the guess's standing is in the ideas list)")
    SHOWN["on"] = shown_on
    # the start of a run is part of the experiment (2026-12-13): a new session takes --run-start; a continued one keeps its own (its brief kept the sentence)
    kept_rs = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("run_start", False)) if was else None
    if was and a.run_start and (a.run_start == "on") != kept_rs:
        ap.error(f"session {SID} works {'with' if kept_rs else 'without'} the start of each run as part of the experiment, so --run-start {a.run_start} does not apply to it")
    RUN_START["on"] = kept_rs if was else a.run_start == "on"
    # the supervisor's findings without a cap (2026-12-13): a new session takes --findings-all; a continued one keeps its own
    kept_fa = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("findings_all", False)) if was else None
    if was and a.findings_all and (a.findings_all == "on") != kept_fa:
        ap.error(f"session {SID} works {'without' if kept_fa else 'with'} a cap of 2 on the supervisor's findings a look, so --findings-all {a.findings_all} does not apply to it")
    FINDINGS_ALL["on"] = kept_fa if was else a.findings_all == "on"
    # the two fixes after s087 (2026-12-14): a new session takes --ground-restated and --findings-first; a continued one keeps its own
    for sw, arg, key in ((GROUND_RESTATED, "ground_restated", "ground-restated"), (FINDINGS_FIRST, "findings_first", "findings-first"), (SHOWN_SAME, "shown_same_answer", "shown-same-answer"), (KEEP_OPEN, "keep_open", "keep-open"),
                         (NOT_RUN, "not_yet_run", "not-yet-run"), (GAP_LIMIT, "gap_limit", "gap-limit")):
        kept = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get(arg, False)) if was else None
        if was and getattr(a, arg) and (getattr(a, arg) == "on") != kept:
            ap.error(f"session {SID} works with --{key} {'on' if kept else 'off'}, not {getattr(a, arg)}")
        sw["on"] = kept if was else getattr(a, arg) == "on"
    if SHOWN_SAME["on"] and not was and not shown_on:   # after s089 (2026-12-15); a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--shown-same-answer on needs --shown-by-reading on (it is about those claims)")
    if KEEP_OPEN["on"] and not was and not test_look_on:   # after s089 (2026-12-15); a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--keep-open on needs --test-look on (it acts on the supervisor's look after each test)")
    for sw, key in ((NOT_RUN, "not-yet-run"), (GAP_LIMIT, "gap-limit")):   # 3b and 3c of 2026-12-18; a new session: no empty folder is left behind
        if sw["on"] and not was and not tools.is_rdma(brief):
            (tools.SESSION / "runs").rmdir()
            tools.SESSION.rmdir()
            ap.error(f"--{key} on is for a brief of an RDMA network only (it reads the runs' settings{' and their reorder buffer' if sw is GAP_LIMIT else ''})")
    # --close-part (the operator's decision 3f of 2026-12-18): a new session takes it; a continued one keeps its own
    kept_cp = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("close_part", False)) if was else None
    if was and a.close_part and (a.close_part == "on") != kept_cp:
        ap.error(f"session {SID} works with --close-part {'on' if kept_cp else 'off'}, not {a.close_part}")
    CLOSE_PART["on"] = kept_cp if was else a.close_part == "on"
    if CLOSE_PART["on"] and not was and not test_look_on:   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--close-part on needs --test-look on (it acts on the supervisor's look after each test)")
    # --both-agree (build 3 of the operator's message of 2026-12-30 ~23:15): a new session takes it; a continued one keeps its own
    kept_ba = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("both_agree", False)) if was else None
    if was and a.both_agree and (a.both_agree == "on") != kept_ba:
        ap.error(f"session {SID} works with --both-agree {'on' if kept_ba else 'off'}, not {a.both_agree}")
    BOTH_AGREE["on"] = kept_ba if was else a.both_agree == "on"
    if BOTH_AGREE["on"] and not was and not (arm == "supervised" and ideas and tools.is_rdma(brief)):   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--both-agree on is for the arm supervised with --ideas on and an RDMA brief (its lists read the ideas, the probe's readings and the settings' ranges)")
    # --shared-picture (2027-01-01): a new session takes it; a continued one keeps its own
    kept_sp = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("shared_picture", False)) if was else None
    if was and a.shared_picture and (a.shared_picture == "on") != kept_sp:
        ap.error(f"session {SID} works with --shared-picture {'on' if kept_sp else 'off'}, not {a.shared_picture}")
    SHARED_PICTURE["on"] = kept_sp if was else a.shared_picture == "on"
    if SHARED_PICTURE["on"] and not was and not BOTH_AGREE["on"]:   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--shared-picture on needs --both-agree on (its end is both-agree's question)")
    # the compact record (2026-12-31): a new session takes --compact-record; a continued one keeps its own
    kept_cr = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("compact_record", False)) if was else None
    if was and a.compact_record and (a.compact_record == "on") != kept_cr:
        ap.error(f"session {SID} works with --compact-record {'on' if kept_cr else 'off'}, not {a.compact_record}")
    COMPACT["on"] = kept_cr if was else a.compact_record == "on"
    if COMPACT["on"] and not was and not (arm == "supervised" and pictures and tools.is_rdma(brief)):   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--compact-record on is for the arm supervised with --picture on and an RDMA brief (a card stands in the place of a run's line and picture, "
                 "the supervisor checks it, and its row is read from the run's own files)")
    if COMPACT["on"] and not was:   # the tools' lines: detail beside the others (a continued session keeps the lines it was given)
        brief["tools"] = {**brief["tools"], "detail": DETAIL_TOOL}
    # a finding is closed only by a tested idea (2026-12-13): a new session takes --close-by-idea; a continued one keeps its own
    kept_cb = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("close_by_idea", False)) if was else None
    if was and a.close_by_idea and (a.close_by_idea == "on") != kept_cb:
        ap.error(f"session {SID} works {'with' if kept_cb else 'without'} findings closed only by a tested idea, so --close-by-idea {a.close_by_idea} does not apply to it")
    close_on = kept_cb if was else a.close_by_idea == "on"
    if close_on and not was and not (ideas and (test_look_on or shown_on)):   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--close-by-idea on needs --ideas on, and --test-look on or --shown-by-reading on (an idea closes a finding when it is confirmed or shown by a reading)")
    CLOSE_BY_IDEA["on"] = close_on
    # the trim (2026-12-13): a new session takes --trim; a continued one keeps its own
    kept_tr = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("trim", False)) if was else None
    if was and a.trim and (a.trim == "on") != kept_tr:
        ap.error(f"session {SID} works {'with' if kept_tr else 'without'} the trimmed instructions, so --trim {a.trim} does not apply to it")
    trim_on = kept_tr if was else a.trim == "on"
    if trim_on and not was and not (arm == "supervised" and no_rival):   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--trim on is for the arm supervised with --no-rival on: its cuts are made in those instructions")
    TRIM["on"] = trim_on
    # one name (2026-12-13): a new session takes --one-name (with --ideas on); a continued one keeps its own
    kept_on = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("one_name", False)) if was else None
    if was and a.one_name and (a.one_name == "on") != kept_on:
        ap.error(f"session {SID} works {'with' if kept_on else 'without'} one name for the ideas, so --one-name {a.one_name} does not apply to it")
    one_on = kept_on if was else a.one_name == "on"
    if one_on and not was and not ideas:   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--one-name on needs --ideas on: it names the ideas the supervisor tracks")
    ONE_NAME["on"] = one_on
    # the new final report (2026-12-13): a new session takes --report-tree; a continued one keeps its own
    kept_rt = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("report_tree", False)) if was else None
    if was and a.report_tree and (a.report_tree == "on") != kept_rt:
        ap.error(f"session {SID} works {'with' if kept_rt else 'without'} the new final report, so --report-tree {a.report_tree} does not apply to it")
    tree_on = kept_rt if was else a.report_tree == "on"
    if tree_on and not was and not (arm == "supervised" and no_rival and ideas):   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--report-tree on is for the arm supervised with --no-rival on and --ideas on: its reasons are ideas with their standing")
    REPORT_TREE["on"] = tree_on
    # B1 of s088's review (2026-12-14): a new session takes --prediction-source; a continued one keeps its own
    kept_ps = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("prediction_source", False)) if was else None
    if was and a.prediction_source and (a.prediction_source == "on") != kept_ps:
        ap.error(f"session {SID} works {'with' if kept_ps else 'without'} the prediction's source, so --prediction-source {a.prediction_source} does not apply to it")
    ps_on = kept_ps if was else a.prediction_source == "on"
    if ps_on and not was and not tree_on:   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--prediction-source on needs --report-tree on (it is a part of the new final report's prediction)")
    PRED_SOURCE["on"] = ps_on
    # --keep-run-prediction (2027-01-01): a new session takes it; a continued one keeps its own
    kept_kr = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("keep_run_prediction", False)) if was else None
    if was and a.keep_run_prediction and (a.keep_run_prediction == "on") != kept_kr:
        ap.error(f"session {SID} works with --keep-run-prediction {'on' if kept_kr else 'off'}, not {a.keep_run_prediction}")
    KEEP_RAN["on"] = kept_kr if was else a.keep_run_prediction == "on"
    if KEEP_RAN["on"] and not was and not tree_on:   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--keep-run-prediction on needs --report-tree on (the rule it eases is the new final report's)")
    # B2 of s088's review (2026-12-14): a new session takes --number-context; a continued one keeps its own
    kept_nc = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("number_context", False)) if was else None
    if was and a.number_context and (a.number_context == "on") != kept_nc:
        ap.error(f"session {SID} works {'with' if kept_nc else 'without'} the numbers' context, so --number-context {a.number_context} does not apply to it")
    nc_on = kept_nc if was else a.number_context == "on"
    if nc_on and not was and not tree_on:   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--number-context on needs --report-tree on (it adds to the new final report)")
    if nc_on and not was and not tools.is_rdma(brief):   # each run's congestion control and measured part: an RDMA network's
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--number-context on is for a brief of an RDMA network only (it reads each run's congestion control and measured part)")
    NUMBER_CONTEXT["on"] = nc_on
    # B3 of s088's review (2026-12-14): a new session takes --untested-label; a continued one keeps its own
    kept_ul = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("untested_label", False)) if was else None
    if was and a.untested_label and (a.untested_label == "on") != kept_ul:
        ap.error(f"session {SID} works {'with' if kept_ul else 'without'} the untested label, so --untested-label {a.untested_label} does not apply to it")
    ul_on = kept_ul if was else a.untested_label == "on"
    if ul_on and not was and not tree_on:   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--untested-label on needs --report-tree on (it labels the new final report)")
    UNTESTED_LABEL["on"] = ul_on
    # decision 3a of 2026-12-18: a new session takes --report-lines; a continued one keeps its own
    kept_rl = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("report_lines", False)) if was else None
    if was and a.report_lines and (a.report_lines == "on") != kept_rl:
        ap.error(f"session {SID} works {'with' if kept_rl else 'without'} a report line for each setting compared, so --report-lines {a.report_lines} does not apply to it")
    rl_on = kept_rl if was else a.report_lines == "on"
    if rl_on and not was and (why_not := lines_refused(tree_on, brief)):   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error(why_not)
    REPORT_LINES["on"] = rl_on
    # B4 of s088's review (2026-12-14): a new session takes --untested-list; a continued one keeps its own
    kept_ut = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("untested_list", False)) if was else None
    if was and a.untested_list and (a.untested_list == "on") != kept_ut:
        ap.error(f"session {SID} works {'with' if kept_ut else 'without'} the list of untested ideas, so --untested-list {a.untested_list} does not apply to it")
    ut_on = kept_ut if was else a.untested_list == "on"
    if ut_on and not was and not (arm == "supervised" and ideas):   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--untested-list on is for the arm supervised with --ideas on (it lists ideas and their findings)")
    UNTESTED_LIST["on"] = ut_on
    if RUN_START["on"] and not was:   # the brief's description, as both agents read it and as session.json keeps it
        brief["description"] = brief["description"].rstrip() + RUN_START_SENTENCE
    # A + B (2026-12-13, the operator: "Build A + B, run the checks, start its session"): a new session of an RDMA brief takes --records; a continued one keeps its own
    kept_rc = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("records", False)) if was else None
    if was and a.records and (a.records == "on") != kept_rc:
        ap.error(f"session {SID} works {'with' if kept_rc else 'without'} the records of every simulation, so --records {a.records} does not apply to it")
    records_on = kept_rc if was else a.records == "on"
    if records_on and not tools.is_rdma(brief):   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--records on is for an RDMA network only: its records are what that simulator writes")
    records.ON["on"] = records_on
    if records_on:
        tools.TOOLS = tools.TOOLS_RECORDS
        if not was:   # a continued session keeps the tools' lines it was given (session.json)
            brief["tools"] = rdma.records_told(brief["tools"])
    # the instrument (2026-12-13, the operator's decision and standing order): a new session takes --instruments; a continued one keeps its own
    kept_in = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("instruments", False)) if was else None
    if was and a.instruments and (a.instruments == "on") != kept_in:
        ap.error(f"session {SID} works {'with' if kept_in else 'without'} instruments, so --instruments {a.instruments} does not apply to it")
    instruments_on = kept_in if was else a.instruments == "on"
    if instruments_on and not was and not (records_on and arm == "supervised"):   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--instruments on needs --records on (its record is read as the records are) and the arm supervised (the supervisor reviews each instrument)")
    INSTRUMENTS["on"] = instruments_on
    # B7 of s088's review (2026-12-14): a new session takes --instrument-example (the tool's line in plain words, with an example); a continued one keeps its tools' lines
    example_on = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("instrument_example", False)) if was else a.instrument_example == "on"
    if was and a.instrument_example and (a.instrument_example == "on") != example_on:
        ap.error(f"session {SID} works {'with' if example_on else 'without'} the instrument's example, so --instrument-example {a.instrument_example} does not apply to it")
    if example_on and not was and not instruments_on:   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--instrument-example on needs --instruments on (it is a part of the instrument's line)")
    if instruments_on and not was:   # the tools' lines: the instrument's line and its header, beside series and measure
        brief["tools"] = {**brief["tools"], "instrument": instruments.told(plain=example_on)}
    # 3e of 2026-12-18 (after s101, s104, s108): a new session with --instruments on takes --run-labels; a continued one keeps its own
    kept_rl = bool(json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("run_labels", False)) if was else None
    if was and a.run_labels and (a.run_labels == "on") != kept_rl:
        ap.error(f"session {SID} works with --run-labels {'on' if kept_rl else 'off'}, not {a.run_labels}")
    rl_on = kept_rl if was else a.run_labels == "on"
    if rl_on and not was and not instruments_on:   # a new session: no empty folder is left behind
        (tools.SESSION / "runs").rmdir()
        tools.SESSION.rmdir()
        ap.error("--run-labels on needs --instruments on (it reads the names of an instrument's runs)")
    RUN_LABELS["on"] = rl_on
    competitors = arm == "supervised" and (json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("competitors", False) if was else COMPETITORS or no_rival)   # a session keeps what it started with; the no-rival mode works with the questions' boxes
    COMP["on"] = competitors
    notebook = json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("notebook") == "on" if was else a.notebook == "on"   # a session keeps what it started with
    if was and a.notebook and (a.notebook == "on") != notebook:
        ap.error(f"session {SID} works with the notebook {'on' if notebook else 'off'}, not {a.notebook}")
    NOTEBOOK["on"] = notebook
    COMP["rival"] = not no_rival
    # the short format of the arm "hypotheses" (2026-11-22): a new session, or one that started in it; a session started before keeps the full format
    short = SHORT_FORMAT and arm == "hypotheses" and (was is None or json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("format") == "short")
    asks_budget = arm == "plain" or (arm == "hypotheses" and not short)   # the formats that still have budget_request (the turn's text names it)
    schema, system = built_texts(schema, system, brief, arm, competitors, short, rival=not no_rival)   # the instructions and the format, as every text audit reads them too
    why_schema = schema["properties"]["whys"]["items"] if "whys" in schema["properties"] else None   # a restated guess (the arm "supervised", 2026-11-22)
    RV = "competes_with" if competitors else "rival"   # stage 5: the repair names an existing guess
    repair_schema = {"type": "object", "additionalProperties": False, "required": ["decision_rule", RV, "rival_predicts", "runs"], "properties": {   # a repaired test (the arm "supervised", 2026-11-22)
        "decision_rule": {"type": "string"}, RV: {"type": "string", **({"pattern": "^Y[0-9]+$", "description": "the id of an existing live guess the rule competes with (not the hypothesis's own)"} if competitors else {})}, "rival_predicts": {"type": "string", "enum": ["held", "failed"]},
        "runs": {"type": "array", "items": schema["properties"]["experiment"]["anyOf"][0]["properties"]["runs"]["items"], "description": "only if the simulations must change; empty keeps them"}}}
    if no_rival:   # the no-rival mode (2026-12-10): a repaired test is its rule and its simulations
        repair_schema = {**repair_schema, "required": ["decision_rule", "runs"], "properties": {k: v for k, v in repair_schema["properties"].items() if k in ("decision_rule", "runs")}}
    judged, judge_written = {}, set()   # each pair of a guess and a hypothesis is judged once in a session: a second attempt of the same turn gets the same reading
    def judge_fn(why, h):
        k = (why["guess"], h["text"])
        if k not in judged:
            stage("judge")
            judged[k] = judge_link(model, brief, why, h)
        return judged[k]
    # gate 0 of the arm "supervised": each new guess is read by the supervisor against the records it cites, once for a statement (a second attempt of the same
    # turn gets the same reading). A guess with a defect is refused the first time; a guess about the same records stated after that is accepted whatever the
    # supervisor finds, and its review says so: the supervisor can be wrong, and it must not be able to stop the work
    grounded, refused_about, ground_written = {}, {}, set()
    def ground_take(k, w, g, saw):
        """A guess's reading, by itself or in the batched first review: whether it is refused (once in a turn for the same records), kept for the turn."""
        about = tuple(sorted(w["about"]))
        warning = g["defect"] in GROUND_WARNINGS or (IDEAS["on"] and g["defect"] == "repeats")   # recorded, and the guess is accepted (2026-11-22, after s050 and s051); --ideas on: a repeat is joined (sort_out), or stands as its own
        scope = (turn if REFUSED_ONCE == "turn" else None, about)   # once in a turn (the coherence audit, 2026-11-22: it was once in the session)
        refuse = g["defect"] != "none" and not warning and not refused_about.get(scope)
        if refuse:
            refused_about[scope] = 1
        grounded[k] = {**g, "saw": saw, "refuse": refuse, "warning": warning, "result": w["result"], "guess": w["guess"]}
    def ground_fn(w):
        k = gkey(w)
        if k not in grounded:
            try:
                stage("ground")
                g, saw = ground_of(model, brief, ledger, w)
            except (ValueError, KeyError, TypeError) as e:
                g, saw = {"records_show": "", "nearest_earlier": "none", "defect": "none", "because": f"the supervisor's reading could not be read ({type(e).__name__}): the guess is accepted unread", "unread": True}, ""
            ground_take(k, w, g, saw)
        return grounded[k]
    prereviewed = {}   # test_key -> (the batched first review's answer for that test, what was shown): taken by round 1 instead of a call of its own
    def prefetch(parsed, mode_now):
        """The batched first review of this reply (stage 4 of the coherence audit, 2026-11-22): a dry run of sort_out (no call to anyone) finds the new
        guesses and tests the harness accepts; those not yet read are asked in one request; the answers fill the caches the single reviews use."""
        found = []
        if prereviewed.get("turn") != turn:   # an answer no round took does not outlive its turn (B5: s055 turn 10, H14)
            prereviewed.clear()
            prereviewed["turn"] = turn
        def collect(w):
            k = gkey(w)
            if k not in grounded and k not in [x[0] for x in found]:
                found.append((k, json.loads(json.dumps(w))))
            return {"records_show": "", "nearest_earlier": "none", "defect": "none", "because": "", "refuse": False, "warning": False}
        try:
            ok0, _no0 = sort_out(json.loads(json.dumps(parsed)), brief, ledger, max(0, budget - sims), mode_now, insist=not asked, judge=None, supervised=True, ground=collect, short=short, restate=None)
        except Exception:   # the real pass says what is wrong; the batch is only a way to ask sooner
            return
        tests, new = [], {}
        ex0 = ok0.get("experiment")
        if ex0 is not None and ex0.get("kind") == "test":
            n_h, n_y = sum(r["type"] == "hypothesis" for r in ledger), sum(r["type"] == "why" for r in ledger)
            hyps, whys = {f"H{n_h + i + 1}": h for i, h in enumerate(ok0["hypotheses"])}, {f"Y{n_y + i + 1}": w for i, w in enumerate(ok0["whys"])}
            ys = {gkey(w): y for y, w in whys.items()}
            new = {ys[k]: f"NEW{i + 1}" for i, (k, _) in enumerate(found) if k in ys}   # the id each new guess will have, by its name in the request
            pseudo = ledger + [{"id": y, "type": "why", "turn": turn, "by": "model", "parent": None, "body": w} for y, w in whys.items()] + [{"id": k, "type": "hypothesis", "turn": turn, "by": "model", "parent": None, "body": h} for k, h in hyps.items()]   # the reply's own guesses and hypotheses, as they will be recorded
            for hid in ex0.get("tests") or []:
                if any(rival_check(d, pseudo, competitors) or rule_size_problem(d) for d in ex0.get("decision_rules") or [] if d.get("for") == hid):
                    continue   # refused by the harness before any review
                h = hyps.get(hid) or next((r["body"] for r in ledger if r["type"] == "hypothesis" and r["id"] == hid), None)
                if h is None:
                    continue
                w = whys.get(h.get("from_why")) or next((r["body"] for r in ledger if r["type"] == "why" and r["id"] == h.get("from_why")), None)
                key = test_key(ex0, hid, h.get("text"))
                if key not in prereviewed:
                    tests.append((hid, ex0, _case(ledger, hid, [d for d in ex0.get("decision_rules") or [] if d.get("for") == hid], h=h, w=w), key))
        if len(found) + len(tests) < 2:   # one item is asked alone, as before: nothing to share
            return
        try:
            stage("review")
            g_ans, t_ans, saw = first_review(model, brief, ledger, [w for _, w in found], [(hid, ex, case) for hid, ex, case, _ in tests], tledger=pseudo if tests else None, new=new if tests else None)
        except (ValueError, KeyError, TypeError, IndexError, AttributeError) as e:   # a model server error ends the session, as at any other call
            append(ledger, turn, "note", ledger[-1]["id"] if ledger else None, {"text": f"the supervisor's batched first review could not be read ({type(e).__name__}): each new guess and test is asked alone"})
            return
        own = {g: y for y, g in new.items()}
        for i, ((k, w), x) in enumerate(zip(found, g_ans)):
            m = re.match(r"\s*([YH]\d+)\b", str((x or {}).get("nearest_earlier") or "")) if isinstance(x, dict) else None
            if m and own.get(f"NEW{i + 1}") == m.group(1):   # the guess compared with itself (s056): not taken, the guess is read alone
                append(ledger, turn, "note", ledger[-1]["id"] if ledger else None, {"text": f"the supervisor's batched reading of new guess NEW{i + 1} named the guess itself ({m.group(1)}) as its nearest earlier guess: that reading is not taken, and the guess is read alone"})
                continue
            if isinstance(x, dict):
                try:
                    g, _saw = ground_of(model, brief, ledger, w, pre=x, pre_saw=saw)
                    ground_take(k, w, g, saw)
                except (ValueError, KeyError, TypeError):
                    pass   # an item that cannot be read: that guess is asked alone
        ided = lambda v: re.sub(r"\bNEW\d+\b", lambda m: own.get(m.group(0), m.group(0)), v) if isinstance(v, str) else v   # B4: in what is said about a test, a new guess by the id it has in the ledger
        for (hid, ex, case, key), x in zip(tests, t_ans):
            if isinstance(x, dict):
                prereviewed[key] = ({k: ided(v) for k, v in x.items()}, saw)
    restated_cache = {}
    def restate_fn(w, why, by):
        """One restatement of a guess that was not accepted (the arm "supervised", 2026-11-22): a short call to the researcher with the reason, the guess as
        stated, what was learned since its last guess and what was measured; the guess's own format. Returns the restated guess, or None (not readable)."""
        k = (" ".join(str(w.get("guess")).split()), why)
        if k in restated_cache:   # a second attempt of the same turn: the same restatement
            return restated_cache[k]
        flat = lambda v: " ".join(str(v).split())
        since = learned_since(ledger)
        user = (f"YOUR GUESS WAS NOT ACCEPTED AS YOU STATED IT ({'the supervisor' if by == 'supervisor' else 'the harness'}): {flat(why)}\n\nTHE GUESS AS YOU STATED IT:\n  about: {', '.join(map(str, w.get('about') or []))}\n"
                f"  result: {flat(w.get('result'))}\n  guess: {flat(w.get('guess'))}\n  revises: {w.get('revises')}\n" + (f"  competes_with: {w.get('competes_with')}\n" if COMP["on"] else "") + "\nWHAT WAS LEARNED SINCE YOUR LAST GUESS:\n"
                + ("\n".join(record_line(r, ledger) for r in ledger if r["id"] in (since or ()) and r["type"] != "simulation") or "  nothing") + "\n"
                + cited_part(w.get("about"), ledger) + measures_part(brief) + f"WHAT HAS BEEN MEASURED SO FAR:\n{_measured(ledger)}\n\n" + notebook_part(ledger) + "Restate this guess once, in the same form: about (the ids of the records it starts from), result (that result, with its numbers), "
                "guess (what in the system would make it so), revises (the id of an earlier guess it states more exactly, or null)"
                + (", competes_with (the id of an earlier guess whose result it explains by another cause, or null: a guess competes with a guess or revises it, never both)" if COMP["on"] else "")
                + ". It is taken as you restate it; if it still does not meet "
                "the rule above, it is recorded as contested. Answer with one JSON object.")
        try:
            stage("restate", by=by)
            content, _d, _f, _u = called("researcher", model, RESTATE_SYSTEM, user, why_schema, a.draft == "on", a.temperature, min(a.max_tokens, SHORT_CALL_TOKENS))
            count["calls"] += 1
            out = json.loads(content)
            out = findings_in_whys({"whys": [out]}, ledger)["whys"][0] if isinstance(out, dict) else None
        except ValueError:
            out = None
        restated_cache[k] = out
        return out
    judge = judge_fn if a.judge == "on" and arm == "hypotheses" else None   # the supervised arm has the supervisor's review of the test in its place
    tol_given = type((brief.get("goal") or {}).get("tolerance")) in (int, float)   # tools.check_brief has made sure it is a number of per cent between 0 and 100
    TOLERANCE = float(brief["goal"]["tolerance"]) if tol_given else DEFAULT_TOLERANCE
    decision_rules.EQUAL_WITHIN = TOLERANCE   # == holds within the tolerance, as the turn's text says two results are equal (the coherence audit, 2026-11-22)
    a.budget = brief["limits"]["simulations"] if a.budget is None else a.budget
    a.max_tokens = a.max_tokens or (32000 if a.draft == "on" else 3000)
    limit = brief["limits"]["simulations"]  # the most simulations the session can ever be granted
    LEDGER, meta = tools.SESSION / "ledger.jsonl", tools.SESSION / "session.json"
    if a.budget > limit:
        if not meta.exists():  # a new session that cannot start leaves no empty folder behind
            (tools.SESSION / "runs").rmdir()
            tools.SESSION.rmdir()
        ap.error(f"the starting budget is at most the brief's limit of {limit} simulations")
    def refuse(text):   # a new session that cannot start leaves no empty folder behind
        if not meta.exists():
            (tools.SESSION / "runs").rmdir()
            tools.SESSION.rmdir()
        ap.error(text)
    # each agent's model (the supervisor's since 2026-11-30, the researcher's since 2026-12-01): a new session takes --researcher-model and
    # --supervisor-model; a continued one keeps its own (a session started before its agent's model could be chosen: the model server's)
    was_flags = json.loads(meta.read_text()).get("flags", {}) if meta.exists() else {}
    for who, D, chosen, spec, most in [("researcher", RES, a.researcher_model, a.researcher_providers, a.max_tokens)] + ([("supervisor", SUP, a.supervisor_model, a.supervisor_providers, remote_room(9000)[0])] if arm == "supervised" else []):
        kept = was_flags.get(who) if isinstance(was_flags.get(who), dict) else None
        if kept:
            D.update(model=kept.get("model") or s3_model.get(who, model), server=kept.get("server_id", "local"), providers=kept.get("providers", "any"), takes_temperature=kept.get("takes_temperature", True))
        elif meta.exists() or chosen == "local":
            D.update(model=s3_model.get(who, model), server="local")
        else:
            D.update(model=chosen, server="openrouter", providers=spec or default_providers(chosen))
        if not re.fullmatch(PROVIDERS_RE, D["providers"]):
            refuse(f"--{who}-providers is any, fp8 or provider tags separated by commas, not {D['providers']!r}")
        if D["server"] == "local" and not D["model"]:
            refuse(f"the {who}'s model is the model server's, and the model server ({API}) does not answer")
        if D["server"] == "openrouter":
            REMOTE[D["model"]] = OPENROUTER
            if globals()["ask"] is ASK0 and not os.environ.get("OPENROUTER_API_KEY"):   # a real session: it would fail at the agent's first request
                refuse(f"the {who}'s model {D['model']} is on OpenRouter and OPENROUTER_API_KEY is not set in this process's environment")
            if globals()["ask"] is ASK0 and not meta.exists():   # a new real session: the model, its providers, the answer format, a draft, the most tokens
                D["providers"], wrong, D["takes_temperature"] = check_remote(D["model"], spec, most)
                if wrong:
                    refuse(f"the {who}'s model: {wrong}")
    remote = [(who, D["model"], most) for who, D, most in [("researcher", RES, a.max_tokens)] + ([("supervisor", SUP, remote_room(9000 + 2000 * 4)[0])] if arm == "supervised" else []) if D["server"] == "openrouter"]
    if remote and globals()["ask"] is ASK0 and not meta.exists():   # a new real session: the key can pay for one request of each agent on OpenRouter
        short_of = credit_problem(remote)
        if short_of:
            refuse(short_of)
    s3_record(s3, refuse)   # S3: each agent's model at its own server, checked
    model = RES["model"]   # the researcher's (and the judge's) model from here on; the supervisor's is SUP["model"]
    if not meta.exists():  # the session's own record of what it was given; the scheduling policy is not in it
        res_rec = {"model": RES["model"], "server": SERVERS[RES["server"]], **({"providers": RES["providers"]} if RES["server"] == "openrouter" else {}), **({"temperature": "its own: none of its providers takes a temperature"} if not RES["takes_temperature"] else {})}
        meta.write_text(json.dumps({"id": SID, "brief": brief["id"], "model": model, "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                    "models": {"researcher": res_rec, **({"judge": dict(res_rec)} if arm == "hypotheses" and a.judge == "on" else {}),
                                               **({"supervisor": {"model": SUP["model"], "server": SERVERS[SUP["server"]], **({"providers": SUP["providers"]} if SUP["server"] == "openrouter" else {}), **({"temperature": "its own: none of its providers takes a temperature"} if not SUP["takes_temperature"] else {})}} if arm == "supervised" else {})},
                                    "flags": {"budget": a.budget, "draft": a.draft, "max_tokens": a.max_tokens, **({"draft_tokens": draft_tokens(a.max_tokens)} if a.draft == "on" else {}), "room": "told in every request; the harness ends a thinking at its limit and asks for the answer (2026-12-08)", "temperature": a.temperature, "baseline": a.baseline, "judge": a.judge if arm == "hypotheses" else "off", **({"arm": arm} if arm != "hypotheses" else {"format": "short"} if short else {}), **({"competitors": True} if competitors else {}), **({"notebook": "on"} if notebook else {}), **({"no_rival": True} if no_rival else {}), **({"ideas": True} if ideas else {}), **({"look_for": True} if look_for else {}), **({"test_look": True} if test_look_on else {}), **({"shown_by_reading": True} if shown_on else {}), **({"run_start": True} if RUN_START["on"] else {}), **({"findings_all": True} if FINDINGS_ALL["on"] else {}), **({"ground_restated": True} if GROUND_RESTATED["on"] else {}), **({"findings_first": True} if FINDINGS_FIRST["on"] else {}), **({"shown_same_answer": True} if SHOWN_SAME["on"] else {}), **({"keep_open": True} if KEEP_OPEN["on"] else {}), **({"evidence_checks": True} if EVIDENCE_CHECKS["on"] else {}), **({"run_labels": True} if RUN_LABELS["on"] else {}), **({"close_by_idea": True} if CLOSE_BY_IDEA["on"] else {}), **({"close_part": True} if CLOSE_PART["on"] else {}), **({"both_agree": True} if BOTH_AGREE["on"] else {}), **({"compact_record": True} if COMPACT["on"] else {}), **({"shared_picture": True} if SHARED_PICTURE["on"] else {}), **({"keep_run_prediction": True} if KEEP_RAN["on"] else {}), **({"flows_per_server": True} if FLOWS["on"] else {}), **({"trim": True} if TRIM["on"] else {}), **({"one_name": True} if ONE_NAME["on"] else {}), **({"report_tree": True} if REPORT_TREE["on"] else {}), **({"prediction_source": True} if PRED_SOURCE["on"] else {}), **({"number_context": True} if NUMBER_CONTEXT["on"] else {}), **({"untested_label": True} if UNTESTED_LABEL["on"] else {}), **({"report_lines": True} if REPORT_LINES["on"] else {}), **({"untested_list": True} if UNTESTED_LIST["on"] else {}), **({"records": True} if records_on else {}), **({"instruments": True} if instruments_on else {}), **({"instrument_example": True} if example_on else {}), **({"change_fixed": True, "fixed_open": FIXED["open"]} if change_fixed else {}), **({"picture": True} if pictures else {}), **({"idle_note": True} if IDLE_NOTE["on"] else {}), **({"not_yet_run": True} if NOT_RUN["on"] else {}), **({"gap_limit": True} if GAP_LIMIT["on"] else {}),
                                              "researcher": {"model": RES["model"], "server_id": RES["server"], **({"providers": RES["providers"], "draft_rule": "on OpenRouter the harness ends the draft at draft_tokens, as the model server does"} if RES["server"] == "openrouter" else {}), **({"takes_temperature": False, "temperature_rule": "its own: none of its providers takes a temperature: the flag temperature is not sent"} if not RES["takes_temperature"] else {})},
                                              **({"supervisor": {"model": SUP["model"], "server_id": SUP["server"], **({"providers": SUP["providers"]} if SUP["server"] == "openrouter" else {}), "temperature": 0 if SUP["takes_temperature"] else None, **({"takes_temperature": False, "temperature_rule": "its own: none of its providers takes a temperature"} if not SUP["takes_temperature"] else {}), **({"max_tokens": remote_room(9000)[0], "draft_tokens": REMOTE_DRAFT, "follow_up_tokens": remote_room(AGAIN_TOKENS)[0], "draft_rule": f"on OpenRouter the draft may run to {REMOTE_DRAFT} tokens; the answer keeps the room it has on the model server"} if SUP["server"] == "openrouter" else {"max_tokens": 9000, "draft_tokens": draft_tokens(9000, True), "follow_up_tokens": AGAIN_TOKENS}), "questions": ("follows, honest, consistent" if no_rival else "follows, honest, consistent, correct") if competitors else "rival and defect", **({"rulings": "none: the harness rules from the checks (the no-rival mode)"} if no_rival else {}), "first_review": "one request for the new guesses and tests of a reply" if BATCH_FIRST else "one request each", "sees": "the brief's description, the guess, the hypothesis, the decision rules, the planned simulations, the measured numbers; not the researcher's observations or reasons"}} if arm == "supervised" else {})}, "given": brief, "prompt": system}, indent=1) + "\n")
    if s3 and not was_flags:   # S3: a new session records each agent's own server (a continued one keeps its record)
        m = json.loads(meta.read_text())
        for who, D in (("researcher", RES), ("supervisor", SUP), ("judge", RES)):
            if D["model"] is not None and D["server"] == "local":
                if isinstance(m.get("flags", {}).get(who), dict):
                    m["flags"][who]["server_url"] = api_of(D["model"])
                if isinstance(m.get("models", {}).get(who), dict):
                    m["models"][who]["server"] = f"the model server on this machine ({api_of(D['model'])})"
        meta.write_text(json.dumps(m))
    print(f"session {SID} (brief {brief['id']}): {tools.SESSION}", flush=True)
    ledger = load_ledger()
    fresh = not ledger   # a new ledger: the baseline runs now (inside the guard below, after the stop handlers: the coherence audit, 2026-11-22)
    turn, sims, tool_only, pending, budget = max([r["turn"] for r in ledger], default=0), 0, 0, [], a.budget
    stay, stay_next = 0, False   # the calls of the researcher after the first in this turn; whether the next call stays in this turn (CONTINUES)
    asked = False  # whether the model was already asked for the verdicts that were missing when it sent its report
    held_turns = set()  # the turns in which a report was held back for findings never looked at (at most FINDING_HOLDS)
    giving_up = False  # set after UNUSABLE turns in a row without a usable answer: the next turn is the last and takes only the report
    free_left = FREE_TURNS  # the turns after the budget is used up in which the researcher may still look and test on simulations already run (s048)
    if not fresh:   # a continued session (the coherence audit, 2026-11-22: it got its whole budget again): what it used, was granted and where it stands, from its ledger
        sims = sum(1 for r in ledger if r["type"] == "simulation" and r["turn"] >= 1 and "same_as" not in r["body"])
        grants = [int(g.group(1)) for r in ledger if r["type"] == "note" and (g := re.search(r"the budget is now (\d+)", str(r["body"].get("text") or "")))]
        budget = grants[-1] if grants else budget
        free_left = max(0, FREE_TURNS - sum(1 for r in ledger if r["type"] == "turn" and r["body"].get("last_turn") == "free"))
        giving_up = any(r["type"] == "turn" and r["body"].get("last_turn") == "report" for r in ledger)
    how, unusable = None, 0  # how the session ended (None while it runs); turns in a row without a usable answer
    count = {"calls": 0, "length": 0}  # requests answered by the model server, and how many of them ended with finish_reason "length"

    def sup_log(rid, gate, saw, answer):
        """Beside the ledger: what the supervisor was shown for one of its records, and what it answered (no tool reads it; the page shows it on request)."""
        with (tools.SESSION / SUPERVISOR_FILE).open("a") as f:
            f.write(json.dumps({"id": rid, "turn": turn, "gate": gate, "shown": saw, "answer": answer}) + "\n")


    # ---- the review of a test before it runs, in rounds (the arm "supervised"; 2026-11-22, the operator, after the reviews of s047 and s050) ----
    objected = {}   # hypothesis -> the supervisor's last feedback, for a test run although it still objected (AFTER_ROUNDS "contested")
    def round_label(approved, n):
        return "approved" if approved else AFTER_ROUNDS if n >= REVIEW_ROUNDS else "sent_back"

    def test_of(ex, hid):
        """One test of an experiment as an experiment of its own: its rules, the simulations they name, its needs."""
        return without_tests(ex, [h for h in ex.get("tests") or [] if h != hid])

    def record_round(hid, n, test, rev, saw, by="supervisor", label=None):
        """One round of the review of a test: the test as proposed, the boxes and the feedback, the round and the decision. By the supervisor, or by the
        harness when its own checks refused the repaired test (in the last round: not_run, the coherence audit, 2026-11-22: it was "contested", the
        supervisor's word, for a test that did not run). Returns (the record's id, the decision)."""
        label = label or round_label(rev.get("approved"), n)
        if competitors and by == "supervisor" and not rev.get("approved") and (rev.get("missing") or (label == "contested" and rev.get("consistent") != "pass")):
            label = "held"   # stage 5: the competing cause is no guess yet (no repair this turn), or after the last round the test does not test its claim: not run, the hypothesis stays open
        gid = append(ledger, turn, "review", hid, {"for": hid, "gate": "design", "round": n, "decision": label,
                                                  "test": {"decision_rules": [{k: d.get(k) for k in (("decision_rule", "rival", "rival_predicts") if COMP["rival"] else ("decision_rule",)) + (("competes_with",) if d.get("competes_with") else ())} for d in (test or {}).get("decision_rules") or []],
                                                           "runs": [{"label": r.get("label"), "params": r.get("params"), **({"structure": r["structure"]} if r.get("structure") else {})} for r in (test or {}).get("runs") or [] if isinstance(r, dict)]},
                                                  "rules": [d.get("decision_rule") for d in (test or {}).get("decision_rules") or []],
                                                  "simulations": next((x.get("simulations") for x in (test or {}).get("needs") or [] if x.get("for") == hid), [r.get("label") for r in (test or {}).get("runs") or []]),
                                                  **{k: v for k, v in rev.items() if k != "approved"}}, by=by)
        if by == "supervisor":
            sup_log(gid, "design", saw, rev)
        if rev.get("cut"):
            append(ledger, turn, "note", gid, {"text": f"the harness cut {rev['cut']} part(s) of the supervisor's feedback on the test of {hid} (round {n}): they wrote a decision rule, and the repair is the researcher's"})
        return gid, label

    def held_note(hid, gid, rev):
        """A test held by the supervisor (stage 5): not run in this turn, and its hypothesis stays open; the note says why and what to do."""
        own = next((r["body"].get("from_why") for r in ledger if r["type"] == "hypothesis" and r["id"] == hid), None)
        append(ledger, turn, "note", gid, {"text": (f"the test of {hid} is not run in this turn and {hid} stays open: the supervisor names a competing cause that is none of your guesses: {rev['missing']} "
                                                    f"Write it as a guess (competes_with: {own}), then test {hid} against it" if rev.get("missing") else
                                                    f"the test of {hid} is not run and {hid} stays open: after the last round it does not test its claim (Consistent failed): {rev.get('consistent_why')}"),
                                           "part": f"test of {hid}", "reason": "held by the supervisor"})

    def drop_after(hid, feedback, n):
        append(ledger, turn, "drop", hid, {"for": hid, "why": f"the supervisor still refused its test after round {n} of {REVIEW_ROUNDS}: {feedback}"}, by="harness")

    def design_round_one(ex):
        """Round one of each test of an experiment: the harness refuses, with no call, a rule whose rival is missing or would pass it too
        (rival_problem, as in the arm "hypotheses"); the supervisor reviews each other test. Returns (the experiment of the tests that run now,
        or None; the tests sent back for repair: (hypothesis, its test, the review, the review's id, the experiment's simulations))."""
        bad = {}
        for d in ex.get("decision_rules") or []:
            why = rival_check(d, ledger, competitors) or rule_size_problem(d)
            if why and d.get("for") not in bad:
                bad[d.get("for")] = why
        for h, why in bad.items():
            append(ledger, turn, "note", h, {"text": f"refused part of the answer: test of {h}. Reason: {why}. The other parts of that answer were accepted.", "part": f"test of {h}", "reason": why})
        every = list(ex.get("runs") or [])
        if bad:
            ex = without_tests(ex, list(bad))
            if ex is None:
                return None, []
        held, gone, gone_h = [], [], []
        ahead = {}   # hypothesis -> the text of its first review's request, sent ahead with the others (2026-11-27)
        AHEAD.clear()
        if TOGETHER:
            h_text = lambda hid: next((r["body"].get("text") for r in ledger if r["type"] == "hypothesis" and r["id"] == hid), "")
            alone = [hid for hid in ex["tests"] if test_key(ex, hid, h_text(hid)) not in prereviewed or restated_since(ledger, turn, ex, hid)]
            reqs = [(hid, asked_first(lambda take, hid=hid: review_design(model, brief, ledger, ex, hid, ask_fn=take))) for hid in alone] if len(alone) > 1 else []
            reqs = [(hid, r) for hid, r in reqs if r]
            if len(reqs) > 1:
                for hid, _r in reqs:
                    stage("design", hid, 1)
                supervise_ahead(model, [(u, sc, mt, {"step": "design", "about": hid, "round": 1, "by": None}) for hid, (u, sc, mt) in reqs])
                ahead = {hid: u for hid, (u, _sc, _mt) in reqs}
        for hid in ex["tests"]:
            test = test_of(ex, hid)
            pre = prereviewed.pop(test_key(ex, hid, next((r["body"].get("text") for r in ledger if r["type"] == "hypothesis" and r["id"] == hid), "")), None)   # its answer in the batched first review
            moved = restated_since(ledger, turn, ex, hid) if pre is not None else []
            if moved:   # 2026-11-27 (s065 H3): that answer read a guess as first stated, and the guess was restated in this turn: the test is reviewed again, alone
                pre = None
            try:
                if pre is None and ahead.get(hid) not in AHEAD:
                    stage("design", hid, 1)
                rev, saw = review_or_cannot(lambda text, hid=hid: append(ledger, turn, "note", hid, {"text": text}), model, brief, ledger, ex, hid, pre=pre[0] if pre else None, pre_saw=pre[1] if pre else None)
                if moved:
                    rev["after_restatement"] = moved
            except (ValueError, KeyError, TypeError) as e:
                append(ledger, turn, "note", hid, {"text": f"the supervisor's review of the test of {hid} could not be read ({type(e).__name__}): the test is run unreviewed"})
                continue
            gid, label = record_round(hid, 1, test, rev, saw)
            if label == "held":
                held_note(hid, gid, rev)
                gone_h.append(hid)
                continue
            if label == "sent_back":
                held.append((hid, test, rev, gid, every))
            elif label == "contested":
                objected[hid] = rev["feedback"]
            elif label == "dropped":
                drop_after(hid, rev["feedback"], 1)
                gone.append(hid)
        out = without_tests(ex, [h for h, *_ in held] + gone + gone_h) if held or gone or gone_h else ex
        return out, held

    def repaired(test, hid, rp, every, reserved=0, refused_runs=()):
        """The test as the researcher repaired it, made whole and checked by the harness as any test: (the test, what is wrong with it, or None)."""
        rule = {"for": hid, "decision_rule": rp.get("decision_rule"), **({"competes_with": rp.get("competes_with")} if competitors else {"rival": rp.get("rival")}), "rival_predicts": rp.get("rival_predicts")} if not no_rival else {"for": hid, "decision_rule": rp.get("decision_rule")}
        # runs given replace the simulations of the same label and add new ones; the others are kept (the coherence audit, 2026-11-22: the prompt said
        # "only if they must change", while any list replaced all of them); what no rule names leaves below
        given = {r.get("label"): r for r in rp.get("runs") or [] if isinstance(r, dict)} if isinstance(rp.get("runs"), list) else {}
        base = [r for r in test.get("runs") or [] if isinstance(r, dict)]
        base += [r for r in every if isinstance(r, dict) and r.get("label") not in {q.get("label") for q in base}]
        for r in refused_runs:   # the refused repair's simulations may be named again (s056 H5); each label once (the review of 2026-11-27, B1: s063 G30 held q100 twice)
            if isinstance(r, dict) and r.get("label") not in {q.get("label") for q in base}:
                base.append(r)
        runs = [dict(given.pop(r.get("label"), r)) for r in base] + [dict(r) for r in given.values()]
        bad = bad_labels(runs)   # a label a rule cannot name is refused as a label, before the rule is read (2026-12-04, s075 H15)
        named = set(re.findall(r"@([A-Za-z0-9_]+)", str(rule.get("decision_rule") or "")))
        if named and not bad and any(r.get("label") in named for r in runs):   # the simulations the repaired rule no longer names leave before anything is counted (s055 H7)
            runs = [r for r in runs if r.get("label") in named]
        t2 = {"kind": "test", "tests": [hid], "question": test.get("question") or "", "measurements": list(MEASURES.values()) or test.get("measurements") or [], "runs": runs, "decision_rules": [rule],   # every measurement of the answer: a repaired rule may name one a sibling test defined
              "varied": varied_of(runs, brief), "control": None}
        if not isinstance(rule["decision_rule"], str) or not rule["decision_rule"].strip():
            return t2, "the repaired test needs a decision rule"
        if bad:
            return t2, label_refusal(bad)
        why = rival_check(rule, ledger, competitors) or rule_size_problem(rule)
        if why:
            return t2, why
        try:   # in the order of the normal path (s052, 2026-11-22: a repair's network change that could not be applied stopped the session)
            needs, why, idle = lean_needs(t2, brief)
            if why:
                return t2, why
            t2 = {**t2, "needs": needs}
            why = experiment_problem(t2, brief, ledger, None, states(ledger)[0], lean=True)   # the experiment as sent: labels, knobs, its network changes
            if why:
                return t2, why
            t3, cuts = trim(t2, brief, ledger)
            if t3 is None:
                return t2, "; ".join(w for _, w in cuts) or "no simulation of the repaired test can be run"
            needs, why, idle = lean_needs(t3, brief)
            if why:
                return t3, why
            t3 = without_tests({**t3, "needs": needs}, []) or t3   # the simulations no rule names leave
            why = experiment_problem(t3, brief, ledger, max(0, budget - sims - reserved), states(ledger)[0], lean=True)   # within what the approved tests of this turn leave
            return t3, why
        except (ValueError, KeyError, TypeError) as e:   # whatever the harness cannot check in a repair refuses that round, with its reason; it never stops the session
            return t2, f"the repaired test could not be checked: {' '.join(str(e).split())[:300]}"

    def repair_user(hid, test, n, who, feedback, reserved=0, refused=None, stands=None):
        """What the researcher is given to repair one test: the hypothesis and its guess, the test as proposed, the round, the feedback, the records the
        feedback and the guess cite, what was measured, the measurements of the answer, the knobs, and how a network change is written."""
        flat = lambda v: " ".join(str(v).split())
        h = next((r["body"] for r in ledger if r["type"] == "hypothesis" and r["id"] == hid), {})
        y = next((r["body"] for r in ledger if r["type"] == "why" and r["id"] == h.get("from_why")), {})
        rules = "".join(f"  decision rule: {flat(d.get('decision_rule'))}\n" + ("" if no_rival else (f"  competes_with: {d.get('competes_with')}\n" if competitors else f"  rival: {flat(d.get('rival'))}\n") + f"  rival_predicts: {d.get('rival_predicts')}\n") for d in test.get("decision_rules") or [])
        runs = "".join(f"  {r.get('label')} {{{', '.join(f'{k}={v}' for k, v in (r.get('params') or {}).items())}}}" + (f"; network changed: {edits_say(edits_of(r))}" if edits_of(r) else "") + (f"; {fixed_items_say(fixed_checked(r)[0])}" if FIXED["on"] and fixed_checked(r)[0] else "") + "\n" for r in test.get("runs") or [] if isinstance(r, dict))
        knobs = "; ".join(f"{k} ({', '.join(map(str, v['choices'])) if 'choices' in v else str(v['min']) + ' to ' + str(v['max'])})" for k, v in brief["knobs"].items())
        ids = {r["id"]: r for r in ledger}
        cited = [i for i in dict.fromkeys(re.findall(r"\b([A-Z]{1,2}\d+)\b", str(feedback)) + [a_ for a_ in y.get("about") or [] if isinstance(a_, str)]) if i in ids and ids[i]["type"] in LEARNED + ("simulation",)]
        mine = "".join(f"  {m['name']} = {m['stat']} of {m['of']}" + (f" against the level {m['level']}" if m.get("level") is not None else "") + "\n" for m in MEASURES.values())
        left = max(0, budget - sims - reserved)
        example = change_example(brief) if may_change(brief) else None
        return (f"YOUR TEST OF {hid} WAS SENT BACK BEFORE IT RAN. This is round {n} of at most {REVIEW_ROUNDS}.\n\nYOUR GUESS {h.get('from_why')}: {flat(y.get('guess'))}\n"
                f"YOUR HYPOTHESIS {hid}: {flat(h.get('text'))}\n\nTHE TEST AS PROPOSED:\n{rules}  simulations:\n{runs}\n"
                + (f"YOUR LAST REPAIR, WHICH THE HARNESS COULD NOT USE (the test above stands until a repair is accepted):\n" + "".join(f"  decision rule: {flat(d.get('decision_rule'))}\n" for d in refused.get("decision_rules") or [])
                   + "  simulations:\n" + "".join(f"  {r.get('label')} {{{', '.join(f'{k}={v}' for k, v in (r.get('params') or {}).items())}}}" + (f"; network changed: {edits_say(edits_of(r))}" if edits_of(r) else "") + (f"; {fixed_items_say(fixed_checked(r)[0])}" if FIXED["on"] and fixed_checked(r)[0] else "") + "\n" for r in refused.get("runs") or [] if isinstance(r, dict)) if refused else "")
                + f"WHY IT WAS SENT BACK ({who}): {flat(feedback)}\n\n"
                + (f"THE SUPERVISOR'S OBJECTION TO THE TEST ABOVE, WHICH STILL STANDS: {flat(stands)}\n\n" if stands else "")
                + (live_guesses_text(ledger, hid) if competitors and not no_rival else "")
                + (f"THE RECORDS THE FEEDBACK AND YOUR GUESS CITE:\n" + "\n".join(record_line(ids[i], ledger) for i in cited) + "\n\n" if cited else "")
                + measures_part(brief) + f"WHAT HAS BEEN MEASURED SO FAR:\n{_measured(ledger, pictures=True)}\n\n" + (f"THE MEASUREMENTS YOUR ANSWER DEFINES (a rule may name them as name@label):\n{mine}\n" if mine else "") + f"THE KNOBS: {knobs}\n\n" + fixed_part(brief) + notebook_part(ledger) +
                "Repair this test only. The hypothesis's sentence and its guess stay as they are: a repair changes the rule" + (" and the simulations" if no_rival else ", the guess it competes with and the simulations") + ". If the objection is to the "
                "sentence itself, no repair meets it: send the test as it stands, and if it is then not run, drop the hypothesis in your next reply and state a new one. decision_rule: the comparison that decides the hypothesis, in the form of your instructions (numbers; measure@label; + - * / and parentheses; abs(), "
                f"min(), max(); one of < <= > >= == in each comparison; at most {COMPARISONS_MOST} comparisons, joined by AND and OR). "
                + ("" if no_rival else "competes_with: the id of an existing live guess the rule tells yours from (not your hypothesis's own guess nor one linked to it by revises); a competing cause you have not written as a guess cannot be named here: write it as a guess in your next reply. "
                   "rival_predicts: what the rule gives if that guess is true and yours false (held is refused: choose simulations where the two differ). " if competitors else
                   "rival: the strongest competing explanation you can think of, one sentence. rival_predicts: held or failed, what the rule gives if the rival is true (held is refused: choose simulations where the two differ). ")
                + "runs: only the simulations that are new "
                "or change, each with a label and a value for every knob: one with the label of a simulation of the test replaces it, the others are kept; an empty list keeps them all. "
                "A simulation your repaired rule does not name is not run. "
                "A rule that names only simulations already run cannot fail and is refused, unless it compares a measurement your answer defines (listed above), which is computed now from "
                "what those simulations recorded: " + (f"name at least one simulation that has not run yet ({left} can still run), or such a measurement." if left else "no new simulation can run now, so compare such a measurement.")
                + (" A simulation may change the network (structure), as your instructions describe: a run keeps its change unless the feedback is about it, and a run you give states its "
                   "whole change again. Each change states every field, for example, on this network: " + json.dumps(example) if example else
                   " A simulation may change the network (structure), as your instructions describe: a run keeps its change unless the feedback is about it." if may_change(brief) else ""))

    def repair_rounds(hid, test, rev, gid, every, reserved=0):
        """The rounds after the first for one test sent back: the researcher repairs it from the feedback (a short call that asks for the test only),
        the harness checks the repair, the supervisor reviews it; at most REVIEW_ROUNDS rounds, then AFTER_ROUNDS. Returns the test to run now, or
        None. A repair that cannot be read gives a note: the test does not run in this turn, and nothing else is refused."""
        say = lambda t: "; ".join(f"{d.get('decision_rule')}" + (f" (competes with {d['competes_with']})" if d.get("competes_with") else "") for d in (t or {}).get("decision_rules") or [] if d.get("for") == hid) + " | simulations: " + ", ".join(str(r.get("label")) for r in (t or {}).get("runs") or [] if isinstance(r, dict))   # v2 (B3): a round's test in a line
        n, parent, earlier, refused, refused_runs = 1, gid, [(1, "the supervisor", rev["feedback"], say(test))], None, []
        while True:
            who, feedback = earlier[-1][1], earlier[-1][2]
            stands = next((f for _n, w, f, _t in reversed(earlier) if w == "the supervisor"), None) if who != "the supervisor" else None   # B2: the supervisor's objection still stands after a refusal by the harness
            user = repair_user(hid, test, n + 1, who, feedback, reserved, refused, stands)
            try:
                stage("repair", hid, n + 1)
                content, _d, _f, _u = called("researcher", model, (REPAIR_SYSTEM_NR if no_rival else REPAIR_SYSTEM_COMP if COMP["on"] else REPAIR_SYSTEM) + (structure_text(brief) if may_change(brief) else ""), user, repair_schema, a.draft == "on", a.temperature, min(a.max_tokens, SHORT_CALL_TOKENS))
                count["calls"] += 1
                rp = json.loads(content)
                if not isinstance(rp, dict):
                    raise ValueError("not an object")
            except ValueError as e:
                append(ledger, turn, "note", parent, {"text": f"your repair of the test of {hid} for round {n + 1} could not be read ({e}): the test is not run in this turn and {hid} stays open", "part": f"repair of {hid}", "reason": "could not be read"})
                return None
            n += 1
            rid = append(ledger, turn, "repair", parent, {"for": hid, "round": n, **{k: rp.get(k) for k in (("decision_rule",) if no_rival else ("decision_rule", "competes_with" if competitors else "rival", "rival_predicts"))}, "runs": rp.get("runs") or []})
            t2, problem = repaired(test, hid, rp, every, reserved, refused_runs)
            if problem:   # the harness's own checks: a round of its own, with its reason as the feedback
                gid, label = record_round(hid, n, t2, {"approved": False, "feedback": problem, "because": problem, "defect": "none"}, "", by="harness", label="not_run" if n >= REVIEW_ROUNDS else None)
                if label != "sent_back":   # the last round: a test the harness cannot use is not run, and its hypothesis stays open (the harness's refusal is no objection of the supervisor's)
                    append(ledger, turn, "note", gid, {"text": f"the test of {hid} is not run: its last repair could not be used ({problem}); {hid} stays open"})
                    return None
                earlier.append((n, "the harness", problem, say(t2)))
                parent, refused = gid, t2   # the test stays the last one the harness accepted: a refused repair is not what the next is read against
                refused_runs = [q for q in (t2.get("runs") or []) + (rp.get("runs") or []) if isinstance(q, dict)]   # but its simulations, as kept and as written, may be named again (s056 H5)
                continue
            try:
                stage("design", hid, n)
                rev, saw = review_or_cannot(lambda text, rid=rid: append(ledger, turn, "note", rid, {"text": text}), model, brief, ledger, t2, hid, round_no=n, earlier=earlier)
            except (ValueError, KeyError, TypeError) as e:
                append(ledger, turn, "note", rid, {"text": f"the supervisor's review of the repaired test of {hid} could not be read ({type(e).__name__}): the test is run unreviewed"})
                return t2
            gid, label = record_round(hid, n, t2, rev, saw)
            if label == "held":
                held_note(hid, gid, rev)
                return None
            if label == "approved":
                return t2
            if label == "contested":
                objected[hid] = rev["feedback"]
                return t2
            if label == "dropped":
                drop_after(hid, rev["feedback"], n)
                return None
            earlier.append((n, "the supervisor", rev["feedback"], say(t2)))
            parent, test, refused, refused_runs = gid, t2, None, []

    def rule_tests(ex):
        """Gate 2: the harness has checked the rules; the supervisor says what each check means. Its ruling is the hypothesis's verdict."""
        xid = next(r["id"] for r in reversed(ledger) if r["type"] == "experiment")
        AHEAD.clear()
        if TOGETHER and len(ex["tests"]) > 1 and not no_rival:   # the rulings of this experiment's tests, sent together (2026-11-27); rule_one then takes each answer in its turn
            reqs = [(hid, asked_first(lambda take, hid=hid: rule_request(xid, hid, take))) for hid in ex["tests"]]
            reqs = [(hid, r) for hid, r in reqs if r]
            if len(reqs) > 1:
                for hid, _r in reqs:
                    stage("ruling", hid)
                supervise_ahead(model, [(u, sc, mt, {"step": "ruling", "about": hid, "round": None, "by": None}) for hid, (u, sc, mt) in reqs])
                ruling_ahead.update({hid: u for hid, (u, _sc, _mt) in reqs})
        n0 = len(ledger)
        for hid in ex["tests"]:
            rule_one(xid, hid)
        AHEAD.clear()
        ruling_ahead.clear()
        if no_rival and TEST_LOOK["on"]:   # --test-look on (2026-12-13): the supervisor's look at each ruling just made, sent together
            parts_named.extend(look_rulings(model, brief, ledger, turn, [r["id"] for r in ledger[n0:] if r["type"] == "verdict" and r.get("by") == "harness"], sup_log))

    ruled_again = set()   # the checked hypotheses whose missing ruling was asked for again (once each)
    def rule_missing():
        """A checked hypothesis without a ruling (its ruling could not be read) gets it asked for again at the start of the next turn, once (s053, 2026-11-22:
        H2's ruling was lost, H2 could be neither dropped nor followed, and the session was stuck)."""
        ruled = {r["body"]["for"] for r in ledger if r["type"] == "verdict"}
        for r in [r for r in ledger if r["type"] == "check" and r["body"]["result"] in ("held", "failed")]:
            hid, xid = r["body"]["for"], r["body"]["experiment"]
            if hid not in ruled and (xid, hid) not in ruled_again and states(ledger)[0].get(hid) == "open":
                ruled_again.add((xid, hid))
                append(ledger, turn, "note", hid, {"text": f"{hid}'s test was checked ({r['id']}) but has no ruling: the supervisor is asked for it again"})
                rule_one(xid, hid)
                ruled.add(hid)

    ruling_ahead = {}   # hypothesis -> the text of its ruling's request, sent ahead with the others
    parts_named = []    # --close-part on: the looks of this answer's tests that name a finding, closed after the answer's own decisions (part_close)
    def rule_request(xid, hid, ask_fn):
        """The request for the ruling on one checked test, as rule_one makes it (for asked_first: ask_fn takes it instead of sending it)."""
        if not any(r["type"] == "check" and r["body"]["experiment"] == xid and r["body"]["for"] == hid and r["body"]["result"] in ("held", "failed") for r in ledger):
            return None
        doubt = next((r["body"].get("doubt_if") or "" for r in reversed(ledger) if r["type"] == "review" and r.get("by") == "supervisor" and r["body"].get("gate") != "ground" and r["body"].get("for") == hid), "")
        last_rev = next((r["body"] for r in reversed(ledger) if r["type"] == "review" and r.get("by") == "supervisor" and r["body"].get("gate") == "design" and r["body"].get("for") == hid), None)
        return rule_on(model, brief, ledger, xid, hid, doubt, ask_fn=ask_fn, contested=objected.get(hid), review=last_rev if competitors else None)

    def rule_one(xid, hid):
        """The supervisor's ruling on one checked test: the hypothesis's verdict. In the no-rival mode the harness's, from the checks (rule_from_checks)."""
        if no_rival:   # 2026-12-10: no supervisor call after a run; the last review of the test (its Follows) and whether it ran contested go with it
            last_rev = next((r["body"] for r in reversed(ledger) if r["type"] == "review" and r.get("by") == "supervisor" and r["body"].get("gate") == "design" and r["body"].get("for") == hid), None)
            ruling = rule_from_checks(ledger, xid, hid, contested=objected.get(hid), review=last_rev)
            if ruling is not None:
                append(ledger, turn, "verdict", hid, ruling, by="harness")
            return
        if True:
            if not any(r["type"] == "check" and r["body"]["experiment"] == xid and r["body"]["for"] == hid and r["body"]["result"] in ("held", "failed") for r in ledger):
                return   # nothing was checked for it (a simulation its rule names failed): it stays open
            doubt = next((r["body"].get("doubt_if") or "" for r in reversed(ledger) if r["type"] == "review" and r.get("by") == "supervisor" and r["body"].get("gate") != "ground" and r["body"].get("for") == hid), "")   # a harness round has none (the coherence audit: KeyError stopped the session)
            try:
                if ruling_ahead.get(hid) not in AHEAD:
                    stage("ruling", hid)
                last_rev = next((r["body"] for r in reversed(ledger) if r["type"] == "review" and r.get("by") == "supervisor" and r["body"].get("gate") == "design" and r["body"].get("for") == hid), None)
                ruling, saw = rule_on(model, brief, ledger, xid, hid, doubt, contested=objected.get(hid), review=last_rev if competitors else None)
            except (ValueError, KeyError, TypeError) as e:
                append(ledger, turn, "note", hid, {"text": f"the supervisor's ruling on {hid} could not be read ({type(e).__name__}): {hid} stays open"})
                return
            vid = append(ledger, turn, "verdict", hid, {"for": hid, "result": ruling["result"], "because": ruling["because"], "next": ruling["retest"], "fair": ruling["fair"], "defect": ruling["defect"],
                                                       "shows": ruling["shows"], "checks": ruling["checks"], "experiment": xid, **({"doubt_if": doubt} if doubt else {}),
                                                       **({"changed_by_harness": ruling["changed_by_harness"]} if ruling.get("changed_by_harness") else {}), **({"contested": True} if objected.get(hid) else {}),
                                                       **{k: ruling[k] for k in ("questions", "fits", "competes_with", "fits_again", "fits_contradicted", "misses", "follows", "changed", "cannot_tell") if ruling.get(k)}}, by="supervisor")
            sup_log(vid, "ruling", saw, ruling)
            if ruling.get("findings_cut"):
                append(ledger, turn, "note", vid, {"text": f"the supervisor's ruling on {hid} ran on in its findings and was cut off at its limit: the ruling stands, its findings are left out"})
            if not LOOK_AFTER_REPLY:
                take_sup_findings(ledger, turn, ruling.get("findings"), vid)   # what it found unexplained in these results (2026-11-22)

    def still_missing_step():
        """--both-agree on (a): the supervisor asked once what is still missing; its record (still_missing) stands in this turn's message (missing_part)."""
        left = budget - sims
        user_m, data, d, lines, err = None, None, None, None, None
        try:
            user_m, data = missing_request(ledger, brief, left, budget)
            stage("still_missing")
            d = supervise(model, user_m, STILL_MISSING_SCHEMA, AGREE_TOKENS)
            lines = missing_lines(d)
        except Exception as e:   # not needed to go on: its record says so, and the researcher is shown nothing of it
            err = f"{type(e).__name__}: {_cut(str(e), 300)}"
        said = (f"what is still missing, in the supervisor's view, with {left} of {budget} simulations left: " + (" ".join(f"{k}. {x}" for k, x in enumerate(lines, 1)) or "nothing")
                if err is None else f"the supervisor could not be asked what is still missing, with {left} of {budget} simulations left ({err})")
        mid = append(ledger, turn, "still_missing", ledger[-1]["id"] if ledger else None, {"left": left, "of": budget, **({"lines": lines} if err is None else {"error": err}),
                                                                                         "lists": data, "text": said}, by="supervisor" if d is not None else "harness")
        sup_log(mid, "still_missing", user_m, d if d is not None else {"error": err})

    held_by_guard = set()   # --shared-picture on (R3): the turns whose report the new guards held (the board not done; waiting for a new simulation)

    def agree_step(report, mode, parent):
        """--both-agree on (b): the supervisor asked whether it agrees to end with this report. Returns the report (accepted) or None (held back)."""
        left = max(0, budget - sims)
        held = sum(1 for r in ledger if r["type"] == "agreement" and r["body"].get("outcome") == "refused")
        if SHARED_PICTURE["on"] and left > 0 and mode is None and (why_not := board_not_done(ledger)):   # --shared-picture on (3a): not sent to the supervisor
            _note(ledger, turn, "report", why_not)
            held_by_guard.add(turn)
            return None
        if SHARED_PICTURE["on"] and left > 0 and mode is None and (wait := report_waits(ledger, sims)):   # --shared-picture on: the held reports' guard
            _note(ledger, turn, "report", wait)
            held_by_guard.add(turn)
            return None
        user_a, d, said, lines, err, kind = None, None, None, [], None, None
        try:
            user_a, _data = agree_request(ledger, brief, report, left, budget)
            stage("agree_to_end")
            d = supervise(model, user_a, AGREE_SCHEMA_PICTURE if SHARED_PICTURE["on"] else AGREE_SCHEMA, AGREE_TOKENS)
            said, lines = agree_of(d)
            kind = refusal_of(d, said) if SHARED_PICTURE["on"] else None   # --shared-picture on: a no says which kind it is
        except Exception as e:   # an answer that cannot be used holds nothing back: the report is accepted, not agreed
            err = f"{type(e).__name__}: {_cut(str(e), 300)}"
            if isinstance(d, dict):   # an answer that could not be used (a no that names nothing, an agree that is neither): what it said is kept
                said = _flat(d.get("agree")).lower() if _flat(d.get("agree")).lower() in ("yes", "no") else None
                lines = [x for x in (_flat(x) for x in d.get("missing") or [] if isinstance(x, str)) if x][:AGREE_LINES] if isinstance(d.get("missing"), list) else []
        hold = err is None and said == "no" and left > 0 and mode is None and held < AGREE_REFUSALS
        if SHARED_PICTURE["on"]:   # while simulations are left, no report without the supervisor's agreement; an answer that cannot be used counts as a no for the report itself
            hold, kind = left > 0 and mode is None and (err is not None or said == "no"), kind if err is None else REFUSAL_KINDS[1]
        why = (f"its answer could not be used ({err})" if err else
               "" if said == "yes" or hold else
               "it said no, and no simulation was left" if left == 0 else
               "it said no in a last turn, which takes only the final report" if mode is not None else
               f"it said no after the report had been held back {held} times, the most a session allows")
        text = ((f"the supervisor does not agree to end with this report ({left} of {budget} simulations left): it is held back ({kind})" if err is None else
                 f"the supervisor's answer could not be used ({err}): the report is held back ({kind})") if hold and SHARED_PICTURE["on"] else
                f"the supervisor does not agree to end with this report ({left} of {budget} simulations left): it is held back ({held + 1} of at most {AGREE_REFUSALS})" if hold else
                "the supervisor agrees to end with this report" if said == "yes" and err is None else f"the report is accepted without the supervisor's agreement: {why}")
        gid = append(ledger, turn, "agreement", parent, {"agree": said, "usable": err is None, "missing": lines, "left": left, "of": budget, "outcome": "refused" if hold else "accepted",
                                                         **({"held_back": held + 1} if hold else {}), **({"why": why} if why else {}), **({"error": err} if err else {}),
                                                         **({"refusal": kind, "sims_at": sims} if SHARED_PICTURE["on"] else {}),
                                                         "text": text + ("; what it says is still missing: " + " ".join(f"{k}. {x}" for k, x in enumerate(lines, 1)) if lines else "")},
                     by="supervisor" if d is not None else "harness")
        sup_log(gid, "agree_to_end", user_a, d if d is not None else {"error": err})
        if not hold:
            return report
        if SHARED_PICTURE["on"]:   # what the researcher is told, with the rule for its next report
            _note(ledger, turn, "report", ("the report is held back: the supervisor does not agree to end yet" if err is None else
                                           f"the report is held back: the supervisor's answer could not be used ({err}), and while simulations are left no report is accepted without its agreement")
                  + (". What it says is still missing, the most important first: " + " ".join(f"{k}. {x}" for k, x in enumerate(lines, 1)) if lines else "")
                  + f". {left} simulation{'s are' if left != 1 else ' is'} left. "
                  + ("Run at least one new simulation on what it names before giving the report again" if kind == REFUSAL_KINDS[0] else
                     f"You may give a corrected report without a new simulation, at most {REPORT_FIX_MOST} times in a row; after that the next report waits for a new simulation"))
            return None
        _note(ledger, turn, "report", "the report is held back: the supervisor does not agree to end yet. What it says is still missing, the most important first: "
              + " ".join(f"{k}. {x}" for k, x in enumerate(lines, 1)) + f" {left} simulation{'s are' if left != 1 else ' is'} left. Work on what is missing, then give the report again")
        return None

    def finish():
        """session.json: when and how the session ended, the report's ledger id, the hypotheses still open."""
        m = json.loads(meta.read_text())
        st = states(ledger)[0]
        m.update(ended=time.strftime("%Y-%m-%dT%H:%M:%S"), how=how or "stopped from outside", report=next((r["id"] for r in reversed(ledger) if r["type"] == "report"), None),
                 left_open=[h for h, v in st.items() if v == "open"], without_verdict=[h for h in sorted(states(ledger)[1], key=lambda h: int(h[1:])) if st.get(h) == "open"], turns=turn, simulations=sims, calls=count["calls"], calls_by_agent=dict(CALLS.get("by") or {}), cut_off=count["length"])
        try:   # each agent's calls whose thinking ran to its limit, beside cut_off (2026-12-07, the operator); from calls.jsonl's numbers, every run of the session
            think = thinking_cut.count(tools.SESSION / "calls.jsonl", m.get("started"))
            if think is not None:
                m["thinking_cut_off"] = think
        except (OSError, ValueError, TypeError, KeyError):
            pass   # a count that cannot be made never stops the session's end from being written
        for who, D in (("supervisor", SUP), ("researcher", RES)):   # the providers that answered each agent on OpenRouter: requests by provider, an earlier run's included
            sv = (m.get("models") or {}).get(who)
            if sv is not None and D["served_by"]:
                sv["served_by"] = {k: sv.get("served_by", {}).get(k, 0) + D["served_by"].get(k, 0) for k in {**sv.get("served_by", {}), **D["served_by"]}}
                D["served_by"] = {}
        if BOTH_AGREE["on"]:   # --both-agree on (c): whether both agreed to end
            ended, why, held, _rid = agreement_end(ledger)
            m.update(agreement=ended, reports_held_back=held, **({"agreement_why": why} if why else {}))
        meta.write_text(json.dumps(m, indent=1) + "\n")

    if meta.exists() and json.loads(meta.read_text()).get("report"):
        ap.error(f"session {SID} ended with its final report ({json.loads(meta.read_text())['report']}) and cannot be continued")
    if meta.exists() and "how" in (m := json.loads(meta.read_text())):  # a session that is continued is running again
        meta.write_text(json.dumps({k: v for k, v in m.items() if k not in ("ended", "how", "report", "left_open", "agreement", "agreement_why", "reports_held_back")}, indent=1) + "\n")
    for sig in (signal.SIGTERM, signal.SIGHUP):  # stopped from outside, or its terminal closed: still record that it ended
        signal.signal(sig, lambda *_: sys.exit(143))
    try:
        if a.baseline == "on":
            baseline(ledger)
        looked = set() if fresh else {r["id"] for r in ledger if r["type"] == "experiment"}   # the experiments the supervisor has looked at for findings, or will not (a session taken up again)
        if arm == "supervised" and fresh and not LOOK_AFTER_REPLY and any(r["id"] == "E0" for r in ledger):   # findings (2026-11-22): the baseline's results come in with no ruling, so the supervisor looks at them
            try:
                stage("look", "X0")
                items, saw = sup_findings_of(model, brief, ledger, "X0")
                take_sup_findings(ledger, 0, items, "E0")
                sup_log("X0", "findings", saw, {"findings": items})
            except Exception as e:   # its look is not needed to go on: a note, and the session goes on (the coherence audit, 2026-11-22: a model server error stopped it unrecorded)
                append(ledger, 0, "note", "E0", {"text": f"the supervisor's look at the baseline could not be read ({type(e).__name__}): no finding of its own"})
        while how is None:
            # a last turn: "report" after too many unusable answers (only the final report is accepted), "budget" when the
            # budget is used up (no experiment is accepted and the report is required); otherwise an ordinary turn
            staying, stay_next = stay_next, False   # the same turn goes on (CONTINUES): its mode as it was, no new turn record
            if staying:
                need_now = False
            else:
                mode, need_now = "report" if giving_up else ("free" if free_left > 0 else "budget") if sims >= budget else None, False
                free_left -= mode == "free"
            text = (render(ledger, readings=arm == "supervised", rethinks=arm == "hypotheses", supervised=arm == "supervised") if not COMPACT["on"] else
                    compact_render(ledger, turn if staying else turn + 1))   # --compact-record on: the size check reads the compact text
            size = draft_count(text)   # the model server's tokenizer (a third of the characters when it does not answer), whatever the researcher's model
            if size > LEDGER_TOKENS:
                append(ledger, turn, "note", ledger[-1]["id"] if ledger else None, {"text": f"loop stopped by the harness: the rendered ledger is {size} tokens, over the limit of {LEDGER_TOKENS}"})
                how = "ledger too large"
                break
            stay = stay + 1 if staying else 0
            if not staying:
              turn += 1
              since = max((i for i, r in enumerate(ledger) if r["type"] == "turn"), default=-1)  # what was added after the previous turn's record
              append(ledger, turn, "turn", ledger[-1]["id"] if ledger else None, {"simulations_left": max(0, budget - sims), "open_hypotheses": sum(v == "open" for v in states(ledger)[0].values()),
                                                                                    "added": [r["id"] for r in ledger[since + 1:]], "last_turn": mode})
            if arm == "supervised" and not staying:
                CALLS["turn"] = turn
                n_was = len(ledger)
                rule_missing()   # a checked hypothesis whose ruling could not be read: asked for once more, before the researcher's reply (s053, 2026-11-22)
                if len(ledger) > n_was:   # what it added is in this turn's ledger text (the coherence audit, 2026-11-22: the text was rendered before it)
                    text = render(ledger, readings=True, rethinks=False, supervised=True) if not COMPACT["on"] else compact_render(ledger, turn)
            if BOTH_AGREE["on"] and not SHARED_PICTURE["on"] and not staying and mode is None and 0 < budget - sims <= AGREE_LEFT and not any(r["type"] == "still_missing" for r in ledger):
                still_missing_step()   # --both-agree on (a): asked once; the answer stands in this turn's message (missing_part), not in the ledger text
            # the last turn names the hypotheses that still need a verdict: "give your verdicts on the checked hypotheses" was read as "judge every one again"
            # (s030: seventeen second verdicts, each refused)
            st_now, checked_now = states(ledger)
            waiting = sorted((h for h, v in st_now.items() if v == "open" and h in checked_now), key=lambda h: (len(h), h))
            last_ask = ("Write the final report (report). The rulings on the tested hypotheses are the supervisor's; none is owed by you." if not no_rival else
                        "Write the final report (report). The rulings on the tested hypotheses are the harness's, from its checks; none is owed by you.") if arm == "supervised" else "Write the final report (report)." if arm == "plain" else ((f"Give a verdict on each hypothesis that is still open and has a checked decision rule ({', '.join(waiting)}), and write the final report (report). " if waiting
                   else "Every hypothesis that has a checked decision rule already has its verdict: write the final report (report). ") + \
                "A hypothesis that already has a verdict is closed: do not judge it again (a second verdict for it is refused).")
            due_before = [f["id"] for f in finding_states(ledger).values() if finding_due(f, ledger, turn)]   # the findings that need a decision in this turn
            shown = {**brief, "how_to_run": HOW_TO_RUN["plain" if arm == "plain" else "other"]} if "how_to_run" in brief else brief
            if not asks_budget and shown["limits"].get("simulations") != budget:   # v2 (C9; s059: "limits": {"simulations": 20} beside "12 granted so far", in an arm that cannot ask for more)
                shown = {**shown, "limits": {**shown["limits"], "simulations": budget}}
            if COMPACT["on"]:   # --compact-record on (rule 3): the supervisor checks each card that leaves the window with this request; then the LEDGER part
                check_cards(model, brief, ledger, turn, cards_leaving(ledger, turn), sup_log)
                text, view_n = compact_render(ledger, turn), len(ledger)   # view_n (C): the records this request shows
            user = (shared_block(ledger, turn, mode) if SHARED_PICTURE["on"] else findings_block(ledger, turn, mode)) + (ideas_block(ledger) if IDEAS["on"] else "") + (f"BRIEF:\n{json.dumps(shown, indent=1)}\n\n{settings_part(brief)}{fixed_part(brief)}{untested_part(ledger, mode)}{not_run_part(ledger, brief, mode)}{lines_part(ledger, brief, mode)}{missing_part(ledger, turn)}SIMULATION BUDGET: " + (f"used up. THIS IS THE LAST TURN: no experiment is accepted{' and budget_request is no longer possible' if asks_budget else ''}. "
                    + last_ask if mode == "budget" else
                    f"closed. THIS IS THE LAST TURN: the last {UNUSABLE} turns gave no usable answer, so the session ends now. Only the final report (report) is accepted in this turn; "
                    "write it from what the ledger holds." if mode == "report" else
                    f"used up: all {budget} simulations have run. Before the last turn, which takes only the final report, you have this turn{f' and {free_left} more' if free_left else ''} "
                    + {"plain": "to look further: requests, and experiments whose simulations have all run already (their results are returned, not run again). ",
                       "supervised": "to look further and to test on the simulations already run: requests, guesses, hypotheses, and tests whose simulations have all run already. ",
                       "hypotheses": "to look further and to test on the simulations already run: requests, guesses and their rethinks, hypotheses, and tests whose simulations have all run already. "}[arm]
                    + ("" if arm == "plain" else "What those simulations gave is known, so a test on them is decided by a measurement you define for it (computed from what they recorded): a rule on their outputs alone cannot fail and is refused. ")
                    + "An experiment that needs a new "
                    f"simulation is not accepted{', and budget_request is no longer possible' if asks_budget else ''}. You may also give the final report now." if mode == "free" else
                    f"{budget - sims} simulations left ({budget} granted so far{f"; budget_request can raise that to at most {limit}, the brief's limit" if asks_budget else ""}). This turn's experiment may run at most {spend_cap(budget - sims, per)} new simulations (half of what is left, rounded up, and never more than the brief's {per} for one experiment; it may list at most {per}, repeats included), so that something remains for what its results raise.")
                    + (f"\n\nLOOK AGAIN FIRST: results have come in for hypotheses of these guesses since you last settled them: {look_again(tested_whys(ledger))}. Before anything new, give a rethink "
                       "for each in this answer (id: the why's own id; now: supported, refuted, verify or set_aside; because of what in those results). No new hypothesis and no experiment "
                       "is accepted until each has its rethink." if arm == "hypotheses" and mode != "report" and tested_whys(ledger) else "")
                    + f"\n\nTOLERANCE: {TOLERANCE:g} % ({'stated by the brief' if tol_given else 'the default of the harness: the brief states none'}){'' if arm == 'plain' else ': ' + TOLERANCE_IN_A_RULE}. "
                      "A difference inside it is not a finding, and a setting is not better for it."
                    + f"\n\nLEDGER:\n{text}")
            if pending:
                ids = [p for p in pending if p != "limit"]
                user += ("\n\nTOOL RESULTS: your last requests were answered" + (f": {', '.join(ids)}, in the LEDGER above" if ids else "") + (f". Every reading stays in the ledger for the rest of the session (one longer than {CAP:,} characters is cut to that, and once the readings pass {READINGS_ROOM:,} characters in all the older long ones are shortened)." if not COMPACT["on"] else "." + READINGS_KEPT.format(keep=COMPACT_KEEP, cap=CAP, room=READINGS_ROOM))
                         + (" The limit of turns with requests only is reached: decide now." if "limit" in pending else ""))
                pending = []
            if staying:   # the same turn goes on (CONTINUES): why, and what ends it
                step_is, step_now = ("an experiment or a report", "state your experiment now") if arm == "plain" else ("a hypothesis, test, drop, verdict or report" if arm == "hypotheses" else "a hypothesis, test, drop or report", "state your hypotheses and their test now")
                user += (f"\n\nTHIS TURN GOES ON (your reply {stay + 1} in this turn, at most {CONTINUES + 1}): your last reply stated no {step_is}, "
                         "and what it asked for is answered in the LEDGER above. A turn ends with a step: " + (f"{step_now}. Requests in this reply are answered "
                         "too, and you are asked once more in this turn." if stay < CONTINUES else f"this is the last reply of this turn, so {step_now} "
                         "(what this reply asks for is answered, and shown to you in the next turn)."))
            if arm != "plain" and mode in (None, "free"):   # the ids a reply's new parts get, said before it writes them (part 9: s057 turn 3 numbered its guesses from Y13, not Y10)
                n_y_now, n_h_now = sum(r["type"] == "why" for r in ledger), sum(r["type"] == "hypothesis" for r in ledger)
                user += (f"\n\nNEW IDS: the {'guesses' if arm == 'supervised' else 'whys'} you write in this answer are recorded as Y{n_y_now + 1}, Y{n_y_now + 2}, ... and your new hypotheses "
                         f"as H{n_h_now + 1}, H{n_h_now + 2}, ..., in the order you write them: name them by these ids (in from_why, competes_with, revises, tests and decision rules).")
            due, turn_schema = [], schema
            if COMPACT["on"]:   # --compact-record on: the runs read here for the first time get the researcher's sentences (rule 2); the request kept within its limit (F)
                due = cards_due(ledger, view_n, mode)
                if due:
                    user += CARDS_ASK.format(runs=", ".join(due), chars=CARD_CHARS, keep=COMPACT_KEEP)
                    turn_schema = cards_format(schema, due)
                user, text, _n = compact_fit(model, brief, ledger, turn, user, text, lambda u: sent_tokens(model, system, u, turn_schema, a.draft == "on", a.max_tokens), sup_log)
                view_n = len(ledger)
            got_cards = None   # the answer's cards, taken out before it is sorted out
            got_picture = None   # --shared-picture on: the answer's picture fields, taken out before it is sorted out
            last, parsed, err, content, refused = (ledger[-1]["id"] if ledger else None), None, None, "", []
            ins = None   # --instruments on: the answer's instrument (set when an attempt's answer is read)
            again = ""   # the second attempt of a turn is told why the first could not be used (it was asked the very same thing before: a refused answer cost a whole reply and taught nothing)
            CALLS["turn"] = turn
            nb_shown = notebook_block(ledger)   # the notebook the LEDGER part ends with ("" without --notebook on)
            was_cut = False   # THIRD_TRY: whether the attempt before was cut off (an empty answer, or one ended at the token limit)
            for _attempt in range(3):
                if _attempt == 2 and not third_try(mode, was_cut):   # a third attempt only in a last turn whose second attempt was cut off
                    break
                was_cut, got_cards = False, None
                if _attempt and NOTEBOOK["on"]:   # the second attempt: the LEDGER part with the notebook the first attempt's answer wrote
                    user, text = notebook_renewed(user, text, nb_shown, notebook_block(ledger))
                    nb_shown = notebook_block(ledger)
                stage("reply", round_no=stay + 1 if staying else None, again=_attempt > 0)
                content, draft, finish_reason, usage = called("researcher", model, system, user + again, turn_schema, a.draft == "on", a.temperature, a.max_tokens)
                count["calls"] += 1
                count["length"] += finish_reason == "length"
                if a.draft == "on":
                    last = append(ledger, turn, "draft", last, {"chars": len(draft), "tokens": usage.get("completion_tokens"), "model": model, "finish_reason": finish_reason})
                    with (tools.SESSION / "drafts.jsonl").open("a") as f:  # the text itself: its own file, one line per draft, by the ledger id
                        f.write(json.dumps({"id": last, "turn": turn, "text": draft}) + "\n")
                if not content.strip() or finish_reason == "length":
                    err, refused, was_cut = f"empty content or finish_reason={finish_reason}", [], True
                    continue
                try:
                    parsed = json.loads(content)
                except ValueError as e:
                    err, parsed = f"invalid JSON: {e}", None
                    continue
                if COMPACT["on"] and isinstance(parsed, dict):   # --compact-record on: the cards are the harness's to keep (take_cards), not a step
                    got_cards = parsed.pop("cards", None)
                if SHARED_PICTURE["on"] and isinstance(parsed, dict):   # --shared-picture on: its fields are the picture's (settle_picture), not a step
                    got_picture = {k: parsed.pop(k) for k in list(PICTURE_FIELDS) if k in parsed}
                nb_got = keep_notebook(parsed, ledger, turn, last) if NOTEBOOK["on"] else None   # the notebook (--notebook on): out of the answer and kept, never checked
                if arm == "supervised" and isinstance(parsed, dict):
                    parsed = lean_fill(parsed, brief)
                elif short and isinstance(parsed, dict):
                    parsed = short_fill(parsed, brief)
                received = json.loads(json.dumps(parsed))   # answers.jsonl keeps the answer as before findings (what findings_fill and findings_in_whys add is the harness's)
                if got_cards is not None:   # and the cards as they came (--compact-record on)
                    received["cards"] = got_cards
                if got_picture:   # and the picture's fields as they came (--shared-picture on)
                    received.update(got_picture)
                if nb_got is not None:   # and the notebook as it came
                    received["notebook"] = nb_got
                if SHARED_PICTURE["on"] and isinstance(parsed, dict):   # --shared-picture on: a finding comes into the picture only as a proposal both agree to
                    parsed["findings"], parsed["decisions"] = [], []
                if isinstance(parsed, dict):   # findings (2026-11-22): none given is none; a why about a finding is about the records it rests on
                    if FINDINGS_FIRST["on"] and arm == "supervised" and mode in (None, "free"):   # --findings-first on: the answer's findings first, so its ideas can name them
                        parsed = findings_first(findings_fill(parsed), ledger, turn)
                    parsed = findings_in_whys(findings_fill(parsed), ledger)
                if arm == "supervised" and BATCH_FIRST and isinstance(parsed, dict) and mode in (None, "free"):
                    prefetch(parsed, mode)   # one request for the reply's new guesses and tests (stage 4 of the coherence audit, 2026-11-22)
                ok, no = sort_out(parsed, brief, ledger, max(0, budget - sims), mode, insist=not asked, judge=judge, supervised=arm == "supervised", ground=ground_fn if arm == "supervised" else None, short=short, restate=restate_fn if arm == "supervised" and RESTATE_GUESSES else None, second=_attempt > 0)
                rq = [] if mode not in (None, "free") else (parsed.get("requests") or [])[:LOOKS if arm == "supervised" else REQUESTS_MOST]   # a free turn may look too (s048, 2026-11-22)   # looking is cheap in the supervised arm: more requests in one turn
                if any(r.startswith(WAIT) for _, r in no):  # said once; the note shows it, and the report is then taken as it comes
                    asked = need_now = True
                if PRED_SOURCE["on"] and any(r.startswith(MATCH_SAID) for _, r in no):   # B1: the matching question is asked once in a session
                    PRED_SOURCE["sent"] = True
                ins = parsed.get("instrument") if INSTRUMENTS["on"] and mode in (None, "free") and isinstance(parsed.get("instrument"), dict) else None   # --instruments on: one per answer
                if (any(ok.values()) or rq or ins or ((parsed.get("findings") or parsed.get("decisions") or (SHARED_PICTURE["on"] and got_picture and any(got_picture.values()))) and mode not in ("budget", "report"))) and not report_asked_again(ok, no, mode, _attempt):   # in the last turns only the report is a usable reply (the coherence audit, 2026-11-22)  # something in the answer can be used: it is accepted, without the refused parts
                    err = None
                    break
                again = ("\n\nYOUR ANSWER TO THIS TURN COULD NOT BE USED, AND YOU ARE ASKED ONCE MORE. What the harness refused, and why: " + " | ".join(f"{part}: {why}" for part, why in no)) if no else ""
                err = ("nothing in the answer could be used. " + " | ".join(f"{part}: {why}" for part, why in no)) if no else \
                    "the answer does nothing: no hypothesis, drop, verdict, experiment, report or request"
                refused = [{"part": part, "reason": why} for part, why in no]
                parsed = None
                if need_now:  # no second try with the same text: the model must first see which verdicts are missing
                    break
            if parsed is None:
                append(ledger, turn, "malformed", last, {"error": err, "refused": refused or [{"part": "whole answer", "reason": err}], "content": content[:2000]})
                if mode == "report":  # the last turn that was given for the report alone
                    how = f"{UNUSABLE} turns in a row without a usable answer"
                elif mode == "budget":
                    how = None if need_now else "all simulations used, no usable report"  # after the one request for verdicts: one more last turn
                else:
                    unusable += 1
                    if unusable >= UNUSABLE:  # no ending yet: one last turn follows, which accepts only the final report
                        giving_up = True
                        append(ledger, turn, "note", ledger[-1]["id"], {"text": f"{UNUSABLE} turns in a row gave no usable answer: the harness ends the session after one last turn, in which only the final report is accepted"})
                continue
            if SHARED_PICTURE["on"]:   # (R3) the count before this usable answer, for a turn whose only usable part is a held report
                unusable_was = unusable
            unusable = 0
            with (tools.SESSION / "answers.jsonl").open("a") as f:  # the accepted answer as it was received, before any part was refused or cut: what was asked, to compare with what was run. No tool reads it
                f.write(json.dumps({"turn": turn, "answer": received}) + "\n")
            if COMPACT["on"]:   # --compact-record on: what this accepted answer had in view (C), and its sentences on the runs it read first (rule 2)
                append(ledger, turn, "view", None, {"upto": view_n})
                take_cards(ledger, turn, due, got_cards)
            for part, why in no:  # each refused part: a note, shown to the model in the next turn; the rest of the answer was accepted
                append(ledger, turn, "note", last, {"text": f"refused part of the answer: {part}. Reason: {why.rstrip('.')}. The other parts of that answer were accepted.", "part": part, "reason": why})
            for k, g in grounded.items():   # a guess the supervisor did not accept: its reading is a record of its own, so that a person sees on what ground
                if g["refuse"] and k not in ground_written:
                    ground_written.add(k)
                    gid = append(ledger, turn, "review", None, {"for": None, "gate": "ground", "decision": "sent_back", "result": g["result"], "guess": g["guess"], "about": list(k[1]), **{q: g[q] for q in ("records_show", "nearest_earlier", "defect", "because")}})
                    sup_log(gid, "ground", g["saw"], {q: g[q] for q in ("records_show", "nearest_earlier", "defect", "because")})
            br = ok["budget_request"]
            if br:  # granted up to the brief's limit, before this turn's experiment is counted
                granted = max(0, min(br["simulations"], limit - budget))
                budget += granted
                append(ledger, turn, "note", last, {"text": f"budget request: {br['simulations']} more simulations asked, {granted} granted; the budget is now {budget} (the brief's limit is {limit})", "why": br["why"]})
            asked_for = [q for q in parsed.get("requests") or [] if isinstance(q, dict)]
            if len(asked_for) > len(rq):   # what was not answered, and why (the coherence audit, 2026-11-22: they were dropped silently)
                append(ledger, turn, "note", last, {"text": (f"requests are not answered in the last turns: {len(asked_for)} left unanswered" if mode not in (None, "free") else
                                                             f"only the first {len(rq)} requests of a reply are answered: {len(asked_for) - len(rq)} more were left unanswered ({', '.join(str(q.get('tool')) for q in asked_for[len(rq):])})")})
            for q in rq:  # each tool request and what came back are kept in the ledger (request: by the model; result: by the harness);
                if COMPACT["on"] and q.get("tool") == "detail":   # --compact-record on: a run back in full for one turn (compact_plan: the rest of this one when the turn goes on, else the next)
                    out, run = detail_answer(ledger, q)
                    qid = append(ledger, turn, "request", last, {"tool": "detail", "args": q.get("args") or {}})
                    pending.append(append(ledger, turn, "result", qid, {"tool": "detail", "result": out, **({"run": run} if run else {})}))
                    continue
                out = call(q)  # the result (a reading) stays in the ledger text of every later turn, and the supervisor is given it too
                qid = append(ledger, turn, "request", last, {"tool": q.get("tool"), "args": q.get("args") or {}})
                tid = append(ledger, turn, "result", qid, {"tool": q.get("tool"), "result": out})
                pending.append(tid)
            if ins:   # --instruments on: the answer's instrument, reviewed, built and proved; its outcome is a reading of this turn
                pending.append(instrument_step(model, brief, ledger, turn, last, ins, sup_log))
            ex, report = ok["experiment"], ok["report"]
            if not (ok["rethink"] or ok["whys"] or ok.get("joined") or ok["hypotheses"] or ok["drop"] or ok.get("shown") or ok["verdicts"] or ok["objections"] or ex is not None or report is not None or br):  # only requests
                tool_only += not staying   # turns that only look, not replies (the coherence audit, 2026-11-22: a turn's continued replies counted as turns)
                if tool_only > (LOOKS if arm == "supervised" else LOOK_TURNS):
                    pending.append("limit")
                append(ledger, turn, "note", last, {"observations": parsed.get("observations"), "requests": rq}, by="model")
                stay_next = mode in (None, "free") and stay < CONTINUES   # no step yet: the researcher is asked again in this turn, with what it asked for answered
                settle_findings(remap_refs(parsed), ledger, turn, due_before, [r["id"] for r in ledger if r["turn"] == turn and r["type"] == "result"], [], goes_on=stay_next)
                settle_picture(got_picture, ledger, turn, goes_on=stay_next)   # --shared-picture on: its answers, proposals and decisions
                if mode == "report":   # a last turn without the report ends the session, as an unusable one does (the coherence audit, 2026-11-22: the last turn came again without end)
                    how = f"{UNUSABLE} turns in a row without a usable answer"
                elif mode == "budget" and not need_now:
                    how = "all simulations used, no usable report"
                continue
            tool_only = 0
            stay_next = mode in (None, "free") and stay < CONTINUES and not (ok["hypotheses"] or ok["drop"] or ok.get("shown") or ok["verdicts"] or ok["objections"] or ex is not None or report is not None)
            seen = [parsed.get("observations")]  # what the model said it read, kept once: in the first record this turn adds
            obs = lambda: {"observations": seen.pop()} if seen else {}
            for v in ok["verdicts"]:
                append(ledger, turn, "verdict", v["for"], {k: v.get(k) for k in ("for", "result", "because", "next")} | obs())
            for o in ok["objections"]:   # the researcher's objection to one ruling, and the supervisor's second look at it: a new ruling record, which stands
                was = next(r for r in ledger if r["id"] == o["to"])
                oid = append(ledger, turn, "objection", o["to"], {"to": o["to"], "for": was["body"]["for"], "because": o["because"]} | obs())
                try:
                    stage("objection", was["body"]["for"])   # its own step (the coherence audit, 2026-11-22: its call carried the step before it)
                    again, saw = answer_objection(model, brief, ledger, was, o["because"])
                    vid = append(ledger, turn, "verdict", was["body"]["for"], {"for": was["body"]["for"], "result": again["result"], "because": again["because"], "next": was["body"].get("next") or "" if again["stands"] else "",
                                                                             "fair": again["fair"], "defect": was["body"].get("defect", "none") if again["stands"] else "none",
                                                                             "checks": was["body"].get("checks") or [], "after": oid, "stands": again["stands"], "answer": again["answer"]}, by="supervisor")
                    sup_log(vid, "objection", saw, again)
                except (ValueError, KeyError, TypeError) as e:
                    append(ledger, turn, "note", oid, {"text": f"the supervisor's answer to the objection {oid} could not be read ({type(e).__name__}): the ruling {o['to']} stands as it was"})
            for d in ok["drop"]:
                append(ledger, turn, "drop", d["id"], {"for": d["id"], "why": d["why"]} | obs())
            for c in ok.get("shown") or []:   # --shown-by-reading on: the claim, answered in the supervisor's next look
                if not c.get("_after_guesses"):   # --shown-same-answer on: a claim on a guess of this answer is recorded after the guesses (below)
                    append(ledger, turn, "shown_by_reading", c["guess"], dict(c) | obs())
            for k, (follows, because) in judged.items():  # what the judge read in this turn, kept for a person (not shown to the model: a refusal reaches it as a note)
                if k not in judge_written:
                    judge_written.add(k)
                    append(ledger, turn, "judge", None, {"guess": k[0], "hypothesis": k[1], "follows": follows, "because": because})
            for k in ok["rethink"]:
                append(ledger, turn, "rethink", k["id"], {"for": k["id"], "in_light_of": k["in_light_of"], "now": k["now"], "because": k["because"]} | obs())
            made_whys = []   # the ids of this reply's guesses (the coherence audit: a continued turn paired them with the turn's first ones)
            for w in ok["whys"]:
                fb = next((r["id"] for r in reversed(ledger) if r["type"] == "review" and r["body"].get("missing") and w.get("competes_with")
                           and next((q["body"].get("from_why") for q in ledger if q["type"] == "hypothesis" and q["id"] == r["body"].get("for")), None) == w["competes_with"]), None) if competitors else None
                last = append(ledger, turn, "why", last, {k: w[k] for k in ("about", "result", "guess", "unseen", "matters", "worth", "reason")} | ({"revises": w["revises"]} if w.get("revises") else {}) | ({"beside": w["beside"]} if w.get("beside") else {})
                              | ({"competes_with": w["competes_with"]} if w.get("competes_with") else {}) | ({"from_feedback": fb} if fb else {}) | ({"ground": w["ground"]} if w.get("ground") else {}) | ({"restated": w["restated"]} if w.get("restated") else {}) | ({"contested": w["contested"]} if w.get("contested") else {}) | obs())
                made_whys.append(last)
                if w.get("kept_open"):   # --keep-open on: the idea it revises stays open; the researcher is told why
                    append(ledger, turn, "note", w["beside"], {"text": kept_open_words(w["beside"], last, w["kept_open"]), "kept_open": {"idea": w["beside"], "beside": last, "tests": w["kept_open"]}})
                if w.get("ground"):   # the supervisor's reading of the records this guess cites
                    k = gkey(w)
                    ground_written.add(k)
                    gid = append(ledger, turn, "review", last, {"for": last, "gate": "ground", "decision": "approved" if w["ground"]["defect"] == "none" or w["ground"].get("warning") else "contested", **w["ground"]})
                    sup_log(gid, "ground", (grounded.get(k) or {}).get("saw", ""), w["ground"])
            for j in ok.get("joined") or []:   # --ideas on: a guess said again, joined to the one it repeats: a note, not a guess of its own
                w = j["guess"]
                said = (f"your guess “{_cut(w.get('guess'), 200)}” says again what {j['to']} says"
                        + (f" (the supervisor: {_cut(j['ground'].get('because'), 400)})" if j.get("ground") else " (word for word)") + f": it is joined to {j['to']}, not recorded as a guess of its own")
                nid = append(ledger, turn, "note", j["to"], {"text": said, "joined": {"to": j["to"], "by": j["by"], "guess": w.get("guess"), "result": w.get("result"), "about": w.get("about"),
                                                                                  **({"ground": j["ground"]} if j.get("ground") else {})}})
                if j.get("ground"):   # the supervisor's reading of it, kept as for a guess
                    k = gkey(w)
                    ground_written.add(k)
                    sup_log(nid, "ground", (grounded.get(k) or {}).get("saw", ""), j["ground"])
            for c in ok.get("shown") or []:   # --shown-same-answer on: the claims on a guess of this answer, now that it is recorded
                if c.get("_after_guesses"):
                    append(ledger, turn, "shown_by_reading", c["guess"], {k: v for k, v in c.items() if k != "_after_guesses"} | obs())
            for h in ok["hypotheses"]:
                last = append(ledger, turn, "hypothesis", last, {"text": h["text"], "question": h["question"], "why": h["why"], "prediction": h.get("prediction"), "follows_from": h["follows_from"], "from_why": h["from_why"]} | ({"judge": h["judge"]} if h.get("judge") else {}) | obs())
            later = []   # the arm "supervised" (2026-11-22, after the reviews of s047 and s050): the tests sent back in round one, repaired in this same turn
            if ex is not None and arm == "supervised" and ex.get("kind") == "test":
                ex, repairs = design_round_one(ex)
                reserved = sum(1 for q in plan(ledger, ex["runs"]) if not q.get("prior")) if ex is not None else 0   # the new simulations the approved tests will run
                for hid, test, rev, gid, every in repairs:   # every repair round ends before any simulation of this experiment runs, so that each rule is fixed before the results it names
                    ex2 = repair_rounds(hid, test, rev, gid, every, reserved)
                    if ex2 is not None:
                        later.append(ex2)
                        reserved += sum(1 for q in plan(ledger, ex2["runs"]) if not q.get("prior"))   # the next repair is checked against what is left after this one (the coherence audit, 2026-11-22)
            if ex is not None:
                sims += experiment(ledger, turn, (ex.get("tests") or [last])[0], ex | obs())
                if arm == "supervised" and ex.get("kind") == "test":
                    rule_tests(ex)
            for ex2 in later:   # a repaired test that was approved (or contested) runs now, in this turn, as an experiment of its own
                sims += experiment(ledger, turn, ex2["tests"][0], ex2 | obs())
                rule_tests(ex2)
            if ex is not None:
                if arm == "supervised" and ex.get("kind") != "test" and not LOOK_AFTER_REPLY:   # results with no ruling (an explore experiment): the supervisor looks at them for findings (2026-11-22)
                    xid = next(r["id"] for r in reversed(ledger) if r["type"] == "experiment")
                    try:
                        stage("look", xid)
                        items, saw = sup_findings_of(model, brief, ledger, xid)
                        take_sup_findings(ledger, turn, items, xid)
                        sup_log(xid, "findings", saw, {"findings": items})
                    except (ValueError, KeyError, TypeError) as e:
                        append(ledger, turn, "note", xid, {"text": f"the supervisor's look at {xid} could not be read ({type(e).__name__}): no finding of its own"})
            # findings and decisions (2026-11-22): after every other record of this answer, so that a decision can name what this answer made
            made = [r["id"] for r in ledger if r["turn"] == turn and (r["type"] == "result" or (r["type"] == "experiment" and r.get("by") == "model"))]
            whys_made = [(rid, w.get("_findings") or []) for rid, w in zip(made_whys, ok["whys"])]
            settle_findings(remap_refs(parsed), ledger, turn, due_before, made, [x for x in whys_made if x[1]], goes_on=stay_next)
            settle_picture(got_picture, ledger, turn, goes_on=stay_next)   # --shared-picture on: its answers, proposals and decisions
            for vid, gid, d in parts_named:   # --close-part on: a held test whose look decides a part closes the finding it names (after the answer's own decisions)
                part_close(ledger, turn, vid, gid, d)
            parts_named.clear()
            if arm == "supervised" and LOOK_AFTER_REPLY and not stay_next:
                # the supervisor's look (2026-11-27): the experiments of earlier turns, whose results this turn's reply has now answered. It is shown the ledger as
                # it stood for that reply and what the reply stated (its guesses, findings and decisions), not what this turn's own experiment measured
                due = [r["id"] for r in ledger if r["type"] == "experiment" and r["turn"] < turn and r["id"] not in looked and any(e["type"] == "evidence" and e["body"]["experiment"] == r["id"] for e in ledger)]
                if due or (SHARED_PICTURE["on"] and any(r.get("by") == "model" for r in open_proposals(ledger))):   # --shared-picture on: also to answer the researcher's proposals
                    looked.update(due)
                    then = [r for r in ledger if r["turn"] < turn or r["type"] in ("why", "hypothesis", "finding", "decision", "drop")]
                    claims = shown_pending(ledger) if SHOWN["on"] else []   # --shown-by-reading on: the claims not answered yet, asked in this same look
                    parks = parks_pending(ledger) if RUN_START["on"] else []   # --run-start on: the parks not judged yet, asked in this same look
                    closes = closes_pending(ledger) if CLOSE_BY_IDEA["on"] else []   # --close-by-idea on: the closes not confirmed yet, asked in this same look
                    try:
                        stage("look", due[-1] if due else "picture")
                        if SHARED_PICTURE["on"]:   # --shared-picture on: the look is the supervisor's review of the shared picture (its answers and proposals)
                            got, saw = picture_look(model, brief, then, due, ledger, also=look_extra(ledger, claims, parks, closes) if claims or parks or closes else None)
                            sup_log(take_picture_look(ledger, turn, got, due[-1] if due else None), "picture_look", saw, got)
                        else:
                            if claims or parks or closes:
                                items, saw, got = sup_findings_of(model, brief, then, due, also=look_extra(ledger, claims, parks, closes))
                            else:
                                items, saw = sup_findings_of(model, brief, then, due)
                            take_sup_findings(ledger, turn, items, due[-1])
                            sup_log(due[-1], "findings", saw, {"findings": items, "about": due, **({"readings": list(got.get("readings") or [])} if claims else {}),
                                                               **({"parks": list(got.get("parks") or [])} if parks else {}), **({"closes": list(got.get("closes") or [])} if closes else {})})
                        if claims:
                            take_shown(ledger, turn, claims, got.get("readings"), saw, sup_log)
                        if parks:
                            take_parks(ledger, turn, parks, got.get("parks"), saw, sup_log)
                        if closes:
                            take_closes(ledger, turn, closes, got.get("closes"), saw, sup_log)
                    except Exception as e:   # its look is not needed to go on: a note, and the session goes on (also at a model server error, as the look at the baseline was)
                        append(ledger, turn, "note", due[-1] if due else None, {"text": f"the supervisor's look at {', '.join(due) or 'the shared picture'} could not be read ({type(e).__name__}): no finding of its own"})
            if report is not None and (ran_now := [r["id"] for r in ledger if r["turn"] == turn and r["type"] == "experiment" and r.get("by") != "harness"]):   # the coherence audit, 2026-11-22: a report with an experiment was taken before its results
                _note(ledger, turn, "report", f"the report is held back: this answer's experiment ({', '.join(ran_now)}) ran in this turn, and its results and checks come to you in the next turn. Give the report after you have read them")
                report = None
            if report is not None and mode in (None, "free") and len(held_turns - {turn}) < FINDING_HOLDS and (unseen := [f for f in findings_unseen(ledger) if f not in {r["id"] for r in ledger if r["type"] == "finding" and r["turn"] == turn}]):   # 2026-11-27 (A3): not one raised in this turn
                held_turns.add(turn)   # the researcher can still work: a finding never looked at is worked on, not left (the operator, 2026-11-22)
                _note(ledger, turn, "report", f"the report is held back: these findings were never looked at (no reading, check or evidence reaches them): {', '.join(unseen)}. "
                      "Look at each first (a reading, a measurement on simulations already run, or a test), or close it with the records that explain it; then give the report")
                report = None
            if report is not None and BOTH_AGREE["on"]:   # --both-agree on (b): a report the harness would accept, and the supervisor's agreement to end
                report = agree_step(report, mode, last)
                if SHARED_PICTURE["on"] and report is None and turn in held_by_guard and not (any(v for k, v in ok.items() if k != "report") or rq or ins or (got_picture and any(got_picture.values()))):
                    unusable = unusable_was + 1   # (R3): nothing else in this answer was usable
                    _note(ledger, turn, "report", f"this turn counts as one without a usable answer ({unusable} of {UNUSABLE} in a row): its only usable part was a report held back", refused=False)
                    if unusable >= UNUSABLE:
                        giving_up = True
                        append(ledger, turn, "note", ledger[-1]["id"], {"text": f"{UNUSABLE} turns in a row gave no usable answer: the harness ends the session after one last turn, in which only the final report is accepted"})
            if report is not None and FIXED["on"]:   # the mode: each claim whose evidence rests on a simulation beyond the brief is marked, by the harness
                report = fixed_marks(report, ledger)
            if report is not None:   # every finding not closed stands in open_questions by its id
                report, added = findings_in_report(report, ledger)
                if added:
                    _note(ledger, turn, "report", f"open_questions did not name {', '.join(added)}: the harness added them there, as not resolved", refused=False)
                report, added, linked = untested_in_report(report, ledger)   # and every hypothesis never tested (2026-12-04)
                if added:
                    _note(ledger, turn, "report", f"open_questions did not name {', '.join(added)}, never tested: the harness added them there", refused=False)
                if linked:
                    _note(ledger, turn, "report", f"open_questions names a tested hypothesis as the same claim as {', '.join(linked)}, never tested: the harness wrote beside it how that one was ruled", refused=False)
                if arm == "supervised":   # A4 (2026-12-08): each such pair the supervisor confirms leaves open_questions for settled_by_another_test
                    def ask_same(h, k, user):
                        stage("same_claim", h)
                        return supervise(model, user, SAME_SCHEMA)
                    report, pairs = settled_by_another(report, ledger, ask_same)
                    for h, k, user, d, err in pairs:
                        sup_log(h, "same_claim", user, d if d is not None else {"error": err})
                        _note(ledger, turn, "report", (f"the supervisor could not be asked whether {k}'s ruling settles {h} ({err}): {h} stays in open_questions" if err else
                              f"the supervisor {'confirmed' if d.get('same') is True else 'did not confirm'} that {k}'s ruling settles {h} (the same claim): {_flat(d.get('because'))}"), refused=False)
                    moved = [x for s_ in report["settled_by_another_test"] for x in s_["hypotheses"]] if isinstance(report.get("settled_by_another_test"), list) else []
                    if moved:
                        _note(ledger, turn, "report", f"settled by another test, out of open_questions: {', '.join(moved)}", refused=False)
                if IDEAS["on"]:   # --ideas on (2026-12-12): beside each claim the rulings it cites, and the ideas with their standing, from the ledger
                    report = ideas_in_report(report, ledger)
                if REPORT_LINES["on"]:   # --report-lines on: each compared setting's line with what it gave and its records, from the records
                    try:
                        report = lines_in_report(report, ledger, brief)
                    except Exception as e:   # the report is kept as written
                        _note(ledger, turn, "report", f"compared could not be filled in by the harness ({type(e).__name__}): kept as written", refused=False)
                if REPORT_TREE["on"]:   # --report-tree on (2026-12-13): what the harness adds to the new final report
                    try:
                        report = tree_in_report(report, ledger, brief)
                    except Exception as e:   # LAST_TRY: a report kept although its check refused it may lack what the additions read; it is kept without them
                        if not (ok.get("report_note") or ok.get("ran_note")):
                            raise
                        report = {**report, "added": {"not_added": f"{type(e).__name__}: {' '.join(str(e).split())[:200]}"}}
                if ok.get("report_lacks"):   # A3 (2026-12-08): a last turn's report without them, accepted all the same
                    _note(ledger, turn, "report", f"accepted without {' and '.join(ok['report_lacks'])}: this is the last turn, and a report refused here would leave the session without one", refused=False)
                if ok.get("report_note"):   # LAST_TRY: the new form's report of a last turn's second attempt, accepted although its check refused it
                    _note(ledger, turn, "report", f"accepted although {ok['report_note']}: this is the last turn's second attempt, and a report refused here would leave the session without one", refused=False)
                if ok.get("ran_note"):   # --keep-run-prediction on: the report this rule alone refused, kept, its refusal noted
                    _note(ledger, turn, "report", f"accepted although {ok['ran_note']}: a report that only this rule refuses is kept, with the refusal noted", refused=False)
            if report is None and seen and seen[0]:   # an answer none of whose parts made a record (each was refused): its observations are kept all the same
                append(ledger, turn, "note", last, {"observations": seen.pop()}, by="model")
            if report is not None and BOTH_AGREE["on"]:   # --both-agree on (c): whether both agreed to end, in the report
                report = {**report, "agreement": agreement_in_report(ledger)}
            if report is not None and SHARED_PICTURE["on"]:   # --shared-picture on: the picture and, at the report's end, the dropped findings
                report = {**report, **picture_in_report(ledger)}
            if report is not None:  # accepted (sort_out): the ledger, report.json, and the session is over
                append(ledger, turn, "report", last, report | obs())
                (tools.SESSION / "report.json").write_text(json.dumps(report, indent=1) + "\n")
                how = "done by the model" if mode in (None, "free") else "all simulations used, report given in the last turn" if mode == "budget" else f"{UNUSABLE} turns in a row without a usable answer, report given in the last turn"
            elif mode == "report":
                how = f"{UNUSABLE} turns in a row without a usable answer"
            elif mode == "budget" and not need_now:  # a last turn without a usable report (after the one request for verdicts there is one more)
                how = "all simulations used, no usable report"
    except ModelServerError as e:  # the session ends cleanly: the error is in the ledger, and session.json says how it ended
        append(ledger, turn, "note", ledger[-1]["id"] if ledger else None, {"text": f"model server error: {e}"})
        how = "model server error"
    except Exception as e:   # a fault of the harness itself (s052, 2026-11-22: it was recorded as "stopped from outside"): the ledger and session.json say so
        try:
            append(ledger, turn, "note", ledger[-1]["id"] if ledger else None, {"text": f"harness error: {type(e).__name__}: {' '.join(str(e).split())[:300]}"})
        except Exception:
            pass
        how = f"harness error: {type(e).__name__}"
        raise
    finally:
        try:
            if any(r["type"] == "finding" for r in ledger):   # for each finding: how it ended and what looked at it (2026-11-22)
                findings_end(ledger, turn)
        except Exception as e:   # the session's end is recorded whatever happens here
            print(f"findings at the end could not be recorded: {type(e).__name__}: {e}", flush=True)
        finish()
    print(f"stopped: session {SID}, {how or 'stopped from outside'}, {sims} simulations, {turn} turns, ledger {LEDGER}")

if __name__ == "__main__":
    main()
