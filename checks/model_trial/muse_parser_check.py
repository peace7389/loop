"""Does the repaired muse_answer_parser.py say "reasoning has ended" at the same token as the first version? (2026-12-31, the operator:
"Repair muse_answer_parser.py so it does not decode the whole text at every token".) No model, no GPU: Muse's tokenizer only.
The prompt: s171/80's stored instructions and request rendered by Muse's chat template (88,000+ tokens, as the server reads it). Written
text: made-up sequences in Muse's channel format (reasoning spans closed and open, the answer header, tool calls, headers inside reasoning,
markers split over blocks) and random mixes of those pieces. For every sequence the two versions are asked as vLLM asks them: token by token
(the structured-output engine; blocks of 1, 4 and 16 tokens like the frontend and a drafter) with the prompt before the written tokens, and
on the written tokens alone (the frontend's stream). Kept the same: the first block where each says yes (after it vLLM asks no more), and
the answer on the prompt alone. Also timed: one call of each at a written token.
    /research/silbmark/chunguck.kim/venvs/vllm-0.36.0/bin/python -I muse_parser_check.py [--quick]"""
import json, random, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REAL = Path("/home/chunguck.kim/project")
MODEL = "/raid/grp_silbmark/chunguck.kim/hf_cache/hub/models--meta-models--Muse-Glimmer-1.5-30B/snapshots/4bc2b4050e6e7ea0d989131dbe55d7eb5b1a72aa"
sys.path.insert(0, str(HERE))


def old_class():
    """The first version (commit b9f90d1f), registered under another name."""
    src = subprocess.run(["git", "-C", str(REAL), "show", "b9f90d1f:checks/model_trial/muse_answer_parser.py"], capture_output=True,
                         text=True, check=True).stdout
    src = src.replace('register_module("muse_answer")', 'register_module("muse_answer_first")')
    ns = {}
    exec(compile(src, "muse_answer_parser_first", "exec"), ns)
    return ns["MuseAnswerReasoningParser"]


def prompt_ids(tok):
    for line in open(REAL / "sessions" / "s171" / "calls.jsonl"):
        d = json.loads(line)
        if d.get("n") == 80:
            msgs = [{"role": "system", "content": d["system"]}, {"role": "user", "content": d["user"]}]
            text = tok.apply_chat_template(msgs, add_generation_prompt=True, tokenize=False)
            return tok.encode(text, add_special_tokens=False)
    raise SystemExit("s171/80 not found")


WORDS = " the plan is to run go_back_n at 1,000 km and compare goodput; "
MADE_UP = {
    "reasoning then answer": "to=self<|message|>" + WORDS * 40 + "<|eom|>to=user<|message|>{\"report\": \"x\", \"n\": 1}<|eot|>",
    "two reasoning spans": "to=self<|message|>" + WORDS * 10 + "<|eom|>to=self<|message|>" + WORDS * 10 + "<|eom|>to=user<|message|>{\"a\": [1, 2]}<|eot|>",
    "open reasoning, then answer": "to=self<|message|>" + WORDS * 15 + "to=user<|message|>{\"a\": 1}<|eot|>",
    "answer header inside reasoning": "to=self<|message|>" + WORDS * 5 + " I will write to=user<|message|> next " + WORDS * 5 + "<|eom|>to=user<|message|>{}<|eot|>",
    "talks about to=user, no header": "to=self<|message|>" + WORDS * 5 + " then to=user and <|start|> words " + WORDS * 5 + "<|eom|>to=user<|message|>{}<|eot|>",
    "tool echoed in reasoning": "to=self<|message|> <atem:invoke name=\"x\"> <atem:function_calls> " + WORDS * 8 + "<|eom|>to=user<|message|>{}<|eot|>",
    "tool call": "to=self<|message|>" + WORDS * 8 + "<|eom|>to=functions.run<|message|><atem:function_calls><atem:invoke name=\"run\"></atem:invoke></atem:function_calls><|eom|>",
    "open reasoning, then tool": "to=self<|message|>" + WORDS * 8 + "to=functions.run<|message|><atem:invoke name=\"run\">",
    "never answers": "to=self<|message|>" + WORDS * 30 + "<|eom|><|eot|>",
    "answer at once": "to=user<|message|>{\"a\": 1}<|eot|>",
    "new assistant turn": "to=self<|message|>" + WORDS * 3 + "<|eom|><|start|>assistant to=self<|message|>" + WORDS * 3 + "<|eom|>to=user<|message|>{}<|eot|>",
    "non-latin text": "to=self<|message|> é 中文 ü — " + WORDS * 6 + "<|eom|>to=user<|message|>{\"t\": \"中文\"}<|eot|>",
}
PIECES = ["to=self<|message|>", "<|eom|>", "to=user<|message|>", "<|eot|>", "<|start|>assistant", "to=functions.run<|message|>",
          "<atem:function_calls>", "<atem:invoke name=\"x\">", "to=user", "<|message|>", WORDS, "{\"a\": 1}", "to=self", " é 中文 ", "\n",
          "to=commentary<|message|>", "<|start|>user<|message|>hi<|eot|>"]


