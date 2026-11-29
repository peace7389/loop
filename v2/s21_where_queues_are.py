"""After v2.3 (2026-11-29). The operator's professor: "a scheduler inside a link is physically absurd". The operator: "Fix."
The simulation was right: net.cc installs every queue disc on a node's device (TrafficControlHelper::Install(l.devs.Get(side))), so a queue or
the scheduler stands in a host, in front of its network card, as Linux's queue disciplines do. The words were wrong: the description made the
link own its devices and their queues ("a link may have a queue on each of its two sides", "a queue's id is its link's", "the scheduler of
link l1", "the queue in front of link l1 on the side of sender"). Every text an agent is sent now says where a queue is: in a host, in front of
that host's device on a link. The data and its addresses stay as they are (l1.queue.length, the measures l1_drops, l1_q_udp, a change's id
and on), so that every older session reads as before. The scheduler is said to be this project's own queue disc, not one of ns-3's.
A link's rate stays "the link's rate": a link's capacity is a physical notion; only where a queue or a scheduler is changes.
Texts of the page and the briefs' descriptions: in the same stage, outside this script (viewer files, briefs)."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from patchlib import sub, done

L = "harness/loop.py"; N = "harness/network.py"
sub(L,
    '''A new link has a one-way delay of 50us, packets of at most 1500 bytes, a device queue of 10 packets and, on each of its two sides, a plain queue of 100 packets, first in, first out.''',
    '''A new link has a one-way delay of 50us, carries packets of at most 1500 bytes, and puts a device (a network card) with a transmit queue of 10 packets in each of its two hosts and, in front of each device, in its host, a plain queue of 100 packets, first in, first out.''',
    "(researcher) a new link: its devices and their queues stand in its two hosts")
sub(L,
    '''   - do add_queue: id (the link), on (the host whose sending side of the link it is) and kind (state it). A queue is added only on a side that has none: to put another kind where one stands, remove that one first, in the same list. A new queue holds 100 packets, and a link may have a queue on each of its two sides.''',
    '''   - do add_queue: id (the link), on (the host: the queue stands in it, in front of its device on that link) and kind (state it). A queue is added only where none stands: to put another kind where one stands, remove that one first, in the same list. A new queue holds 100 packets; each of a link's two hosts may have one in front of its device.''',
    "(researcher) add_queue: the queue stands in a host, in front of its device on the link")
sub(L,
    '''scheduler: a queue for each flow that passes it, each with an equal part of the link.''',
    '''scheduler: this project's own (not one of ns-3's), a queue for each flow that passes it, each with an equal part of the device's rate.''',
    "(researcher) the scheduler: this project's own, and it divides its device's rate")
sub(L,
    '''   - do remove: kind (host, link, flow or queue) and id (a queue's id is its link's; where the link has a queue on each side, on says which).''',
    '''   - do remove: kind (host, link, flow or queue) and id (of a queue: the link its device is on; on names the host where both hosts of that link have one).''',
    "(researcher) remove: a queue is named by the link of its device and its host")
sub(L,
    '''else f"+{e['kind'] or 'scheduler'} on {e['on']}'s side of {e['id']}" if e["do"] == "add_queue" else f"-{e['kind']} {e['id']}" + (f" ({e['on']}'s side)" if e.get("kind") == "queue" and e.get("on") else ""))''',
    '''else f"+{e['kind'] or 'scheduler'} in {e['on']} for {e['id']}" if e["do"] == "add_queue" else (f"-queue in {e['on']} for {e['id']}" if e.get("on") else f"-queue for {e['id']}") if e.get("kind") == "queue" else f"-{e['kind']} {e['id']}")''',
    "(evidence line) a change of a queue in a few words: the host it stands in and the link of its device")
sub(L,
    '''a link's queue taken out and put back of the same kind, a plain queue (fifo) put on a link's side.''',
    '''a queue taken out and put back of the same kind, a plain queue (fifo) put in front of a host's device.''',
    "(docstring) the same")

sub(N,
    '''flows between them, and on one
sending side of a link a plain queue or the scheduler.''',
    '''flows between them, and in a
host, in front of its device on a link, a plain queue or the scheduler.''',
    "(docstring) where a queue stands")
sub(N,
    '''common; where an end differs, or to put a queue on either or both of its sending sides, the link carries "ends":''',
    '''common; where an end differs, or to put a queue in front of either device or both (in the device's host), the link carries "ends":''',
    "(docstring) the same")
sub(N,
    '''            bad.append(f"the queue of link {l['id']} needs on (one of its two hosts), kind''',
    '''            bad.append(f"the queue for link {l['id']} needs on (the host it stands in, one of the link's two), kind''',
    "(refusal) a queue in the older form needs the host it stands in")
sub(N,
    '''        of = f"the queue of link {l['id']}" + (f" on the side of {h}" if a.count(".") == 2 else "")''',
    '''        of = f"the queue in {h} for link {l['id']}"''',
    "(refusals) a queue is named by its host and the link of its device")
sub(N,
    '''            bad.append(f"{of} needs " + ("on (one of its two hosts), " if a.count(".") == 1 else "")''',
    '''            bad.append(f"{of} needs " + ("on (the host it stands in, one of the link's two), " if a.count(".") == 1 else "")''',
    "(refusal) the same")
sub(N,
    '''            bad.append(f"no flow passes {sch}: a scheduler divides its link between the flows that pass it on that side")''',
    '''            bad.append(f"no flow passes {sch}: a scheduler divides the rate of its host's device between the flows that host sends on the link")''',
    "(refusal) what a scheduler divides")
sub(N,
    '''f"packets of flow {name} dropped from its queue in the scheduler of link {l['id']}" if who == [name]
                                                       else f"packets of the flows {', '.join(who)} dropped from the queue they share (class {name}) in the scheduler of link {l['id']} on the side of {h}")''',
    '''f"packets of flow {name} dropped from its queue in the scheduler in {h} for link {l['id']}" if who == [name]
                                                       else f"packets of the flows {', '.join(who)} dropped from the queue they share (class {name}) in the scheduler in {h} for link {l['id']}")''',
    "(measures) a scheduler's drops: the scheduler in its host")
sub(N,
    '''f"packets dropped from the queue in front of link {l['id']} on the side of {h}"
            elif''',
    '''f"packets dropped from the queue in {h} in front of its device on link {l['id']}"
            elif''',
    "(measures) a plain queue's drops: the queue in its host")
sub(N,
    '''back[f"{l['id']}_drops_back"] = f"packets dropped from the plain queue in front of link {l['id']} on the side of {h}"''',
    '''back[f"{l['id']}_drops_back"] = f"packets dropped from the plain queue in {h} in front of its device on link {l['id']}"''',
    "(measures) the same")
sub(N,
    '''                front[f"{l['id']}_drops"] = f"packets dropped from the queue in front of link {l['id']} on the side of {h}"''',
    '''                front[f"{l['id']}_drops"] = f"packets dropped from the queue in {h} in front of its device on link {l['id']}"''',
    "(measures) the same")
sub(N,
    '''      add_queue  id (the link), on (the host whose sending side it is), kind (scheduler or fifo; empty: scheduler); 100 packets.
                 A link may have one on each of its two sides.
      remove     kind (host, link, flow or queue) and id (a queue's id is its link's; on: its side, where the link has two).''',
    '''      add_queue  id (the link), on (the host it stands in, in front of its device on the link), kind (stated); 100 packets.
                 Each of a link's two hosts may have one.
      remove     kind (host, link, flow or queue) and id (of a queue: the link of its device; on: its host, where both have one).''',
    "(docstring) the change list")
sub(N,
    '''                raise ValueError(f"{n}: a queue is put on a side of a link that has none there (id: the link; on: one of its two hosts)")''',
    '''                raise ValueError(f"{n}: a queue is put only where none stands, in front of a host's device on a link (id: the link; on: the host, one of the link's two)")''',
    "(refusal) where a queue may be added")
sub(N,
    '''                    raise ValueError(f"{n}: link {oid} has a queue on each side: say which one (on: {sides[0]} or {sides[1]})")''',
    '''                    raise ValueError(f"{n}: both hosts of link {oid} have a queue in front of their device on it: say which one (on: {sides[0]} or {sides[1]})")''',
    "(refusal) which of two queues")
sub(N,
    '''(kind: host, link, flow or queue; a queue's id is its link's)")''',
    '''(kind: host, link, flow or queue; a queue is named by the link of its device)")''',
    "(refusal) how a queue is named")
done("stage21_where_queues_are", "after v2.3 (2026-11-29): a queue and the scheduler stand in a host, in front of its device; they are not in the link")
