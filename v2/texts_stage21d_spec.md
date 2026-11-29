# stage 21, the spec (2026-11-29)
Every text changed in this stage, before and after (exact). `why` names the item of the audit or of the plan.

## (spec) where a queue stands

`HARNESS_SPEC.md`

before:

```
transmit queue of its own (second build, 2026-11-17). A **queue** stands on
one sending side of a link, and a link may have one on each side. Where none
is described, packets wait in a plain queue of 100 packets.
```

after:

```
transmit queue of its own (second build, 2026-11-17). A device is a network
card and belongs to its host (ns-3: a NetDevice of a Node); the channel is the
cable, with its delay. A **queue** stands in a host, in front of that host's
device on a link (ns-3: the root queue disc of the device, installed by
`TrafficControlHelper::Install(device)`); each of a link's two hosts may have
one. Where none is described, packets wait in a plain queue of 100 packets.
The description keeps a queue under its link (`l1.queue`, `l1.ends.<host>.queue`,
the measures `l1_drops`, `l1_q_<flow>`), but every text an agent or the page
reads says where it is: "the queue in sender, in front of its device on link
l1", "sender's queue for l1" (stage 21, 2026-11-29, after the operator's
professor read "the scheduler of link l1" as a scheduler inside the cable).
```

## (spec) the older form

`HARNESS_SPEC.md`

before:

```
in common. `"queue"` with `"on"` describes the queue of one sending side (the
form of every brief before 2026-11-17, read as before).
```

after:

```
in common. `"queue"` with `"on"` describes the queue in front of the device of
the host `on` (the form of every brief before 2026-11-17, read as before).
```

## (spec) ends

`HARNESS_SPEC.md`

before:

```
queue of that side, so that a link can have one on each side; a side has at
most one).
```

after:

```
queue in that host in front of its device, so that both hosts of a link can
have one; a device has at most one).
```
