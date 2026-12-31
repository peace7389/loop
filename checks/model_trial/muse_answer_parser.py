"""Muse-Glimmer's reasoning parser with one more end of reasoning (2026-12-31, B's fourth try; a server plugin, not the harness):
vLLM 0.36.0's muse_glimmer parser says reasoning has ended only when a TOOL channel opens, so the structured-output engine never applies
the answer form to an answer written in the user channel. This subclass also says so once the current assistant turn has opened the answer
channel `to=user<|message|>` (outside a reasoning span), so the form applies from the token after that header; everything else is
muse_glimmer's own.
    vllm serve ... --reasoning-parser-plugin muse_answer_parser.py --reasoning-parser muse_answer

Speed repair (2026-12-31 evening, the operator's GO): the structured-output engine asks is_reasoning_end_streaming at EVERY written token
(and at every drafted token with a drafter) with the whole prompt plus everything written so far; muse_glimmer's answer to it decodes all
of that text (88,000+ tokens) and the first version of this plugin decoded it a second time. Now: (1) one decode for both rules; (2) at a
written token only the last few tokens are decoded, and the full check runs only when they complete one of the markers without which
neither rule can turn true: `<|message|>` (every channel header ends with it, `to=user<|message|>` included), `<atem:function_calls>`,
`<atem:invoke`. Between such markers the full check cannot change from no to yes (text only grows at the end; a closed reasoning span stays
closed; an open span stops at the next header), so the answer is the same at every token where it matters: the first yes comes at the same
token as before, and after it vLLM no longer asks. muse_parser_check.py compares the two versions token by token.
"""
from vllm.reasoning import ReasoningParserManager
from vllm.reasoning.muse_glimmer_reasoning_parser import MuseGlimmerReasoningParser

_ANSWER_OPEN = "to=user<|message|>"
_TOOL_OPENS = ("<atem:function_calls>", "<atem:invoke")       # muse_glimmer's own tool rule
_MARKERS = ("<|message|>",) + _TOOL_OPENS                      # without one of these appearing, neither rule can turn true
_TAIL = 48                                                     # tokens decoded before the newest ones (a marker is a few tokens)


@ReasoningParserManager.register_module("muse_answer")
class MuseAnswerReasoningParser(MuseGlimmerReasoningParser):
    def _ended(self, text):
        remainder = self._tool_channel_remainder(text)          # muse_glimmer's is_reasoning_end, on text decoded once
        if any(m in remainder for m in _TOOL_OPENS):
            return True
        return _ANSWER_OPEN in self._scoped_turn(text)         # the current turn, reasoning spans removed

    def is_reasoning_end(self, input_ids):
        """The full check (the prompt at a request's start, and where a marker just appeared)."""
        try:
            text = self.model_tokenizer.decode(list(input_ids))
        except Exception:
            return False
        return self._ended(text)

    def is_reasoning_end_streaming(self, input_ids, delta_ids):
        """At a written token (or a block of them): the full check only if the newest tokens completed a marker."""
        n, d = len(input_ids), len(list(delta_ids))
        if n == 0:
            return False
        d = min(max(d, 1), n)
        lo = max(0, n - d - _TAIL)
        try:
            after = self.model_tokenizer.decode(list(input_ids[lo:n]))
            before = self.model_tokenizer.decode(list(input_ids[lo:n - d]))
        except Exception:
            return self.is_reasoning_end(input_ids)
        if not any(after.count(m) > before.count(m) for m in _MARKERS):
            return False
        return self.is_reasoning_end(input_ids)
