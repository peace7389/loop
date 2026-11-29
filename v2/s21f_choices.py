"""Stage 21f, the page (2026-11-29): the brief 4_hosts offered fa.type with 11 choices, 6 different (found in a review the operator pasted).
The builder read the ticked boxes of a setting from the whole builder (N.node), where the same setting's boxes stand twice, so each choice
ticked in both was saved twice. Now the boxes of the group that was clicked are read, in the order of N.TCP, each once; and a brief is saved
with each choice once."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from patchlib import sub, done
BN = "viewer/brief_net.js"
sub(BN, "list = [...N.node.querySelectorAll(`[data-choice=\"${a}\"]`)].filter(x => x.checked).map(x => x.value);",
        "grp = t.closest('[data-choices]') || N.node, on = new Set([...grp.querySelectorAll(`[data-choice=\"${a}\"]`)].filter(x => x.checked).map(x => x.value)), list = N.TCP.filter(c => on.has(c));",
        "(page, builder) the ticked TCP types: the clicked group, each once")
sub(BN, "knobs[k] = q.choices ? { choices: q.choices, default:", "knobs[k] = q.choices ? { choices: [...new Set(q.choices)], default:", "(page, builder) a brief is saved with each choice once")
done("stage21f_choices", "stage 21f, the page (2026-11-29): a setting's choices are saved once each")
