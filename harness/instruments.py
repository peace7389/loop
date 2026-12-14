"""The instrument (2026-12-13, plans/2026-12-13-instruments-design.md): the researcher's own measuring code for the RDMA simulator.
Its text is checked (check_text), wrapped (source: instrument_prelude.h, the text inside namespace instr, one extern "C" entry per event
it has), built as a library under the sandbox's build limits (build), and loaded by the simulator (--instrument) under the run limits
(run). What it writes is a record: instrument.csv, with instrument.json (rows, cut, error, events). read_record names its rows as the
ports and flows records do."""
import csv, io, json, os, re, time
from pathlib import Path
import rdma, records, sandbox

HERE = Path(__file__).resolve().parent
PRELUDE = HERE / "instrument_prelude.h"
HEADER = HERE / "instrument.h"
MAX_CHARS = 6000
EVENTS = {   # each event: the extern "C" entry's parameters, and its call of the researcher's function
    "start": ("", "instr::start()"),
    "tick": ("double t", "instr::tick(t)"),
    "enqueue": ("double t, const instr::Port* p, const instr::Pkt* k", "instr::enqueue(t, *p, *k)"),
    "dequeue": ("double t, const instr::Port* p, const instr::Pkt* k", "instr::dequeue(t, *p, *k)"),
    "mark": ("double t, const instr::Port* p", "instr::mark(t, *p)"),
    "drop": ("double t, const instr::Port* p, const instr::Pkt* k", "instr::drop(t, *p, *k)"),
    "pause": ("double t, const instr::Port* p, int on", "instr::pause(t, *p, on != 0)"),
    "send": ("double t, const instr::Flow* f, const instr::Pkt* k, int resend", "instr::send(t, *f, *k, resend != 0)"),
    "forward": ("double t, const instr::Port* a, const instr::Port* b, const instr::Pkt* k", "instr::forward(t, *a, *b, *k)"),
    "done": ("double t, const instr::Flow* f", "instr::done(t, *f)"),
    "end": ("double t", "instr::end(t)"),
}
# Words the text may not have, with the reason given back. They give an early, clear refusal; the sandbox is what stops them.
FORBIDDEN = [
    (r"__\w*|\w*__\w*", "names with two underscores (the compiler's own)"),
    (r"asm|extern|_Pragma|reinterpret_cast|volatile", "{w}: only plain C++ over what the header gives"),
    (r"namespace", "namespace (only `using namespace std;` is allowed)"),
    (r"ns3|dlopen|dlsym|dlvsym|syscall|mmap|munmap|mprotect|ptrace", "{w}: no names from the simulator or the system"),
    (r"FILE|fopen|freopen|fdopen|open|openat|fstream|ofstream|ifstream|fprintf|fwrite|fputs|fputc|printf|puts|putchar|cout|cerr|clog|"
     r"write|read|remove|rename|unlink|tmpfile", "{w}: no files and no output but row()"),
    (r"system|popen|fork|vfork|execl|execlp|execle|execv|execvp|execve|execvpe|spawn|posix_spawn|thread|jthread|async|pthread_create|"
     r"socket|connect|bind|getenv|setenv|putenv|signal|raise|kill|sigaction", "{w}: no processes, threads, network, environment or signals"),
    (r"exit|_Exit|quick_exit|abort|terminate|at_quick_exit|atexit|longjmp|setjmp", "{w}: an instrument may not end the simulation"),
]


