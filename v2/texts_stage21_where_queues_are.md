# after v2.3 (2026-11-29): a queue and the scheduler stand in a host, in front of its device; they are not in the link
Every text changed in this stage, before and after (exact). `why` names the item of the audit or of the plan.

## (researcher) a new link: its devices and their queues stand in its two hosts

`harness/loop.py`

before:

```
A new link has a one-way delay of 50us, packets of at most 1500 bytes, a device queue of 10 packets and, on each of its two sides, a plain queue of 100 packets, first in, first out.
```

after:

```
A new link has a one-way delay of 50us, carries packets of at most 1500 bytes, and puts a device (a network card) with a transmit queue of 10 packets in each of its two hosts and, in front of each device, in its host, a plain queue of 100 packets, first in, first out.
```

## (researcher) add_queue: the queue stands in a host, in front of its device on the link

`harness/loop.py`

before:

```
   - do add_queue: id (the link), on (the host whose sending side of the link it is) and kind (state it). A queue is added only on a side that has none: to put another kind where one stands, remove that one first, in the same list. A new queue holds 100 packets, and a link may have a queue on each of its two sides.
```

after:

```
   - do add_queue: id (the link), on (the host: the queue stands in it, in front of its device on that link) and kind (state it). A queue is added only where none stands: to put another kind where one stands, remove that one first, in the same list. A new queue holds 100 packets; each of a link's two hosts may have one in front of its device.
```

## (researcher) the scheduler: this project's own, and it divides its device's rate

`harness/loop.py`

before:

```
scheduler: a queue for each flow that passes it, each with an equal part of the link.
```

after:

```
scheduler: this project's own (not one of ns-3's), a queue for each flow that passes it, each with an equal part of the device's rate.
```

## (researcher) remove: a queue is named by the link of its device and its host

`harness/loop.py`

before:

```
   - do remove: kind (host, link, flow or queue) and id (a queue's id is its link's; where the link has a queue on each side, on says which).
```

after:

```
   - do remove: kind (host, link, flow or queue) and id (of a queue: the link its device is on; on names the host where both hosts of that link have one).
```

## (evidence line) a change of a queue in a few words: the host it stands in and the link of its device

`harness/loop.py`

before:

```
else f"+{e['kind'] or 'scheduler'} on {e['on']}'s side of {e['id']}" if e["do"] == "add_queue" else f"-{e['kind']} {e['id']}" + (f" ({e['on']}'s side)" if e.get("kind") == "queue" and e.get("on") else ""))
```

after:

```
else f"+{e['kind'] or 'scheduler'} in {e['on']} for {e['id']}" if e["do"] == "add_queue" else (f"-queue in {e['on']} for {e['id']}" if e.get("on") else f"-queue for {e['id']}") if e.get("kind") == "queue" else f"-{e['kind']} {e['id']}")
```

## (docstring) the same

`harness/loop.py`

before:

```
a link's queue taken out and put back of the same kind, a plain queue (fifo) put on a link's side.
```

after:

```
a queue taken out and put back of the same kind, a plain queue (fifo) put in front of a host's device.
```

## (docstring) where a queue stands

`harness/network.py`

before:

```
flows between them, and on one
sending side of a link a plain queue or the scheduler.
```

after:

```
flows between them, and in a
host, in front of its device on a link, a plain queue or the scheduler.
```

## (docstring) the same

`harness/network.py`

before:

```
common; where an end differs, or to put a queue on either or both of its sending sides, the link carries "ends":
```

after:

```
common; where an end differs, or to put a queue in front of either device or both (in the device's host), the link carries "ends":
```

## (refusal) a queue in the older form needs the host it stands in

`harness/network.py`

before:

```
            bad.append(f"the queue of link {l['id']} needs on (one of its two hosts), kind
```

after:

```
            bad.append(f"the queue for link {l['id']} needs on (the host it stands in, one of the link's two), kind
```

## (refusals) a queue is named by its host and the link of its device

