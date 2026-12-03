#!/usr/bin/env python3
"""Offline optimal (lower-bound) path assignment for the torus-rdma Oracle scheme.

For each flow, picks a path (not necessarily minimal-length -- flows here
are bandwidth-bound and queueing-dominated, not latency-dominated) through
the torus that minimizes contention with every other flow's path, using a
greedy widest-path (minimax bottleneck) assignment: process flows in
(start_time, then size descending) order, and for each one find the
src->dst path minimizing the worst (highest-loaded) directed edge it would
have to use, breaking ties by fewest hops then lowest total load. After a
flow is assigned, every directed edge on its path has its load incremented,
so later flows route around already-busy links.

Directed-edge model: each physical torus link is actually two independent
QbbNetDevice egress queues in ns-3 (one per direction, full duplex), so two
flows only contend if they use the SAME direction on the SAME physical
link -- going src->dst on a link never contends with dst->src traffic on
that same link. The graph here has two directed edges per physical link to
match that.

IMPORTANT SCOPE LIMITATION: this only produces a correct routing when every
destination host appears in at most one flow in the trace (true for
`gen_flows.py --workload permutation --flows-per-node 1`, i.e. the
"random full bisection" pattern -- a derangement where every host both
sends and receives exactly once). The scratch driver's Oracle scheme keys
routing table entries by destination IP only (reusing SwitchNode's
existing AddTableEntry primitive, exactly like DOR), not by a real per-flow
5-tuple / source-routing header, so if two flows shared a destination they
would be forced onto the SAME path -- silently wrong for any workload with
repeated destinations (permutation with flows-per-node > 1, MoE, dynamic
arrivals, etc.). This script refuses to run if that precondition doesn't
hold; a general Oracle needs real per-flow source routing, which is out of
scope here.

Output format (read by the scratch driver's scheme=oracle):

    <num_flows>
    <src_host> <dst_host> <num_hops> <dir_0> <dir_1> ... <dir_{num_hops-1}>
    ... (num_flows lines)

dir values use the generalized N-dimensional direction encoding shared with
the C++ side (switch-node.h / torus-rdma.cc): for dimension d, direction
2*d means "+1 step in dimension d", direction 2*d+1 means "-1 step in
dimension d". For the original 3D case this is identical to the old
PX=0,MX=1,PY=2,MY=3,PZ=4,MZ=5 encoding (d=0 is X, d=1 is Y, d=2 is Z).
"""
import argparse
import heapq
import sys
from collections import defaultdict

from torus_common import Torus


def read_topology(path):
    with open(path) as f:
        header = f.readline().split()
        D = int(header[0])
        dims = [int(x) for x in header[1:1 + D]]
        f.readline()  # total_nodes switch_count link_count (not needed: prod(dims) derives switch_count)
    return Torus(dims)


def read_flows(path, torus: Torus):
    flows = []
    with open(path) as f:
        n = int(f.readline())
        for _ in range(n):
            src_host, dst_host, pg, dport, size, start = f.readline().split()
            src_switch = torus.switch_of_host(int(src_host))
            dst_switch = torus.switch_of_host(int(dst_host))
            flows.append({
                "src_host": int(src_host), "dst_host": int(dst_host),
                "src_switch": src_switch, "dst_switch": dst_switch,
                "size": int(size), "start": float(start),
            })
    return flows


def direction_between(torus: Torus, a: int, b: int) -> int:
    """Which of the 2*D directions connects adjacent switches a -> b."""
    ac = torus.coords(a)
    bc = torus.coords(b)
    diffs = [d for d in range(torus.d) if ac[d] != bc[d]]
    if len(diffs) != 1:
        raise ValueError(f"switches {a} and {b} are not adjacent (differ in {len(diffs)} dims)")
    dim = diffs[0]
    k = torus.dims[dim]
    if bc[dim] == (ac[dim] + 1) % k:
        return 2 * dim
    if bc[dim] == (ac[dim] - 1) % k:
        return 2 * dim + 1
    raise ValueError(f"switches {a} and {b} are not adjacent in dimension {dim}")


