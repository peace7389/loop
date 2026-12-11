# The researcher's notebook, behind a switch (part B of the notebook sheet; 2026-12-11, branch `notebook`, not deployed)
Every text changed by this stage, before and after (exact), and what each agent is given. The operator's decisions of 2026-12-10:
"Part B: yes, on the branch notebook"; "For part B, do not cut other instruction text; I will decide about the limit after part A".

**With `--notebook off` (the default) every request to both agents is as before, byte for byte** (`checks/notebook_off/notebook_off.py`).
With it on, the researcher is given the texts of section A; the supervisor is given nothing of the notebook.

## A. What the researcher is given with `--notebook on`

### A1. The instruction: a proposal awaiting the operator's approval

It is added at the end of the instructions, after the findings text (two sentences). Arm "supervised":

```
THE NOTEBOOK (notebook): your own notes for your later turns, in your own words, at most 1,200 characters: ideas you have not tested yet, doubts, what you mean to do next. No one reviews it or refuses anything in it, the supervisor never sees it, and each later request shows you only your latest notebook, so carry over what you still need.
```

Arms "hypotheses" and "plain" (no supervisor):

```
THE NOTEBOOK (notebook): your own notes for your later turns, in your own words, at most 1,200 characters: ideas you have not tested yet, doubts, what you mean to do next. No one reviews it or refuses anything in it, and each later request shows you only your latest notebook, so carry over what you still need.
```

Length: 343 characters with its blank line (supervised), 313 (the other arms).
The supervised arm's whole instructions, as deployed (competitors): two-hosts-open 10,407 characters off, **10,750 on**, against
the limit of 10,500. The limit is not met with the switch on, and no other text was cut, as the operator asked. Every
brief that can be built (42): off 10,407 to 14,073, on 10,750 to 14,416. 17 of them are over
10,500 already with the switch off; with it on, 42 are. The limit is checked by `harness_checks/test_supervised.py` and
`test_stage5.py` on a session without the notebook, which stays under it.

### A2. The answer format: one more part, last and required

```
{
 "notebook": {
  "type": "string",
  "maxLength": 1200,
  "description": "your own notes for your later turns, in your own words; only the latest is shown to you again"
 }
}
```

### A3. The LEDGER part of a turn's request: the latest notebook, last

