# How numbers get from a simulation to the agents, and the researcher's own listener: review and plan (2026-12-12)

The operator, 2026-12-12: "Review an idea and write a plan. Change no code. Do not disturb s083; reading files is fine now, but use the model
only after it ends." Nothing was changed and no model was asked. Counts are from the ledgers of s080 to s082 and of s083 up to its turn 6
(s083 still running). One measurement was made: one compile of the simulator's program into a scratch file (one core, lowest priority).

## Part 1. The structure we already have

### 1.1 The map: every way a number goes from a simulation to an agent or to the page

What the RDMA program writes for each run (scratch/longcable/longcable.cc, header): metrics.json, series.csv, goodput.csv, flows.csv,
flows.txt, ports.csv, summary.json, run_info.txt, topology.txt; with --probe also probe.csv and probe.json. The harness writes params.json,
runs/index.json, and with the picture on, keeps the probe record as picture_probe.csv.

| # | path | what it records or reads | who uses it | used in s080-s083 | overlaps with |
|---|---|---|---|---|---|
| 1 | metrics.json -> the simulation record -> the evidence line | one number per measure over the measured part (from 100 ms), filtered to the brief's outputs (tools.shown) | both agents (every request), checks, report check, page | every simulation (46 fresh) | #2, #9, runs/index.json |
| 2 | tool `metrics` | metrics.json, the same filter | researcher | 1 (s082) | #1, word for word |
| 3 | series.csv | all flows / within a site / between sites goodput, sent, drops (running total), pauses, max queue; one row per series step | tools series and measure, picture, page charts | every run | #6 (same columns per class), #8 |
| 4 | tool `series` | rows of series.csv or probe.csv (at most 100, window, columns) | researcher | 10 (0 on the probe) | #5 (both read the same records) |
| 5 | tool `measure` | one statistic of a column or arithmetic, over a window, from series.csv or probe.csv | researcher | 82 (52 on the series, 29 on the probe, 1 error) | #7 (same code, defined twice), #4 |
| 6 | probe.csv / probe.json via tool `probe` | the same simulation run again with trace sinks that only listen: per kind of port queue max/mean, marks, pauses; per leaf data by cable and uplink; per server marked arrivals, notices, data in. Kept only if metrics.json and series.csv are byte for byte those of the first run | researcher (then series/measure on it), experiment measurements | 22 probe runs (s080 6, s081 5, s082 6, s083 5 so far) | #8 (the same record, made again) |
| 7 | the experiment's `measurements` | name, of, stat, window, level: evaluated by tools.measure on each of the experiment's simulations; forces a probe run when the probe is missing | researcher defines, harness evaluates, both agents read the values | 11 (s080 3, s082 6, s083 2) | #5: one thing (a statistic of a record) defined in two places, validated by two functions (loop.measurement_problem, tools.measure) |
| 8 | the picture (--picture on) | from series.csv (goodput by class, 25 ms means from 0 ms; drops before/after 100 ms), picture_probe.csv (longest queue by kind before/after 100 ms), summary.json per_flow (each flow's share and largest gap) | both agents, under each simulation's line | every fresh run of s083 | #6: picture_probe.csv is the probe record at 1 ms; #3/#5: its goodput numbers are fixed readings of series.csv |
| 9 | the statistics' list | mean ... first_time_below (15) | tools.MEASURE_STATS (with words), schema.json (the enum the agent reads), viewer/evidence_meas.js MEAS_STAT (words for the page), loop.measurement_problem (checks) | - | the same list in four places |
| 10 | tools `list_runs`, `describe_system`, `grep_trace` | runs/index.json (params + metrics), the brief, flowmon.xml (the RDMA program writes none: "not available") | researcher | 0 | list_runs = #1; describe_system = the brief every request holds; grep_trace answers nothing on RDMA |
| 11 | goodput.csv, flows.csv, ports.csv, summary.json (beyond per_flow), run_info.txt | each flow's in-order bytes every 100 us (3,000 rows x 16 flows); per flow paths, delays, bytes, finish, gaps; per link end bytes, pauses, drops, headroom; derived values | the page (summary.json: evidence_panels.js, evidence_system.js); the picture (per_flow); no agent | - | not reachable by any tool (after-baseline list item 6) |
| 12 | ledger records | `simulation` (params, metrics, picture; hidden from the agents' text), `evidence` (one line per simulation, shown), `request`/`result` (each tool call; shown as readings), `check` (each decision rule's values), `note` (harness messages, refusals) | both agents through render() / _measured / _looked; the page | s080-s082: 57 simulation, 27 evidence, 103 request/result, 32 check, 48 note | simulation and evidence hold each simulation's numbers twice; runs/index.json a third time |

Who reads what, in one line: the researcher reads #1 always, #4 #5 #6 #2 when it asks, #7's values and #8 under each line; the supervisor
reads #1, every reading (#4 #5 #6 results; the operator's decision of 2026-11-22), #7's values and #8 for the simulations at hand.

### 1.2 Where two of them do the same job (checked)

1. **The picture's probe and the researcher's probe are the same record, made twice.** In s083, probe.csv of r001, r002 and r007 is byte
   for byte picture_probe.csv: the researcher's three probe calls each ran a full simulation again (median simulation 207 s in s080-s083) to
   make a file that was already there. The picture keeps its record apart by design ("probe.csv stays the researcher's, made when it asks
   for one", harness/picture.py).
2. **measure and the experiment's measurements** define one thing twice: a statistic of a record over a window. The computation is already
   one (tools.measure); the definitions and their checks are two (loop.measurement_problem against tools.measure's own refusals).
3. **The statistics' list is in four places** (#9). Your description says "the same statistics written twice, in harness/tools.py and in
   viewer/evidence_meas.js": the page computes no statistic, it holds their words. And three statistics removed long ago, crossings, corr
   and lag, are still named in the page and in loop.measurement_problem, with an argument `with` that tools.measure no longer takes (dead
   code: the schema never offers them, so no request reaches it).
4. **metrics, list_runs and describe_system** give what every request already holds; grep_trace has nothing to read on RDMA. Used once in
   four sessions, all together.
5. **A simulation's numbers are kept three times** (simulation record, evidence record, runs/index.json). This is the ledger format; see 1.4.

### 1.3 The structure: confirmed, with one change

Two concepts are enough, and the candidate is right with one widening:

- **RECORD**: a table one run wrote down. Rows by time (series, the probe, goodput.csv) or rows by item (a flow: flows.csv, summary.json
  per_flow; a port: ports.csv). A record is made once per run and kept by one name: by the simulation itself, or by a listening run that is
  checked to change nothing. The series, the probe and a researcher's listener are three cases of it.
- **READING**: a view of a record. Rows (series), one statistic over a window (measure; an experiment's measurement is a reading declared in
  advance and taken on each of its simulations), and the picture's fixed views (a reading the harness takes of every run). metrics.json is
  the simulator's own fixed reading.

The widening: rows by item, not only over time. Without it per-flow and per-port data (#11), which the program already writes, has no place.

Under this structure:

| change | kind | what the agents would read | check |
|---|---|---|---|
| R1. One probe record per run and step: probe(run, every) returns the record the picture already kept when the step is the same, instead of running the simulation again | merge | the same answer text, byte for byte; minutes saved per call | rebuilt_requests.sh on s083 (requests and ledger the same) |
| R2. One definition of a reading: measure and measurements share one validator | merge (code) | the same, if every refusal keeps its wording | rebuilt_requests.sh on s080-s083, test_stage5 |
| R3. One list of statistics (tools.MEASURE_STATS); schema.json's enum written from it in the same order; crossings, corr, lag and `with` removed from loop.py and the page | remove | the same (the enum is byte for byte the same) | rebuilt_requests.sh; ev_page on a measurement |
| R4. The tools metrics, list_runs, describe_system, grep_trace no longer told to an RDMA session (the code stays for two-host briefs, which have flowmon.xml) | remove | about 320 characters fewer in every reply | its own check: a replay on stored requests (item (f) of the agreed order) |
| R5. per-flow and per-port records (#11) opened to series and measure as records by item | add | a new record name in the tools' text | its own session |
| R6. The listener (Part 2) as a third way to make a record | add | see Part 2 | its own session |

Nothing is renamed that an agent reads ("probe", "measure", "series" stay). picture_probe.csv could be renamed probe.csv under R1; that
is a file name only. R1 to R3 change no text an agent reads; R4 to R6 do.

### 1.4 Earlier decisions this touches

- 2026-11-18: the researcher may ask for measurements the simulator did not record, and may not change what a simulation gives (Part 2
  extends it; R1 keeps it).
- 2026-11-22: the supervisor is given every reading (unchanged); the page shows the measurements the researcher makes up (R3 touches the
  page's words for them).
- 2026-12-01: per-flow path delays for the agents (my record of it: the code hides every per-flow file from them, after-baseline item 6; R5).
- 2026-12-03: the agents get the brief's outputs only (tools.shown, Claude chat's finding c), the probe for RDMA, tool answers cut at 6,000
  characters and series at 100 rows (R5 must keep these).
- 2026-12-08: the instructions' limit of 10,500 characters. The researcher's are at 10,407: 93 left. Part 2's text does not fit without (f).
- 2026-12-10: the ledger format of 12-10 (stages 1 to 5) declined. Nothing here changes a ledger record; the threefold keeping of a
  simulation's numbers (1.2 item 5) stays.
- 2026-12-11: the picture's decisions (the supervisor sees only the simulations at hand; the longest queue split at 100 ms). R1 changes
  where its record is kept, not what it shows. Whether "probe.csv stays the researcher's" was your decision or the build's, I could not find.
- 2026-12-12: the agreed order (a) to (f); nothing before the picture's session or sessions; Part 2 after (a) to (f).
- Unclear origin: the program's own header says flows.csv is "for a person, never for the harness's AI". R5 would undo that if it was a
  decision.

### 1.5 Redundant structure outside measurements (for a later decision, not planned here)

- Each simulation's numbers in three places: the simulation record, the evidence record, runs/index.json.
- The final report in three places: the ledger's report record, report.json, session.json's report.
- Each answer in three places: the ledger records, answers.jsonl, calls.jsonl's answer.
- Each thinking in two places: drafts.jsonl and calls.jsonl's reasoning; live_call.json repeats the last call.
- Each probe run in two places: probes.jsonl and the probe request's result record.
- Each simulation's seconds in two places: checks/operator.jsonl and the run's result.
- Three page files read series.csv each on its own (evidence_panels.js, evidence_tiles.js, evidence_chain.js).

## Part 2. The researcher's own listener

**a. Feasible?** Yes. The program is ours (scratch/longcable), built against Jakob's ns-3.43 libraries; a listener can be compiled with it.
Events it could attach to: the port's trace sources (QbbEnqueue, QbbDequeue, QbbDrop, QbbPfc, PhyTxBegin/End, PhyRxBegin/End, MacTx/MacRx,
RdmaQpDequeue, TxRxQbb), the driver's QpComplete, and periodic samples that read counters the cards keep (as the probe reads the sender's
notices and the receiver's marked arrivals). Three hooks are single slots the program already uses (SwitchNode::s_markHook, s_forwardHook,
the receiver's RxDataComplete): a listener needs a fan-out there. **SwitchNode::s_dropHook must never be offered: it returns whether a packet
is dropped.** Build: one compile of longcable.cc took 12.9 s and 613 MB (one core, -O3); linking is about a second. It runs on this machine
(CPU only). A listening run is a whole simulation again: median 207 s, up to 271 s.

**b. Is comparing metrics.json and series.csv enough?** No.
- Every run writes seven more files. Per-flow and per-port results (flows.csv, ports.csv, goodput.csv, summary.json) can differ while the
  two compared files, which are sums, stay the same. Compare every file the program writes, except the listener's own, byte for byte.
- This gap exists today: with the picture on, every run's stored files come from the run with the probe, and only metrics.json and
  series.csv are compared with the run without it. summary.json, whose per-flow shares the picture shows, is not compared.
- A listener compiled into the program makes a new binary. -O3 may then inline and order the program's own floating-point work differently:
  a difference that is the compiler's, not the listener's. A listener built apart (a shared library the program loads) avoids that.
- Equal files show nothing changed in this run, not that the code only reads: a write that matters only under other settings would not
  show. So the check must be made on every run the listener is used for, as the probe's is. It rests on the program being deterministic:
  22 of 22 probe runs in s080-s083 (to 21:05) gave the same result.

**c. The smallest shape.** Not code. The researcher writes a listener as data: an event from a fixed menu (a packet queued, dequeued,
marked, dropped or paused at a port; data delivered to a flow; a notice received), a filter (port kind, leaf, spine, flow, server), what to
count (packets, bytes, the queue's length, the time between two events of one packet), per what (port, flow, server) and a step in ms. One
generic listener, written once by a person in C++, does every such count. The researcher's part is JSON, like an experiment's measurements.
Model-written C++ is the larger shape; it cannot be held to "only reads" by the language (any pointer can be written), only by the check of b.

**d. Known numbers to check a new record against.**
- each flow over time: the sum over flows = the series' goodput x step; each flow's total = flows.csv delivered_bytes; goodput.csv already
  has each flow's in-order bytes every 100 us.
- each port's queue over time: the largest over the ports of a kind = the probe's <kind>_qmax_kb at the same step.
- each port's marks, drops, pauses: summed by kind = the probe's <kind>_marked; drops = the series' drops and ports.csv drop_pkts; pauses =
  ports.csv paused_us and the metrics' paused fractions.
- each server's notices and marked arrivals: the probe's server<i>_notices and server<i>_marked.
- a quantity with no known total (a delay between two events): packets dequeued = packets queued - those still queued at the end; the mean
  queue = the arrival rate x the mean delay (Little's law) against the probe's qmean.
Your step 3 is right; the harness can pick the check from the event and the count.

**e. Running model-written code safely here.** No root; unprivileged user namespaces are refused (AppArmor, `unshare -rn` fails); no bwrap,
firejail or apptainer; this account is not in the docker group. Available: Landlock ABI 4 (kernel 6.8: a process can make the whole file
system read-only except its own folder, and forbid TCP connect and bind; UDP and local sockets need a seccomp filter set by the launcher),
rlimits (CPU time, memory, file size, no core), the timeout and the cut of output the harness has today. The compile step reads files too
(#include) and must run under the same limits. With shape c (data, not code) none of this is needed: the program is ours and the spec is
checked like any answer.

**f. The supervisor.** Shown the listener in words (event, filter, count, per, step), the proof check as a harness fact under THE HARNESS'S
CHECKS ("reproduces the series' goodput to 0.0 %"), that every file came out the same, and the readings. Asked nothing new: Consistent (does
the record measure what the rule needs) and Honest (could the test fail) already cover it.

**g. Costs.** One try: a listening run (median 207 s), plus about 15 s of build for code (0 for data), plus the proof check (seconds).
Tries: as probe calls, at most two a turn. Instructions: about 1,200 to 1,800 characters for the menu and the rules; they do not fit the
93 characters left under 10,500 without item (f) (about 2,000).

**h. Can the local model write this?** For data: likely. In s080-s083 it made 82 measure requests with one error (a column not recorded)
and defined 11 measurements, all accepted. For C++: no evidence; it never wrote code in a session, and its thinking already ran to its limit
in 16 of 35 replies. Testable after s083 by a replay: stored states, the menu, ask for listeners, count how many pass the proof check.

**i. The cheaper way.** Cheaper still than a person extending the probe: the program already writes each flow over time (goodput.csv) and
per flow and per port totals (flows.csv, ports.csv, summary.json), and no agent can read them (R5). Opening them costs no simulator change
and no run. Per port over time needs a person to add per-port columns to the probe once (it already has each leaf's uplinks). Researcher
code that reads finished files is then not needed: measure's arithmetic covers what the baselines asked. This gives most of the gain: the
baselines' misses (the start-up cut, the drops before 100 ms, the climb) are all in the series and the picture; what is missing for "which
flows lose, and when" is per-flow and per-port data, which this provides.

**j. Where the listener sits.** It makes a RECORD (a third case beside the series and the probe), by a listening run with the probe's check;
the same READINGs (series, measure, an experiment's measurements) read it. In shape c the probe itself is one fixed listener spec, so probe
and listener become one tool.

## Recommendation

Do the cheaper way first, and keep the listener for later as data, not code.
1. Now (after the picture's session or sessions; code only, every stored request byte for byte the same, checked with
   checks/picture/rebuilt_requests.sh): R1 (one probe record), R2 (one validator), R3 (one list of statistics, the dead ones removed), and
   the probe's check widened from two files to every file the program writes.
2. In the agreed order: R4 with item (f).
3. After (a) to (f): R5 (per-flow and per-port records for the agents), then a person's per-port probe columns, each with its own session.
4. Only if sessions then show the researcher asking for something no record holds: the listener of c (a JSON spec over a fixed menu, one
   generic listener in the program, the proof check of d), tried first by a replay of the local model. Not model-written C++: this machine
   has no sandbox without the administrator, and C++ cannot be held to "only reads".

**Where your description is off:** the page holds the statistics' words, not a second computation (1.2 item 3); the probe's check covers 2 of
the 9 files every run writes; with the picture on, a run's stored files come from the listened run, so "the first run always from the frozen
simulator" is already not true there; three of the "events already announced" are single slots in use, and one decides drops.

**What I am unsure of:** whether "probe.csv stays the researcher's" was your decision (R1 depends on it); whether the program stays byte for
byte deterministic when a listener is loaded as a library (likely, untested); whether Landlock plus a seccomp filter would hold model C++
(not built, not tested); how well the local model writes either shape (no test yet: model use waits for s083's end); and whether flows.csv
was kept from the AI by your decision (R5).
