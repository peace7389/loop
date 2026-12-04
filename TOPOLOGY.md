# TOPOLOGY: a network the operator builds, and that the AI may change

Plan sheet, written 2026-11-17 for the operator's two requests of that day. Nothing in it is built yet.
It follows the form of the earlier sheets: stages in order, one at a time, each with a "Done when" that is checked
before the next begins.

## 1. What was asked

1. **The operator builds the network on the new-session page.** Drag an ns-3 object onto the picture to add it, drag
   it out to remove it. Choosing what to add is easy; near a place where it can go, an add sign shows where it will
   land if the button is released now.
2. **The AI may propose a different structure as part of its answer** (add or remove objects), and run the simulations
   it wants on it, within a reasonable limit, starting from the network the operator built. The operator switches this
   on or off on the new-session page.

Decided by the operator on 2026-11-17:
- The objects of the first version: **hosts, links, flows, queues**. Any number of hosts joined by point-to-point
  links (a host with several links forwards, so it acts as a router); UDP and TCP flows between any two hosts; a
  plain queue or the weighted scheduler on the sending side of any link.
- The two settings left from NOTEBOOK_VIEW Step C (a largest rate per flow at the scheduler; the policy "UDP first")
  are **folded into this work** as properties of the scheduler. Their code is written and not built.
- **This sheet first**, then stage by stage.

Decided the same afternoon, after the operator asked why it should take a week ("Do the first two now"):
- **The stages run back to back**, each with its report, without waiting for a go-ahead between them.
- **The old program is left alone.** A brief without a network is run by `two-hosts` exactly as before (its settings,
  its seven measures, its sweeps, keys and scores); only a brief that has a network is run by the new program. So
  nothing has to stay identical byte for byte, and no recorded session is touched.
- The four choices of section 6 are taken at their defaults.

## 2. What it changes underneath (read this before the stages)

Today the simulator is one fixed program: two hosts, one link, one UDP flow, one TCP flow, one scheduler. Three
things rest on that, and each has to move:

| Today | With a network that can change |
|---|---|
| One program, `two-hosts.cc`, with a fixed list of options | One program that builds whatever a network description says |
| Settings are flat names (`udpRate`, `weightUdp`, `queuePkts`) | A setting belongs to an object: the rate of flow `udp`, the length of the queue on link `l1` |
| Seven fixed measures (`udp_goodput_bps`, `tcp_goodput_bps`, ...) | Measures per flow, per queue and per link, made from the network |

