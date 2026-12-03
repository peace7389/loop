# Long-cable fat tree experiment (setup program: longcable.cc)
Build, from the ns3-rdma folder (system Python; miniforge's Python 3.14 breaks ./ns3):
    /usr/bin/python3 ./ns3 configure -d default --enable-modules='point-to-point;applications;internet' --disable-examples --disable-tests
    /usr/bin/python3 ./ns3 build -j 16
Run (every setting is a flag, `--help` lists them; defaults = two sites 1000 km apart, 4 spines + 4 leaves
(2 per site), 4 servers/leaf, 100 Gb/s, per-packet adaptive routing, go-back-N NIC, DCQCN, 100 ms, random permutation):
    build/scratch/longcable/ns3.43-longcable-default --name=C --out=../runs/C_two_site_adaptive
Examples: --crossSiteKm=1 (all cables short), --routing=ecmp, --rtxMode=1 --reorderPkts=200000 (reorder-tolerant NIC),
--headroom=per_cable --bufferMb=2000 (lossless long cables), --topology=FILE --flows=FILE (hand-written; formats at top of longcable.cc).
Results in --out: summary.json (goodput vs ideal, local vs cross-site, PFC pauses, drops, resends, every setting used),
plus goodput.csv (delivered bytes over time), flows.csv, ports.csv, topology.txt, flows.txt, run_info.txt.
Changes to Jakob's code: `git log` (Node type init fix; fat-tree adaptive routing + drop counters in switch-node;
optional drop print in switch-mmu). run.py + configs/ = an earlier settings-file wrapper, not maintained.
