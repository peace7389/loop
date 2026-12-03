# rdma-sim: the RDMA network simulator (the files that differ from stock ns-3.43)

The simulator that the harness runs for the third kind of system, the RDMA network (`harness/rdma.py`, briefs `long-cable`
and `long-cable-realistic`). It is **Jakob Krebs' ns3-rdma-ooo** (ns-3.43 with an RDMA model of the HPCC/SimAI lineage:
RdmaHw, QbbNetDevice, SwitchNode, SwitchMmu; go-back-N or selective repeat; a receiver reorder buffer), **plus our changes**
for the long-cable experiments. The RDMA model is his work. Our changes, their commit ids, the faults we found and our
fixes are described in `NOTES-longcable.md`. ns-3 is under GPL-2.0-only; some files of the model carry a GPL version 2
header, others carry none.

**What is here:** only the files that differ from stock ns-3.43 (tag `ns-3.43` of gitlab.com/nsnam/ns-3-dev), at the same
paths as in the simulator, so file:line references to the simulator hold here too. Everything else is stock ns-3.43. Left
out: 8 files that also differ from stock but are not part of the RDMA model (LTE and spectrum test data and figures, three
doc figure links). The list is `FILES.txt`; the simulator's commit these files come from is in `COMMIT`.

**Where to start:**

- `scratch/longcable/longcable.cc`: our program. It builds the fat tree and the traffic (every setting a flag) and writes
  metrics.json, series.csv, summary.json, flows.csv and ports.csv. `README.md` beside it; `repro.py` makes the reproduction
  runs (`plans/2026-12-03-reproduction.md`); `fix_checks.py` holds the checks of our fixes.
- `src/point-to-point/model/`: the RDMA model. `switch-node.cc` (routing, including our fat-tree adaptive routing and the
  routing of acknowledgements), `switch-mmu.cc` (shared buffer, pause and ECN thresholds), `rdma-hw.cc` (the card: rates,
  congestion control, loss recovery, our timers), `qbb-net-device.cc` (sending, pause frames), `rdma-queue-pair.cc`, and
  the pause, CN and qbb headers.
- `src/network/utils/`: the model's custom and INT headers, the sequence and timestamp header, and the switch's egress
  queues (`broadcom-egress-queue.cc`).

**Building it:** take stock ns-3.43, copy these files over it, then
`./ns3 configure -d optimized --enable-modules "point-to-point;applications;internet;flow-monitor"` and `./ns3 build`
(with a system Python 3; the harness uses the build in `~/rdma/ns3-rdma`).

**Kept up to date:** `../snapshot.sh` runs `sync.sh`, which copies these files from `~/rdma/ns3-rdma` (its last commit),
plus every file changed there since Jakob's tree as received, and removes what the simulator no longer has. The simulator's
own repository (peace7389/ns3-rdma-ooo) is private and has the whole tree and its history.