What must **not** change:
- A brief without a network works exactly as today, with the old program (see the decisions above; the first draft of
  this sheet asked instead that the new program reproduce today's results byte for byte).
- Today's set-up exists as a network too (the **default network**): flows `udp` and `tcp`, link `l1`. Its measures
  are named by the same rule as every network's, so `udp_goodput_bps` and `tcp_goodput_bps` keep their names and the
  others get new ones (`l1_util`, `l1_drops_udp`).
- Every recorded session (s001 to s039) stays readable and is shown as it is now.
- The model still cannot see the scheduling policy, the answer keys or anything under `checks/`.

What is lost, and should be known before starting:
- **No answer key for a changed network.** The sweeps and the score exist for the default network only. A session on
  another network, or one where the AI changes the structure, is judged by its records and its report, not by a gap
  to a best row.
- **The question changes when the AI may change the structure**: from "understand this system" to "design a
  system". The loop's instructions ("ask why before you ask which") stay, but a structure change can make an aim
  trivial (remove the UDP flow and "UDP loss at most 1 %" always holds). So the brief must be able to **lock**
  objects, and what the aim names is locked by itself (stage 5).

## 3. The network description

One object in the brief, `topology`, with four lists. The names are the ones the page shows and the model reads.

```
"topology": {
  "hosts": [ {"id": "sender"}, {"id": "receiver"} ],
  "links": [ {"id": "l1", "between": ["sender", "receiver"], "rate": "1Gbps", "delay": "50us", "mtu": 1500,
              "queue": {"on": "sender", "kind": "scheduler", "length": 100,
                        "parts": {"udp": 0.5, "tcp": 0.5}, "largest_rate": {}} } ],
  "flows": [ {"id": "udp", "kind": "udp", "from": "sender", "to": "receiver", "rate": "2Gbps", "packet_bytes": 1400},
             {"id": "tcp", "kind": "tcp", "from": "sender", "to": "receiver", "type": "TcpCubic"} ]
}
```

- **Host**: a node with the internet stack. With more than one link it forwards (ns-3 global routing).
- **Link**: point-to-point, with rate, delay, MTU and each device's transmit queue.
- **Queue**: on one sending side of a link. `fifo` (one queue for everything) or `scheduler` (the project's own
  `LinkQueueDisc`, one band per flow that passes it, a part of the link for each, and optionally a largest rate for
  each). The **scheduling policy** (share, cap, and the new "first in the list first") stays the operator's choice and
  stays out of the description the model reads, as today.
- **Flow**: `udp` (constant rate) or `tcp` (always has data), from one host to another. It must have a path.

A brief without `topology` is run by the old program, unchanged.

A **setting** is addressed as `object.property`: `l1.rate`, `l1.delay`, `l1.mtu`, `l1.device_queue`,
`l1.queue.length`, `l1.queue.parts.udp`, `l1.queue.largest_rate.tcp`, `udp.rate`, `udp.packet_bytes`, `tcp.type`.
The network holds each setting's fixed value; the brief's `knobs` names, by address, those the AI may change. The
settings of a simulation that belong to no object keep their names (`duration`, `seed`, `tcpInitCwnd`,
`tcpBufBytes`). The parts of a scheduler are divided by their sum, so they need not add up to 1.

**Measures** are made from the network: for each flow `<flow>_goodput_bps`, for a UDP flow `<flow>_loss_frac`, for a
TCP flow `<flow>_retrans`; for each link `<link>_util` and `<link>_util_back` (the two directions); for a link's
scheduler `<link>_drops_<flow>`, for its plain queue `<link>_drops`, and `<link>_drops_back` for the plain queue of
its other side. The session's brief lists them with their meanings.

Rules that keep a network unambiguous: one link for each two hosts; a link has at most one described queue (its other
side has a plain queue of 100 packets); a flow has exactly one shortest way (a network in which a flow has two equally
short ways is refused, because the simulator would choose one itself); every flow that passes a scheduler has a part
in it; ids are at most 12 lower-case letters and digits; at most 8 hosts, 12 links, 8 flows. A flow's TCP type is its
own; TCP's first window and buffers are the same for every TCP flow of a simulation.

## 4. Stages

One at a time. Each ends with its checks, a commit and a push, and a short report. A stage is not started before the
operator has seen the report of the one before (as with RESTRUCTURE_PLAN).

### Stage 1. The network as data, and a program that builds it

- A new ns-3 program, `net`, beside `two-hosts` (which stays) that reads a network description and builds it: hosts,
  links, queues, flows, the measures of section 3, the per-sample series.
- The scheduler takes one band per flow instead of exactly two, and gets the two folded settings: a largest rate per
  band, and the third policy (the first flow of the list is always served first; with the default network that is
  "UDP first").
- Nothing in the harness or the page changes in this stage.

**Done when:** with the default network the new program agrees with the old one within 1 % on every measure they
share, under share and under cap (not byte for byte: the receiving side has a plain queue now, and the scheduler
tells flows apart by their ports); operator checks each predict a number and meet it: a largest rate of 200 Mbps holds TCP at 200 Mbps of
packets; under "first in the list first" the ratio changes nothing and a 2 Gbps UDP flow leaves TCP under 1 Mbps;
two senders through a third host share one bottleneck link by their parts; removing a flow gives the other the link.

### Stage 2. The harness works on a network

- `briefs/<id>.json` may hold `topology`; `tools.check_brief` checks it (ids unique, every link between two hosts
  that exist, every flow with a path, parts above 0, limits on size).
- Settings by `object.property`, the old names kept for the default network; the knobs, `clamp`, the answer format
  and the task sentence (`tools.task_text`) are made from the brief as now.
- Measures made from the network; decision rules, the evidence tables and the final report use them.
- `control.py` runs operator simulations and sweeps on a brief's network. Score and answer keys stay as they are and
  apply to the default network only; a session on another network says "no answer key" instead of a gap.

**Done when:** every harness test of today passes unchanged (they run on briefs without a network); a scripted
session on a three-host brief states its knobs by `object.property`, has a rule that compares two flows' goodputs checked by the harness, and ends with a
report; a brief whose flow has no path, or whose link names a host that is not there, is refused with the reason.

### Stage 3. The page shows any network

- "The system" (the picture and its tables) is drawn from the session's network, not from a fixed layout: hosts as
  the layer stacks they are now, links as the channel between two devices, the queue on its device, each flow in its
  host's application layer with a line to its destination. `objects.json` becomes the catalogue of object kinds (ns-3
  class, rows), no longer one fixed picture; `check_objects.py` compares the catalogue with the program.
