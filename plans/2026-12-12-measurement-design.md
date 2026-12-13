# The measurement: one design for records, readings and the researcher's listener (2026-12-12)

The operator's decisions of 2026-12-12 (two pasted messages, on plans/2026-12-12-measurements-structure-and-listener-plan.md and my review
of it): allowed are A (open what every run already writes), B (per-port columns in the probe, written once by me) and C (the researcher
orders its own listener from a fixed menu, counted by one listener I write; no model-written code). The tool measure, an experiment's
measurements and C become one thing. The longcable.cc comment "never for the harness's AI" no longer holds. One probe record per run. Stage 1
(R1 to R3 and the wider check) is built now on a branch and merged only after the picture's session or sessions. The limit of 10,500
characters for the instructions stays.

## 1. A measurement = a RECORD + a READING

**RECORD**: a table one run wrote down, read by name. Two shapes:
- rows over time (column t in seconds): `series` (every run, 1 ms), `probe` (a listening run, its step), `flow_rate` (A, every run),
  a listener's record (C, a listening run);
- rows by item (a column naming the item): `flows` (A: one row per flow), `ports` (A: one row per link end).

| record | from | rows | columns (first version; the exact list is fixed at stage A or B, before any agent sees it) |
|---|---|---|---|
| series | series.csv | 1 ms | as today |
| probe | probe.csv, probe.json | the step asked (10 us to the run's length) | as today; B adds per-port columns (section 4) |
| flow_rate (A) | goodput.csv (each flow's in-order bytes every 100 us, a running total) | 1 ms, the series' times | `flow<i>_gbps`: each flow's in-order delivery in Gb/s over each 1 ms step, the series' unit (the operator: a rate, not running bytes) |
| flows (A) | summary.json per_flow, flows.csv | one per flow | class (within a site, between sites), source and destination server, paths, path delay, round trip, goodput and share of its ideal over the measured part, packets sent and resent, largest reorder and gap, go-backs |
| ports (A) | ports.csv, topology | one per link end | its name (section 4), kind (to_server, up_short, up_long, down_short, down_long, server), rate, cable delay, bytes sent, pauses and their time, drops, headroom kept and needed; over the whole run, said so in its meaning |
| a listener's record (C) | listen_<name>.csv from the listening run | its step (default 1 ms) | `<name>_<item>` per item it counts (section 3) |

Each record's columns have a meaning written once (as rdma.outputs and rdma.PROBE_COLUMNS have today), and the agents get the meanings,
not the files. Per-flow and per-port records give names, not server numbers alone: `flow3` with its class and its servers; ports by role.

**READING**: a view of a record. Three kinds, as today plus one:
- rows: the tool series (at most 100 rows, a window, chosen columns);
- one statistic over a window of time: the tool measure's 15 statistics, arithmetic over columns as today (`of`);
- one statistic over a set of items (new, for `flows` and `ports`): min, max, mean, sum, p05, p50, p95 of a column, over the items a filter
  keeps (class, kind, leaf, spine, server). **min and max also say which item** (the operator): `{"value": 0.31, "which": "flow4 (within a
  site, server 4 to server 9)"}`.

**Arithmetic across records**: allowed between records whose rows have the same times (series, flow_rate, a probe or listener at 1 ms);
otherwise refused, naming the steps. A listener's step defaults to the series' 1 ms, so its columns combine with the series as any column
does (the operator's requirement).

**One definition, used the same way in three places**: a measurement is {name, of, stat, t_from, t_to, level} as today, plus `over`
(time, or flows / ports with a filter) and, for C, the listener orders it reads. The same object is (1) a request to look (the tool measure;
series for rows), (2) an experiment's measurement, which a decision rule names as name@label, and (3) what the page draws under "derived
metrics". One validator for all three (stage 1 makes it one function; C extends it).

## 2. The listening run and the check that nothing changed (the operator: point 2 agreed)

- **Every listened simulation gets its own plain twin.** Today only the first simulation of a batch run with the probe gets one, and the
  others take its verdict (tools.run_many).
- **The twin's files are the run's result.** The plain run writes into runs/<id>/; the listened run into runs/<id>/_listen/. Only the
  listener's records (probe.csv, probe.json, listen_*.csv) are taken from the listened run. The stored results come from the frozen
  simulator again.
- **Every file is compared**, byte for byte: goodput.csv, flows.csv, flows.txt, ports.csv, topology.txt, metrics.json, series.csv;
  summary.json and run_info.txt without folder paths, the run's name and wall_seconds. Not compared: the listener's own records.
- A failed comparison keeps no listened record and says so, as today ("the same simulation run without the probe gave another result").
- **probe(run, every) runs again only for a finer step** (the operator, decision 5). A record kept at the same or a finer step is taken as
  it is: for a picture's run (1 ms), probe(run, 0.001) costs no simulation. Its answer names the record's own step. probes.jsonl says where
  the record came from (not read by any agent).
- One listening run per simulation serves every listener asked for it in the same request or experiment.

## 3. C: the listener the researcher orders

**The menu**: every event the program announces without deciding anything:

| event | at | counts it offers |
|---|---|---|
| queued (QbbEnqueue) | a switch port or a server's card | packets, bytes, the queue's length after it (KB) |
| sent from a queue (QbbDequeue) | the same | packets, bytes, queue length; **the wait in this queue** (queued to sent, same port: the only time between two events of one packet in the first version) |
| marked (the mark hook, told after the mark is set) | a switch port | packets |
| dropped (QbbDrop: told after the drop; **never s_dropHook, which decides a drop**) | a switch port | packets, bytes |
| paused (QbbPfc) | a link end | pauses, paused time |
| delivered in order (the receiver's data-complete call) | a flow | bytes |
| a notice received (the sender's count, read every 50 us as the probe does) | a flow | notices |

Filters: kind of port, leaf, spine, server, flow (a switch port's packet is told by its header's ports and addresses, read from a copy).
Per: port, flow, server, or all together. Step: 1 ms by default, at least 10 us. Statistic within a step for a length or a wait: mean or max.

**What the researcher writes** (data, checked like any answer): `{"name": "upwait", "event": "sent", "count": "wait", "within_step": "max",
"at": {"kind": ["up_long"]}, "per": "port", "step_ms": 1}`. **The ledger holds it in words** ("upwait: the longest wait of a packet in the
queue of each leaf port with a long cable, every 1 ms"), and the supervisor sees those words with every reading of it.

**Proof before trust**, shown as a harness fact under THE HARNESS'S CHECKS: each new record is first checked against a number already
known, chosen from its event and count: per-flow delivery summed = the series' goodput; queue lengths' largest by kind = the probe's
<kind>_qmax_kb; marks or drops summed by kind = the probe's <kind>_marked, the series' drops and ports.csv; pauses = ports.csv paused_us;
notices = the probe's server notices; a wait: packets sent = packets queued minus those still queued at the end, and the mean queue = the
arrival rate x the mean wait (Little's law) against the probe's qmean. A record that fails its proof is kept out, with the numbers.

**The program's part** (point 7 agreed): one generic listener in our copy of scratch/longcable, in the part that runs only while listening
(as --probe today), taking the orders as a file. Three hooks hold one callback each and are already in use (the mark hook, the forward hook,
the receiver's data-complete call): the listener shares them through one dispatcher. Proof that the program is unchanged when it does not
listen: stored simulations of s080 to s083 run again from their params.json give their stored files (compared as in section 2). Our own
copy only (~/rdma/ns3-rdma and the published rdma-sim/ folder), never Jakob's repository.

## 4. B: per-port columns in the probe

Each switch port gets, per probe step: its data queue (largest, KB), packets marked, time paused, and data sent (Gb/s). Ports are named by
role, the same names in the probe, in `ports` and in a listener: `L2>S1` (leaf 2's uplink to spine 1), `S1>L2`, `L2>h9` (to server 9),
`h9>L2`. In long-cable networks the role says the cable: the meanings list which uplinks are long. About 48 switch ports x 4 = 192 more
columns: **the probe's answer then names them by pattern** ("per port: <port>_qmax_kb, ... for the ports L0>S0 ... S3>L3"), so that it stays
under 6,000 characters; series asks for columns by name as today (at most 100 rows).

## 5. Limits and room

- Answers: 6,000 characters and 100 rows stay. Wide records are read by named columns.
- The menu and the records' meanings belong in the tools' text of the brief (today 4,858 characters, the probe's 2,308), not in the
  instructions. The instructions grow only by the measurement's new fields in the answer format (over, the listener's name: about 150 to
  300 characters, measured at stage C); 93 are left under 10,500, so item (f) comes before C (the operator: decision 8).

## 6. Stages, each with its check; a stop before every stage that changes what the agents read

**Stage 1 (now, on the branch `stage1`; merged after the picture's session or sessions; no agent text changes)**
- R1: probe() takes a record kept at the same or a finer step instead of running again; a picture's run keeps its probe.json beside its
  record (today deleted) so that the answer can be given whole.
- R2: one validator: the parts measure and an experiment's measurements check alike (the statistics, the ones that need a level, reading
  `of`) are one function; every refusal keeps its wording.
- R3: one list of statistics: schema.json's enum is written from tools.MEASURE_STATS (the same order); crossings, corr, lag and `with`,
  which nothing offers since 2026-11-22, leave loop.py and the page (no stored session used them).
- The wider check of section 2 (a twin for every listened simulation, the twin's files as the result, every file compared).
- Checks: checks/picture/rebuilt_requests.sh on s080 to s082 now and on s083 (and s084) when it has ended: every request and every ledger
  record the same, byte for byte (its stand-in simulator is taught the twin's folder and the picture's record); the file comparison on stored
  run folders (a changed path, name or wall_seconds passes; a changed byte in flows.csv fails); after s083 has ended (no simulation before):
  test_picture, and a new check of stage 1 on the tiny RDMA brief (every listened simulation has its twin; probe at 1 ms after a picture
  costs no run; at 10 us it runs again).

**Stage A + B (one session; A alone if B's check is not ready)**: what the researcher and the supervisor read changes: the tools' text names
the new records and their meanings; the readings may name flow_rate, flows, ports and the per-port probe columns. Checks: the new records
against their known numbers on stored runs (A: flow_rate summed = series goodput_gbps per row; flows = summary.json; ports = ports.csv),
B's columns against the probe's sums by kind, the program's proof of section 3, the texts' lengths, then the session.

**Stage C (after item (f))**: the listener and the one measurement. Checks: each menu entry's proof on stored settings, the program's
proof, a replay of the local model ordering listeners on stored states (how many orders it writes that pass), then the session.

## 7. The combined order (the operator, decision 6)

| step | picture scores 3 or more | picture scores under 3 |
|---|---|---|
| 0 | the picture's session or sessions | the same |
| 1 | stage 1 (no session) | stage 1 (no session) |
| 2 | A + B (session) | (b) what to look for (session) |
| 3 | (a) the supervisor gets the fixed settings' meanings (session) | A + B (session) |
| 4 | (c), (d), (f) and the unused tools (replays, no session) | (a) (session) |
| 5 | C (session) | (c), (d), (f) and the unused tools (replays) |
| 6 | (e) the old ledger shortened (replay, then session) | C (session) |
| 7 | (b) what to look for (session) | (e) (replay, then session) |

## 8. Model-written code later: what the administrator would set up

1. A sandbox this account can start: bubblewrap with an AppArmor profile that lets it make user namespaces, or a rootless container runtime.
2. A separate account for model code, with no access to ~/project, the keys or the home folder, its network blocked by a firewall rule.
3. A cgroup slice for that account with caps on CPU, memory, processes and disk, so that it cannot starve the shared machine.

## 9. Unsure

- Whether a packet keeps its identity from switch to switch in this simulator (decides waits across hops; first version: one port only).
- How much listening to every packet slows a run (a guess: 10 to 30 %).
- The exact columns of flows and ports, and whether whole-run totals (ports.csv) confuse an agent used to the measured part: each meaning
  will say its window.

## 10. Stage 1: built, checked, waiting to be merged (2026-12-12, 21:30)

Branch `stage1` (8393028), pushed, **not merged**: it is merged after the picture session or sessions.

- Every simulation run with the probe gets a plain twin. The plain run writes runs/<id>/, and its files are the result. The listened run
  writes runs/<id>/_listen/. Only probe.csv and probe.json are taken from it, and only if every other file is the same (summary.json and
  run_info.txt without folder paths, the run's name and wall_seconds). probe() re-runs use the same comparison.
- probe() runs nothing when the run already keeps a record at the step asked or a finer one: its own, or the picture's, which then
  becomes probe.csv with its probe.json. probes.jsonl says where the record came from. The picture run's probe.json is now kept
  (picture_probe.json).
- R2: measure and the measurements read `of` and the level statistics in one place. R3: the list of statistics is written into the
  answer format from tools.MEASURE_STATS; crossings, corr, lag and `with` left loop.py and the page.

Checks run (no model, no simulation):

| check | result |
|---|---|
| requests rebuilt with the stage-1 harness (checks/picture/rebuilt_requests.sh) | s080 58/58, s081 48/48, s082 59/59 byte for byte, ledgers identical; s083 so far 47/47 |
| answer formats of all 43 briefs (built_formats.py) | 43/43 byte for byte; negative control (the list reordered) fails as it should |
| measure and measurements, the same inputs to the old and the new harness (same_refusals.py) | 9,057 inputs, 0 different answers; one input the format cannot carry (a measurement with `with`, which schema.json forbids) is no longer refused |
| the every-file comparison on copies of two stored runs (same_files_check.py) | 14/14 cases (paths, name, wall_seconds ignored; one byte, a missing line, a missing or extra file caught; the listener's records ignored) |

Still to run, after s083 ends (they run simulations): test_picture.py; a tiny-brief session that shows every listened simulation has a
twin, a probe at 1 ms after the picture runs nothing, and one at 10 us runs again.

Cost: at most 4 simulations per experiment on long-cable-compare-3, so at most 8 at once with the twins, on 256 cores. A twin runs at
the same time as its simulation, so wall time does not change.

Found while building, for a later stage (it changes what the agents read): the refusal "measurements is a list of at most 8, each with
name, of, stat, t_from, t_to, level and with" still names `with`, which no format has.

### After s084 (2026-12-13): the two waiting checks, one fault found, stage 1 merged

- test_picture.py on the stage-1 harness: PASS. checks/stage1/twin_check.py: PASS (T1 to T6).
- The rebuild of s084 (the second picture session) with the stage-1 harness, which the plan asked for: **13 of 82 requests byte for
  byte**. From turn 2 on, the researcher asked probe(r001, every 0.005); the session's harness ran the simulation again at 5 ms (60
  samples); stage 1 answered from the picture's 1 ms record (300 samples). R1 as written ("a record kept at the same or a finer step is
  taken as it is") changes what the researcher reads in every session with the picture on whenever a coarser step is asked; s080 to
  s083 never asked one, so their rebuilds did not show it. A 5 ms record cannot be computed exactly from the 1 ms one (each column is a
  largest, a mean or a share over its own interval, written to 6 digits).
- Fixed on the branch (fbcf25a): a kept record answers only the step it was made at (the picture's 1 ms answers probe(run, 0.001), as
  planned); a coarser step runs again, as before. Then s084 82 of 82 and s083 66 of 66 byte for byte, ledgers identical; twin_check T4
  now checks that a coarser step starts one run and gives main's answer byte for byte.
- **Waits for the operator**: taking the finer record for a coarser step (the rest of decision 5). It changes what the researcher reads
  (more rows than asked, at the record's own step) and needs its own check; it can go with stage A + B, which changes the tools' text anyway.
- Merged into main with ideas after it (plans/2026-12-12-ideas-free-and-tracked.md). On the merged tree: s080 to s084 rebuilt byte for
  byte (58, 48, 59, 66, 82 requests; ledgers identical); test_picture, twin_check, test_no_rival and test_ideas pass; the page of every
  stored session the same as main's (85 sessions, 5,621 parts the same; the 4 that differ are the report pane and card of the two
  scratch sessions with the ideas on, which only the new page can show).

## 11. A + B: built on the branch `records` (2026-12-13, the operator's standing order: "Build A + B, run the checks, start its session")

The simulator's change is on its own branch `probe-ports` in ~/rdma/ns3-rdma (scratch/longcable/longcable.cc only); the harness, the page and
the checks on the branch `records` here. Behind one switch: `--records on` (loop.py; control.py `records`; the RDMA form's row "more records").

**What changes for the agents, with the switch on** (off: nothing, byte for byte):
- The tools' lines (in the BRIEF part of every request, not the instructions): 4,739 -> 9,106 characters. series names the records
  (record: series, probe, flow_rate, flows, ports; where) and their columns' meanings; measure takes over (time, flows, ports) and where;
  probe names each switch port's own columns.
- The instructions: one sentence after the measurement's fields (RECORDS_TEXT, 359 characters): long-cable-compare-3 as the next session
  starts (no rival, ideas, look-for): 10,014 -> 10,373 (limit 10,500). With a rival, 16 RDMA texts would go over 10,500 (10,669 / 10,766).
- The answer format: an experiment's measurement has over and where (both required), and stat may be sum (over items only).
- Answers: series(record=flow_rate | flows | ports, where), measure over the flows or the ports (min and max say which item:
  `"which": "flow4 (within a site, h4 to h0)"`), measure over the time combining the series and the flows' rates (and the probe when its
  rows have the same times; otherwise refused, naming the steps); the probe's answer names the ports' columns by their pattern and lists
  the 48 ports (it stays under 6,000 characters); an experiment's evidence line says which item after a min or max over items.

**Decisions I made myself, and why** (the standing order: "decide small open questions yourself and write down the decision and the reason"):
1. A switch, default off: the stored sessions then rebuild byte for byte, and the next session differs from s085 by this one change.
2. Ports named `L2_S1`, not `L2>S1`: `of` is read as arithmetic, where `>` would be a comparison. The same names in the probe and in ports.
3. `where` is a text (`kind=up_long; leaf=L2`), not an object: the answer format lists every property of an object, so a filter with free
   keys cannot be an object there; one text field can.
4. The program writes the ports' columns only with `--probePorts=1`, after all the others: without it probe.csv is byte for byte as
   before, which the proof shows (below).
5. A port's `_marked` is a count, not a share: the share needs a fifth column (the packets sent); the counts add up to probe.json's
   `marked_pkts`. A leaf's port to a server has no `_paused` (a server sends no pause, as the kind columns): 176 columns, not 192.
6. A port's `_gbps` is the data that left its queue (the plan: "data sent"); `leaf<j>_up_spine<k>_gbps` stays the data put on it. The check
   compares the two through the queue they imply.
7. flow_rate's last row (t = the run's end) is taken from flows.csv's delivered_bytes: goodput.csv's last sample is one step before it.
   With it the 16 rates add up to the series' goodput_gbps on every row (19,800 rows checked).
8. The rest of decision 5 goes with the switch: a kept record at the step asked or a finer one answers, at its own step, and must have
   the ports' columns (else the run is made again). Off: as stage 1 (the same step only).
9. With the switch on, an experiment's simulations run with the probe only when one of its measurements reads the probe (flows, ports
   and flow_rate need none). Off: as before (any measurement).
10. Each column's window is the program's: per flow, goodput, ideal and the largest gap over the measured part; packets sent and resent,
    the reorder depth, a gap's age and the go-backs over the whole run; per port everything over the whole run. Each meaning says so.
11. Statistics over items: min, max, mean, sum, p05, p50, p95 (the plan's list); over the time the 15 statistics stay (no sum).

**Sizes**: probe.csv at 10 us with the ports: about 2.5 to 3 times today's 16 MB (up to some 45 MB a file; GitHub's limit is 100 MB);
the picture's 1 ms record: some 500 KB instead of 169 KB.

**Checks** (no model):
- checks/records/program_proof.py: s080/r001, s081/r002, s082/r003, s083/r001, s084/r001, s085/r001 run again with the new program, plain,
  with --probe=0.001, and with --probePorts=1: every file as stored in all 18; the 1 ms probe byte for byte the stored picture probe
  (s083, s084); with the ports, 176 more columns and the 100 before them byte for byte. PASS. (A build of the program alone: 18 s.)
- checks/records/records_checks.py: A on 66 stored runs of s080 to s085 (flow rates = goodput per row; flows = summary.json's sums, by
  class, slowest_flow_frac, the largest gaps; ports = drops, the ports by kind, the long cables' headroom) and B on the 6 runs with the
  ports (the kinds' qmax and paused from their ports; marks over the measured part = probe.json; each uplink's implied queue). PASS.
- checks/records/test_records.py R1 to R7 (430 texts off byte for byte main's; on: the sentence once, over and where, the tools' lines;
  sizes; the start's refusals; the server; the tools on a copy of s084; the validator and when the probe runs; probe(r001, 0.005) answered
  from a kept 1 ms record with the ports, at its own step, 5,601 characters): PASS, 0 failed. (An answer that lists 48 ports is near the
  6,000 characters; a network with more switches would have its probe answer cut: noted, not needed for long-cable-compare-3.)
- checks/picture/rebuilt_requests.sh with this tree, every switch off: s080 58/58, s081 48/48, s082 59/59, s083 66/66, s084 82/82 requests
  byte for byte, ledgers identical.
- checks/records/ev_rc_form.py (the form's row, the flags sent, filled in from a session) and checks/look_for/ev_lf_form.py: PASS. The
  measurement cards of s084 and s044 the same on this page as on main's (51 lines, 27 cards; 19, 8).

**Next** (the standing order): when s085 has ended and is scored: merge, put the new program in place (build/scratch/longcable, the
other files of the build unchanged), publish rdma-sim/, restart the page, and start the session: s085's settings (long-cable-compare-3,
supervisor local, temperature 0.3, the picture, ideas, no rival, look-for) plus `records`. It is compared with s085 (one change).

### Merged and live, its session started (2026-12-13, 21:23)

- s085 scored first (2.5, with b 2.5; plans/2026-12-11-baseline-comparison.md).
- The simulator: `fixes` fast-forwarded to `probe-ports` (da63518) and built (18 s; only longcable.cc compiled, 50 lines added), pushed
  to its repository; rdma-sim/ refreshed from it (038733e). Checked on the new program before anything else moved: s085's r001 run again
  plain, with --probe=0.001, and with --probePorts=1: every file as stored, probe.csv's first 100 columns byte for byte the plain probe's
  and 176 port columns after them (program_proof.py PASS); records_checks.py on s085's 13 stored runs (3,900 rows of flow rates) and on
  six port runs, s080 to s085: PASS.
- `records` merged into main (03f5f1a, no conflict: 15 files); the stored requests of s085 rebuilt by the same harness (on the look and
  instruments branches, both made from `records`) with every switch as the session had it: 51 of 51 byte for byte, 0 of 421 ledger
  records differing (checks/picture/rebuilt_requests.sh).
- The page's server restarted (control.py has the field `records`).
- **s086 started 21:23**: long-cable-compare-3, s085's command line plus `--records on` (one change; compared with s085). Runner
  scratchpad records_session/run.sh in tmux `records`: committed at its start, every 15 minutes, and at its end.
