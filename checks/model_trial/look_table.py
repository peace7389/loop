#!/usr/bin/env python3
"""The model-look table. The operator, 12-30 ~23:15 (C): "One table with Flash-Next and Qwen3.8-27B beside them: started or not, valid
answer or cut on each call, reading and writing speed." Round 2's model by the advance GO (~00:00): "the model whose three answers were
all valid; if both were, the faster writer; if neither was, repeat round 1 on Flash-Next."
Reads only: each folder's results.json and server.log, look_c.log (its last "=== C and D" block), picks.json (the calls as stored in the
sessions) and B's results_2.json. Writes look_table.md beside this file and prints it.
A valid answer: JSON, every required field, not cut, not empty (as replay_calls.py records them).
Reading speed: tokens read that were not in the prefix cache / the server's prefill seconds, over the three calls; writing speed:
tokens written / the server's decode seconds (both summed by replay_calls.py from vLLM's own counters, one call at a time).
    python3 -I look_table.py
"""
import json, re
from pathlib import Path

T = Path(__file__).resolve().parent
CALLS = ("s171/80", "s182/71", "s182/72")
NEW = (("Muse-Glimmer-1.5-30B", "meta-models/Muse-Glimmer-1.5-30B", "muse-glimmer-1.5-30b"),
       ("Qwen4-35B-A3B-FP8", "Qwen/Qwen4-35B-A3B-FP8", "qwen4-35b-a3b-fp8"))
# the look again (2026-12-31 ~09:00, look_r2.sh, at most 30 minutes a model): Muse's server line unchanged, Qwen4 with --trust-remote-code
AGAIN = (("Muse-Glimmer-1.5-30B, again (12-31, r2: the same server line and calls; answers, missing fields and the size before the answer kept)",
          "meta-models/Muse-Glimmer-1.5-30B", "muse-glimmer-1.5-30b-r2"),
         ("Qwen4-35B-A3B-FP8, again (12-31, r2: served with --trust-remote-code, the one change)", "Qwen/Qwen4-35B-A3B-FP8", "qwen4-35b-a3b-fp8-r2"))
# B (the operator, 12-31 ~14:20): Muse made to keep the answer form, one server change per try (muse_tries.sh, GPU 7, port 18001)
TRIES = {"hf": "--reasoning-parser hf in place of muse_glimmer",
         "inreason": "--structured-outputs-config '{\"enable_in_reasoning\": true}' added",
         "noparser": "--reasoning-parser left out (not tried: the operator, 12-31 ~14:50, \"Leave c out\")",
         "plugin": "--reasoning-parser-plugin muse_answer_parser.py --reasoning-parser muse_answer"}


def try_started(n, name):
    p = T / "muse_tries.log"
    st = "not tried"
    lines = p.read_text().splitlines() if p.is_file() else []
    heads = [k for k, l in enumerate(lines) if "=== Muse's tries" in l]
    for l in lines[heads[-1]:] if heads else lines:   # the last run of muse_tries.sh only
        if f" try {n} ({name}): " not in l:
            continue
        m = re.search(r"ready after (\d+) s", l)
        if m:
            st = f"yes, ready after {int(m.group(1)) // 60} min {int(m.group(1)) % 60} s"
        if "DID NOT START" in l:
            st = "NO: " + l.split(": ", 1)[1]
        if "replay exit 124" in l:
            st += "; replay STOPPED at the 20 minutes"
    return st


def valid(c):
    return bool(c.get("json") and c.get("required_fields") and not c.get("cut") and not c.get("empty"))


