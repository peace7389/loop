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

(filled in as they come: the sandbox check, the program proof, the try.)
