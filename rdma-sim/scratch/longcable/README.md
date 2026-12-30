# Long-cable fat tree experiment (setup program: longcable.cc)
Build, from the ns3-rdma folder (system Python; miniforge's Python 3.14 breaks ./ns3):
    /usr/bin/python3 ./ns3 configure -d default --enable-modules='point-to-point;applications;internet' --disable-examples --disable-tests
    /usr/bin/python3 ./ns3 build -j 16
Run (every setting is a flag, `--help` lists them; defaults = two sites 1000 km apart, 4 spines + 4 leaves
(2 per site), 4 servers/leaf, 100 Gb/s, per-packet adaptive routing, go-back-N NIC, DCQCN, 100 ms, random permutation):
    build/scratch/longcable/ns3.43-longcable-default --name=C --out=../runs/C_two_site_adaptive
Examples: --crossSiteKm=1 (all cables short), --routing=ecmp, --rtxMode=1 --reorderPkts=200000 (reorder-tolerant NIC),
--headroom=per_cable --bufferMb=2000 (lossless long cables), --topology=FILE --flows=FILE (hand-written; formats at top of longcable.cc).
Traffic (2026-12-30): --traffic=fan_in, the 12 servers outside leaf 0 each send one flow to a server under leaf 0, three per receiver
(a fixed list; the built-in fat tree of 4 leaves with 4 servers only, --trafficScope any); --traffic=permutation_fan_in, the permutation
and after it the same fan-in flows with the same start times (refused for a seed whose permutation already has one of their pairs).
Results in --out: summary.json (goodput vs ideal, local vs cross-site, PFC pauses, drops, resends, every setting used),
plus goodput.csv (delivered bytes over time), flows.csv, ports.csv, topology.txt, flows.txt, run_info.txt.
With --probe=SECONDS (2026-12-03): probe.csv, a finer record that only listens, one row a step (each kind of switch port:
largest and mean data queue, share of its data packets marked there, share of the step paused; each leaf: data routed onto
its short and long uplinks, data arriving for its servers over short and long cables, and since 2026-12-04 the data on each
of its uplinks (leaf<j>_up_spine<k>_gbps), Gb/s; each server: its data packets
that reached their receiver marked, the notices it received, and the data arriving at its leaf's port to it, Gb/s), and
probe.json, the same over the measured window. It
uses trace sinks, one hook in SwitchNode told of a mark after it is set (s_markHook, empty by default) and counters the
cards keep anyway; it changes no result. probe_checks.py runs the checks of that (same files with and without it).
Changes to Jakob's code: `git log` (Node type init fix; fat-tree adaptive routing + drop counters in switch-node;
optional drop print in switch-mmu). run.py + configs/ = an earlier settings-file wrapper, not maintained.