def cell(c):
    if c is None:
        return "not sent"
    if c.get("error"):
        m = re.search(r'"message": "([^"]*)"', str(c["error"]))
        return "REFUSED by the server: " + (m.group(1) if m else " ".join(str(c["error"]).split())[:150]).replace("|", "/")
    w, s = c.get("written") or 0, c.get("seconds") or 0
    if "reasoning_chars" in c:   # r2 rows: the part before the answer as the stream gave it (its size only)
        s_txt = f"{s:.0f} s; before the answer {c['reasoning_chars']:,} characters, {c.get('reasoning_tokens_counted') or 0:,} tokens"
        if valid(c):
            return f"valid ({w:,} written, {s_txt})"
        if c.get("cut"):
            return f"cut at {w:,} written ({c.get('ended')}, {s_txt})"
        why = "empty" if c.get("empty") else f"JSON {c.get('json')}, fields {c.get('required_fields')}"
        return f"not valid ({why}; {c.get('ended')}, {w:,} written, {s_txt})"
    if c.get("json") is None and not c.get("cut"):
        return f"ended {c.get('ended')} ({w:,} written, {s:.0f} s)"
    if valid(c):
        return f"valid ({w:,} written, {s:.0f} s)"
    if c.get("cut"):
        return f"cut at {w:,} written ({c.get('ended')}, {s:.0f} s)"
    why = "empty" if c.get("empty") else f"JSON {c.get('json')}, fields {c.get('required_fields')}"
    return f"not valid ({why}; {c.get('ended')}, {w:,} written, {s:.0f} s)"


def speeds(calls):
    rd = pf = wr = dc = 0.0
    for c in calls:
        s = c.get("server") or {}
        if s.get("request_prefill_time_seconds_sum") is None or s.get("request_decode_time_seconds_sum") is None:
            return None, None
        rd += (s.get("prompt_tokens_total") or 0) - (s.get("prompt_tokens_cached_total") or 0)
        pf += s["request_prefill_time_seconds_sum"]
        wr += s.get("generation_tokens_total") or 0
        dc += s["request_decode_time_seconds_sum"]
    return (rd / pf if pf else None), (wr / dc if dc else None)


def by_call(calls):
    d = {c.get("call"): c for c in calls}
    return [d.get(k) for k in CALLS]


def look_block(name="look_c.log", head="=== C and D"):
    p = T / name
    lines = p.read_text().splitlines() if p.is_file() else []
    starts = [k for k, l in enumerate(lines) if l.endswith(head) or (head.endswith("(r2)") and head in l)]   # not "=== C and D DONE"
    return lines[starts[-1]:] if starts else []


def started(model, block):
    mine = [l for l in block if f" {model}: " in l]
    st = "not tried"
    for l in mine:
        m = re.search(r"ready after (\d+) s", l)
        if m:
            st = f"yes, ready after {int(m.group(1)) // 60} min {int(m.group(1)) % 60} s"
        if "DID NOT START" in l:
            st = "NO: " + l.split(": ", 1)[1]
        if "DOES NOT HOLD" in l:
            st = "started, but DOES NOT HOLD the 131,072 window"
        if "replay exit 124" in l:
            st += "; replay STOPPED at the " + ("30" if "30 minutes" in l else "45") + " minutes"
    return st


def room(folder):
    p = T / folder / "server.log"
    txt = p.read_text(errors="replace") if p.is_file() else ""
    kv = re.findall(r"KV cache size: ([\d,]+) tokens", txt)
    mc = re.findall(r"Maximum concurrency for ([\d,]+) tokens per request: ([\d.]+)x", txt)
    return (kv[-1] if kv else None), (float(mc[-1][1]) if mc else None), (mc[-1][0] if mc else None)