- Measures and settings are named from the network everywhere (tables, charts, hover boxes, the rule bars). Each
  flow has a colour of its own; the default network keeps UDP blue and TCP orange.
- The replay, the live view, exports and print work as now.

**Done when:** every page check of today passes on the recorded sessions; the scripted three-host session of stage 2
is shown whole (picture, settings, tests, report) with no name of a flow that is not in it; in the replay nothing of
a later record shows; the picture of a five-host network fits the card without scrolling sideways at 1,440 px.

### Stage 4. Building the network by drag and drop (the operator's request 1)

On the set-up page, block "The network":

- **A palette** of the four kinds, each with its sign and one line that says what it is: Host, Link, Flow (UDP),
  Flow (TCP), Queue / Scheduler.
- **Adding:** press on a kind and drag it over the picture. Every place where it can go lights up; the nearest one
  shows an **add sign** and a pale preview of the object as it would stand there. Release: it is added there, with
  default values, and its fields open in its card. Release anywhere else: nothing happens.
  - a host: anywhere on the canvas;
  - a link: onto a host, then onto a second host (the line follows the pointer between the two);
  - a flow: onto its sending host, then onto its receiving host; refused, with the reason, if there is no path;
  - a queue: onto one sending side of a link.
- **Removing:** drag an object out of the picture; while it is outside, a remove sign says it will be removed on
  release. What depends on it goes with it and is named before the release ("also removes flow tcp and link l2").
  Delete on a chosen object does the same.
- **Undo and redo** for every change; the last 50.
- **Without a mouse:** every add and remove can be done from the keyboard (choose a kind, Tab to a place, Enter).
- The page never moves by itself during a drag; nothing changes size when an object is chosen.
- What cannot be saved is said where it is (a flow without a path, a host with no link) and the Start button says
  why it is off, as today.