Only the latest notebook is shown: an empty one is not kept, so the last one stays in view. Each line is indented by two spaces.
From the scripted session (turn 2's request, the end of its LEDGER part):

```
[V1] turn 1 verdict by the supervisor on H1: supported. the script's supervisor rules as the checks say What the records show: what the checks say It said beforehand it would doubt the test if: UDP equal in both
turn 1 your notebook (the latest you wrote):
  NBMARK-1 an idea not tested yet: weightUdp 0.5 may balance the two flows.
  - a doubt: the queue may limit TCP, not the scheduler.
```

A notebook longer than 1,200 characters is kept cut, and its line says so (turn 3's request):

```
turn 2 your notebook (the latest you wrote; cut at 1,200 of its 1,408 characters):
  NBMARK-3 a long notebook, cut at its limit. a long notebook, cut at its limit. a long notebook, cut at its limit. a long notebook, cut at its limit. a long notebook, cut at it ...
```

### A4. The restatement and the repair: the latest notebook in a part of its own

These two short requests have no LEDGER part. The notebook stands just before what they ask (from the scripted session):

```
...
YOUR NOTEBOOK (the latest you wrote, in turn 1):
  NBMARK-1 an idea not tested yet: weightUdp 0.5 may balance the two flows.
  - a doubt: the queue may limit TCP, not the scheduler.

Restate this guess once, in the same form: about (the ids of ...
```

```
...
YOUR NOTEBOOK (the latest you wrote, in turn 1):
  NBMARK-1 an idea not tested yet: weightUdp 0.5 may balance the two flows.
  - a doubt: the queue may limit TCP, not the scheduler.

Repair this test only. The hypothesis's sentence and its gue ...
```

### A5. A turn's second attempt

When an answer cannot be used and the turn is asked once more, the second request is the first one with the notebook that
answer wrote in place of the earlier one, at the end of the LEDGER part. Nothing else changes.

### A6. The supervisor

Nothing. No request to it holds the notebook or names it. This is checked on every request of the scripted sessions: with
competitors and the batched first review as deployed, and without them.

## B. The code, before and after (exact)

## 1: the record type notebook: its id B (PREFIX) and its author, the model (BY)

`harness/loop.py`

before:

```
UNUSABLE = 3  # the loop stops after this many turns in a row without a usable answer (each turn is already two attempts)
PREFIX = {"why": "Y", "rethink": "K", "judge": "J", "hypothesis": "H", "drop": "W", "experiment": "X", "simulation": "S", "evidence": "E", "check": "C", "verdict": "V", "report": "R",
          "malformed": "M", "note": "N", "draft": "D", "request": "Q", "result": "T", "turn": "U", "review": "G", "objection": "O",
          "finding": "F", "decision": "A", "findings_end": "Z", "repair": "P"}   # findings (2026-11-22): a thing the results do not explain, the researcher's decision on one, the end tally
# who produced the content of a record, written into it as "by": the model (what it wrote), the simulator (what was
# measured), the harness (what it computed, found or decided itself), the operator (the person; no record type is theirs yet)
SOURCES = ("model", "harness", "simulator", "operator", "supervisor")   # supervisor: the second agent of the arm "supervised" (its reviews, and there the verdicts)
BY = {"draft": "model", "why": "model", "rethink": "model", "judge": "harness", "hypothesis": "model", "drop": "model", "experiment": "model", "verdict": "model", "report": "model",
      "simulation": "simulator", "evidence": "harness", "check": "harness", "malformed": "harness", "note": "harness", "request": "model", "result": "harness", "turn": "harness", "review": "supervisor", "objection": "model",
      "finding": "model", "decision": "model", "findings_end": "harness", "repair": "model"}
HIDDEN = ("draft", "scratch", "simulation", "request", "result", "turn", "judge", "finding", "decision", "findings_end")  # kept on disk, not replayed: what the model wrote before its answer, and the
                                             # simulation records (the evidence record has one line for each of them)
# ---- a brief with a network whose structure the model may change (TOPOLOGY.md, stage 5): a simulation may carry "structure", a list of changes
```

after:

```
UNUSABLE = 3  # the loop stops after this many turns in a row without a usable answer (each turn is already two attempts)
PREFIX = {"why": "Y", "rethink": "K", "judge": "J", "hypothesis": "H", "drop": "W", "experiment": "X", "simulation": "S", "evidence": "E", "check": "C", "verdict": "V", "report": "R",
          "malformed": "M", "note": "N", "draft": "D", "request": "Q", "result": "T", "turn": "U", "review": "G", "objection": "O",
          "finding": "F", "decision": "A", "findings_end": "Z", "repair": "P", "notebook": "B"}   # findings (2026-11-22): a thing the results do not explain, the researcher's decision on one, the end tally
# who produced the content of a record, written into it as "by": the model (what it wrote), the simulator (what was
# measured), the harness (what it computed, found or decided itself), the operator (the person; no record type is theirs yet)
SOURCES = ("model", "harness", "simulator", "operator", "supervisor")   # supervisor: the second agent of the arm "supervised" (its reviews, and there the verdicts)
BY = {"draft": "model", "why": "model", "rethink": "model", "judge": "harness", "hypothesis": "model", "drop": "model", "experiment": "model", "verdict": "model", "report": "model",
      "simulation": "simulator", "evidence": "harness", "check": "harness", "malformed": "harness", "note": "harness", "request": "model", "result": "harness", "turn": "harness", "review": "supervisor", "objection": "model",
      "finding": "model", "decision": "model", "findings_end": "harness", "repair": "model", "notebook": "model"}
HIDDEN = ("draft", "scratch", "simulation", "request", "result", "turn", "judge", "finding", "decision", "findings_end")  # kept on disk, not replayed: what the model wrote before its answer, and the
                                             # simulation records (the evidence record has one line for each of them)
# ---- a brief with a network whose structure the model may change (TOPOLOGY.md, stage 5): a simulation may carry "structure", a list of changes
```

## 2: render(): a notebook is not shown where it stands

`harness/loop.py`

before:

```
    out, forms = [], reading_forms(ledger)
    for r in ledger:
        b = r.get("body") or {}
        if r.get("by") == "model" and b.get("observations"):
            out.append(f"turn {r['turn']} your observations: " + " ".join(str(b["observations"]).split())[:CAP])
        if r["type"] == "note" and r.get("by") == "model" and not b.get("requests"):
```

after:

```
    out, forms = [], reading_forms(ledger)
    for r in ledger:
        b = r.get("body") or {}
        if r["type"] == "notebook":   # the researcher's notebook (2026-12-10, --notebook on): only the latest is shown, last (below)
            continue
        if r.get("by") == "model" and b.get("observations"):
            out.append(f"turn {r['turn']} your observations: " + " ".join(str(b["observations"]).split())[:CAP])
        if r["type"] == "note" and r.get("by") == "model" and not b.get("requests"):
```

## 3: render(): the latest notebook, last in the LEDGER part

`harness/loop.py`

before:

```
            out.append(forms[r["id"]])
        elif r["type"] not in HIDDEN:
            out.append(f"[{r['id']}] turn {r['turn']} {r['type']} " + shown(r, st)[:CAP])
    return "\n".join(out) or "(empty)"

class ModelServerError(RuntimeError):
```

after:

```
            out.append(forms[r["id"]])
        elif r["type"] not in HIDDEN:
            out.append(f"[{r['id']}] turn {r['turn']} {r['type']} " + shown(r, st)[:CAP])
    nb = notebook_block(ledger)   # the researcher's latest notebook, last; none without --notebook on, and the text is as before
    if nb:
        out.append(nb)
    return "\n".join(out) or "(empty)"

class ModelServerError(RuntimeError):
```

## 4: the switch, the limit, the instruction (a proposal), the format's part, the block, the record, the second attempt

`harness/loop.py`

before:

```
    s = out if isinstance(out, str) else json.dumps(out)
    return s[:CAP] + (" ...[truncated]" if len(s) > CAP else "")

FINDING_ABOUT = {"plain": "the ids of the records it rests on: evidence tables, simulations or readings (for example E2, T7)",
                 "supervised": "the ids of the records it rests on: evidence tables, simulations, checks, rulings or readings (for example E2, C3, T7)"}
```

after:

```
    s = out if isinstance(out, str) else json.dumps(out)
    return s[:CAP] + (" ...[truncated]" if len(s) > CAP else "")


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

FINDING_ABOUT = {"plain": "the ids of the records it rests on: evidence tables, simulations or readings (for example E2, T7)",
                 "supervised": "the ids of the records it rests on: evidence tables, simulations, checks, rulings or readings (for example E2, C3, T7)"}
```

## 5: built_texts(): the part last in the format, its instruction last in the instructions

`harness/loop.py`

before:

```
        item = json.loads(json.dumps(schema["properties"]["findings"]["items"]))
        item["properties"]["about"]["description"] = FINDING_ABOUT[arm]
        schema["properties"]["findings"] = {**schema["properties"]["findings"], "items": item}
    stated_rules(system, arm)
    stated_new_link(system, brief)
    if arm == "plain" and [w for w in PLAIN_WORDS if w in system.lower()]:   # the plain arm is told nothing of hypotheses (the coherence audit, 2026-11-22: STRUCTURE was added after plain_prompt's check)
```

after:

```
        item = json.loads(json.dumps(schema["properties"]["findings"]["items"]))
        item["properties"]["about"]["description"] = FINDING_ABOUT[arm]
        schema["properties"]["findings"] = {**schema["properties"]["findings"], "items": item}
    if NOTEBOOK["on"]:   # the researcher's notebook (--notebook on): one more part, last, and its instruction, last
        schema, system = notebook_format(schema), system + NOTEBOOK_TEXT[arm]
    stated_rules(system, arm)
    stated_new_link(system, brief)
    if arm == "plain" and [w for w in PLAIN_WORDS if w in system.lower()]:   # the plain arm is told nothing of hypotheses (the coherence audit, 2026-11-22: STRUCTURE was added after plain_prompt's check)
```

## 6: the switch --notebook on|off (default off)

`harness/loop.py`

before:

```
    ap.add_argument("--supervisor-providers", help=f"the providers on OpenRouter that may answer the supervisor: any (OpenRouter's choice), fp8 (any provider that runs the model at fp8 or finer), or provider tags "
                    f"in order, comma-separated, no others. Default: {SUP_PROVIDERS} for {SUP_MODEL}; for another model fp8, or any where none of its providers says its precision (a model only its maker serves)")
    ap.add_argument("--baseline", choices=["on", "off"], default="on", help="on an empty ledger, first run the harness's own default experiment X0")
    a = ap.parse_args()
    global LEDGER, SID, TOLERANCE
    tools.POLICY = a.policy
```

after:

```
    ap.add_argument("--supervisor-providers", help=f"the providers on OpenRouter that may answer the supervisor: any (OpenRouter's choice), fp8 (any provider that runs the model at fp8 or finer), or provider tags "
                    f"in order, comma-separated, no others. Default: {SUP_PROVIDERS} for {SUP_MODEL}; for another model fp8, or any where none of its providers says its precision (a model only its maker serves)")
    ap.add_argument("--baseline", choices=["on", "off"], default="on", help="on an empty ledger, first run the harness's own default experiment X0")
    ap.add_argument("--notebook", choices=["on", "off"], help="on: the researcher's answer has one more part, notebook (its own notes, at most 1,200 characters), kept as a record "
                    "of its own and shown in every later request to the researcher, never to the supervisor, never reviewed or refused. Default off. A session that is "
                    "continued keeps what it started with")
    a = ap.parse_args()
    global LEDGER, SID, TOLERANCE
    tools.POLICY = a.policy
```

## 7: a new session takes the switch, a continued one keeps its own

`harness/loop.py`

before:

```
    arm = was or a.arm or "hypotheses"
    competitors = arm == "supervised" and (json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("competitors", False) if was else COMPETITORS)   # a session keeps what it started with
    COMP["on"] = competitors
    # the short format of the arm "hypotheses" (2026-11-22): a new session, or one that started in it; a session started before keeps the full format
    short = SHORT_FORMAT and arm == "hypotheses" and (was is None or json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("format") == "short")
    asks_budget = arm == "plain" or (arm == "hypotheses" and not short)   # the formats that still have budget_request (the turn's text names it)
```

after:

```
    arm = was or a.arm or "hypotheses"
    competitors = arm == "supervised" and (json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("competitors", False) if was else COMPETITORS)   # a session keeps what it started with
    COMP["on"] = competitors
    notebook = json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("notebook") == "on" if was else a.notebook == "on"   # a session keeps what it started with
    if was and a.notebook and (a.notebook == "on") != notebook:
        ap.error(f"session {SID} works with the notebook {'on' if notebook else 'off'}, not {a.notebook}")
    NOTEBOOK["on"] = notebook
    # the short format of the arm "hypotheses" (2026-11-22): a new session, or one that started in it; a session started before keeps the full format
    short = SHORT_FORMAT and arm == "hypotheses" and (was is None or json.loads((tools.SESSION / "session.json").read_text()).get("flags", {}).get("format") == "short")
    asks_budget = arm == "plain" or (arm == "hypotheses" and not short)   # the formats that still have budget_request (the turn's text names it)
```

## 8: the restatement: the latest notebook before what it is asked

`harness/loop.py`

before:

```
        user = (f"YOUR GUESS WAS NOT ACCEPTED AS YOU STATED IT ({'the supervisor' if by == 'supervisor' else 'the harness'}): {flat(why)}\n\nTHE GUESS AS YOU STATED IT:\n  about: {', '.join(map(str, w.get('about') or []))}\n"
                f"  result: {flat(w.get('result'))}\n  guess: {flat(w.get('guess'))}\n  revises: {w.get('revises')}\n" + (f"  competes_with: {w.get('competes_with')}\n" if COMP["on"] else "") + "\nWHAT WAS LEARNED SINCE YOUR LAST GUESS:\n"
                + ("\n".join(record_line(r, ledger) for r in ledger if r["id"] in (since or ()) and r["type"] != "simulation") or "  nothing") + "\n"
                f"WHAT HAS BEEN MEASURED SO FAR:\n{_measured(ledger)}\n\nRestate this guess once, in the same form: about (the ids of the records it starts from), result (that result, with its numbers), "
                "guess (what in the system would make it so), revises (the id of an earlier guess it states more exactly, or null)"
                + (", competes_with (the id of an earlier guess whose result it explains by another cause, or null: a guess competes with a guess or revises it, never both)" if COMP["on"] else "")
                + ". It is taken as you restate it; if it still does not meet "
```

after:

```
        user = (f"YOUR GUESS WAS NOT ACCEPTED AS YOU STATED IT ({'the supervisor' if by == 'supervisor' else 'the harness'}): {flat(why)}\n\nTHE GUESS AS YOU STATED IT:\n  about: {', '.join(map(str, w.get('about') or []))}\n"
                f"  result: {flat(w.get('result'))}\n  guess: {flat(w.get('guess'))}\n  revises: {w.get('revises')}\n" + (f"  competes_with: {w.get('competes_with')}\n" if COMP["on"] else "") + "\nWHAT WAS LEARNED SINCE YOUR LAST GUESS:\n"
                + ("\n".join(record_line(r, ledger) for r in ledger if r["id"] in (since or ()) and r["type"] != "simulation") or "  nothing") + "\n"
                f"WHAT HAS BEEN MEASURED SO FAR:\n{_measured(ledger)}\n\n" + notebook_part(ledger) + "Restate this guess once, in the same form: about (the ids of the records it starts from), result (that result, with its numbers), "
                "guess (what in the system would make it so), revises (the id of an earlier guess it states more exactly, or null)"
                + (", competes_with (the id of an earlier guess whose result it explains by another cause, or null: a guess competes with a guess or revises it, never both)" if COMP["on"] else "")
                + ". It is taken as you restate it; if it still does not meet "
```

## 9: session.json: flags.notebook, only when on

`harness/loop.py`

before:

```
        meta.write_text(json.dumps({"id": SID, "brief": brief["id"], "model": model, "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                    "models": {"researcher": res_rec, **({"judge": dict(res_rec)} if arm == "hypotheses" and a.judge == "on" else {}),
                                               **({"supervisor": {"model": SUP["model"], "server": SERVERS[SUP["server"]], **({"providers": SUP["providers"]} if SUP["server"] == "openrouter" else {}), **({"temperature": "its own: none of its providers takes a temperature"} if not SUP["takes_temperature"] else {})}} if arm == "supervised" else {})},
                                    "flags": {"budget": a.budget, "draft": a.draft, "max_tokens": a.max_tokens, **({"draft_tokens": draft_tokens(a.max_tokens)} if a.draft == "on" else {}), "room": "told in every request; the harness ends a thinking at its limit and asks for the answer (2026-12-08)", "temperature": a.temperature, "baseline": a.baseline, "judge": a.judge if arm == "hypotheses" else "off", **({"arm": arm} if arm != "hypotheses" else {"format": "short"} if short else {}), **({"competitors": True} if competitors else {}),
                                              "researcher": {"model": RES["model"], "server_id": RES["server"], **({"providers": RES["providers"], "draft_rule": "on OpenRouter the harness ends the draft at draft_tokens, as the model server does"} if RES["server"] == "openrouter" else {}), **({"takes_temperature": False, "temperature_rule": "its own: none of its providers takes a temperature: the flag temperature is not sent"} if not RES["takes_temperature"] else {})},
                                              **({"supervisor": {"model": SUP["model"], "server_id": SUP["server"], **({"providers": SUP["providers"]} if SUP["server"] == "openrouter" else {}), "temperature": 0 if SUP["takes_temperature"] else None, **({"takes_temperature": False, "temperature_rule": "its own: none of its providers takes a temperature"} if not SUP["takes_temperature"] else {}), **({"max_tokens": remote_room(9000)[0], "draft_tokens": REMOTE_DRAFT, "follow_up_tokens": remote_room(AGAIN_TOKENS)[0], "draft_rule": f"on OpenRouter the draft may run to {REMOTE_DRAFT} tokens; the answer keeps the room it has on the model server"} if SUP["server"] == "openrouter" else {"max_tokens": 9000, "draft_tokens": draft_tokens(9000, True), "follow_up_tokens": AGAIN_TOKENS}), "questions": "honest, consistent, correct" if competitors else "rival and defect", "first_review": "one request for the new guesses and tests of a reply" if BATCH_FIRST else "one request each", "sees": "the brief's description, the guess, the hypothesis, the decision rules, the planned simulations, the measured numbers; not the researcher's observations or reasons"}} if arm == "supervised" else {})}, "given": brief, "prompt": system}, indent=1) + "\n")
    print(f"session {SID} (brief {brief['id']}): {tools.SESSION}", flush=True)
```

after:

```
        meta.write_text(json.dumps({"id": SID, "brief": brief["id"], "model": model, "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                    "models": {"researcher": res_rec, **({"judge": dict(res_rec)} if arm == "hypotheses" and a.judge == "on" else {}),
                                               **({"supervisor": {"model": SUP["model"], "server": SERVERS[SUP["server"]], **({"providers": SUP["providers"]} if SUP["server"] == "openrouter" else {}), **({"temperature": "its own: none of its providers takes a temperature"} if not SUP["takes_temperature"] else {})}} if arm == "supervised" else {})},
                                    "flags": {"budget": a.budget, "draft": a.draft, "max_tokens": a.max_tokens, **({"draft_tokens": draft_tokens(a.max_tokens)} if a.draft == "on" else {}), "room": "told in every request; the harness ends a thinking at its limit and asks for the answer (2026-12-08)", "temperature": a.temperature, "baseline": a.baseline, "judge": a.judge if arm == "hypotheses" else "off", **({"arm": arm} if arm != "hypotheses" else {"format": "short"} if short else {}), **({"competitors": True} if competitors else {}), **({"notebook": "on"} if notebook else {}),
                                              "researcher": {"model": RES["model"], "server_id": RES["server"], **({"providers": RES["providers"], "draft_rule": "on OpenRouter the harness ends the draft at draft_tokens, as the model server does"} if RES["server"] == "openrouter" else {}), **({"takes_temperature": False, "temperature_rule": "its own: none of its providers takes a temperature: the flag temperature is not sent"} if not RES["takes_temperature"] else {})},
                                              **({"supervisor": {"model": SUP["model"], "server_id": SUP["server"], **({"providers": SUP["providers"]} if SUP["server"] == "openrouter" else {}), "temperature": 0 if SUP["takes_temperature"] else None, **({"takes_temperature": False, "temperature_rule": "its own: none of its providers takes a temperature"} if not SUP["takes_temperature"] else {}), **({"max_tokens": remote_room(9000)[0], "draft_tokens": REMOTE_DRAFT, "follow_up_tokens": remote_room(AGAIN_TOKENS)[0], "draft_rule": f"on OpenRouter the draft may run to {REMOTE_DRAFT} tokens; the answer keeps the room it has on the model server"} if SUP["server"] == "openrouter" else {"max_tokens": 9000, "draft_tokens": draft_tokens(9000, True), "follow_up_tokens": AGAIN_TOKENS}), "questions": "honest, consistent, correct" if competitors else "rival and defect", "first_review": "one request for the new guesses and tests of a reply" if BATCH_FIRST else "one request each", "sees": "the brief's description, the guess, the hypothesis, the decision rules, the planned simulations, the measured numbers; not the researcher's observations or reasons"}} if arm == "supervised" else {})}, "given": brief, "prompt": system}, indent=1) + "\n")
    print(f"session {SID} (brief {brief['id']}): {tools.SESSION}", flush=True)
```

## 10: the repair: the latest notebook before what it is asked

`harness/loop.py`

before:

```
                + (f"THE SUPERVISOR'S OBJECTION TO THE TEST ABOVE, WHICH STILL STANDS: {flat(stands)}\n\n" if stands else "")
                + (live_guesses_text(ledger, hid) if competitors else "")
                + (f"THE RECORDS THE FEEDBACK AND YOUR GUESS CITE:\n" + "\n".join(record_line(ids[i], ledger) for i in cited) + "\n\n" if cited else "")
                + f"WHAT HAS BEEN MEASURED SO FAR:\n{_measured(ledger)}\n\n" + (f"THE MEASUREMENTS YOUR ANSWER DEFINES (a rule may name them as name@label):\n{mine}\n" if mine else "") + f"THE KNOBS: {knobs}\n\n"
                "Repair this test only. The hypothesis's sentence and its guess stay as they are: a repair changes the rule, the guess it competes with and the simulations. If the objection is to the "
                "sentence itself, no repair meets it: send the test as it stands, and if it is then not run, drop the hypothesis in your next reply and state a new one. decision_rule: the comparison that decides the hypothesis, in the form of your instructions (numbers; measure@label; + - * / and parentheses; abs(), "
                f"min(), max(); one of < <= > >= == in each comparison; at most {COMPARISONS_MOST} comparisons, joined by AND and OR). "
```

after:

```
                + (f"THE SUPERVISOR'S OBJECTION TO THE TEST ABOVE, WHICH STILL STANDS: {flat(stands)}\n\n" if stands else "")
                + (live_guesses_text(ledger, hid) if competitors else "")
                + (f"THE RECORDS THE FEEDBACK AND YOUR GUESS CITE:\n" + "\n".join(record_line(ids[i], ledger) for i in cited) + "\n\n" if cited else "")
                + f"WHAT HAS BEEN MEASURED SO FAR:\n{_measured(ledger)}\n\n" + (f"THE MEASUREMENTS YOUR ANSWER DEFINES (a rule may name them as name@label):\n{mine}\n" if mine else "") + f"THE KNOBS: {knobs}\n\n" + notebook_part(ledger) +
                "Repair this test only. The hypothesis's sentence and its guess stay as they are: a repair changes the rule, the guess it competes with and the simulations. If the objection is to the "
                "sentence itself, no repair meets it: send the test as it stands, and if it is then not run, drop the hypothesis in your next reply and state a new one. decision_rule: the comparison that decides the hypothesis, in the form of your instructions (numbers; measure@label; + - * / and parentheses; abs(), "
                f"min(), max(); one of < <= > >= == in each comparison; at most {COMPARISONS_MOST} comparisons, joined by AND and OR). "
```

## 11: a turn's second attempt: the LEDGER part with the notebook the first attempt's answer wrote

`harness/loop.py`

before:

```
            last, parsed, err, content, refused = (ledger[-1]["id"] if ledger else None), None, None, "", []
            again = ""   # the second attempt of a turn is told why the first could not be used (it was asked the very same thing before: a refused answer cost a whole reply and taught nothing)
            CALLS["turn"] = turn
            for _attempt in range(2):
                stage("reply", round_no=stay + 1 if staying else None, again=_attempt > 0)
                content, draft, finish_reason, usage = called("researcher", model, system, user + again, schema, a.draft == "on", a.temperature, a.max_tokens)
                count["calls"] += 1
```

after:

```
            last, parsed, err, content, refused = (ledger[-1]["id"] if ledger else None), None, None, "", []
            again = ""   # the second attempt of a turn is told why the first could not be used (it was asked the very same thing before: a refused answer cost a whole reply and taught nothing)
            CALLS["turn"] = turn
            nb_shown = notebook_block(ledger)   # the notebook the LEDGER part ends with ("" without --notebook on)
            for _attempt in range(2):
                if _attempt and NOTEBOOK["on"]:   # the second attempt: the LEDGER part with the notebook the first attempt's answer wrote
                    user, text = notebook_renewed(user, text, nb_shown, notebook_block(ledger))
                    nb_shown = notebook_block(ledger)
                stage("reply", round_no=stay + 1 if staying else None, again=_attempt > 0)
                content, draft, finish_reason, usage = called("researcher", model, system, user + again, schema, a.draft == "on", a.temperature, a.max_tokens)
                count["calls"] += 1
```

## 12: the answer's notebook: taken out and kept as it is read, never checked

`harness/loop.py`

before:

```
                except ValueError as e:
                    err, parsed = f"invalid JSON: {e}", None
                    continue
                if arm == "supervised" and isinstance(parsed, dict):
                    parsed = lean_fill(parsed, brief)
                elif short and isinstance(parsed, dict):
                    parsed = short_fill(parsed, brief)
                received = json.loads(json.dumps(parsed))   # answers.jsonl keeps the answer as before findings (what findings_fill and findings_in_whys add is the harness's)
                if isinstance(parsed, dict):   # findings (2026-11-22): none given is none; a why about a finding is about the records it rests on
                    parsed = findings_in_whys(findings_fill(parsed), ledger)
                if arm == "supervised" and BATCH_FIRST and isinstance(parsed, dict) and mode in (None, "free"):
```

after:

```
                except ValueError as e:
                    err, parsed = f"invalid JSON: {e}", None
                    continue
                nb_got = keep_notebook(parsed, ledger, turn, last) if NOTEBOOK["on"] else None   # the notebook (--notebook on): out of the answer and kept, never checked
                if arm == "supervised" and isinstance(parsed, dict):
                    parsed = lean_fill(parsed, brief)
                elif short and isinstance(parsed, dict):
                    parsed = short_fill(parsed, brief)
                received = json.loads(json.dumps(parsed))   # answers.jsonl keeps the answer as before findings (what findings_fill and findings_in_whys add is the harness's)
                if nb_got is not None:   # and the notebook as it came
                    received["notebook"] = nb_got
                if isinstance(parsed, dict):   # findings (2026-11-22): none given is none; a why about a finding is about the records it rests on
                    parsed = findings_in_whys(findings_fill(parsed), ledger)
                if arm == "supervised" and BATCH_FIRST and isinstance(parsed, dict) and mode in (None, "free"):
```

## 13: control.py: a new session's choice, on or off

`harness/control.py`

before:

```
            raise Refused(400, f"{name} is a model id on OpenRouter (such as deepseek/deepseek-v4-flash) or local (the model server on this machine)")
    if arm not in (None, "hypotheses", "supervised", "plain"):
        raise Refused(400, "arm is supervised (a researcher and a supervisor, a second AI that reviews each test and rules on its checks), hypotheses (one AI that judges its own tests) or plain (no hypothesis format); left out: hypotheses")
    if (budget is not None and (type(budget) is not int or budget < 1)) or draft not in ("on", "off") or policy not in ("share", "cap", "prio", "random") or type(base) is not bool:
        raise Refused(400, "budget must be a whole number of at least 1 (or left out: the brief's limit), draft on or off, policy (the scheduling policy) share, cap or random, baseline true or false")
    if (tokens is not None and (type(tokens) is not int or not 256 <= tokens <= 100000)) or (temp is not None and (type(temp) not in (int, float) or not 0 <= temp <= 2)):
```

after:

```
            raise Refused(400, f"{name} is a model id on OpenRouter (such as deepseek/deepseek-v4-flash) or local (the model server on this machine)")
    if arm not in (None, "hypotheses", "supervised", "plain"):
        raise Refused(400, "arm is supervised (a researcher and a supervisor, a second AI that reviews each test and rules on its checks), hypotheses (one AI that judges its own tests) or plain (no hypothesis format); left out: hypotheses")
    notebook = body.get("notebook", "off")   # the researcher's notebook (2026-12-10, part B of the notebook sheet): a new session's choice; left out: off
    if notebook not in ("on", "off"):
        raise Refused(400, "notebook is on (the researcher keeps notes of its own, shown to it in every later request and never to the supervisor) or off; left out: off")
    if (budget is not None and (type(budget) is not int or budget < 1)) or draft not in ("on", "off") or policy not in ("share", "cap", "prio", "random") or type(base) is not bool:
        raise Refused(400, "budget must be a whole number of at least 1 (or left out: the brief's limit), draft on or off, policy (the scheduling policy) share, cap or random, baseline true or false")
    if (tokens is not None and (type(tokens) is not int or not 256 <= tokens <= 100000)) or (temp is not None and (type(temp) not in (int, float) or not 0 <= temp <= 2)):
```

## 14: control.py: --notebook on for a new session only

`harness/control.py`

before:

```
            path.write_text(json.dumps(sorted(set(json.loads(path.read_text()) if path.is_file() else []) | {sid})) + "\n")
        (CHECKS / "sessions").mkdir(parents=True, exist_ok=True)
        log = CHECKS / "sessions" / f"{sid}.log"
        flags = {"session": sid, "brief": brief, "budget": budget, "draft": draft, "max-tokens": tokens, "temperature": temp, "policy": chosen, "baseline": "on" if base else "off", "arm": arm if sid_given is None and arm not in (None, "hypotheses") else None, "researcher-model": res_model if sid_given is None else None, "supervisor-model": sup_model if sid_given is None and arm == "supervised" else None}   # an existing session keeps its own arm
        cmd = LOOP + [x for k, v in flags.items() if v is not None for x in (f"--{k}", str(v))]
        with log.open("a") as f:
            f.write(" ".join(cmd) + "\n")
```

after:

```
            path.write_text(json.dumps(sorted(set(json.loads(path.read_text()) if path.is_file() else []) | {sid})) + "\n")
        (CHECKS / "sessions").mkdir(parents=True, exist_ok=True)
        log = CHECKS / "sessions" / f"{sid}.log"
        flags = {"session": sid, "brief": brief, "budget": budget, "draft": draft, "max-tokens": tokens, "temperature": temp, "policy": chosen, "baseline": "on" if base else "off", "arm": arm if sid_given is None and arm not in (None, "hypotheses") else None, "researcher-model": res_model if sid_given is None else None, "supervisor-model": sup_model if sid_given is None and arm == "supervised" else None,
                 "notebook": "on" if sid_given is None and notebook == "on" else None}   # an existing session keeps its own arm and its own notebook
        cmd = LOOP + [x for k, v in flags.items() if v is not None for x in (f"--{k}", str(v))]
        with log.open("a") as f:
            f.write(" ".join(cmd) + "\n")
```

## The page

The page's words for the notebook, which no agent is given:
- the New session form, after "who rules on the tests" (two-host, network and RDMA forms): "the researcher’s notebook",
  off or on, note "default: off · notes of the researcher’s own, shown to it in every later request, never to the supervisor".
  Its box on hover: "On: the researcher's answer has one more part, its notebook: notes of its own, in its own words, at most
  1,200 characters. It is shown to the researcher again in every later request (only the latest) and never to the supervisor;
  it is never reviewed or refused. Each turn's notebook stands in that turn's work log. Off: the session runs as before."
- a session's settings: "the researcher’s notebook (notes of its own, shown to it in every later request, never to the
  supervisor)", default off;
- the letter B in a record's box: "researcher’s notebook: notes the researcher wrote for its later turns, in its own words, as one
  part of an answer: never reviewed or refused, never shown to the supervisor; every later request showed it the latest one";
- a turn's work log, under "3 · Why, in its own words": "✍ B1 its notebook", with its text, line breaks kept. Two in one turn
  say "(1 of 2 this turn: one in each answer it gave)". A cut one says "cut at 1,200 of its N characters".