def first_yes(parser, ids_before, out, block, streaming=True):
    """The first block end (count of written tokens) where the parser says yes, as vLLM asks: blocks of `block` tokens."""
    prev = 0
    for end in sorted(set(list(range(block, len(out), block)) + [len(out)])):
        if parser.is_reasoning_end_streaming(ids_before + out[:end], tuple(out[prev:end])):
            return end
        prev = end
    return None


def per_token_first(parser, ids_before, out):
    """The engine's way: every token on its own, with everything before it (the earliest yes)."""
    for i in range(1, len(out) + 1):
        if parser.is_reasoning_end_streaming(ids_before + out[:i], (out[i - 1],)):
            return i
    return None


def main():
    quick = "--quick" in sys.argv
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(MODEL)
    import muse_answer_parser as new_mod
    New, Old = new_mod.MuseAnswerReasoningParser, old_class()
    new, old = New(tok), Old(tok)
    p = prompt_ids(tok)
    print(f"prompt: {len(p):,} tokens (s171/80 rendered by Muse's template)")
    for m in ("<|message|>", "<|eom|>", "<|eot|>", "<|start|>"):
        print(f"  {m} -> {tok.encode(m, add_special_tokens=False)}")
    same = []
    assert new.is_reasoning_end(p) == old.is_reasoning_end(p), "prompt alone: different"
    print(f"prompt alone: both say {new.is_reasoning_end(p)}")
    seqs = dict(MADE_UP)
    rnd = random.Random(20261231)
    for k in range(20 if quick else 120):
        seqs[f"random {k}"] = "".join(rnd.choice(PIECES) for _ in range(rnd.randint(5, 40)))
    short = p[-3000:]   # the random mixes: the prompt's last 3,000 tokens (the first version's cost grows with the prompt)
    bad = 0
    for name, text in seqs.items():
        out = tok.encode(text, add_special_tokens=False)
        before = p if not name.startswith("random") else short
        res = {}
        res["engine"] = (per_token_first(old, before, out), per_token_first(new, before, out))
        for b in (4, 16):
            res[f"blocks of {b}"] = (first_yes(old, before, out, b), first_yes(new, before, out, b))
        res["frontend (written only)"] = (per_token_first(old, [], out), per_token_first(new, [], out))
        ok = all(a == c for a, c in res.values())
        bad += not ok
        if not ok or not name.startswith("random"):
            print(f"{'same' if ok else 'DIFFERENT'}: {name} ({len(out)} tokens): " + "; ".join(f"{k} {a}/{c}" for k, (a, c) in res.items()))
        same.append(ok)
    print(f"{sum(same)} of {len(same)} sequences: the first yes at the same token in every way of asking (first version / repaired)")
    out = tok.encode(MADE_UP["reasoning then answer"], add_special_tokens=False)[:200]
    for name, par in (("first version", old), ("repaired", new)):
        t = time.perf_counter(); r = 20
        for i in range(r):
            par.is_reasoning_end_streaming(p + out[:100 + i], (out[99 + i],))
        print(f"{name}: {(time.perf_counter() - t) / r * 1000:.2f} ms per written token (prompt {len(p):,} tokens)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