def code_only(text):
    """The text with its comments removed and its string and character literals emptied (the words a check looks at)."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            out.append(" ")
            i = n if j < 0 else j + 2
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            out.append(c + c)
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def check_text(text):
    """None when the text may be built; otherwise why not, in a sentence (with the line)."""
    if not isinstance(text, str) or not text.strip():
        return "code is empty"
    if len(text) > MAX_CHARS:
        return f"code has {len(text):,} characters; at most {MAX_CHARS:,}"
    if "\\\n" in text:
        return "a line may not end in a backslash"
    if "??=" in text or "??/" in text:
        return "no trigraphs (??=, ??/)"
    plain = code_only(text)
    for k, line in enumerate(plain.split("\n"), 1):
        s = line.lstrip()
        if s.startswith("#") or s.startswith("%:"):
            return f"line {k}: no preprocessor lines (#include, #define): the header gives everything there is"
    words = re.sub(r"\busing\s+namespace\s+std\s*;", " ", plain)
    for pat, why in FORBIDDEN:
        m = re.search(rf"\b(?:{pat})\b", words)
        if m:
            k = words[:m.start()].count("\n") + 1
            return f"line {k}: " + why.format(w=m.group(0))
    if not re.search(r"\bvoid\s+(?:" + "|".join(EVENTS) + r")\s*\(", words):
        return "it has none of the events (start, tick, enqueue, dequeue, mark, drop, pause, send, forward, done, end)"
    if not re.search(r"\bcolumns\s*\(", words):
        return "it never calls columns(): a record needs its columns, in start"
    return None


def events_of(text):
    """The events the text writes (or declares: a declared one it does not write fails at the build)."""
    return [e for e in EVENTS if re.search(rf"\bvoid\s+{e}\s*\(", code_only(text))]


def source(text):
    """The whole file the build compiles: the prelude, the text in namespace instr (its line numbers its own), the entries."""
    entries = "".join(f'void instr_{e}({EVENTS[e][0]})\n{{\n    try {{ {EVENTS[e][1]}; }}\n'
                      f'    catch (...) {{ instr::api_->fail("{e}() threw an exception"); }}\n}}\n' for e in events_of(text))
    return (PRELUDE.read_text() + '\nnamespace instr\n{\n#line 1 "instrument.cc"\n' + text + '\n}\n#line 1 "harness"\n'
            'extern "C"\n{\nvoid instr_init(const instr::Api* a) { instr::api_ = a; }\n' + entries + "}\n")


GXX = "/usr/bin/x86_64-linux-gnu-g++-13"
BUILD_READ = ["/usr/include", "/usr/lib/gcc/x86_64-linux-gnu/13", "/usr/libexec/gcc"]
BUILD_EXEC = [GXX, "/usr/libexec/gcc/x86_64-linux-gnu/13", "/usr/bin/x86_64-linux-gnu-as", "/usr/bin/x86_64-linux-gnu-ld.bfd"]
BUILD_S = 60
ERROR_CHARS = 1500


def build_errors(out, folder):
    """The compiler's answer cut for the researcher: its folder's path out, the lines about the researcher's text first."""
    text = out.replace(str(folder) + "/", "").replace(str(folder), "")
    lines = [l for l in text.splitlines() if l.strip()]
    mine = [l for l in lines if l.startswith("instrument.cc:")]
    keep = (mine or lines)[:12]
    said = "\n".join(keep)
    return said[:ERROR_CHARS] + (" ..." if len(said) > ERROR_CHARS else "")


def build(text, folder):
    """(the library's path, None) or (None, why not). The folder is the build's own scratch folder."""
    why = check_text(text)
    if why:
        return None, why
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "i.cc").write_text(source(text))
    log = folder.parent / f"{folder.name}.build.txt"
    with open(log, "w") as out:
        rc, stopped = sandbox.run("build", folder, [GXX, "-std=c++20", "-O2", "-fPIC", "-shared", "-Wl,--no-undefined", "-fmax-errors=5",
                                                     "-o", "instrument.so", "i.cc"], BUILD_S, nofile=256, reads=BUILD_READ, execs=BUILD_EXEC,
                                  stdout=out, stderr=out)
    said = log.read_text(errors="replace")
    if stopped:
        return None, f"the build was stopped at its limit ({'time: ' + str(BUILD_S) + ' s' if stopped == 'time' else 'output'})"
    if rc != 0 or not (folder / "instrument.so").exists():
        m = re.search(r"undefined reference to `instr::(\w+)\(", said)
        if m and m.group(1) in EVENTS:
            return None, f"{m.group(1)} is declared but not written as the header has it (its parameters exactly as there)"
        return None, "the build failed:\n" + build_errors(said, folder)
    return folder / "instrument.so", None


RUN_MEM = 4 << 30
RUN_FILE = 64 << 20
RUN_FOLDER = 256 << 20