def main():
    block = look_block()
    rows, new = [], []
    picks = json.loads((T / "qwen3.8-27b/picks.json").read_text())["picks"]
    stored = {f"{p['session']}/{p['n']}": {"written": p["written"], "seconds": p["seconds"], "ended": p["ended"],
                                            "cut": p["ended"] == "length", "json": None} for p in picks}
    rows.append(("Flash-Next, as stored in the sessions (two GPUs, vLLM 0.32.0, beside other calls)", "yes (the sessions' model)",
                 [cell(stored.get(k)) for k in CALLS], "not split", "not split", "4.10 (two GPUs, 536,972 tokens)"))
    b2 = json.loads((T / "together/flash-next/results_2.json").read_text())
    rows.append(("Flash-Next, B two at once (12-31 00:33)", "yes", [cell(c) for c in by_call(b2["calls"])], "not split",
                 "not split", "4.10 (two GPUs, 536,972 tokens)"))
    r27 = json.loads((T / "qwen3.8-27b/results.json").read_text())
    rd, wr = speeds(r27["calls"])
    rows.append(("Qwen3.8-27B (12-30 acceptance replay, one GPU)", "yes", [cell(c) for c in by_call(r27["calls"])],
                 f"{rd:,.0f}" if rd else "-", f"{wr:.1f}" if wr else "-", "not kept here"))
    for name, model, folder in NEW:
        res = T / folder / "results.json"
        kv, mc, at = room(folder)
        st = started(model, block)
        if res.is_file():
            r = json.loads(res.read_text())
            calls = by_call(r["calls"])
            rd, wr = speeds([c for c in calls if c])
            allv = all(c is not None and valid(c) for c in calls)
        else:
            calls, rd, wr, allv = [None] * 3, None, None, False
        new.append((name, model, allv, wr, mc))
        rows.append((f"{name} (one GPU, vLLM 0.36.0)", st, [cell(c) for c in calls], f"{rd:,.0f}" if rd else "-",
                     f"{wr:.1f}" if wr else "-", f"{mc:.2f} ({kv} tokens)" if mc is not None else "-"))
    block2 = look_block("look_r2.log", "=== the look again (r2)")
    missing, full = [], []
    for name, model, folder in AGAIN:
        res = T / folder / "results.json"
        kv, mc, at = room(folder)
        st = started(model, block2) if block2 else "not tried yet"
        calls = by_call(json.loads(res.read_text())["calls"]) if res.is_file() else [None] * 3
        rd, wr = speeds([c for c in calls if c and not c.get("error")]) if any(c and not c.get("error") for c in calls) else (None, None)
        rows.append((f"{name} (one GPU, vLLM 0.36.0)", st, [cell(c) for c in calls], f"{rd:,.0f}" if rd else "-",
                     f"{wr:.1f}" if wr else "-", f"{mc:.2f} ({kv} tokens)" if mc is not None else "-"))
        fc = T / folder / "form_check_full.json"
        if fc.is_file():
            for k, v in json.loads(fc.read_text())["calls"].items():
                full.append(f"- {name.split(',')[0]}, {k}: " + (v if isinstance(v, str) else f"{len(v)} faults: " + "; ".join(v)))
        for k, c in zip(CALLS, calls):
            if c and c.get("missing_fields"):
                missing.append(f"- {name.split(',')[0]}, {k}: " + ", ".join(c["missing_fields"]))
            elif c and c.get("missing_fields") == [] and not c.get("error"):
                missing.append(f"- {name.split(',')[0]}, {k}: none missing")
    for folder in sorted(T.glob("muse-glimmer-1.5-30b-t[0-9]-*")):
        n, name = folder.name.split("-t", 1)[1].split("-", 1)
        res, fcp = folder / "results.json", folder / "form_check_full.json"
        if not res.is_file() and try_started(n, name) == "not tried":   # a folder of a run that never started it (14:52), not a try
            continue
        kv, mc, at = room(folder.name)
        calls = by_call(json.loads(res.read_text())["calls"]) if res.is_file() else [None] * 3
        fc = json.loads(fcp.read_text())["calls"] if fcp.is_file() else {}
        rd, wr = speeds([c for c in calls if c and not c.get("error")]) if any(c and not c.get("error") for c in calls) else (None, None)
        label = f"Muse-Glimmer-1.5-30B, try {n} (12-31, B: {TRIES.get(name, name)}; GPU 7)"
        cells = [cell(c) + (f"; full check: {'holds' if fc.get(k) == 'holds' else fc[k].split(':')[0]}" if c and k in fc else "")
                 + (("; REASONING KEPT" if (c.get("reasoning_chars") or 0) > 0 else "; NO REASONING") if c and not c.get("error") else "")
                 for k, c in zip(CALLS, calls)]
        rows.append((f"{label} (one GPU, vLLM 0.36.0)", try_started(n, name), cells, f"{rd:,.0f}" if rd else "-",
                     f"{wr:.1f}" if wr else "-", f"{mc:.2f} ({kv} tokens)" if mc is not None else "-"))
        for k, v in fc.items():
            full.append(f"- Muse try {n} ({name}), {k}: {v}")
        for k, c in zip(CALLS, calls):
            if c and c.get("missing_fields"):
                missing.append(f"- Muse try {n} ({name}), {k}: " + ", ".join(c["missing_fields"]))
            elif c and c.get("missing_fields") == [] and not c.get("error"):
                missing.append(f"- Muse try {n} ({name}), {k}: none missing")
    out = ["# The model look (C), 12-31: three stored calls, one at a time, temperature 0.3, window 131,072", "",
           "| model | started | " + " | ".join(CALLS) + " | reading, tokens/s | writing, tokens/s | requests of 131,072 at once (vLLM) |",
           "|---|---|---|---|---|---|---|---|"]
    for name, st, cells, rd, wr, mc in rows:
        out.append(f"| {name} | {st} | " + " | ".join(cells) + f" | {rd} | {wr} | {mc} |")
    ok = [n for n in new if n[2]]
    if len(ok) == 1:
        pick = f"{ok[0][0]} (the only new model with all three answers valid)"
    elif len(ok) == 2:
        a, b = ok
        w = a if (a[3] or 0) >= (b[3] or 0) else b
        pick = f"{w[0]} (both had all three valid; the faster writer: {a[0]} {a[3]:.1f}, {b[0]} {b[3]:.1f} tokens/s)"
    else:
        pick = "neither new model had all three answers valid: round 1 again on Flash-Next"
    chosen = ok[0] if len(ok) == 1 else (w if len(ok) == 2 else None)
    out += ["", "All numbers measured [m] (from results.json, server.log, picks.json, results_2.json); \"not split\": no prefill and "
            "decode seconds were kept for those calls. The first look (05:10-05:45) kept no answers, so its missing fields cannot be listed; "
            "its \"reasoning 0\" is vLLM 0.36.0's count, which the muse_glimmer parser never makes (it returns 0 always); the r2 rows give the "
            "size of the part before the answer as the stream gave it.", "",
            "Required fields missing in the r2 answers and in B's tries (top level, or list[item].field):", ""] + (missing or ["- (no r2 answers yet)"]) + [
            "", "The full check of the r2 answers and of B's tries against their answer form (form_check_full.json: jsonschema, where each fault is: the path, the "
            "rule broken; anyOf = matches none of its allowed shapes, type = the wrong type):", ""] + (full or ["- (not run yet)"]) + [
            "", "Qwen4's s182/71 was cut AT THE WINDOW (115,159 read + 15,913 written = 131,072), as Flash-Next (stored) and Qwen3.8-27B were on the "
            "same call; its part before the answer was 14,532 tokens. Muse wrote exactly as many tokens in r2 as at 05:21 on each call (4,129, "
            "2,409, 2,349); the server again reported 0 reasoning tokens for it, while the stream gave 2,173, 1,758 and 1,598 tokens before the answer."] + [
            "", f"ROUND 2 (the advance GO's rule, applied at 05:45 to the first look only): {pick}. The look again (r2) picks no model: "
            "after it Flash-Next is back and the pairs go on (the operator, 12-31 ~09:00)."]
    if chosen:
        mc = chosen[4]
        out.append(f"Room: {mc} requests of 131,072 at once on one GPU -> " +
                   ("the two sessions side by side." if mc is not None and mc >= 2.0 else
                    "one session at a time: long-cable-explore first, then long-cable-multi-flow.") +
                   " (my criterion, to confirm: side by side only at 2.0 or more)")
        out.append(f"MODEL={chosen[1]}")
    text = "\n".join(out) + "\n"
    (T / "look_table.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