`harness/network.py`

before:

```
        of = f"the queue of link {l['id']}" + (f" on the side of {h}" if a.count(".") == 2 else "")
```

after:

```
        of = f"the queue in {h} for link {l['id']}"
```

## (refusal) the same

`harness/network.py`

before:

```
            bad.append(f"{of} needs " + ("on (one of its two hosts), " if a.count(".") == 1 else "")
```

after:

```
            bad.append(f"{of} needs " + ("on (the host it stands in, one of the link's two), " if a.count(".") == 1 else "")
```

## (refusal) what a scheduler divides

`harness/network.py`

before:

```
            bad.append(f"no flow passes {sch}: a scheduler divides its link between the flows that pass it on that side")
```

after:

```
            bad.append(f"no flow passes {sch}: a scheduler divides the rate of its host's device between the flows that host sends on the link")
```

## (measures) a scheduler's drops: the scheduler in its host

`harness/network.py`

before:

```
f"packets of flow {name} dropped from its queue in the scheduler of link {l['id']}" if who == [name]
                                                       else f"packets of the flows {', '.join(who)} dropped from the queue they share (class {name}) in the scheduler of link {l['id']} on the side of {h}")
```

after:

```
f"packets of flow {name} dropped from its queue in the scheduler in {h} for link {l['id']}" if who == [name]
                                                       else f"packets of the flows {', '.join(who)} dropped from the queue they share (class {name}) in the scheduler in {h} for link {l['id']}")
```

## (measures) a plain queue's drops: the queue in its host

`harness/network.py`

before:

```
f"packets dropped from the queue in front of link {l['id']} on the side of {h}"
            elif
```

after:

```
f"packets dropped from the queue in {h} in front of its device on link {l['id']}"
            elif
```

## (measures) the same

`harness/network.py`

before:

```
back[f"{l['id']}_drops_back"] = f"packets dropped from the plain queue in front of link {l['id']} on the side of {h}"
```

after:

```
back[f"{l['id']}_drops_back"] = f"packets dropped from the plain queue in {h} in front of its device on link {l['id']}"
```

## (measures) the same

`harness/network.py`

before:

```
                front[f"{l['id']}_drops"] = f"packets dropped from the queue in front of link {l['id']} on the side of {h}"
```

after:

```
                front[f"{l['id']}_drops"] = f"packets dropped from the queue in {h} in front of its device on link {l['id']}"
```

## (docstring) the change list

`harness/network.py`

before:

```
      add_queue  id (the link), on (the host whose sending side it is), kind (scheduler or fifo; empty: scheduler); 100 packets.
                 A link may have one on each of its two sides.
      remove     kind (host, link, flow or queue) and id (a queue's id is its link's; on: its side, where the link has two).
```

after:

```
      add_queue  id (the link), on (the host it stands in, in front of its device on the link), kind (stated); 100 packets.
                 Each of a link's two hosts may have one.
      remove     kind (host, link, flow or queue) and id (of a queue: the link of its device; on: its host, where both have one).
```

## (refusal) where a queue may be added

`harness/network.py`

before:

```
                raise ValueError(f"{n}: a queue is put on a side of a link that has none there (id: the link; on: one of its two hosts)")
```

after:

```
                raise ValueError(f"{n}: a queue is put only where none stands, in front of a host's device on a link (id: the link; on: the host, one of the link's two)")
```

## (refusal) which of two queues

`harness/network.py`

before:

```
                    raise ValueError(f"{n}: link {oid} has a queue on each side: say which one (on: {sides[0]} or {sides[1]})")
```

after:

```
                    raise ValueError(f"{n}: both hosts of link {oid} have a queue in front of their device on it: say which one (on: {sides[0]} or {sides[1]})")
```

## (refusal) how a queue is named

`harness/network.py`

before:

```
(kind: host, link, flow or queue; a queue's id is its link's)")
```

after:

```
(kind: host, link, flow or queue; a queue is named by the link of its device)")
```
