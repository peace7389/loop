"""Muse-Glimmer's reasoning parser with one more end of reasoning (2026-12-31, B's fourth try; a server plugin, not the harness):
vLLM 0.36.0's muse_glimmer parser says reasoning has ended only when a TOOL channel opens, so the structured-output engine never applies
the answer form to an answer written in the user channel. This subclass also says so once the current assistant turn has opened the answer
channel `to=user<|message|>` (outside a reasoning span), so the form applies from the token after that header; everything else is
muse_glimmer's own.
    vllm serve ... --reasoning-parser-plugin muse_answer_parser.py --reasoning-parser muse_answer
"""
from vllm.reasoning import ReasoningParserManager
from vllm.reasoning.muse_glimmer_reasoning_parser import MuseGlimmerReasoningParser

_ANSWER_OPEN = "to=user<|message|>"


@ReasoningParserManager.register_module("muse_answer")
class MuseAnswerReasoningParser(MuseGlimmerReasoningParser):
    def is_reasoning_end(self, input_ids):
        if super().is_reasoning_end(input_ids):
            return True
        try:
            text = self.model_tokenizer.decode(list(input_ids))
        except Exception:
            return False
        return _ANSWER_OPEN in self._scoped_turn(text)   # the current turn, reasoning spans removed
