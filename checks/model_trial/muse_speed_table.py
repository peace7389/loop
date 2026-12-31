#!/usr/bin/env python3
"""Muse-Glimmer-1.5-30B: today's rows and the speed tries in one table (the operator, 2026-12-31 evening: "Report as one table beside today's
Muse rows"). The same three stored calls everywhere, one at a time, GPU 6 (first look, r2) or GPU 7 (the tries), vLLM 0.36.0, 131,072.
Reads only each folder's results.json, form_check_full.json, try.json, metrics.txt and server.log; writes muse_speed_table.md and prints it.
Valid, writing and reading speed as in look_table.py (valid: JSON, every required field, not cut, not empty; writing: tokens written / the
server's decode seconds over the three calls). The form: form_check_full.py's full check against the answer form. Drafter: vLLM's own
spec-decode counters over the three calls (accepted tokens / drafted tokens; tokens per step = 1 + accepted / drafts).
    python3 -I muse_speed_table.py"""
import json, re, sys
from pathlib import Path

T = Path(__file__).resolve().parent
sys.path.insert(0, str(T))
from look_table import CALLS, by_call, speeds, valid  # noqa: E402

ROWS = (("first look (05:21, GPU 6)", "muse_glimmer parser (vLLM's own)", "muse-glimmer-1.5-30b", 625),
        ("r2 (10:27, GPU 6)", "muse_glimmer parser (vLLM's own), the same line", "muse-glimmer-1.5-30b-r2", 535),
        ("try a (14:54, GPU 7)", "--reasoning-parser hf", "muse-glimmer-1.5-30b-t1-hf", None),
        ("try d (15:03, GPU 7)", "plugin muse_answer_parser.py, FIRST version", "muse-glimmer-1.5-30b-t2-plugin", None),
        ("speed 1 (tonight, GPU 7)", "plugin muse_answer_parser.py, REPAIRED", "muse-glimmer-1.5-30b-speed1-plugin", None),
        ("speed 2, first start (19:32, GPU 7)", "REPAIRED plugin + drafter: dflash, Muse-Glimmer-1.5-30B-assistant, 15 tokens",
         "muse-glimmer-1.5-30b-speed2-dflash-first-start", None),
        ("speed 2 (tonight, GPU 7)", "REPAIRED plugin + drafter: dflash, Muse-Glimmer-1.5-30B-assistant, 15 tokens",
         "muse-glimmer-1.5-30b-speed2-dflash", None),
        ("speed 3 = way 1 (tonight, GPU 7)", "vLLM's own muse_glimmer parser + the same drafter (speed only)",
         "muse-glimmer-1.5-30b-speed3-dflashglimmer", None),
        ("speed 4 = way 2 (tonight, GPU 7)", "REPAIRED plugin + the same drafter + startup file muse_site/sitecustomize.py (this server only)",
         "muse-glimmer-1.5-30b-speed4-dflashsite", None),
        ("speed 5 = way 1 + --enforce-eager (tonight, GPU 7)", "as speed 3, with --enforce-eager added (speed only)",
         "muse-glimmer-1.5-30b-speed5-dflashglimmereager", None),
        ("speed 6 = way 2 + --enforce-eager (tonight, GPU 7)", "as speed 4, with --enforce-eager added (only if speed 5 wrote faster than 26.4)",
         "muse-glimmer-1.5-30b-speed6-dflashsiteeager", None))


def metric(txt, name):
    m = re.findall(rf"^{re.escape(name)}(?:\{{[^}}]*\}})? ([\d.e+]+)$", txt, re.M)
    return sum(float(x) for x in m) if m else None


