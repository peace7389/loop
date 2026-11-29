# stage 22 (2026-11-29): the scheduler is said to be what it is, not what it achieves
Every text changed in this stage, before and after (exact). `why` names the item of the audit or of the plan.

## (researcher) the scheduler: what it is, not what it achieves

`harness/loop.py`

before:

```
scheduler: this project's own (not one of ns-3's), a queue for each flow that passes it, each with an equal part of the device's rate.
```

after:

```
scheduler: this project's own: a queue for each flow that passes it, each with a part (all equal when added); how it serves them is not told.
```

## (refusal) the same

`harness/network.py`

before:

```
bad.append(f"no flow passes {sch}: a scheduler divides the rate of its host's device between the flows that host sends on the link")
```

after:

```
bad.append(f"no flow passes {sch}: a scheduler has a queue for each flow its host sends on the link")
```