def run(params, lib, every, out, bin_path=None, lib_dir=None, time_s=900):
    """The simulation with these settings into folder out (created), with the instrument; the sandbox's run limits. Returns
    (exit code, what stopped it: None, "time" or "output", seconds). Its own output goes beside the folder (out.log)."""
    out = Path(out)
    out.mkdir(parents=True)
    bin_path, lib_dir = Path(bin_path or rdma.BIN), Path(lib_dir or rdma.LIB)
    cmd = [str(bin_path)] + rdma.command(params, out)[1:] + [f"--instrument={lib}"] + ([f"--instrumentEvery={every}"] if every else [])
    t0 = time.time()
    with open(out.parent / f"{out.name}.log", "w") as log:
        rc, stopped = sandbox.run("run", out, cmd, time_s, mem_b=RUN_MEM, fsize_b=RUN_FILE, folder_cap=RUN_FOLDER,
                                  reads=[str(lib_dir), str(Path(lib).parent)], execs=[str(bin_path)], ld_path=str(lib_dir), stdout=log, stderr=log)
    return rc, stopped, round(time.time() - t0, 1)


def read_record(run_dir):
    """The instrument's record of a run: (rows as dicts with names, the summary) or (None, why not). A port's or a flow's row is named as
    the ports and flows records name it (L0_S2, flow4)."""
    d = Path(run_dir)
    try:
        info = json.loads((d / "instrument.json").read_text())
    except (OSError, ValueError):
        return None, "the simulation wrote no instrument.json: it did not end"
    if info.get("error"):
        return None, f"the instrument misused its record: {info['error']}"
    if not (d / "instrument.csv").exists() or info.get("columns", -1) < 0:
        return None, "the instrument never called columns()"
    rows = list(csv.DictReader(io.StringIO((d / "instrument.csv").read_text())))
    first = (rows[0].keys() if rows else next(csv.reader(io.StringIO((d / "instrument.csv").read_text())), ["t"]))
    first = list(first)[0] if first else "t"
    # its shape (the try, 2026-12-13: a record "t,flow,..." with 16 rows at each time, which a reading over the time would join one row of)
    if first in ("port", "flow"):
        n = len(records.ports(d)) if first == "port" else len(records.flows(d))
        ids = [int(float(r[first])) for r in rows]
        bad = next((i for i in ids if not 0 <= i < n), None)
        if bad is not None:
            return None, f"its record names {first} {bad}, which the run does not have ({first} 0 to {n - 1})"
        twice = next((i for k, i in enumerate(ids) if i in ids[:k]), None)
        if twice is not None:
            return None, f"its record has two rows for {first} {twice}: a record by {first} has one row for each {first}"
    else:
        ts = [float(r[first]) for r in rows]
        k = next((k for k in range(1, len(ts)) if ts[k] <= ts[k - 1]), None)
        if k is not None:
            return None, (f"its record has more than one row at the time {ts[k - 1]:g} (its rows {k} and {k + 1}): a record over the time has one row per "
                          "time; give each flow or port a column of its own (f0, f1, ...), or write a row per flow or port in end")
    if first == "port":
        names = [x["port"] for x in records.ports(d)]   # ports.csv's rows, the order the simulator numbers them
        for r in rows:
            r["port"] = names[int(float(r["port"]))]
    elif first == "flow":
        for r in rows:
            r["flow"] = f"flow{int(float(r['flow']))}"
    return rows, info


def keep(listened, run_dir, name, meta):
    """Keep a proved record in the run's own folder: <name>.csv (the program's record, a port's or a flow's row named as read_record names
    it) and <name>.json (meta: what was checked). Returns the number of rows."""
    rows, info = read_record(listened)
    head = next(csv.reader(io.StringIO((Path(listened) / "instrument.csv").read_text())))
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(head)
    for r in rows:
        w.writerow([r[c] for c in head])
    (Path(run_dir) / f"{name}.csv").write_text(out.getvalue())
    (Path(run_dir) / f"{name}.json").write_text(json.dumps({**meta, "rows": len(rows), "cut": info.get("cut"), "events": info.get("events")}, indent=1))
    return len(rows)


