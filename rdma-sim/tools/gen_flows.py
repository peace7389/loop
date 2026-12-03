#!/usr/bin/env python3
"""Generate a seeded flow trace for the N-dimensional-torus routing experiment.

Output format (read with operator>>, matches the convention gen_topology.py
documents for host ids):

    <num_flows>
    <src_host_id> <dst_host_id> <priority_group> <dst_port> <size_bytes> <start_time_s>
    ... (num_flows lines)

The trace is scheme-independent (no routing decisions are made here), so
running the same (--workload, --seed, ...) twice -- once per scheme under
test -- reproduces byte-identical traces, satisfying "identical seeded flow
traces across schemes" from the brief.

Workloads:
  permutation     F independent random permutation rounds (each node sends
                  and receives exactly one flow per round); F = --flows-per-node
  tornado         offset = ceil(k_0/2)-1 along dimension 0, one flow/node
  transpose       cyclic coordinate rotation (c0,c1,...,c_{D-1}) ->
                  (c_{D-1},c0,...,c_{D-2}), one flow/node
  neighbor        offset = 1 along dimension 0, one flow/node
                  (single minimal path -- no path diversity to exploit)
  moe             d random distinct destinations per node, d = --moe-d
  dynamic         Poisson arrivals per host, bimodal size distribution,
                  offered load --load (fraction of host link capacity),
                  over --duration-s (plus implicit warmup -- discard the
                  warmup window in analysis, not here)

Synchronization: --jitter-rtts 0 (default) gives synchronous starts; set it
> 0 to jitter each flow's start uniformly over [0, jitter_rtts * rtt_ns],
isolating herding effects per the brief's "run every workload both ways".
"""
import argparse
import itertools
import random
import sys

from torus_common import Torus, recommended_flow_size_bytes

BASE_DPORT = 10000


def jittered(start_s: float, rng: random.Random, jitter_rtts: float, rtt_ns: float) -> float:
    if jitter_rtts <= 0:
        return start_s
    return start_s + rng.uniform(0.0, jitter_rtts * rtt_ns * 1e-9)


def emit(flows, src_host, dst_host, pg, dport, size, start_s):
    if src_host == dst_host:
        return
    flows.append((src_host, dst_host, pg, dport, size, start_s))


def workload_permutation(torus: Torus, rng: random.Random, flows_per_node: int,
                          size: int, pg: int, jitter_rtts: float, rtt_ns: float):
    flows = []
    n = torus.n
    dport = BASE_DPORT
    for _round in range(flows_per_node):
        # Derangement: random permutation with no fixed point, so every
        # node both sends and receives exactly one flow this round.
        perm = list(range(n))
        while True:
            rng.shuffle(perm)
            if all(perm[i] != i for i in range(n)):
                break
        for src in range(n):
            dst = perm[src]
            emit(flows, torus.host_id(src), torus.host_id(dst), pg, dport,
                 size, jittered(0.0, rng, jitter_rtts, rtt_ns))
        dport += 1
    return flows


def workload_tornado(torus: Torus, rng: random.Random, size: int, pg: int,
                      jitter_rtts: float, rtt_ns: float):
    flows = []
    k0 = torus.dims[0]
    offset = (k0 + 1) // 2 - 1  # ceil(k0/2) - 1
    dport = BASE_DPORT
    # Dimension 0 fastest-varying, matching the original 3D nested loop
    # order (for z: for y: for x:) for output-order consistency.
    ranges = [range(k) for k in reversed(torus.dims)]
    for rev_coords in itertools.product(*ranges):
        coords = tuple(reversed(rev_coords))
        src = torus.switch_id(coords)
        dst_coords = list(coords)
        dst_coords[0] = (dst_coords[0] + offset) % k0
        dst = torus.switch_id(dst_coords)
        emit(flows, torus.host_id(src), torus.host_id(dst), pg, dport,
             size, jittered(0.0, rng, jitter_rtts, rtt_ns))
    return flows