def main():
    out = ["# Muse-Glimmer-1.5-30B, 12-31: the same three stored calls (s171/80, s182/71, s182/72), one at a time, vLLM 0.36.0, 131,072",
           "", "| run | server change | started | valid answers | form holds (full check) | seconds per call | written per call | "
           "before the answer (tokens) | writing, tokens/s | reading, tokens/s | drafter |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for label, change, folder, load in ROWS:
        d = T / folder
        if not (d / "results.json").is_file():
            err = (d / "error_line.txt").read_text().strip() if (d / "error_line.txt").is_file() else ""
            log = (d / "server.log").read_text(errors="replace").splitlines() if (d / "server.log").is_file() else []
            k = next((i for i, l in enumerate(log) if l.strip() == err), None)
            if err and k is not None and k + 1 < len(log) and log[k + 1].startswith("  "):   # pydantic: the reason is on the next line
                err += " / " + log[k + 1].strip()
            if "See root cause above" in err:   # the engine's own error line (the root cause) from its traceback
                root = [re.sub(r"^.*\[core\.py:\d+\] ", "", l) for l in log if re.search(r"\[core\.py:\d+\] [\w.]+(Error|Exception): ", l)]
                if root:
                    err = root[-1].split(" Available parsers:")[0] + (" Available parsers: ... (the list left out)\"" if " Available parsers:" in root[-1] else "")
                    first = [root[0]] if root and root[0] != root[-1] and "AcceleratorError" in root[0] else []
                    if first:   # the first error of the start (a later one comes from shutting down after it)
                        err = first[0]
                    asserts = [re.sub(r"^.*?(Assertion `)", r"\1", l) for l in log if "Assertion `" in l]
                    if asserts:
                        err += f" / the kernel's message ({len(asserts)} times, in the drafter head's compiled code): " + asserts[0]
            out.append(f"| {label} | {change} | {'NO: ' + err.replace('|', '/') if err else 'not run'} | - | - | - | - | - | - | - | - |")
            continue
        calls = by_call(json.loads((d / "results.json").read_text())["calls"])
        ok = [c for c in calls if c and not c.get("error")]
        rd, wr = speeds(ok) if ok else (None, None)
        fc = json.loads((d / "form_check_full.json").read_text())["calls"] if (d / "form_check_full.json").is_file() else None
        holds = f"{sum(v == 'holds' for v in fc.values())} of {len(fc)}" if fc else "not checked (answers not kept)"
        tj = json.loads((d / "try.json").read_text()) if (d / "try.json").is_file() else {}
        ld = tj.get("load_s", load)
        started = f"yes, ready after {ld // 60} min {ld % 60} s" if ld else "yes"
        if tj.get("replay_exit") == 124:
            started += "; STOPPED at its time limit"
        reason = " / ".join(f"{c.get('reasoning_tokens_counted'):,}" if c and c.get("reasoning_tokens_counted") is not None else "not kept"
                            for c in calls)
        drafter = "-"
        if (d / "metrics.txt").is_file():
            m = (d / "metrics.txt").read_text()
            dr, dt, ac = (metric(m, "vllm:spec_decode_num_drafts_total"), metric(m, "vllm:spec_decode_num_draft_tokens_total"),
                          metric(m, "vllm:spec_decode_num_accepted_tokens_total"))
            if dr and dt:
                drafter = f"{ac / dt:.0%} of drafted tokens accepted; {1 + ac / dr:.2f} tokens a step"
        out.append(f"| {label} | {change} | {started} | {sum(valid(c) for c in ok)} of 3 | {holds} | "
                   + " / ".join(f"{c['seconds']:.0f}" if c else "-" for c in calls) + " | "
                   + " / ".join(f"{c['written']:,}" if c else "-" for c in calls) + f" | {reason} | "
                   + (f"{wr:.1f}" if wr else "-") + " | " + (f"{rd:,.0f}" if rd else "-") + f" | {drafter} |")
    out += ["", "All figures measured [m] from the folders named in muse_speed_table.py. \"before the answer\": the tokens the stream gave "
            "before the answer (the server's own count is 0 for Muse); not kept in the first look.",
            "", "speed 2's first start failed by my mistake, not the A100: the drafter was downloaded at a fixed revision, so the cache had no "
            "refs/main, and the server runs offline (HF_HUB_OFFLINE=1); refs/main written with the same revision, then started again.",
            "", "speed 2 did not start, and not because of the A100: the drafter never reached the GPU. Loading it, vLLM 0.36.0 builds the "
            "drafter's own config, which looks up the reasoning parser by name (dflash/utils.py load_dflash_model -> config/vllm.py "
            "__post_init__ -> reasoning.py initialize_token_ids); in the engine process the plugin file is imported only later, by the "
            "structured-output manager (v1/structured_output/__init__.py), so 'muse_answer' is not registered yet: KeyError. Stopped there "
            "(the operator's rule 3).",
            "", "speed 3 (way 1) did not start: the drafter loaded (weights 1 s; vLLM resolved its architecture as DFlash2DraftModel, as its "
            "config.json declares, model_type qwen3) and was compiled (backbone, dflash_head, dflash2_candidate_selector), then the server's "
            "start-up warm-up (KV-cache sizing, a mixed prefill and decode step) hit a device-side assert in the compiled code of the "
            "dflash_head: an index out of bounds (< 1,048,576). Whether this is the A100 or vLLM 0.36.0's DFlash2 path for this drafter is not "
            "known. Stopped there (the operator's rule 3); way 2 not run.",
            "", "speed 5 (way 1 with --enforce-eager, the operator's last drafter try) did not start either: no torch.compile, no CUDA graphs; "
            "the drafter loaded as before (12.55 GiB for the KV cache), then the same start-up warm-up step (KV-cache sizing, mixed prefill and "
            "decode) ended with an illegal memory access, where the compiled code had asserted an index out of bounds. Speed 6 not run. "
            "No further drafter tries (the operator)."]
    text = "\n".join(out) + "\n"
    (T / "muse_speed_table.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