def same_named(run_dir, rows):
    """The known numbers the harness finds itself (2026-12-13, after the try: no instrument of the model named one): in a record by port or by
    flow, each column named as a number of the run's own ports or flows record (pauses, drop_pkts, sent_bytes; pkts_sent, resent_pkts, ...)
    must equal it at every item (within 0.1%, at least 1e-6). Returns [{column, items, worst, ok}] (empty: no such column)."""
    if not rows:
        return []
    first = list(rows[0].keys())[0]
    if first not in ("port", "flow"):
        return []
    rec = first + "s"
    own = {it[first]: it for it in records.items(run_dir, rec)}
    out = []
    for c in [k for k in rows[0].keys() if k in records.numeric_columns(rec)]:
        worst, n = None, 0
        for r in rows:
            it = own.get(r[first])
            if it is None or it.get(c) is None:
                continue
            a, b = float(r[c]), float(it[c])
            n += 1
            if abs(a - b) > max(1e-6, 1e-3 * max(abs(a), abs(b))) and (worst is None or abs(a - b) > abs(worst[1] - worst[2])):
                worst = (r[first], a, b)
        out.append({"column": c, "items": n, "ok": worst is None and n > 0, "worst": worst})
    return out


# ------------------------------------------------------------------------------------------------ the proof, in a session
PROVE_AT_ONCE = 8   # the most listening runs of instruments at once (a shared machine: each takes one core for minutes)
RUN_MOST_S = 900    # a listening run's time limit at most; twice the stored run's own time + 60 s below that


def time_limit(run_dir):
    """A listening run's time limit: twice what the run took when it ran + 60 s, at most RUN_MOST_S."""
    try:
        took = float(json.loads((Path(run_dir) / "summary.json").read_text()).get("wall_seconds") or 0)
    except (OSError, ValueError):
        took = 0
    return int(min(RUN_MOST_S, 2 * took + 60)) if took else RUN_MOST_S


def prove(name, code, every, reproduces, run_dirs, same_files, work=None, bin_path=None, lib_dir=None, built=None):
    """An instrument proved on simulations that have run: built (unless built gives the library), each run's simulation again with it at once
    under the sandbox, its files compared with the run's own (same_files(plain, listened)), its record read, its known number computed; kept in
    the run's folder as <name>.csv and .json only if all of that holds. work: a scratch folder (made and removed here if None).
    Returns {"build": "ok" or the errors, "runs": [{run, exit, stopped, seconds, unchanged, rows, columns, known, kept, why}]}."""
    import shutil, tempfile
    from concurrent.futures import ThreadPoolExecutor
    own = work is None
    work = Path(work or tempfile.mkdtemp(prefix=f"instr_{name}_"))
    try:
        lib = built
        if lib is None:
            lib, why = build(code, work / "build")
            if not lib:
                return {"build": why, "runs": []}

        def one(d):
            d = Path(d)
            out = work / d.name
            got = {"run": d.name}
            try:
                rc, stopped, secs = run(json.loads((d / "params.json").read_text()), lib, every, out, bin_path=bin_path, lib_dir=lib_dir, time_s=time_limit(d))
            except Exception as e:   # the harness's own failure, said as such
                return {**got, "kept": False, "why": f"the harness could not start the run ({type(e).__name__})"}
            got.update(exit=rc, stopped=stopped, seconds=secs)
            if stopped or rc != 0:
                said = (work / f"{d.name}.log").read_text(errors="replace").strip().splitlines() if (work / f"{d.name}.log").is_file() else []
                last = [l[:300] for l in said if l.strip()][-3:]
                return {**got, "kept": False, "why": ({"time": f"stopped at its time limit ({time_limit(d)} s)", "output": "stopped: it wrote more than its folder may hold"}.get(stopped)
                                                     or (f"the simulation ended with exit {rc}" + (f": {' | '.join(last)}" if last else "")))}
            got["unchanged"] = bool(same_files(d, out))
            if not got["unchanged"]:
                return {**got, "kept": False, "why": "the simulation's own files did not come out as stored: the instrument changed the simulation, and its record is thrown away"}
            rows, info = read_record(out)
            if rows is None:
                return {**got, "kept": False, "why": info}
            got.update(rows=len(rows), columns=list(rows[0].keys()) if rows else next(csv.reader(io.StringIO((out / "instrument.csv").read_text()))), cut=info.get("cut"))
            if reproduces:
                ok, mine, theirs, why = known_number(d, rows, reproduces)
                got["known"] = {"ok": ok, "its": mine, "known": theirs, "why": why}
                if not ok:
                    return {**got, "kept": False, "why": "its record did not give the known number: " + (why or f"{mine} against {theirs}")}
            named = same_named(d, rows)   # its columns named as the run's own numbers: known numbers too
            if named:
                got["same_named"] = named
                bad = [x for x in named if not x["ok"]]
                if bad:
                    w = bad[0]
                    return {**got, "kept": False, "why": f"its column {w['column']} is named as the run's own {w['column']} but differs from it"
                                                         + (f" (at {w['worst'][0]}: {w['worst'][1]:.6g} against {w['worst'][2]:.6g})" if w["worst"] else " (no item to compare)")}
            keep(out, d, name, {"name": name, "every": every, "reproduces": reproduces, "known": got.get("known"), "same_named": got.get("same_named"), "unchanged": True, "seconds": secs})
            return {**got, "kept": True}

        with ThreadPoolExecutor(min(PROVE_AT_ONCE, max(1, len(run_dirs)))) as ex:
            res = list(ex.map(one, run_dirs))
        return {"build": "ok", "runs": res}
    finally:
        if own:
            shutil.rmtree(work, ignore_errors=True)


