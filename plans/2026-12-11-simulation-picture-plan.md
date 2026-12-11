# Plan: each simulation's basic picture, shown to both agents without asking (2026-12-11)

The operator, 2026-12-11: "I want both agents to be shown the basic picture of every simulation without having to ask.
RDMA briefs only. Do not change code yet; write a plan in plans/." The block: goodput over time from 0 ms in 25 ms steps
(all flows, within a site, between sites, each as a share of its ideal); packets dropped before and after the start of
measuring; the longest queue at each kind of port; one line per flow with its share of its ideal and its largest gap.
A switch for a new session, default off; off = every request byte for byte as today, old sessions open as recorded.

Plan only. Nothing is built. The numbers below come from a throwaway prototype run on s078's and s075's run folders
(scratchpad, not in the repo).

## 1. What an RDMA run already writes, and where each line comes from

Every RDMA simulation leaves its own folder `runs/rNNN/`. The block needs four of its files:

| line of the block | file | how |
|---|---|---|
| goodput every 25 ms, three lines | `series.csv` (a row every 1 ms from 1 ms: goodput_gbps, local_gbps, cross_site_gbps) and `summary.json` (ideal_gbps; by_class local / cross_site ideal_gbps) | the mean of the 25 rows of each step, divided by the ideal of its class |
| packets dropped before / after | `series.csv` column drops (a running total) and `params.json` measureFromMs | the total at measureFromMs; the last total minus that. Checked on s075 r004: 56,885 before, 53,802 after; 53,802 is exactly the run's `drops` measure |
| longest queue per kind of port | `probe.csv` (to_server_qmax_kb, up_short/up_long_qmax_kb, down_short/down_long_qmax_kb, each the largest queue in its step) | the largest over the whole run, per kind: leaf to spine = up, spine to leaf = down, leaf to server = to_server |
| one line per flow | `summary.json` per_flow (goodput_gbps, ideal_gbps, class, max_gap_pkts) | goodput / ideal (over the measured part, as the run's measures are) and the largest gap |

**One gap: the queue line needs a probe record.** A simulation gets `probe.csv` only if its experiment defined its own
measurements or the researcher asked for `probe(run_id)` afterwards. In s078 10 of 13 runs had one; in s073 and s074 none
did. No other file has queues per kind of port (`ports.csv` has bytes, pauses, drops and headroom; `series.csv` has
only the largest queue of all ports together). The simulator is frozen, so the plan runs the probe instead:

- With the switch on, every new simulation runs with the probe, at a 1 ms step unless its experiment asks for a finer
  one: 300 rows, about 170 KB a run (today's default is 10 us, 30,000 rows, 9 MB).
- `run_many` already proves the probe changes nothing: the first simulation of each batch also runs without it, beside
  it, and the probe record is kept only if the measures and series are byte for byte the same. The cost is one more
  ns-3 process per experiment, running in parallel, so the wall time stays about the same. It uses no simulation from
  the budget.
- If the twin check fails, or a simulation has no probe record for any other reason, the line says "longest queue: not
  recorded" and the rest of the block stands.

## 2. The block, as it would read (s078's S2, measured from the prototype)

```
S2 km1 (r002), its picture from its own files: 300 ms, measured from 100 ms
goodput as a share of its ideal, every 25 ms from 0 ms:
  all flows: 0.68 0.94 0.95 0.95 0.95 0.95 0.95 0.95 0.95 0.95 0.95 0.96
  within a site: 0.69 0.94 0.95 0.95 0.96 0.95 0.95 0.95 0.96 0.95 0.95 0.96
  between sites: 0.67 0.94 0.95 0.95 0.94 0.96 0.95 0.95 0.94 0.95 0.94 0.95
packets dropped: 0 before 100 ms, 0 after
longest queue, KB: leaf to spine 2; spine to leaf 170; leaf to server 124
each flow, over the measured part: share of its ideal, largest gap in packets:
  f0 between sites: 0.94, gap 140
  ... (16 lines: all eight long-cable briefs send permutation traffic, one flow per server)
```

With long cables in use (s075 r004, 1000 km), the queue line splits each kind of switch port by cable:
"leaf to spine 1093 (short cables), 798 (long); spine to leaf 1862 (short cables), 1469 (long); leaf to server 1204".
A class with no flows has no line (long-cable-pairs keeps every flow within a site: no "between sites" line).

## 3. Where it goes in the requests, and whether it is sent once or every time

Neither agent remembers anything between calls. Each request is a new call that carries the record it needs. So "sent
once" means the picture is in one request and gone from every later one. The plan sends it in every request that shows
the simulation:

**The researcher.** Each turn's request carries the whole ledger text (`render`), where the evidence record lists the
experiment's simulations, one line each. The block goes right under its simulation's line. A reused simulation keeps
its one line, plus "its picture: under S7" (the block is not repeated). The repair request (a test sent back) lists
"WHAT HAS BEEN MEASURED SO FAR" through `_measured`, and gets the same blocks.

**The supervisor.** Its requests list simulations through `_measured`. They get the block of each simulation the
request is about:
- the ruling: the simulations the test's rules name;
- the findings look: what was just measured;
- the design review: the earlier simulations the design reuses;
- the ground review of a guess: the simulations its cited records name.

The lists of "what was measured before" keep their one line per simulation. See unsure item 2 for the alternative of
giving it every block every time.

**The instructions do not change.** The researcher's instructions are at 10,407 characters; one sentence about the
block would pass the 10,500 limit. Instead, the block explains itself in the ledger text, from its first line. The
supervisor's system text also stays as it is: each block carries its own header.

## 4. Length

| | characters | tokens (the harness's rule: a third of the characters) |
|---|---|---|
| one simulation, 300 ms (s078's 13 runs: 987 to 1,158, mean 1,061) | ~1,060 | ~350 |
| one simulation at simTimeMs 1,000 (40 steps a line; possible in the change-fixed mode) | ~1,400 | ~470 |
| 12 simulations | ~12,700 | ~4,200 |
| the researcher's last request in a 12-simulation session (all blocks so far) | +12,700 on today's ~117,000 (s078 at its end): +11% | +4,200 |
| all of the researcher's requests over a session (s078's pace: 15 turns; 1, 2, 3, 3, 7, 8, 10, 10, 11, ... 13 blocks before each) | ~131,000 in all | ~44,000 |
| the supervisor, simulations at hand (s078: 63 requests; about 2 blocks each, my estimate) | ~2,100 a request, ~134,000 in all | ~45,000 |
| the supervisor, every block every time (the alternative; s078: 7.1 blocks a request on average) | up to 13,800 a request, ~475,000 in all | ~158,000 |

The ledger limit (100,000 tokens; s078 ended near 39,000) is far off. Numbers often cost more tokens than a third of
their characters, so the token column may be low by up to half.

## 5. The switch and "off is unchanged"

- `--picture on|off` on loop.py, default off; on the New session form, a tick for RDMA briefs only. POST /api/session
  `picture: true` is refused for a brief that is not RDMA, and for a continued session (which keeps its own setting),
  as the change-fixed switch does.
- With it on, session.json flags get `picture: true`. Each fresh simulation record stores its picture as numbers
  (`body.picture`: the steps, the drops, the queues, the flows). The ledger texts are written from the record, so a
  replay and the page show what the agents were shown.
- With it off, nothing is stored, the probe runs as today, and every text is unchanged. Proof as for the earlier
  switches: the instructions and formats of every brief and arm (texts), the ledger texts of all 77 stored sessions
  (same_texts), the figures (same_figures), test_stage5's 40 scripted sessions file for file, and the page parts
  (same_page).
- Old sessions: nothing in them has the flag, so they open as recorded.
- A scripted test with the switch on, on fake run folders: the block's numbers checked against hand-computed ones (drops
  split at measureFromMs, the 25 ms means, the per-flow shares); a missing probe record gives "not recorded"; a reused
  simulation points to its first; the supervisor's ruling request holds the named simulations' blocks and no others.

## 6. What I am unsure about

1. **A replay before a session.** This changes what the agents are given, and your rule for such changes is a replay
   first. Proposal: replay three of s078's researcher turns (turn 2, turn 5 and turn 12) and one ruling with the blocks
   added. Compare the answers with the recorded ones: which tests and hypotheses change, and whether the picture is
   cited. The cost is about 4 calls.
2. **The supervisor's scope.** I propose the simulations at hand: about 2,100 characters a request instead of up to
   13,800. With every block every time, it would see everything the researcher sees, at about three and a half times the cost.
   Your call.
3. **The queue window.** Over the whole run, as you wrote "from 0 ms" for goodput. It could also be split before and
   after measuring, like the drops. That makes the line twice as long.
4. **The first 25 ms.** The flows start over the first few milliseconds (startSpreadUs), so the first step reads low
   (0.68 above) even in a healthy run. I propose one note in the block's header: "the flows start in the first
   N ms".
5. **Many flows.** Every RDMA session so far had 16 flows. If one ever has many more (an all-to-all of 16 servers would
   have 240), I propose one line each up to 32 flows, and above that the 8 lowest, the 8 with the largest gaps, and a
   count.
6. **The probe on every simulation.** The 1 ms probe has not been timed against a run without it. The twin check
   proves it changes no result, but not that it costs no time. I would time one run before building.
7. **Order with change-fixed.** Both edit the same places in loop.py: the evidence lines, `run_many` and `_measured`.
   I would build this after change-fixed is merged, or on top of its branch.
8. **The page.** Not asked for. The stored picture could be shown in the simulation pane as "what the agents were shown"
   (one fold). Left out unless you want it.
