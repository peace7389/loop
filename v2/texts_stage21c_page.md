# stage 21, the page (2026-11-29): a queue and a device stand in their host
Every text changed in this stage, before and after (exact). `why` names the item of the audit or of the plan.

## (page, builder) a shared queue's hover box

`viewer/brief_canvas.js`

before:

```
`shared queue on ${h.id}'s side of link ${l.id} (to ${other}): click to set it`
```

after:

```
`shared queue in ${h.id}, in front of its device on link ${l.id} (to ${other}): click to set it`
```

## (page, builder) a queue's hover box

`viewer/brief_canvas.js`

before:

```
`${q.kind} on ${h.id}'s side of link ${l.id} (to ${other}): click to set it`
```

after:

```
`${q.kind} in ${h.id}, in front of its device on link ${l.id} (to ${other}): click to set it`
```

## (page, builder) a queue's hover box, the small picture

`viewer/brief_canvas.js`

before:

```
) on its side of link ${l.id} · click to set it`
```

after:

```
) in this host, in front of its device on link ${l.id} · click to set it`
```

## (page, builder) what a link is

`viewer/brief_net.js`

before:

```
'a cable and its two NICs', 'ns-3 PointToPointChannel with a PointToPointNetDevice, the NIC, on each of its two hosts.
```

after:

```
'a cable, and a NIC in each of its two hosts', 'ns-3 PointToPointChannel with a PointToPointNetDevice, the NIC, in each of its two hosts.
```

## (page, builder) what a shared queue is

`viewer/brief_net.js`

before:

```
one queue for all the flows on that sending side of a link, first in, first out'
```

after:

```
one queue, in the host, for all the flows it sends on that link, first in, first out'
```

## (page, builder) what the scheduler is

`viewer/brief_net.js`

before:

```
on one net device: one or more queues and a part of the link for each.
```

after:

```
in front of one net device, in its host: one or more queues and a part of the device’s rate for each.
```

## (page, builder) a queue named in a sentence

`viewer/brief_net.js`

before:

```
return kind === 'queue' ? `the queue of link ${l}${h ? ` on ${h}'s side` : ''}` : `${kind} ${id}`;
```

after:

```
return kind === 'queue' ? `the queue ${h ? `in ${h} ` : ''}for link ${l}` : `${kind} ${id}`;
```

## (page, builder) where a new queue may be put

`viewer/brief_net.js`

before:

```
label: `a ${kind === 'fifo' ? 'shared queue' : 'scheduler'} on ${h}'s side of ${l.id}`
```

after:

```
label: `a ${kind === 'fifo' ? 'shared queue' : 'scheduler'} in ${h}, for ${l.id}`
```

## (page, builder) a scheduler no flow passes

`viewer/brief_net.js`

before:

```
bad.push(`No flow passes the scheduler of link ${x.l.id}${x.id === x.l.id ? '' : ` on ${x.h}'s side`}: put it on the side that sends, make it a plain queue, or remove it.`);
```

after:

```
bad.push(`No flow passes the scheduler in ${x.h} for link ${x.l.id}: put it in the host that sends on that link, make it a plain queue, or remove it.`);
```

## (page, builder) the description of a queue knows its link

`viewer/brief_net.js`

before:

```
const queue = ({ h, q, a }) => {
```

after:

```
const queue = ({ h, q, a, l }) => {
```

## (page, builder) description: a scheduler with one queue

`viewer/brief_net.js`

before:

```
return ` On ${h}'s side a scheduler hands packets to the link from one queue
```

after:

```
return ` In ${h}, in front of its device on ${l.id}, a scheduler hands packets to that device from one queue
```

## (page, builder) the same

`viewer/brief_net.js`

before:

```
The scheduler has no second queue to divide the link with.`; }
```

after:

```
The scheduler has no second queue to divide the device's rate with.`; }
```

## (page, builder) description: a scheduler

`viewer/brief_net.js`

before:

```
` On ${h}'s side a scheduler divides it between
```

after:

```
` In ${h}, in front of its device on ${l.id}, a scheduler divides that device's rate between
```

## (page, builder) description: a shared queue

`viewer/brief_net.js`

before:

```
q.kind === 'fifo' ? ` On ${h}'s side packets wait in one queue
```

after:

```
q.kind === 'fifo' ? ` In ${h}, in front of its device on ${l.id}, packets wait in one queue
```

## (page, builder) description: one of ns-3's queues

`viewer/brief_net.js`

before:

```
: ` On ${h}'s side packets wait in ns-3's
```

after:

```
: ` In ${h}, in front of its device on ${l.id}, packets wait in ns-3's
```

## (page, builder) a queue's card

`viewer/brief_net.js`

before:

```
`<p class="sm">on ${e(x.h)}'s side of link ${e(x.l.id)}
```

after:

```
`<p class="sm">in ${e(x.h)}, in front of its device on link ${e(x.l.id)}
```

## (page, builder) a queue card's title

`viewer/brief_net.js`

before:

```
`Queue of link ${N.qOf(id).l.id}${N.qOf(id).id === N.qOf(id).l.id ? '' : ` · ${N.qOf(id).h}'s side`}`
```

after:

```
`Queue in ${N.qOf(id).h} for link ${N.qOf(id).l.id}`
```

## (page, builder) the policy

`viewer/brief_net.js`

before:

```
How a scheduler divides its link is never told to the AI.
```

after:

```
How a scheduler divides its device's rate is never told to the AI.
```

## (page) a link's facts: the queues in its hosts

`viewer/evidence_chain.js`

before:

```
[`Queue on ${h}’s side`, qOf(h)]
```

after:

```
[`Queue in ${h}`, qOf(h)]
```

## (page) the policy

`viewer/evidence_setting.js`

before:

```
'how a scheduler divides its link is not told to the AI'
```

after:

```
'how a scheduler divides its device’s rate is not told to the AI'
```

## (page) the hosts of a link's two queues

`viewer/evidence_net.js`

before:

```
const [a, c] = l.between || [], E = EV.netEnds(l), own = h => E[h] && E[h].rate !== l.rate, both = E[a] && E[c] && E[a].queue && E[c].queue;
```

after:

```
const [a, c] = l.between || [], E = EV.netEnds(l), own = h => E[h] && E[h].rate !== l.rate, both = E[a] && E[c] && E[a].queue && E[c].queue, hq = (E[a] && E[a].queue) || !(E[c] && E[c].queue) ? a : c, hb = hq === a ? c : a;   // hq: the host of the queue whose drops are <link>_drops, hb: of <link>_drops_back (network.measures)
```

## (page) a plain queue's drops

`viewer/evidence_net.js`

before:

```
`Packets thrown away at the queue in front of link ${l.id}${both ? ` on ${a}'s side` : ''} because it was full.`
```

after:

```
`Packets thrown away at the queue in ${hq}, in front of its device on link ${l.id}, because it was full.`
```

## (page) the other plain queue's drops

`viewer/evidence_net.js`

before:

```
P[`${l.id}_drops_back`] = `drops at ${l.id}, other side`; W[`${l.id}_drops_back`] = `Packets thrown away at the plain queue on ${both ? `${c}'s side` : 'the other side'} of link ${l.id}.`;
```

after:

```
P[`${l.id}_drops_back`] = `drops at ${l.id}, in ${hb}`; W[`${l.id}_drops_back`] = `Packets thrown away at the plain queue in ${hb}, in front of its device on link ${l.id}.`;
```

## (page) a queue's length, by its host

`viewer/evidence_net.js`

before:

```
const at = id === l.id ? l.id : `${l.id}, ${h}'s side`;
        K[`${a}.length`] = `queue length at ${at}`;
```

after:

```
const at = `${h}'s ${q.kind === 'scheduler' ? 'scheduler' : 'queue'} for ${l.id}`;
        K[`${a}.length`] = q.kind === 'scheduler' ? `queue length in ${at}` : `length of ${at}`;
```

## (page) a scheduler's parts, by its host

`viewer/evidence_net.js`

before:

```
K[`${a}.parts.${f}`] = `part of ${f} at ${at}`; K[`${a}.largest_rate.${f}`] = `largest rate of ${f} at ${at}`;
```

after:

```
K[`${a}.parts.${f}`] = `part of ${f} in ${at}`; K[`${a}.largest_rate.${f}`] = `largest rate of ${f} in ${at}`;
```

## (page) a class's drops

`viewer/evidence_net.js`

before:

```
in the scheduler of link ${l.id} on ${h}'s side because the queue was full.`
```

after:

```
in the scheduler in ${h} for link ${l.id} because the queue was full.`
```

## (page) a flow's drops

`viewer/evidence_net.js`

before:

```
at its queue in the scheduler of link ${l.id} because the queue was full.`
```

after:

```
at its queue in the scheduler in ${h} for link ${l.id} because the queue was full.`
```

## (page) a queue's hover box

`viewer/evidence_net.js`

before:

```
(ns-3 ${EV.netDisc(q.kind)[1]}) on ${h}'s side of link ${l.id}: ${star(
```

after:

```
(ns-3 ${EV.netDisc(q.kind)[1]}) in ${h}, in front of its device on link ${l.id}: ${star(
```

## (page) a queue's card

`viewer/evidence_net.js`

before:

```
`on ${e(h)}'s side of ${e(l.id)}, before its device · ${e(does)}`
```

after:

```
`in ${e(h)}, before its device on ${e(l.id)} · ${e(does)}`
```

## (page) a change: a queue replaced

`viewer/evidence_net.js`

before:

```
out.push(`replace the queue on ${n.on}'s side of link ${x.id} with a
```

after:

```
out.push(`replace the queue in ${n.on} for link ${x.id} with a
```

## (page) a change: a queue put or removed

`viewer/evidence_net.js`

before:

```
`put a ${disc(x.kind)} on ${x.on}'s side of link ${x.id}` : `remove ${x.kind === 'queue' ? 'the queue of link' : x.kind} ${x.id}${x.kind === 'queue' && x.on ? ` on ${x.on}'s side` : ''}`
```

after:

```
`put a ${disc(x.kind)} in ${x.on}, in front of its device on link ${x.id}` : `remove ${x.kind === 'queue' ? 'the queue for link' : x.kind} ${x.id}${x.kind === 'queue' && x.on ? ` in ${x.on}` : ''}`
```

## (page) the same, in the past

`viewer/evidence_net.js`

before:

```
EV.netDisc(e.kind || 'scheduler')[0]} on ${e.on}'s side of link ${e.id}` : `removed ${e.kind === 'queue' ? 'the queue of link' : e.kind} ${e.id}${e.kind === 'queue' && e.on ? ` on ${e.on}'s side` : ''}`
```

after:

```
EV.netDisc(e.kind || 'scheduler')[0]} in ${e.on}, in front of its device on link ${e.id}` : `removed ${e.kind === 'queue' ? 'the queue for link' : e.kind} ${e.id}${e.kind === 'queue' && e.on ? ` in ${e.on}` : ''}`
```

## (page) the picture: comment

`viewer/evidence_net.js`

before:

```
    // a device: a box on the outside of its host, at the height of its link; what it is and what it does in its hover box
```

after:

```
    // a device: a box at the edge of its host, inside the host's frame (the frame is widened to take it in: hostSvg), at the height of its link;
    // what it is and what it does in its hover box (2026-11-29: it stood outside its host, on the cable, and read as part of the link)
```

## (page) the picture: a device's hover box

`viewer/evidence_net.js`

before:

```
device of ${h} on link ${l.id}: ns-3 PointToPointNetDevice, the network card at ${h}'s end of the link.
```

after:

```
device of ${h} on link ${l.id}: ns-3 PointToPointNetDevice, ${h}'s network card for this link.
```

## (page) the picture: a host's frame takes in its devices

`viewer/evidence_net.js`

before:

```
<rect class="nh-f" data-nk="node" x="0" y="0" width="${p.w}" height="${p.h}" rx="12"/>
```

after:

```
<rect class="nh-f" data-nk="node" x="${-padL(h)}" y="0" width="${p.w + padL(h) + padR(h)}" height="${p.h}" rx="12"/>
```

## (page) the picture: the room for the devices

`viewer/evidence_net.js`

before:

```
    const hostSvg = h => { const p = pos[h], q = P[h], nth = (t.hosts || []).findIndex(x => x.id === h);
```

after:

```
    const devSide = (h, sd) => links.some(l => l.between.includes(h) && side(h, l) === sd), padL = h => (devSide(h, 'left') ? DW + 8 : 0), padR = h => (devSide(h, 'right') ? DW + 8 : 0);   // the room a host's frame takes for its devices
    const hostSvg = h => { const p = pos[h], q = P[h], nth = (t.hosts || []).findIndex(x => x.id === h);
```

## (page) the picture: room between two hosts for the cable and its words

`viewer/evidence_net.js`

before:

```
NET_DW: 52, NET_DH: 24, NET_GAP: 184,
```

after:

```
NET_DW: 52, NET_DH: 24, NET_GAP: 280,   // 184 until 2026-11-29; the frames now take in their devices (60 more on each side), and a link's words stand between them
```
