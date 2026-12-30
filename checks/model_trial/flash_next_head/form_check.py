"""The speed-up head test (the operator, 2026-12-30 21:37 item 9 and 22:20 item 6: "the three stored calls with the head on and off. Report
speed and valid answers. Do not switch it on for sessions; I decide from the numbers"): one table from what replay_calls.py kept, on/ and
off/ results.json (seconds, tokens read and written, how each call ended, the server's own times), the answers' full check against each
call's answer form (jsonschema; run with the model server's venv python, which has it: the miniforge python has not), and the server's
counters of the draft head where they were kept (head_on_spec.json: the accepted and drafted tokens before and after the replay).
Only figures are printed: no answer text.
    ~/research/venvs/vllm/bin/python -I form_check.py"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ANS = Path("/home/chunguck.kim/research/tools/model_trial/flash_next_head")


def full_check(answer, schema):
    import jsonschema
    try:
        a = json.loads(answer)
    except (TypeError, ValueError):
        return "not JSON"
    errs = list(jsonschema.Draft202012Validator(schema).iter_errors(a))
    return "valid" if not errs else f"{len(errs)} fault(s)"


def main():
    forms = json.loads((HERE / "on/forms.json").read_text())
    rows = []
    for cond in ("on", "off"):
        res = HERE / cond / "results.json"
        if not res.is_file():
            continue
        answers = {}
        af = ANS / f"answers_{cond}.jsonl"
        if af.is_file():
            for l in open(af):
                if l.strip():
                    r = json.loads(l)
                    answers[r["call"]] = r["answer"]
        for c in json.loads(res.read_text())["calls"]:
            k = c["call"]
            srv = c.get("server") or {}
            dec = srv.get("request_decode_time_seconds_sum")
            rows.append({"head": cond, "call": k, "seconds": c.get("seconds"), "read": c.get("read"), "written": c.get("written"),
                         "ended": c.get("ended"), "written_per_s": round(c["written"] / c["seconds"], 1) if c.get("written") and c.get("seconds") else None,
                         "decode_s": dec, "written_per_decode_s": round(c["written"] / dec, 1) if c.get("written") and dec else None,
                         "cached_read": srv.get("prompt_tokens_cached_total"),
                         "form": "no answer kept" if k not in answers else full_check(answers[k], forms[k]["schema"]), "error": c.get("error")})
    print("| head | call | seconds | read | written | ended | written per second (whole call) | written per decode second (server) | read from cache | answer against its form |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        print(f"| {r['head']} | {r['call']} | {r['seconds']} | {r['read']} | {r['written']} | {r['ended']} | {r['written_per_s']} | {r['written_per_decode_s']} | "
              f"{r['cached_read']} | {r['form'] if not r['error'] else 'ERROR ' + r['error'][:80]} |")
    spec = HERE / "head_on_spec.json"
    if spec.is_file():
        s = json.loads(spec.read_text())
        acc = s["after"].get("accepted", 0) - s["before"].get("accepted", 0)
        dra = s["after"].get("drafted", 0) - s["before"].get("drafted", 0)
        print(f"\ndraft head over the replay (server counters): {acc:,.0f} of {dra:,.0f} guessed tokens kept" + (f" ({acc / dra:.0%})" if dra else ""))


if __name__ == "__main__":
    main()