def proof_said(name, says, got):
    """The proof as the agents read it (the instrument's reading)."""
    if got.get("text"):
        return f"{name} was refused before it was built: {got['text']}"
    if got.get("review") and got["review"].get("decision") == "sent_back":
        return f"{name} was sent back by the supervisor ({got['review'].get('id')}) and was not built: {got['review'].get('because')}"
    if got.get("refused"):
        return f"{name} was not run: {got['refused']}"
    if got.get("build") != "ok":
        return f"{name} did not build. The compiler said:\n{got.get('build')}"
    lines = [f"{name} built" + (f", the supervisor's review {got['review']['id']}: approved" if got.get("review") else "") + "."
             + (" Runs named by their label: " + ", ".join(f"{k} is {v}" for k, v in got["as"].items()) + "." if got.get("as") else "")]
    for r in got.get("runs") or []:
        if r.get("kept"):
            lines.append(f"{r['run']}: simulated again with it in {r.get('seconds')} s; the simulation's own files came out byte for byte as stored; its record: "
                         f"{r.get('rows')} rows, columns {', '.join(r.get('columns') or [])}" + (f" (cut at {r['cut']} rows)" if r.get("cut") else "")
                         + (f"; the known number: {r['known']['its']} against {r['known']['known']}, reproduced" if r.get("known") else "")
                         + (f"; its columns named as the run's own ({', '.join(x['column'] for x in r['same_named'])}) equal them at every {('port' if r['columns'][0] == 'port' else 'flow')}" if r.get("same_named") else "")
                         + ("" if r.get("known") or r.get("same_named") else "; no known number was checked") + ". Kept.")
        else:
            lines.append(f"{r['run']}: {r.get('why')}. Nothing kept.")
    if any(r.get("kept") for r in got.get("runs") or []):
        lines.append(f"Read it with series(run_id, record=\"{name}\") and with measure: its columns as {name}_<column>, over the time (beside the series) or, "
                     f"for a record by port or by flow, over the ports or the flows; also in a test's measurements, where the harness runs it on the test's simulations.")
    return "\n".join(lines)


# ------------------------------------------------------------------------------------------------ what the agents are told
# B7 of s088's review (--instrument-example on; the operator, 2026-12-14): in s088's turn 2 the researcher was unsure whether an instrument belongs
# to an experiment, judged it complex and never came back to it. With the switch on, the tool's line says plainly what the field is, and ends with
# one short worked example (checks/after_s088/test_b7.py passes its code through check_text).
PLAIN_START = ("Your own measuring code, in the answer's own field instrument (null when you write none), apart from any experiment: it names 1 to 3 "
               "stored simulations by their run ids, each is run again with it listening, and it costs no simulation of the budget. ")