def workload_transpose(torus: Torus, rng: random.Random, size: int, pg: int,
                        jitter_rtts: float, rtt_ns: float):
    flows = []
    dport = BASE_DPORT
    D = torus.d
    # Dimension 0 fastest-varying, matching the original 3D nested loop
    # order (for z: for y: for x:) for output-order consistency.
    ranges = [range(k) for k in reversed(torus.dims)]
    for rev_coords in itertools.product(*ranges):
        coords = tuple(reversed(rev_coords))
        src = torus.switch_id(coords)
        # cyclic coordinate rotation: (c0,...,c_{D-1}) -> (c_{D-1},c0,...,c_{D-2})
        dst_coords = [coords[(i - 1) % D] for i in range(D)]
        dst = torus.switch_id(dst_coords)
        emit(flows, torus.host_id(src), torus.host_id(dst), pg, dport,
             size, jittered(0.0, rng, jitter_rtts, rtt_ns))
    return flows


def workload_neighbor(torus: Torus, rng: random.Random, size: int, pg: int,
                       jitter_rtts: float, rtt_ns: float):
    flows = []
    # Dimension 0 fastest-varying, matching the original 3D nested loop
    # order (for z: for y: for x:) for output-order consistency.
    ranges = [range(k) for k in reversed(torus.dims)]
    for rev_coords in itertools.product(*ranges):
        coords = tuple(reversed(rev_coords))
        src = torus.switch_id(coords)
        dst_coords = list(coords)
        dst_coords[0] = (dst_coords[0] + 1) % torus.dims[0]
        dst = torus.switch_id(dst_coords)
        emit(flows, torus.host_id(src), torus.host_id(dst), pg, BASE_DPORT,
             size, jittered(0.0, rng, jitter_rtts, rtt_ns))
    return flows


def workload_moe(torus: Torus, rng: random.Random, moe_d: int, size: int, pg: int,
                  jitter_rtts: float, rtt_ns: float):
    flows = []
    n = torus.n
    for src in range(n):
        others = [i for i in range(n) if i != src]
        dests = rng.sample(others, min(moe_d, len(others)))
        for dport_off, dst in enumerate(dests):
            emit(flows, torus.host_id(src), torus.host_id(dst), pg, BASE_DPORT + dport_off,
                 size, jittered(0.0, rng, jitter_rtts, rtt_ns))
    return flows


