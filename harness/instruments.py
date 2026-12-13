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
    if first == "port":
        names = [x["port"] for x in records.ports(d)]   # ports.csv's rows, the order the simulator numbers them
        for r in rows:
            r["port"] = names[int(float(r["port"]))] if int(float(r["port"])) < len(names) else r["port"]
    elif first == "flow":
        for r in rows:
            r["flow"] = f"flow{int(float(r['flow']))}"
    return rows, info
