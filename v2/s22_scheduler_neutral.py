"""Stage 22 (2026-11-29, the operator, on a review they pasted: "Not really fixed: the scheduler hint ... It still tells the AI what the
scheduler achieves and still reveals the secret sharing policy"). "each with an equal part of the device's rate" says what the scheduler
achieves under the policy share (and is untrue under cap and prio); the policy is the operator's and is not told. The scheduler is now said
to be what it is, as the other kinds are by their parts: a queue for each flow, each with a part (equal when added: network.sync); how it
serves them is not told. 26 words, within twice the middle length of the kinds' descriptions (text_audit.py; a first try of 38 was marked). The refusal of a scheduler no flow passes says the same."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from patchlib import sub, done
sub("harness/loop.py",
    "scheduler: this project's own (not one of ns-3's), a queue for each flow that passes it, each with an equal part of the device's rate.",
    "scheduler: this project's own: a queue for each flow that passes it, each with a part (all equal when added); how it serves them is not told.",
    "(researcher) the scheduler: what it is, not what it achieves")
sub("harness/network.py",
    'bad.append(f"no flow passes {sch}: a scheduler divides the rate of its host\'s device between the flows that host sends on the link")',
    'bad.append(f"no flow passes {sch}: a scheduler has a queue for each flow its host sends on the link")',
    "(refusal) the same")
done("stage22_scheduler_neutral", "stage 22 (2026-11-29): the scheduler is said to be what it is, not what it achieves")
