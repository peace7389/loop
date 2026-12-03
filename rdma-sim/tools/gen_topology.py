#!/usr/bin/env python3
"""Generate an N-dimensional-torus topology file for the ns3-rdma scratch driver.

Output format (plain whitespace-separated text, read with operator>>):

    <D> <k_0> <k_1> ... <k_{D-1}>
    <total_node_count> <switch_count> <link_count>
    <switch id 0> <switch id 1> ... <switch id switch_count-1>
    <src> <dst> <rate_gbps> <delay_ns> <error_rate>
    ... (link_count lines)

Node ids: switches are 0..N-1 (mixed-radix, dimension 0 fastest-varying:
id = c0 + k0*(c1 + k1*(c2 + ...))); hosts are N..2N-1, with host N+i attached
to switch i. See torus_common.py for the authoritative mapping shared with
gen_flows.py.

Links: for every switch, one link per dimension to its "+1" neighbor
(wraparound included), plus one host link. That's D*N torus links + N host
links = (2*D+1-D)*N = (D+1)*N... concretely D*N + N links total. The
*wraparound* links (closing each ring, connecting index k-1 back to index 0)
are not marked specially in the file -- the ns-3 driver re-derives "is this
a dateline link" from the dimension sizes and the coordinates it already
knows, so topology and routing/dateline logic never need to agree on a
side-channel.

Per-hop latency: total hop latency is (serialization time at the link rate)
+ (propagation delay = --link-delay-ns). We default --link-delay-ns so that
a ~1 hop traversal of an MTU-sized packet is close to 1us, per the brief,
but this is a config knob -- pass --link-delay-ns explicitly for different
targets.
"""
import argparse
import itertools
import sys

from torus_common import Torus


def build_links(torus: Torus, link_rate_gbps: float, link_delay_ns: float,
                 host_rate_gbps: float, host_delay_ns: float, error_rate: float):
    links = []
    # Dimension 0 fastest-varying, last dimension slowest -- matches the
    # original hand-written 3D nested loop order (for z: for y: for x:) so
    # switch creation / NetDevice install order, and therefore interface
    # index assignment and event-scheduling tie-breaks, stay identical to
    # the pre-generalization 3D driver (exercised by timing-sensitive
    # schemes like bubble-dor's PFC pause/resume cascade).
    ranges = [range(k) for k in reversed(torus.dims)]
    for rev_coords in itertools.product(*ranges):
        coords = tuple(reversed(rev_coords))
        sid = torus.switch_id(coords)
        for dim in range(torus.d):
            nbr_coords = list(coords)
            nbr_coords[dim] = (nbr_coords[dim] + 1) % torus.dims[dim]
            nbr = torus.switch_id(nbr_coords)
            links.append((sid, nbr, link_rate_gbps, link_delay_ns, error_rate))
        # host link
        links.append((sid, torus.host_id(sid), host_rate_gbps, host_delay_ns, error_rate))
    return links


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dims", type=int, nargs="+", default=None,
                     help="per-dimension sizes, e.g. --dims 8 8 8 8 for a 4D 8^4 torus")
    ap.add_argument("--kx", type=int, default=None, help="legacy 3D form (use --dims instead)")
    ap.add_argument("--ky", type=int, default=None)
    ap.add_argument("--kz", type=int, default=None)
    ap.add_argument("--link-rate-gbps", type=float, default=400.0,
                    help="torus link rate in Gbps (default 400 = 4x100G lanes)")
    ap.add_argument("--link-delay-ns", type=float, default=900.0,
                    help="torus link propagation delay in ns (default chosen so "
                         "prop+serialization ~= 1us per hop at the default rate/MTU)")
    ap.add_argument("--host-rate-gbps", type=float, default=None,
                    help="host NIC link rate in Gbps; defaults to --link-rate-gbps "
                         "(host link must be at least as fast as the torus link)")
    ap.add_argument("--host-delay-ns", type=float, default=100.0,
                    help="host-to-switch link propagation delay in ns")
    ap.add_argument("--error-rate", type=float, default=0.0,
                    help="per-link bit error rate (0 for a lossless RDMA fabric)")
    ap.add_argument("-o", "--out", required=True, help="output topology file path")
    args = ap.parse_args()

    if args.dims is not None:
        dims = args.dims
    elif args.kx is not None and args.ky is not None and args.kz is not None:
        dims = [args.kx, args.ky, args.kz]
    else:
        sys.exit("error: pass either --dims k0 k1 ... or all of --kx/--ky/--kz")

    host_rate = args.host_rate_gbps if args.host_rate_gbps is not None else args.link_rate_gbps
    if host_rate < args.link_rate_gbps:
        sys.exit(f"error: host rate ({host_rate} Gbps) must be >= torus link rate "
                  f"({args.link_rate_gbps} Gbps) so the endpoint isn't the bottleneck")

    torus = Torus(dims)
    n = torus.n
    links = build_links(torus, args.link_rate_gbps, args.link_delay_ns,
                         host_rate, args.host_delay_ns, args.error_rate)

    total_nodes = 2 * n
    switch_count = n
    link_count = len(links)
    assert link_count == (torus.d + 1) * n

    with open(args.out, "w") as f:
        f.write(f"{torus.d} " + " ".join(str(k) for k in torus.dims) + "\n")
        f.write(f"{total_nodes} {switch_count} {link_count}\n")
        f.write(" ".join(str(i) for i in range(switch_count)) + "\n")
        for src, dst, rate, delay, err in links:
            f.write(f"{src} {dst} {rate:.3f}Gbps {delay:.3f}ns {err:g}\n")

    dims_str = "x".join(str(k) for k in torus.dims)
    print(f"wrote {args.out}: {dims_str} ({torus.d}D) torus, "
          f"{switch_count} switches, {n} hosts, {link_count} links "
          f"({args.link_rate_gbps:g} Gbps torus / {host_rate:g} Gbps host)",
          file=sys.stderr)


if __name__ == "__main__":
    main()