EXAMPLE_CODE = ("std::map<int, double> b;\n"
                "void start() { columns(\"flow,long_bytes\"); }\n"
                "void forward(double t, const Port& in, const Port& out, const Pkt& k) { if (out.kind == 2 && k.data && k.flow >= 0) b[k.flow] += k.bytes; }\n"
                "void end(double t) { for (int f = 0; f < flows(); f++) row({(double) f, b[f]}); }\n")
EXAMPLE = (" An example, the data bytes of each flow sent up the long cables in r011: says \"data bytes of each flow sent up the long cables\", runs "
           "[\"r011\"], every null, reproduces null, none_because \"no record of the run counts a flow's bytes on the long cables\", code:\n" + EXAMPLE_CODE
           + "Its record is then read as I1_long_bytes, over the flows.")


def told(plain=False):
    """The tool's line (the BRIEF's tools, beside series and measure): what an instrument is, the header, what happens to it. plain: B7's words
    and example (--instrument-example on)."""
    return ((PLAIN_START if plain else "Your own measuring code, run inside the simulator while a stored simulation runs again: the answer's field instrument (null when you "
            "write none). ") + "C++ written against this header, which is all there is:\n" + HEADER.read_text() +
            "Before it runs, the supervisor reads it: does it only read, and does it measure what its sentence (says) says? A no comes back to you. "
            "Then it is built (an error comes back at the next turn) and each run named is simulated again with it (about 4 minutes): the run's own "
            "files must come out byte for byte as stored, or its record is thrown away. Where its record can give a number the run already has "
            "(series, flow_rate, flows, ports), name it in reproduces: the record must give that number first. In a record by port or by flow, a "
            "column named as a number of the ports or flows record (pauses, drop_pkts, sent_bytes; pkts_sent, resent_pkts, ...) is checked the same "
            "way: it must equal the run's own at every port or flow." + READ_TOLD + (EXAMPLE if plain else ""))


READ_TOLD = (" A record kept is read as the others: series(run_id, record=\"I1\"), and measure with its columns as I1_<column> (over the time; over "
             "the ports or the flows for a record by port or by flow), also in a test's measurements (the harness then runs it on the test's "
             "simulations first). It costs no simulation.")


STATS = ("min", "max", "mean", "sum", "p05", "p50", "p95", "last")
KNOWN = ("series", "flow_rate", "flows", "ports")


def format_part():
    """The answer format's field instrument."""
    stat = {"type": "string", "enum": list(STATS)}
    side = {"type": "object", "additionalProperties": False, "required": ["record", "of", "stat", "where"],
            "properties": {"record": {"type": "string", "enum": list(KNOWN)},
                           "of": {"type": "string", "description": "arithmetic over that record's columns"}, "stat": stat,
                           "where": {"type": ["string", "null"], "description": "flows or ports only, as measure's where: ports by kind, leaf, spine, server (one port: kind=up_long; leaf=L0; spine=S2), flows by class, leaf, server; null: all"}}}
    rep = {"type": "object", "additionalProperties": False, "required": ["of", "stat", "where", "equals"],
           "properties": {"of": {"type": "string", "description": "arithmetic over the instrument's own columns"}, "stat": stat,
                          "where": {"type": ["string", "null"], "description": "its rows to keep, by name: port=L0_S2 or flow=flow4 (several: commas); null: all"},
                          "equals": side}}
    return {"anyOf": [{"type": "null"}, {"type": "object", "additionalProperties": False,
                                          "required": ["says", "code", "every", "runs", "reproduces", "none_because"],
                                          "properties": {"says": {"type": "string", "description": "one sentence: what its record measures"},
                                                         "code": {"type": "string", "description": "the C++, against the header in the tool instrument's line"},
                                                         "every": {"type": ["number", "null"], "description": "seconds between two ticks (at least 0.00001); null without tick"},
                                                         "runs": {"type": "array", "items": {"type": "string"}, "description": "1 to 3 stored simulations to run it on, by their run ids (r001: each simulation's line shows it) or labels (the latest simulation with that label)"},
                                                         "reproduces": {"anyOf": [{"type": "null"}, rep], "description": "null, or a number the run already has that its record must give first: of and stat over its rows equal to of and stat over a record the run has"},
                                                         "none_because": {"type": ["string", "null"], "description": "with reproduces null: why no number the run has fits, in one sentence; else null"}}}],
            "description": "null, or your own measuring code (the tool instrument)"}


