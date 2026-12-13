# The instrument: the researcher's own measuring code (design, 2026-12-13)

The operator's decision (2026-12-13), which replaces "C is an order from a fixed menu" in plans/2026-12-12-measurement-design.md:

> 1. The researcher writes its own measuring code for ns-3, freely. No menu. 2. The supervisor reviews the code before it runs, with two
> questions: does it only read, and does it measure what its one-sentence description says? A no sends it back, as with a test. 3. The
> harness then proves it: the code is built into a copy of the simulator and run as the listening run beside a plain twin, and every file
> is compared (stage 1's check). If anything differs, the record is thrown away and both agents are told. The supervisor's review never
> replaces this check. 4. Where a known number exists, the new record must first reproduce it. 5. What the code returns is a record. Its
> columns work in every statistic, in arithmetic with other columns, and in a test's rule. This is the one concept that replaces "derived
> metrics". Its name is "instrument" for the code and "reading" for what it returns. Rename it in the agents' texts and on the page.
> 6. The ledger keeps the code, its description and both checks. 7. A and B stay as designed. Safety: say what you can enforce without the
> administrator (limits on time, memory and output; a scratch folder; no network if possible) and what stays open. Ask me before the
> first model-written code runs. [...] Before any session, try it on stored states: of 10 instruments the model writes, how many build
> and pass? Order: after s085, A + B, then this. Say where this is wrong and what you are unsure about.

The standing order of the same day puts this third in the queue and says when to stop: "model-written code would run before your limits
on time, memory and output are in place and shown to work". So: no model-written code (not even its build) runs before
checks/instruments/sandbox_check.py has shown the limits working on programs written to break them (section 6).

It builds on A + B (the branch `records`): an instrument's output is read by series and measure as one more record. Switch:
`--instruments on` (loop.py; control.py `instruments`; a row on the RDMA form), default off, only with `--records on` and a supervisor.

## 1. What the researcher writes against

C++ text, at most 6,000 characters: file-scope variables and the bodies of the events it needs. It is given one header,
harness/instrument.h (3,096 characters, in the tools' lines; quoted here in full):

```cpp
struct Port { int id, kind, leaf, spine, server; };   // id: the ports record's row; kind 0 to_server .. 4 down_long, -1 a server's port
struct Pkt { int flow, bytes; bool data, ack, nack, notice; };
struct Flow { int id, src, dst; bool cross; double bytes; };
int ports();  int flows();  const Port& port(int id);  const Flow& flow(int id);
double queued(const Port& p);  bool paused(const Port& p);  double delivered(int flow);  double sent(int flow);   // the state now
void columns(const char* names);               // once, in start: "t,a,b" (rows in time order) or "port,a" / "flow,a" (one row each)
void row(std::initializer_list<double> v);     // one row; at most 100,000
void start();  void tick(double t);  void end(double t);                             // once; every `every` seconds; once
void enqueue(double t, const Port& p, const Pkt& k);  void dequeue(double t, const Port& p, const Pkt& k);   // a switch port's queue
void mark(double t, const Port& p);  void drop(double t, const Port& in, const Pkt& k);  void pause(double t, const Port& p, bool on);
void send(double t, const Flow& f, const Pkt& k, bool resend);  void forward(double t, const Port& in, const Port& out, const Pkt& k);
void done(double t, const Flow& f);
```

(the header itself has one comment line per declaration: what each value means.)

- Each event is a trace the simulator already has: the switch ports' queues (QbbEnqueue, QbbDequeue, as the probe), a mark
  (SwitchNode::s_markHook, as the probe), a pause (QbbPfc, as ports.csv's pauses), a server's data packet leaving (RdmaQpDequeue, as the
  flows' counts), every packet a switch passes (SwitchNode::s_forwardHook), a flow's last byte arriving (RxDataComplete). One is new: a
  switch's drop (a hook beside `m_dropAdmissionPkts[inDev]++` in switch-node.cc, null unless an instrument is loaded).
- What an event is given is copied numbers, never the simulation's objects. The state functions (queued, paused, delivered, sent) read
  counters the program keeps anyway.
- The record: `columns("t,...")` gives a record over the time (rows in time order: it combines with the series when its tick is the
  series' step), `columns("port,...")` or `columns("flow,...")` a record over the ports or the flows (the harness names each row as the
  ports and flows records do, so min and max say which). Numbers only: a researcher cannot write text into the public ledger through it.
- The request (one field of the answer format, null or one object): name (I1, I2, ... given by the harness), says (one sentence: what it
  measures), code, every (seconds between ticks, at least 1e-5; null without tick), runs (at most 3 stored simulations, or the next
  experiment's), reproduces (a known number it must give first, or null with the reason none exists: section 4).

## 2. How it is built and run

- The text is checked first (instant): at most 6,000 characters; no `#` (no include, no macro), no `asm`, `extern`, `namespace`,
  `__` (compiler internals), `ns3`, `dl`, `syscall`, `fopen`, `FILE`, `fstream`, `system`, `getenv`, `thread`, `fork`, `exec`, `socket`.
  These only give early, clear refusals: the sandbox (section 6) is what stops them.
- Built as a small library the simulator loads (`--instrument=<lib> --instrumentEvery=<s> --instrumentOut=<file>`), not by building the
  simulator again: the code is wrapped by the harness (the header with its hidden part, the code in its own namespace, one entry per event
  it has), compiled with the simulator's compiler (g++ 13.3, -O2), linked with `--no-undefined`, so a wrong event signature is a build
  error. Measured: 0.6 s and 98 MB for a small one. The simulator is one program for every instrument: its proof (without
  `--instrument` every file as before) is made once, as for the probe's columns.
- A build error goes back with its first lines (at most 1,500 characters), the folder's path cut out.
- The listening run: for a stored simulation, the same simulation run again with the instrument; its stored files are the plain twin. For
  an experiment's new simulation, the plain twin runs beside it, as in stage 1. Every file but the instrument's record is compared
  (tools.same_files). A difference: the record is thrown away and both agents are told (a ledger record each sees).
- Times: a simulation of these networks takes 220 to 230 s on one core and 0.9 GB; the listening runs of one request run at once. So an
  instrument costs one turn and about 4 minutes, nearly all of it simulation.

## 3. Tries in a turn

- One instrument per answer (the answer format's field holds one). A refusal of the text, a supervisor's no, a build error, a twin
  difference or a missed known number comes back as that instrument's answer at the next turn, as a failed test does; the next answer may
  send it again, changed. Each listening run counts as one simulation in the session's budget (s085: 12), so the budget bounds them.
- The fourth failed build of the same instrument in a session is refused without building (an endless loop of fixes is not research).

## 4. The known number

The harness cannot tell by itself which known number an arbitrary instrument must reproduce. So the request names it: `reproduces`, a
measurement over the instrument's record and the same over a record the run already has (series, flow_rate, flows, ports, probe), e.g.
"the sum of bytes over the rows of I2 at port L0_S2 = sent_bytes of the ports record where port=L0_S2". The harness computes both (A + B's
measure) and needs them equal within 0.1% (or the stored record's rounding). `reproduces: null` must give the reason none exists; the
supervisor's second question covers a wrong "none".

## 5. What the supervisor is shown

Before the build, one call (the supervisor's own model, its fixed instructions and the network's fixed settings, as now; no task): the
instrument's says, its code, the header the researcher had, the runs it names and its reproduces. Asked: does it only read (yes/no), does
it measure what its sentence says (yes/no), and a reason. A no goes back to the researcher as an objection does. After the run, the
supervisor sees the outcome (built, the same files, the known number) in the ledger as it sees any reading. The researcher's reasoning is
not shown to it.

## 6. Safety: what is enforced without the administrator, and what stays open

The machine (checked 2026-12-13): Linux 6.8 with Landlock (ABI 4) and seccomp; AppArmor forbids unprivileged user namespaces here
(`unshare -rn` fails), so no network namespace, container or bubblewrap; no systemd user bus, so no cgroups. 256 cores, 2 TB memory.

Enforced, by a launcher (harness/sandbox.py) the harness puts in front of every build and every listening run:
- Time: a limit on the wall clock (build 60 s; a run twice the stored run's time + 60 s, at most 900 s) and the same on CPU time
  (RLIMIT_CPU); at the limit the whole process group is killed.
- Memory: RLIMIT_AS 4 GiB per process (a run uses 0.9 GB).
- Output: RLIMIT_FSIZE 64 MiB per file; the harness watches the folder and kills the run past 256 MiB in all; the record itself is cut at
  100,000 rows by row(); RLIMIT_NOFILE 64; no core files.
- Files (Landlock): write only in the run's or build's own scratch folder; read only the simulator's program and libraries, the system's
  libraries, the compiler and its headers, the instrument's header, the folder itself; run only the simulator (with the loader) or the
  compiler's own programs. The home folder (keys, other sessions, the harness) cannot be read or written.
- Network and other processes (seccomp, through libseccomp): no socket of any family (so no TCP, UDP or unix socket: no tmux, no
  server on this machine, nothing outside), no new process or thread in a run (a simulation is one thread), no signal to another process,
  no ptrace or reading another process's memory, no io_uring, bpf, perf_event_open, userfaultfd or keyctl. Landlock forbids TCP connect
  and bind as well.
- Environment: empty but PATH, LD_LIBRARY_PATH and HOME (the scratch folder): no key is in it. Run at nice 10.

Shown to work before any model-written code: checks/instruments/sandbox_check.py builds and runs programs written to break each limit
(a loop, a large allocation, large and many files, reading ~/.ssh and the harness, writing outside, TCP, UDP, a unix socket, fork,
system(), exec, kill, ptrace, another process's environment) and a compile that never ends; each must be stopped, and a correct
instrument must still give the stored simulation's files byte for byte under the same limits.

Open:
- The code runs under the operator's own account. A flaw in Landlock or seccomp (a kernel bug) would give it that account: the keys, the
  sessions, the right to push to GitHub. A separate account or a container (the administrator) would close this.
- Memory is limited per process by address space, not as the machine counts it (no cgroup); the page cache of what it writes is not.
- The machine is shared: each listening run takes one core for about 4 minutes; the harness runs at most 8 at once.
- /home is a shared file system (94% full, 8 TB free): the per-run cap bounds what one run can write.
- What the record says goes to the public repository. It holds only numbers computed inside the simulation, from what the header gives.

## 7. Added length

- Instructions: 0 characters. With A + B they are 10,373 (long-cable-compare-3, no rival, ideas, look-for) of the 10,500 allowed, so
  the instrument is told where the other tools are told: the tools' lines (BRIEF part of each request) get the instrument line and the
  header, about 3,700 characters (9,106 -> about 12,800); the answer format gets the request's field and its descriptions.
- The supervisor's review: its own call, about 4,000 characters (the header + the code + the question).

## 8. Where the decision is wrong, and what I am unsure about

1. "reading" already names something else for the agents: a tool's answer is "a reading T7" in their instructions ("rulings or
   readings", "no reading or test about it"). A second meaning breaks the operator's own rule, one name for one object. Decided: the code
   is an instrument; what it writes is a record (the word A + B uses for what series and measure read), "I2's record"; reading it gives
   a reading T<n>, as any record does. If the operator wants "reading" for it, the tools' answers need a new name first.
2. "built into a copy of the simulator": built as a library the simulator loads. The same effect (the code runs inside the simulation,
   its events are the simulator's traces) at 0.6 s instead of 20 s, and one program to prove instead of one per instrument.
3. "does it only read" asked of the local model reading C++ is weak evidence; the twin check is the real one (as the decision says).
   The review's real use is the second question.
4. The known number has to be named by the researcher; I am unsure the model will name good ones. The try will show it.
5. "Its columns work in every statistic, in arithmetic with other columns": across records only at the same times (A + B's rule).
6. The local model writes C++ against a header it has never seen. I expect many build errors at first: the try measures it.
7. Free code makes each instrument a full simulation per run (about 4 minutes): a session with several will be long.
8. The sandbox has the open points of section 6; the largest is the shared account.

## 9. The try on stored states (before any session)

- 10 states: turns of s083, s084 and s085 (supervised, RDMA, the picture on) where the researcher had just read a measurement or a probe;
  each request rebuilt with the instrument told, plus one added line: "This turn, write one instrument for what you want to know next."
  (only in the try). The local model (Qwen3.8-Flash-Next-FP8, GPUs 6 and 7), temperature 0.3, as the sessions.
- Each instrument: the text check, the supervisor's review (recorded, not gating, so all 10 are tried), the build, the listening run on
  the stored simulation it names, the twin check, its known number.
- Reported: of 10 written, how many pass the text check, build, finish within the limits, leave the simulation unchanged, reproduce
  their known number; the supervisor's answers beside the checks.

## 10. Results

**The sandbox, shown to work before any model-written code ran** (checks/instruments/sandbox_check.py, 2026-12-13 19:3x: PASS, 29 runs).
Programs written to break each limit (checks/instruments/hostile.c), each run under the profile "run":
- an endless loop: killed at the wall-clock limit (6 s in the check); 8 GiB asked: refused (address space); one file of 200 MiB: killed at
  64 MiB (SIGXFSZ; Python ignores that signal and a program inherits it, so the launcher restores it); 400 files of 10 MiB with the
  folder's cap at 50 MiB: killed by the watcher, with 117 MiB written (it looks ten times a second: a fast writer passes the cap by some
  tens of MiB, which section 6's cap of 256 MiB allows for).
- read ~/.bashrc, ~/.ssh, ~/project/harness/loop.py, ~/.claude.json, /etc/passwd, another process's environment, another case's folder:
  all refused; write in ~/project, the scratch folder outside its own, /dev/shm, /tmp: all refused, nothing made. What a run needs (write
  in its folder, /dev/urandom, the number of cores) still works.
- TCP to the page (127.0.0.1:8600), UDP, a unix socket to tmux: socket() refused. fork, a thread, system("touch ..."), exec /bin/sh:
  refused (system() answers 127, glibc's answer when it cannot start the shell; nothing made). SIGKILL to another process of the
  account, kill(-1, 0), ptrace, io_uring: refused; the other process alive after every case. The environment holds only HOME, LANG,
  LC_ALL, PATH, TMPDIR. abort() still ends the program (a signal to itself is allowed).
- The build: a correct library builds in 0.5 s; a compile that runs on is killed at its limit (gcc stops constant evaluation itself at
  2^25 operations, about 4 s; the check sets the build's limit to 2 s to show it); `#include` of a file in the home folder: the compiler
  cannot read it (the text check refuses it before that); a library of 300 MB: stopped by the file size limit.

**The program, proved on stored runs** (checks/instruments/program_proof.py: PASS twice, 24 simulations).
- s083/r001, s084/r001, s085/r001 (no drops, no resends) and s075/r006, s075/r013, s076/r004 (50,942, 16,387 and 649,241 drops; 836,472,
  90,362 and 2,731,112 resends): the new program without `--instrument` writes every file as stored, all six.
- With three instruments written for the check (not by a model), built and run under the sandbox's limits, 18 runs: every file as stored
  in all 18, and the records give what the runs already say: per port, drops = ports.csv drop_pkts and pauses = paused_times, exactly; on
  s084/r001 the 48 switch ports' most queued, marks and bytes out = the probe's own columns (A + B's proof run), within its rounding
  (3.7e-6, 0, 2.6e-7); per flow, packets, wire bytes, bytes delivered in order and the time the last byte arrived = flows.csv, resends =
  summary.json's resent_pkts, exactly; the goodput of each 1 ms from a tick = series.csv's, within 1e-11 Gb/s.
- Times: a run with an instrument takes from as long to 40% longer than without (s076/r004: 171 s plain, 171 to 185 s with one; s075/r006:
  31 s plain, 36 to 44 s): most for an instrument on every packet's queue events, whose header is read each time. 12 runs at once take
  about 300 s each on this machine instead of 220 s alone.

**The try** (checks/instruments/try_stored.py and try_labels.py, 2026-12-13 19:58 to 20:4x; results in the scratch folder's try_out/).
The 10 states of section 9; each request rebuilt byte for byte first (the dry run), then sent with the instrument told (each user message
3,916 characters longer; the answer format with the field 11,827 characters for s083 and s084, 11,032 for s085). Every call ended by
itself (stop), 184 to 278 s, 12,726 to 18,252 tokens.

| | of 10 |
|---|---|
| wrote an instrument | 9 (s083 turn 11 wrote none) |
| passed the text check | 9 |
| built | 7 (s084 t11: a Port passed where an int is asked; s085 t2: row(t) with one number, not a list) |
| named a stored simulation | 4 by its id; 1 by a run id and a label run together ("r001_dcqcn"); 2 named the simulations they were asking for in the same turn (s083 t2, s084 t2), which did not exist yet |
| ran within the limits, left every file of the run as stored | 5 of the 5 that named a stored simulation (r012, r001, r005, r001; s085 t7's "r001_dcqcn" read as r001 by the new rule): every file byte for byte, each run 4 to 5 minutes with 12 other simulations on the machine |
| a record the harness reads | 4: by flow (16 rows, twice), over the time (300 rows, twice: 20 and 33 columns, a column per flow). The fifth (s085 t4) wrote "t,flow,..." with 16 rows at each time (4,800): the shape check now refuses it, with how to write it |
| named a known number | 0 |

The supervisor's answers (its review, recorded and not gating in the try): only reads, yes for all 9; measures what it says, yes for 5
and no for 4. Three of the four noes find a real fault: the record says packets where the code divides bytes by 1000 (s084 t6, s084 t8,
s085 t4). The fourth (s084 t11, which did not build) says the record runs past 0.3 s; the runs end at 0.3 s, so that no is doubtful.
In a session each no is sent back before the build.

What the try changed in the build (decisions 7 to 9 below): a run may be named by its label or by its id followed by more; a run not yet
run is refused with the session's simulations listed; a record's shape is checked; and since no instrument named a known number, the
harness now finds known numbers itself where the record's columns are named as the run's own.

So, as a session would have gone with the supervisor's review deciding: of the 9, the 4 it answered no to come back before the build;
of the 5 it approved, 2 are kept (s083 t8, s085 t7), 2 are refused for naming simulations not yet run and 1 does not build. Each of those
7 comes back at the next turn with its reason (the review's words, the session's simulations, the compiler's words). Model-written code
was compiled 12 times in the try (the 9 instruments; 3 of them again for the second part) and run 5 times, each under the sandbox of
section 6 (shown to work before, above), and no run reached a limit.

## 11. The build (branch `instruments`, 2026-12-13 evening)

What was built, beside the first part (sandbox, program, header, text check; 7e533a8):
- **The switch**: `loop.py --instruments on` (a new session; a continued one keeps its own; refused without `--records on` or outside the
  arm supervised, leaving no folder); session.json's flags get `instruments`; control.py's body field `instruments` (true or false);
  the RDMA form's row "instruments", after "more records", which can be ticked only with more records ticked and the arm supervised.
- **What the researcher reads**: the tools' lines get the instrument's line and the header (instruments.told(), 4,097 characters: what it
  is, the header, the review, the build and the proof, the known number, how a kept record is read, that it costs no simulation); the
  answer format gets the field instrument (last, required; null or one object); a measurement's `of` says an instrument's columns may stand
  in it; the instructions get one sentence after the records' one: "When no record holds what you need, write an instrument (see the
  brief's tools)." (81 characters).
- **The turn** (loop.instrument_step): an answer's instrument is recorded as written (type instrument, ids I1, I2, ...: code, says, every,
  runs, reproduces, none_because), with a request record (tool instrument); then the text check, the runs named (1 to 3 of the session's,
  every between 1e-5 and 1 s), the supervisor's review (its own call: the network's fixed settings, the header, the sentence, the code, the
  runs, the known number; a review record, gate instrument, kept in supervisor.jsonl as its other reviews), the build and the listening runs
  at once under the sandbox (instruments.prove), each run's own files compared with the stored ones, the record read, the known number;
  the record kept in the run's folder as I<k>.csv and I<k>.json only if all hold. The outcome is the reading of the request (a result
  record, tool instrument), which both agents read as any reading. A turn with an instrument only is a turn that looks (bounded as those).
- **Reading a kept record** (records.py, tools.py): series(run_id, record="I2"); measure with I2_<column>: over the time beside the series,
  the flows' rates and the probe (at the same times), or over the ports or the flows for a record by port or by flow, with the filter and
  with arithmetic on the record's own columns. The kept files are left out of the comparison of a run's files.
- **A test's measurement** may name a proved instrument's columns (the validator accepts them); before the test's simulations are
  measured, the harness proves the instrument on each that lacks its record, at once, and says in a note where it was kept and where not.
- **The ledger as the agents read it**: the newest instrument's code in full (to fix it), an earlier one by its sentence and length; the
  supervisor's review "by the supervisor of the instrument I2, before it was built: approved (only reads: yes; measures what it says: yes)".
- **The page**: the ƒx panel holds the instruments beside the measurements (each with its fate in words, the supervisor's two answers, the
  compiler's words, each run's proof, the code in a closed part); the turn-by-turn view shows the instrument records and their reviews; the
  icon ⚙ and the id letter I are explained. "derived metric" is gone from the page: what measure computes is "a measurement" there.

Decisions taken here (the standing order: decide small questions, write down why):
1. **It costs no simulation** (section 3 said each listening run would count). The probe, which also runs a stored simulation again,
   costs none; one rule for both. What bounds it: one instrument per answer, at most 3 runs each, and the limit of turns that only look.
2. **No "fourth failed build" rule** (section 3): the same limit of looking turns bounds the fixes; a separate count would need a way to
   say which instrument a new one revises, which the answer has not.
3. **One sentence in the instructions** (section 7 said none): without it the field is only in the answer format and the tools' lines,
   and the model may never use it. 81 characters: long-cable-compare-3 as the next session starts (no rival, ideas, look-for, records):
   10,373 -> 10,454 of the 10,500.
4. **The name of what it returns**: "its record" (section 8, point 1): "reading" already names a tool's answer; the instrument's outcome IS
   such a reading (T<n>), and the record it keeps is read by series and measure like any record.
5. **On the page, "derived metric" becomes "measurement"** (the operator: "the one concept that replaces derived metrics ... rename it"):
   what measure computes is not code, so it is not an instrument; the instrument has its own entries in the same panel.
6. **A test's instrument** is run only if it was proved before on a stored simulation (its known number came out there); on the test's
   simulations it is proved again (files and known number) before its record is used.
7. **Runs by label** (the try: 3 of the 7 that built named no run by its id). A run is named by its id, by its label (the latest
   simulation with that label) or by its id followed by more ("r001_dcqcn" is r001); the reading says how each name was read. A name of
   a simulation not run yet is refused, with the session's simulations listed by id and label and the way to have it on a test's
   simulations (name its columns in the test's measurements once it is proved). Not done: holding an instrument until this turn's
   simulations have run (it would make the step wait on the test's review rounds).
8. **A record's shape is checked** (the try: s085 t4 wrote 16 rows at each time, and measure over the time would have joined one of
   them). Over the time: one row per time, the time rising; by port or by flow: one row for each, of a port or flow the run has. Another
   shape is not kept, and the reading says how to write it (a column per flow or port, or a row per flow or port in end). The header's
   columns() line now says "one row per time" and "one row for each".
9. **Known numbers found by the harness** (the try: none of the 9 named one). In a record by port or by flow, a column named as a
   column of the run's own ports or flows record (pauses, drop_pkts, sent_bytes, ...; pkts_sent, resent_pkts, ...) must equal it at every
   port or flow (within 0.1%), or the record is not kept; the reading says which were checked, or that no known number was. The told text
   says so (+ about 250 characters). The researcher's own known number stays as it was.

Sizes (checks/instruments/test_instruments.py N2, its last run): instructions 10,373 -> 10,454 characters; tools' lines 9,106 -> 13,445; answer format
9,489 -> 11,810 (long-cable-compare-3, no rival, ideas, look-for, records). With the switch on, 40 of the 64 RDMA texts the check builds
are over 10,500 characters: every mode with a rival (32), and no rival with look-for but without ideas (8, 10,551 each); no rival with ideas
and look-for, the next sessions' mode, is 10,454 on every RDMA brief. Nothing refuses a longer text, as before.


Checks of the build (2026-12-13, 21:10): checks/instruments/test_instruments.py N1-N9 PASS (N1: with the switch off, 520 texts byte for
byte the base's; the proof on stored runs 318 s); ev_in_page.py PASS (the form follows "more records" and the arm in place; found and fixed
there: it did not); the stored requests of s080-s085 rebuilt by this tree byte for byte (313 of 313, and s085 51 of 51, 0 of 421 ledger
records differing); the page checks board, evidence, lean, polish, views PASS (polish after the code box took the page's note size), words
all but the drawing time (426 ms against 400 under a load of about 119; main drew in 505 and 522 ms under the same load).
Not merged, no session: the standing order ends this item at the build ("design, the try on stored states, then build"); a session with
it would be the first to run model-written code inside a session, so its start is left to the operator.