**Done when** (checked with real pointer events, not by calling the page's functions): each of the four kinds is
added by a drag and removed by a drag-out; during a drag the add sign stands at the place nearest the pointer and
moves when another place becomes nearer; a release outside every place adds nothing; removing a host names and
removes its links and flows; undo restores them; the same additions made from the keyboard give the same brief; a
network built this way is saved, started, and its session's page shows it as built.

### Stage 5. The AI may change the structure (the operator's request 2)

- **The switch**, in block "Who decides what" of the set-up page: "The AI may change the structure: no / yes", and
  with yes the limits (most hosts, links, flows; which kinds it may add) and a **lock** on each object (a padlock in
  its card). An object the aim names is locked by itself and says why.
- **The answer:** a simulation of an experiment may carry `structure`, a list of changes against the session's
  network: add a host, a link, a flow, a queue; remove an object by its id. The harness applies them, checks the
  result like a brief's network (and the limits and the locks), and refuses the simulation with the reason
  otherwise, as it refuses a bad design today. A simulation without `structure` runs on the session's network.
- **The budget** counts simulations as now. A structure is not a free extra: the limit on size is the "reasonable
  limit".
- **Decision rules** may only compare measures that exist in every simulation they name; otherwise the rule is
  refused with the reason.
- **The final report** recommends a structure (the changes, or "as given") together with the settings.
- **The instructions** get one paragraph, only in a session where the switch is on: what may be changed, the limits,
  that a change needs a hypothesis about why it would help, and that removing what the aim measures is refused.
- **The page:** each simulation with a changed structure shows its network small, with what was added and removed
  marked; the notebook card of its test says the change in words; "What it proposes" shows the recommended
  structure beside the one the session started from.

**Done when:** a scripted session adds a flow in one simulation and removes a queue in another, both run, and the
ledger records each simulation's network; a change beyond a limit, a removal of a locked object and a rule that
names a measure missing in one of its simulations are each refused with the reason; with the switch off the answer
format has no `structure` and a session's instructions do not mention it; one real session with the switch on ends
with a report whose recommended structure the page draws.

### Stage 6. The record

The specification's sections on the simulator, briefs, the answer and the page rewritten for the network; the
history file's lessons; the README. Published.

## 5. Sizes, honestly

Earlier sheets of this weight took about a working day each. My estimate: stage 1 one day (the scheduler with any
number of bands is the delicate part, because the default network must stay identical byte for byte); stage 2 one
day; stage 3 one to two days (it touches most page files: the names `udp` and `tcp` stand in about 150 places);
stage 4 two days (the drag and drop and its checks); stage 5 one to two days. About a week in all.

The largest risks: (1) the byte-for-byte rule in stage 1; if it cannot be met, the old program is kept for the
default network and the new one serves every other. (2) The local model writing valid structure changes: the answer
format can force the form, not the sense; stage 5's refusals are what keeps a session going. (3) Pictures of larger
networks: stage 3 sets the limit at what fits (about eight hosts).

## 6. For the operator to decide before stage 1 (my defaults in brackets)

1. The scheduler's bands: one per flow [yes], or one per kind (all UDP together, all TCP together).
2. May the AI, with the switch on, also add a second link between two hosts [no: one link per pair of hosts].
3. Sizes a brief can allow at most: [8 hosts, 12 links, 8 flows].
4. Whether a session on a changed network should get a sweep of its own on request, to have something to score
   against [not in these stages].

## The builder, redrawn (2026-11-17, evening)

The operator, on seeing the first builder: "I want the visualization to look similar with the two host system topology
for consistency. Consider using open-source libraries for better UI/UX … objects grouped in categories presented as a
tool palette." What was built:

- **The picture** is drawn on JointJS 4.3.4 (`@joint/core`, MPL-2.0), carried in `viewer/vendor/joint.min.js` with its
  licence; nothing is fetched from outside. `viewer/brief_canvas.js` (`NETC`) draws; the network stays the builder's own
  data (`BRIEF_NET.s.t`), so saving, undo, the cards and the harness's checks are as before.
- **A host looks like a host of the two-host picture**: its name and "ns-3 Node n"; in columns its applications (a
  pill for each flow that starts or ends there), its internet stack (a socket for each, IPv4), and, where it has a
  queue, its traffic control (a band of slots for each flow that passes, the scheduler as a circle divided by the
  parts). Each flow in its colour through the host and along the links, side by side. A device at each end of a link.
- **Gestures**: a host is moved by dragging it and stays where it is put; a link is drawn by dragging a host's + onto
  another host (the hosts that can take it are marked while it is dragged); the background is dragged to move the
  picture; −, + and "fit"; an object that is chosen carries a × that removes it (also Delete, and a host dragged out
  of the picture).
- **The tools** stand in a palette at the left, in four groups: Nodes (host), Connections (link), Traffic (UDP flow,
  TCP flow), Traffic control (queue / scheduler). A tool is dragged onto the picture; the places it can go are marked
  with a +, the nearest one says what a release adds (as before; the keyboard path is unchanged).
- **The choice between the two set-ups** is two large cards at the top of "New session" (it was a small radio button
  and was overlooked).
- Check: `ev_build.py`, part `canvas` (new) and the parts add, remove, undo, keys, values, save, with real pointer events.
- Not done: a session's own page still draws a network with the earlier, simpler picture (`EV.netSvg`).

## The builder against ns-3: a review (2026-11-17, at the operator's word)

The operator: "as we are using actual ns-3 for the simulation component, the building section should reflect the ns-3
architecture"; "I need more detailed configuration in a host, such as one combined queue in front of the scheduler
instead of two"; "review the overall architecture of the building section: is it really reflecting ns-3, and usable
for making a flexible topology?"

**What a simulation really consists of** (read from `ns-3.49/scratch/net/net.cc`): for every host a `Node` with the
internet stack (`InternetStackHelper`: IPv4, TCP, UDP); for every link a `PointToPointChannel` and two
`PointToPointNetDevice`s, each with a `DropTailQueue`; a /24 address range per link and shortest-path routes
(`Ipv4GlobalRoutingHelper`); on every device a root queue disc of the traffic-control layer (`FifoQueueDisc`, or the
project's own `FlowQueueDisc`: one child `FifoQueueDisc` per flow, served by parts); for every flow an
`OnOffApplication` at a constant rate over UDP or a `BulkSendApplication` over TCP, and a `PacketSink` at the other end.

| ns-3 | The builder today | Faithful? |
|---|---|---|
| `Node` + internet stack | a host; IPv4, sockets shown inside it | yes; a host has no setting of its own |
| `PointToPointNetDevice` (one on each node: its rate, its largest packet, its transmit queue) | a link has ONE rate, one largest packet, one device queue; both devices get them | partly: ns-3 lets the two devices differ (an uneven link); the builder cannot say that |
| `PointToPointChannel` (delay) | the link's delay | yes |
| root queue disc on each device (traffic control) | a "queue" on ONE named side of a link; the other side always gets a plain queue of 100 packets | partly: ns-3 has one on every device, and each can be described; a link that carries flows both ways cannot have a scheduler at both ends |
| kinds of queue disc: Fifo, PfifoFast, Prio, Tbf, Red, CoDel, FqCoDel, Pie … | two kinds: a shared queue (`FifoQueueDisc`), or the project's scheduler | partly: the scheduler is our own class, none of ns-3's stock disciplines can be chosen |
| classes and filters of a classful disc (which packets go to which child queue) | one child queue per flow, always | no: several flows cannot share one of the scheduler's queues (the open point "one band per kind" of the first sheet) |
| applications: OnOff (rate, on and off times), BulkSend (how much), start and stop times | UDP at a constant rate, TCP that always has data; every flow starts at 1 s (+0–10 ms) and runs to the end | partly: no bursts, no start or stop time, no finite transfer |
| TCP per node (congestion control, buffers, first window, options) | congestion control per application; buffers and first window for the whole network | partly: not per host; the options (SACK, timestamps, delayed ACK) cannot be set |
| routing (global, static) | shortest path, computed; a network with two equally short ways is refused | partly: no way to choose a route |
| other devices and channels (CSMA, Wi-Fi), error models | none | no |

**So:** the layers and the objects the builder shows are the ones ns-3 builds, and nothing it shows is invented. But it
is a narrowed view: one description per link where ns-3 has an object at each end, two queue disciplines, one queue per
flow, no timing. For "a flexible topology" the first three rows of gaps are the ones that bite.

**Done the same evening:** the shared queue is a tool of its own beside the scheduler and is drawn as one box that
every flow enters; a host's card and the cards under the picture list every part with what the program fixes.

**Proposed stages** (each: `net.cc` and a build by hand, the operator's checks against known results, `network.py`,
the builder, the tests; a saved brief of today keeps working, read as "both ends alike"):

- **N1. A device at each end of a link.** A link becomes a channel (delay) and two devices; each device has its own
  rate, largest packet, transmit queue and its own queue disc. Queues at both ends; uneven links.
- **N2. The scheduler's queues as classes.** A queue of the scheduler holds the flows it is given (one, several, "all
  UDP"); parts go to the queues. This is the "one combined queue in front of the scheduler" for more than two flows.
- **N3. Applications with times.** Start, stop, on and off periods for UDP; an amount for TCP.
- **N4. TCP per host.** Buffers, first window, congestion control and the options on the host, as ns-3 has them.
- **N5. ns-3's own queue disciplines** (CoDel, FqCoDel, RED, TBF, PfifoFast) beside ours.
- **N6. A route that can be chosen** where two ways are equally short; a loss rate on a link (error model).

Order proposed: N1, N2 (what the operator asked for), then N3, N4; N5 and N6 as wanted.

### N1 and N2, done (2026-11-17, at the operator's "Do it")

- **The program** (`ns-3.49/scratch/net`, second build by hand): a `dev <link> <host> [rate=] [devq=]` line gives one
  device its own rate and transmit queue; a `queue` line may stand for each side of a link; a scheduler's
  `classes=<name>:<flow>+<flow>` puts several flows into one queue (`Band.ports` holds every port of the queue).
  Where both sides have a described plain queue the second host's is `<link>_drops_back` and `<link>_q_back`.
  `checks/net2`: five predictions, all met (p01 a 200 Mbps device on a 1 Gbps link: 192.8 Mbps against 193.07; p02 a
  scheduler on each side: 19.31 and 49.02 Mbps; p03 two plain queues: 97.9 Mbps each way; p04 two UDP flows in one
  queue held to 50 Mbps: 49.02 together; p05 two TCP flows in one queue with the part 0.25: 24.10 together, the third
  flow 72.30). The ten networks of `checks/net1` give byte-identical output.
- **The description** (`harness/network.py`): a link's `"ends"` says by host what one end has of its own (`rate`,
  `device_queue`, `queue`); a scheduler's `"classes"` names the flows that share a queue. Addresses of an end:
  `l.<host>.rate`, `l.<host>.device_queue`, `l.<host>.queue.…`. The older form (`"queue"` with `"on"`) is read as
  before, and every network of today gives the same problems, settings, measures, objects and `network.txt` as it
  did. A change of structure puts a link's first queue in the older form and a second into `ends`, so that nothing
  that stood is renamed.
- **The builder**: a link's card names its two devices ("set separately" gives one its own rate or transmit queue); a
  shared queue or a scheduler goes on any side that has none; a scheduler's card asks for each flow in which queue it
  waits (its own, a shared one, a new shared one), which is the operator's "one combined queue in front of the
  scheduler instead of two", for any number of flows. The picture draws the flows of a shared queue into one box.
- **Tests**: `test_network.py` (a brief with both forms accepted, eight ways of getting it wrong refused with the
  reason, a simulation through `net` equal to the operator's p05, a second queue added and removed again);
  `ev_build.py ends` (the same by real clicks, the page's settings and measures compared with the harness's on every
  step, saved, a session started on it).
- **Found on the way and repaired**: after a name was typed, "Save and start the session" stayed off although the
  page said "Ready"; a host that grew (an application added) could lie over the host under it; a queue changed from
  scheduler to shared queue kept its parts in the list of settings.
- **Still open**: a device's own largest packet (the program takes one MTU per link); N3 to N6.

### The application and its socket, done (2026-11-18, at the operator's "yes do so")

The operator asked whether ns-3 has separate applications for UDP and TCP. It has not: `OnOffApplication` and
`PacketSink` take a socket factory (their `Protocol`), `BulkSendApplication` needs a TCP socket. "UDP application" and
"TCP application" were the builder's own pairings. The operator's rule since then: the viewer matches ns-3.

- **The program** (third build, `./ns3 build net`): a flow's line may say `app=onoff|bulk`; `flow t tcp a b type=TcpCubic
  app=onoff rate=200Mbps packet=1400` is OnOff over TCP. `checks/net3`: five predictions, all met; the 15 networks of
  `checks/net1` and `checks/net2` byte-identical.
- **The description** (`harness/network.py`): a flow's `"app"` (`onoff`, `bulk`); left out it is the socket's own, and
  is not written, so every older brief and `network.txt` is as it was. Settings by the application (`rate`,
  `packet_bytes` for OnOff) and by the socket (`type` for TCP); measures by the socket.
- **The builder**: the tools are "OnOff application" and "BulkSend application"; a flow's card has two choices,
  application and socket (UDP is off for BulkSend, with the reason); cards and hover texts name the ns-3 class
  (OnOffApplication, BulkSendApplication, PacketSink). The Link tool says "a cable and its two NICs" (ns-3 makes the
  net devices with the link), the queue tools name FifoQueueDisc and the project's FlowQueueDisc.
- **Tests**: `test_network.py` (OnOff over TCP accepted, simulated, equal to p03; BulkSend over UDP refused);
  `ev_build.py` (the two choices by real clicks; the card names).
- **Still open**: the AI's own change of structure adds a flow by its socket only; N3 to N6.

### N3, N4 in part, N5, and a device's loss, done (2026-11-18, at the operator's "Do it" for the list of six)

- **N3, applications with times**: `start`, `stop`, `on_time` + `off_time` (OnOff), `max_bytes` on a flow; in the card under "Times",
  each shown as the program has it with a button to state it.
- **N4, TCP**: what ns-3 keeps per host is the congestion control only (`TcpL4Protocol` · `SocketType`); the buffers, the first window
  and the options are attributes of every TCP socket with one default for the simulation. So the options were added where the
  buffers already stood, for the whole network: SACK, timestamps, segments per ACK. Not per host: ns-3 has no such setting.
- **N5, ns-3's queue discs**: Fifo, PfifoFast, CoDel, FqCoDel, RED, PIE in the queue's card, beside the project's scheduler.
- **A device's own largest packet and its loss** (N1's open point, and the error model of N6): `mtu` and `loss` in a link's end.
- **The ns-3 attribute beside every setting**; the AI's change of structure can add OnOff over TCP and any queue disc.
- **Program**: fourth build; `checks/net4`, nine predictions, all met; the 20 older networks byte-identical.
- **Still open**: N6's route that can be chosen; one vocabulary with the ready-made two-host system (its answer keys rest on its names).