# ------------------------------------------------------------------------------------------------ the known number
def _stat(xs, stat):
    if not xs:
        return None
    if stat == "last":
        return xs[-1]
    s = sorted(xs)
    n = len(s)
    pct = lambda q: s[min(n - 1, max(0, round(q * (n - 1))))]
    return {"min": s[0], "max": s[-1], "mean": sum(s) / n, "sum": sum(s), "p05": pct(0.05), "p50": pct(0.5), "p95": pct(0.95)}[stat]


def _value(rows, of, stat):
    """A statistic of an arithmetic over the rows' columns (A + B's rules: + - * /, abs, min, max, numbers, column names)."""
    import ast
    try:
        tree = ast.parse(str(of), mode="eval")
    except SyntaxError:
        return None, f"{of!r} is not arithmetic"
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} - {"abs", "min", "max"}
    cols = set(rows[0]) if rows else set()
    if not names <= cols:
        return None, f"{', '.join(sorted(names - cols))}: not a column (the columns: {', '.join(sorted(cols))})"
    funcs = {"abs": abs, "min": min, "max": max}

    def val(n, r):
        if isinstance(n, ast.Expression):
            return val(n.body, r)
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            return float(n.value)
        if isinstance(n, ast.Name):
            x = r.get(n.id)
            try:
                return float(x)
            except (TypeError, ValueError):
                return float("nan")
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -val(n.operand, r)
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            a, b = val(n.left, r), val(n.right, r)
            return a + b if isinstance(n.op, ast.Add) else a - b if isinstance(n.op, ast.Sub) else a * b if isinstance(n.op, ast.Mult) else (a / b if b else float("nan"))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in funcs and n.args:
            return funcs[n.func.id](*[val(a, r) for a in n.args])
        raise ValueError("only + - * /, abs, min, max, numbers and column names")
    try:
        xs = [x for x in (val(tree, r) for r in rows) if x == x]
    except ValueError as e:
        return None, str(e)
    v = _stat(xs, stat)
    return (v, None) if v is not None else (None, f"{of} has no value on any row kept")


def known_number(run_dir, rows, rep):
    """Whether the instrument's record gives the number the run already has: (ok, its value, the known value, why not)."""
    if not isinstance(rep, dict) or rep.get("stat") not in STATS or not isinstance(rep.get("equals"), dict):
        return False, None, None, "reproduces is not of, stat, where and equals"
    first = next(iter(rows[0])) if rows else "t"
    mine = rows
    if rep.get("where"):
        k, _, v = str(rep["where"]).partition("=")
        if k.strip() != first or first == "t":
            return False, None, None, f"where names the instrument's rows by {first}= (a record over the time keeps them all)"
        keep = {x.strip() for x in v.split(",")}
        mine = [r for r in rows if r.get(first) in keep]
        if not mine:
            return False, None, None, f"no row of the instrument's record is {rep['where']}"
    a, why = _value(mine, rep.get("of"), rep["stat"])
    if why:
        return False, None, None, "its record: " + why
    eq = rep["equals"]
    rec = eq.get("record")
    if rec not in KNOWN or eq.get("stat") not in STATS:
        return False, a, None, "equals names a record of series, flow_rate, flows or ports and a statistic"
    if rec in ("series", "flow_rate"):
        tr = records.time_record(run_dir, rec)
        if not tr:
            return False, a, None, f"the run has no {rec}"
        cols, data = tr
        known_rows = [dict(zip(cols, r)) for r in data]
    else:
        flt, bad = records.parse_where(eq.get("where"), rec)
        if bad:
            return False, a, None, "equals: " + bad
        known_rows = [it for it in records.items(run_dir, rec) if records.keep(rec, it, flt)]
    b, why = _value(known_rows, eq.get("of"), eq["stat"])
    if why:
        return False, a, None, f"the {rec} record: " + why
    ok = abs(a - b) <= max(1e-6, 1e-3 * max(abs(a), abs(b)))
    return ok, a, b, None if ok else f"its record gives {a:.6g}, the run's {rec} gives {b:.6g}"