def neighbors(torus: Torus, s: int):
    c = torus.coords(s)
    out = []
    for dim in range(torus.d):
        k = torus.dims[dim]
        plus = list(c)
        plus[dim] = (plus[dim] + 1) % k
        out.append((torus.switch_id(plus), 2 * dim))
        minus = list(c)
        minus[dim] = (minus[dim] - 1) % k
        out.append((torus.switch_id(minus), 2 * dim + 1))
    return out


def widest_path(torus: Torus, load: dict, src: int, dst: int):
    """Minimax-bottleneck shortest path: minimize the worst directed-edge
    load the path would incur (ties: fewest hops, then lowest load sum).
    Priority tuple = (bottleneck_after_adding_this_flow, hopcount, loadsum).
    Returns list of switch ids from src to dst inclusive."""
    if src == dst:
        return [src]
    best = {src: (0, 0, 0)}
    prev = {}
    pq = [(0, 0, 0, src)]
    while pq:
        bottleneck, hops, loadsum, u = heapq.heappop(pq)
        if (bottleneck, hops, loadsum) != best.get(u):
            continue
        if u == dst:
            break
        for v, _dir in neighbors(torus, u):
            edge_load = load.get((u, v), 0) + 1  # load if THIS flow also used this edge
            cand = (max(bottleneck, edge_load), hops + 1, loadsum + edge_load)
            if cand < best.get(v, (float("inf"), float("inf"), float("inf"))):
                best[v] = cand
                prev[v] = u
                heapq.heappush(pq, (cand[0], cand[1], cand[2], v))
    if dst not in best:
        raise RuntimeError(f"no path found {src} -> {dst} (torus should always be connected)")
    path = [dst]
    while path[-1] != src:
        path.append(prev[path[-1]])
    path.reverse()
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--topology", required=True)
    ap.add_argument("--flows", required=True)
    ap.add_argument("--seed", type=int, default=0, help="unused by the solver itself (greedy order is "
                                                          "deterministic from start_time/size) -- accepted "
                                                          "for interface symmetry with the other generators")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()

    torus = read_topology(args.topology)
    flows = read_flows(args.flows, torus)

    dest_counts = defaultdict(int)
    for fl in flows:
        dest_counts[fl["dst_host"]] += 1
    dupes = {h: c for h, c in dest_counts.items() if c > 1}
    if dupes:
        sys.exit(f"error: {len(dupes)} destination host(s) are targeted by more than one flow "
                  f"(e.g. host {next(iter(dupes))} has {next(iter(dupes.values()))} flows) -- this "
                  "Oracle implementation only supports permutation-style traces (one flow per "
                  "destination), since it keys routing by destination IP, not a real per-flow "
                  "5-tuple. See the module docstring.")

    order = sorted(range(len(flows)), key=lambda i: (flows[i]["start"], -flows[i]["size"]))

    load = {}  # (u,v) -> count of flows using directed edge u->v
    routes = [None] * len(flows)
    for i in order:
        fl = flows[i]
        path = widest_path(torus, load, fl["src_switch"], fl["dst_switch"])
        for a, b in zip(path, path[1:]):
            load[(a, b)] = load.get((a, b), 0) + 1
        dirs = [direction_between(torus, a, b) for a, b in zip(path, path[1:])]
        routes[i] = (fl["src_host"], fl["dst_host"], dirs)

    overloaded = sum(1 for v in load.values() if v > 1)
    max_load = max(load.values()) if load else 0
    print(f"directed edges used: {len(load)}, max load: {max_load}, "
          f"edges with load>1: {overloaded}", file=sys.stderr)

    with open(args.out, "w") as f:
        f.write(f"{len(routes)}\n")
        for src_host, dst_host, dirs in routes:
            f.write(f"{src_host} {dst_host} {len(dirs)} " + " ".join(map(str, dirs)) + "\n")

    print(f"wrote {args.out}: {len(routes)} flow routes", file=sys.stderr)


if __name__ == "__main__":
    main()
