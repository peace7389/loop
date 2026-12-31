"""Token counts of the parts compact.py wrote (SCRATCH/parts_<sid>.jsonl), with the two models' own tokenizers, offline and on the CPU:
Qwen/Qwen3.8-Flash-Next-FP8 (tokenizer.json, and its chat template through transformers) and Qwen/Qwen4-35B-A3B-FP8 (its own tokenizer, trust_remote_code,
for the whole request with its chat encoding; tokenizer-compat/tokenizer.json for the parts, checked equal to its own on every whole request).
A whole request = system + user in the model's chat template with the generation prompt (as the model server builds it: checked against
calls.jsonl's usage.prompt_tokens for Flash-Next). Writes counts_<sid>.json beside this file: numbers only, no text.
Run with: HF_HOME=/raid/grp_silbmark/chunguck.kim/hf_cache HF_HUB_OFFLINE=1 CUDA_VISIBLE_DEVICES= nice -n 19 <vllm venv>/bin/python -I count.py [--suffix _r2] [SID ...]"""
import glob, json, os, sys
from pathlib import Path
from tokenizers import Tokenizer
from transformers import AutoTokenizer
HERE = Path(__file__).resolve().parent
SCRATCH = Path(os.environ["COMPACT_SCRATCH"])
SIDS = "s214 s215 s216 s217 s218 s219 s220".split()
HUB = "/raid/grp_silbmark/chunguck.kim/hf_cache/hub"
FAST = {"flash": Tokenizer.from_file(glob.glob(f"{HUB}/models--Qwen--Qwen3.8-Flash-Next-FP8/snapshots/*/tokenizer.json")[0]),
        "qwen4": Tokenizer.from_file(glob.glob(f"{HUB}/models--Qwen--Qwen4-35B-A3B-FP8/snapshots/*/tokenizer-compat/tokenizer.json")[0])}
HF = {"flash": AutoTokenizer.from_pretrained("Qwen/Qwen3.8-Flash-Next-FP8"),
      "qwen4": AutoTokenizer.from_pretrained("Qwen/Qwen4-35B-A3B-FP8", trust_remote_code=True)}


def n(model, s):
    return len(FAST[model].encode(s, add_special_tokens=False).ids) if s else 0


def whole(model, system, user):
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    if model == "flash":
        return len(FAST["flash"].encode(HF["flash"].apply_chat_template(msgs, tokenize=False, add_generation_prompt=True), add_special_tokens=False).ids)
    ids = HF["qwen4"].apply_chat_template(msgs, tokenize=True, add_generation_prompt=True, return_dict=True)["input_ids"]
    return len(ids[0] if ids and isinstance(ids[0], list) else ids)


def own_qwen4(s):
    return len(HF["qwen4"].encode(s, add_special_tokens=False)) if s else 0


def main(sids, suffix=""):
    for sid in sids:
        out = []
        for line in open(SCRATCH / f"parts_{sid}{suffix}.jsonl"):
            r = json.loads(line)
            c = {k: r[k] for k in ("sid", "n", "turn", "round", "mode", "prompt_tokens", "draft_cut", "runs", "sim_records", "cards", "cards_reused", "compared_lines", "old_records")}
            c.update({k: r[k] for k in ("outcome_lines", "older_kinds", "cut", "fresh_records", "kept_sim_records") if k in r})   # rule set 2 (compact_r2.py)
            c["chars"] = {"stored_user": len(r["stored_user"]), "user_c0": len(r["user_c0"]), "user_c400": len(r["user_c400"]), "system": len(r["system"]), **{f"c0.{k}": v for k, v in r["chars0"].items()}}
            for m in ("flash", "qwen4"):
                t = {"stored": whole(m, r["system"], r["stored_user"]), "c0": whole(m, r["system"], r["user_c0"]), "c400": whole(m, r["system"], r["user_c400"]),
                     "system": n(m, r["system"]), "stored_user": n(m, r["stored_user"]), "user_c0": n(m, r["user_c0"]), "user_c400": n(m, r["user_c400"]), "tail": n(m, r["tail"])}
                for k in ("head_findings", "head_ideas", "head_rest", "head_brief_etc", "head_untested", "head_not_run", "head_compared", "head_missing"):
                    t[k] = n(m, r[k])
                for k, v in r["parts0"].items():
                    t["c0." + k] = n(m, v)
                t["c400.card_sent"] = n(m, r["parts400"].get("card_sent", ""))
                for k, v in r["parts_today"].items():
                    t["today." + k] = n(m, v)
                c[m] = t
            c["qwen4_own_equals_compat"] = all(own_qwen4(r[k]) == c["qwen4"][k] for k in ("stored_user", "user_c0", "user_c400"))
            out.append(c)
            print(sid, c["n"], "usage", c["prompt_tokens"], "flash stored", c["flash"]["stored"], "c0", c["flash"]["c0"], "c400", c["flash"]["c400"],
                  "| qwen4 stored", c["qwen4"]["stored"], "c0", c["qwen4"]["c0"], "c400", c["qwen4"]["c400"], "own=compat", c["qwen4_own_equals_compat"], flush=True)
        (HERE / f"counts_{sid}{suffix}.json").write_text(json.dumps(out, indent=0) + "\n")


if __name__ == "__main__":
    args = sys.argv[1:]
    suffix = args[args.index("--suffix") + 1] if "--suffix" in args else ""   # _r2, _r2s: compact_r2.py's parts; none: compact.py's
    main([a for i, a in enumerate(args) if not a.startswith("--") and not (i and args[i - 1] == "--suffix")] or SIDS, suffix)