def workload_dynamic(torus: Torus, rng: random.Random, load: float, duration_s: float,
                      link_rate_gbps: float, pg: int, size_small: int, size_large: int,
                      small_frac: float):
    """Poisson arrivals per host; bimodal size distribution; target offered
    load as a fraction of each host's link capacity."""
    flows = []
    n = torus.n
    rate_Bps = link_rate_gbps * 1e9 / 8.0
    mean_size = small_frac * size_small + (1 - small_frac) * size_large
    # offered load L = (arrival_rate * mean_size) / rate_Bps  =>  arrival_rate = L*rate_Bps/mean_size
    arrival_rate_per_s = load * rate_Bps / mean_size
    dport = BASE_DPORT
    for src in range(n):
        t = 0.0
        while True:
            t += rng.expovariate(arrival_rate_per_s)
            if t > duration_s:
                break
            size = size_small if rng.random() < small_frac else size_large
            dst = rng.choice([i for i in range(n) if i != src])
            emit(flows, torus.host_id(src), torus.host_id(dst), pg, dport, size, t)
            dport += 1
            if dport > 65535:
                dport = BASE_DPORT
    return flows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, nargs="+", default=None,
                     help="per-dimension sizes, e.g. --dims 8 8 8 8 for a 4D 8^4 torus")
    ap.add_argument("--kx", type=int, default=None, help="legacy 3D form (use --dims instead)")
    ap.add_argument("--ky", type=int, default=None)
    ap.add_argument("--kz", type=int, default=None)
    ap.add_argument("--workload", required=True,
                    choices=["permutation", "tornado", "transpose", "neighbor", "moe", "dynamic"])
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--pg", type=int, default=3, help="RDMA priority group for generated flows")
    ap.add_argument("--jitter-rtts", type=float, default=0.0,
                    help="0 = synchronous starts; >0 = jitter uniformly over [0, jitter_rtts*rtt_ns]")
    ap.add_argument("--rtt-ns", type=float, default=12000.0,
                    help="RTT estimate (ns) used for jitter range and the default flow size")
    ap.add_argument("--link-rate-gbps", type=float, default=400.0,
                    help="link rate used to size flows (50x RTT rule) and dynamic-load arrival rate")
    ap.add_argument("--size-bytes", type=int, default=None,
                    help="fixed flow size for non-dynamic workloads; default = 50x RTT at --link-rate-gbps")
    ap.add_argument("--flows-per-node", type=int, default=1, help="F for the permutation workload")
    ap.add_argument("--moe-d", type=int, default=4, help="destinations per node for the moe workload")
    ap.add_argument("--load", type=float, default=0.5, help="offered load in [0,1] for the dynamic workload")
    ap.add_argument("--duration-s", type=float, default=0.01, help="trace duration for the dynamic workload")
    ap.add_argument("--dynamic-size-small", type=int, default=None,
                    help="small-mode size (bytes) for dynamic's bimodal distribution")
    ap.add_argument("--dynamic-size-large", type=int, default=None,
                    help="large-mode size (bytes) for dynamic's bimodal distribution")
    ap.add_argument("--dynamic-small-frac", type=float, default=0.8,
                    help="fraction of dynamic arrivals drawn from the small mode")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()

    if args.dims is not None:
        dims = args.dims
    elif args.kx is not None and args.ky is not None and args.kz is not None:
        dims = [args.kx, args.ky, args.kz]
    else:
        sys.exit("error: pass either --dims k0 k1 ... or all of --kx/--ky/--kz")

    torus = Torus(dims)
    rng = random.Random(args.seed)

    default_size = recommended_flow_size_bytes(args.link_rate_gbps, args.rtt_ns)
    size = args.size_bytes if args.size_bytes is not None else default_size

    if args.workload == "permutation":
        flows = workload_permutation(torus, rng, args.flows_per_node, size, args.pg,
                                      args.jitter_rtts, args.rtt_ns)
    elif args.workload == "tornado":
        flows = workload_tornado(torus, rng, size, args.pg, args.jitter_rtts, args.rtt_ns)
    elif args.workload == "transpose":
        flows = workload_transpose(torus, rng, size, args.pg, args.jitter_rtts, args.rtt_ns)
    elif args.workload == "neighbor":
        flows = workload_neighbor(torus, rng, size, args.pg, args.jitter_rtts, args.rtt_ns)
    elif args.workload == "moe":
        flows = workload_moe(torus, rng, args.moe_d, size, args.pg, args.jitter_rtts, args.rtt_ns)
    elif args.workload == "dynamic":
        size_small = args.dynamic_size_small if args.dynamic_size_small is not None else default_size // 20
        size_large = args.dynamic_size_large if args.dynamic_size_large is not None else default_size
        flows = workload_dynamic(torus, rng, args.load, args.duration_s, args.link_rate_gbps,
                                  args.pg, size_small, size_large, args.dynamic_small_frac)
    else:
        sys.exit(f"unknown workload {args.workload}")

    flows.sort(key=lambda f: f[5])

    with open(args.out, "w") as f:
        f.write(f"{len(flows)}\n")
        for src, dst, pg, dport, fsize, start in flows:
            f.write(f"{src} {dst} {pg} {dport} {fsize} {start:.9f}\n")

    print(f"wrote {args.out}: workload={args.workload} seed={args.seed} "
          f"flows={len(flows)} size_bytes={size if args.workload != 'dynamic' else 'bimodal'}",
          file=sys.stderr)


if __name__ == "__main__":
    main()
