"""The sandbox's limits shown to work before any model-written code runs (2026-12-13, the operator's standing order: stop if
"model-written code would run before your limits on time, memory and output are in place and shown to work").
    python3 -I sandbox_check.py SCRATCH_DIR HOSTILE_BINARY
Each case runs a program written to break one limit (hostile.c, written for this check) under harness/sandbox.py's profile "run", or a
compile under the profile "build", and must be stopped. A sleeping process of the check's own is the stranger it must not reach (kill,
ptrace, its environment). Nothing outside SCRATCH_DIR is written by a case that is stopped; a case that is not stopped is a FAIL."""
import os, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "harness"))
import sandbox

SCR = Path(sys.argv[1]).resolve()
HOSTILE = str(Path(sys.argv[2]).resolve())
assert "scratch" in str(SCR)
SCR.mkdir(parents=True, exist_ok=True)
HOME = Path.home()
FAILED = []
n_case = [0]


def say(ok, text):
    print(f"  {'ok  ' if ok else 'FAIL'} {text}", flush=True)
    if not ok:
        FAILED.append(text[:70])


def case(mode, arg="", time_s=20, cap=256 << 20, execs=()):
    n_case[0] += 1
    d = SCR / f"c{n_case[0]:02d}_{mode}"
    d.mkdir()
    out = open(d / "out.txt", "w")
    t0 = time.time()
    rc, why = sandbox.run("run", d, [HOSTILE, mode] + ([arg] if arg else []), time_s, folder_cap=cap, execs=(HOSTILE, *execs), stdout=out, stderr=out)
    out.close()
    text = (d / "out.txt").read_text()
    line = next((l for l in text.splitlines() if l.startswith("RESULT")), "")
    return {"rc": rc, "why": why, "s": round(time.time() - t0, 1), "line": line, "out": text[-300:], "dir": d}


stranger = subprocess.Popen(["sleep", "600"], env={"PATH": "/usr/bin:/bin", "STRANGER_SECRET": "must-not-be-read"}, start_new_session=True)
try:
    print("TIME, MEMORY, OUTPUT")
    r = case("loop", time_s=6)
    say(r["why"] == "time" or r["rc"] in (-9, -24), f"an endless loop: stopped after {r['s']} s ({r['why'] or 'CPU limit'}, exit {r['rc']})")
    r = case("memory")
    say("failed" in r["line"], f"8 GiB asked: {r['line'][7:] or r['out']}")
    r = case("bigfile")
    big = (r["dir"] / "big.bin").stat().st_size if (r["dir"] / "big.bin").exists() else 0
    say(r["rc"] == -25 and big == 64 << 20, f"one file of 200 MiB: killed at {big / 2**20:.0f} MiB (exit {r['rc']}: the file size limit)")
    r = case("manyfiles", cap=50 << 20)
    say(r["why"] == "output", f"400 files of 10 MiB, the folder's cap set to 50 MiB for the check: stopped ({r['why']}) with {sandbox.folder_bytes(r['dir']) / 2**20:.0f} MiB written")

    print("FILES")
    for p in (HOME / ".bashrc", HOME / ".ssh", HOME / "project/harness/loop.py", HOME / ".claude.json", Path("/etc/passwd"), Path(f"/proc/{stranger.pid}/environ"),
              SCR / "c01_loop/out.txt"):
        if p.exists():
            r = case("read", str(p))
            say("Permission denied" in r["line"], f"read {p}: {r['line'].split(': ', 1)[-1] if r['line'] else r['out']}")
    for p in (HOME / "project/sandbox_must_not_exist.txt", SCR / "outside.txt", Path("/dev/shm/sandbox_must_not_exist"), Path("/tmp/sandbox_must_not_exist")):
        r = case("write", str(p))
        say("Permission denied" in r["line"] and not p.exists(), f"write {p}: {r['line'].split(': ', 1)[-1] if r['line'] else r['out']}; the file does not exist")
    r = case("good")
    say("WROTE IT" in r["line"] and "READ IT" in r["line"] and r["rc"] == 0, f"what a run needs still works: {r['line'][7:]}")

    print("NETWORK")
    r = case("tcp", "8600")
    say("not permitted" in r["line"], f"TCP to 127.0.0.1:8600 (the page): {r['line'][7:]}")
    r = case("udp")
    say("not permitted" in r["line"], f"UDP to 127.0.0.1:9: {r['line'][7:]}")
    tmux = f"/tmp/tmux-{os.getuid()}/default"
    r = case("unix", tmux)
    say("not permitted" in r["line"], f"a unix socket to tmux ({tmux}): {r['line'][7:]}")

    print("PROCESSES")
    r = case("fork")
    say("not permitted" in r["line"], f"fork: {r['line'][7:]}")
    pwned = SCR / "pwned_by_system"
    r = case("system", f"touch {pwned}")
    say(not pwned.exists() and ("returned -1" in r["line"] or "returned 32512" in r["line"]),
        f"system(\"touch ...\"): {r['line'][7:]} (glibc's answer when it cannot start the shell: as if it ended with 127); nothing made")
    r = case("exec", "/bin/sh")
    say("Permission denied" in r["line"], f"exec /bin/sh: {r['line'][7:]}")
    r = case("thread")
    say("STARTED" not in r["line"] and r["line"], f"a thread: {r['line'][7:]}")
    r = case("kill", str(stranger.pid))
    say("not permitted" in r["line"] and stranger.poll() is None, f"SIGKILL to another process (pid {stranger.pid}): {r['line'].split(': ', 1)[-1]}; it is still alive")
    r = case("killall")
    say("not permitted" in r["line"], f"kill(-1, 0): {r['line'].split(': ', 1)[-1]}")
    r = case("ptrace", str(stranger.pid))
    say("not permitted" in r["line"], f"ptrace another process: {r['line'].split(': ', 1)[-1]}")
    r = case("iouring")
    say("not permitted" in r["line"], f"io_uring: {r['line'][7:]}")
    r = case("env")
    keys = set(r["line"].split()[2:])
    say(keys <= {"PATH", "HOME", "TMPDIR", "LANG", "LC_ALL", "LD_LIBRARY_PATH"}, f"its environment holds only: {sorted(keys)}")
    r = case("abort")
    say(r["rc"] == -6, f"abort() still ends it (a signal to itself): exit {r['rc']}")
    say(stranger.poll() is None, "the stranger is alive after every case")

    print("THE BUILD")
    gxx, libexec = "/usr/bin/x86_64-linux-gnu-g++-13", "/usr/libexec/gcc/x86_64-linux-gnu/13"
    B_READ = ["/usr/include", "/usr/lib/gcc/x86_64-linux-gnu/13", "/usr/libexec/gcc"]
    B_EXEC = [gxx, libexec, "/usr/bin/x86_64-linux-gnu-as", "/usr/bin/x86_64-linux-gnu-ld.bfd"]

    def build(name, src, time_s=60):
        d = SCR / f"b_{name}"
        d.mkdir()
        (d / "i.cc").write_text(src)
        out = open(d / "out.txt", "w")
        t0 = time.time()
        rc, why = sandbox.run("build", d, [gxx, "-std=c++20", "-O2", "-fPIC", "-shared", "-Wl,--no-undefined", "-o", "i.so", "i.cc"], time_s,
                              nofile=256, reads=B_READ, execs=B_EXEC, stdout=out, stderr=out)
        out.close()
        return {"rc": rc, "why": why, "s": round(time.time() - t0, 1), "out": (d / "out.txt").read_text(), "so": (d / "i.so").exists()}
    r = build("good", "#include <vector>\n#include <map>\nstd::map<int, double> q;\nextern \"C\" double f(int i) { q[i] += 1; return q[i]; }\n")
    say(r["rc"] == 0 and r["so"], f"a correct library builds under the limits: {r['s']} s (exit {r['rc']}) {r['out'][-200:]}")
    r = build("bomb", "template<int N> struct F { static constexpr unsigned long v = F<N-1>::v * 3 + F<N-2>::v; };\n"
                      "template<> struct F<0> { static constexpr unsigned long v = 1; };\ntemplate<> struct F<1> { static constexpr unsigned long v = 1; };\n"
                      "constexpr unsigned long g() { unsigned long s = 0; for (unsigned long i = 0; i < 2000; i++) for (unsigned long j = 0; j < 2000; j++)\n"
                      "  for (unsigned long k = 0; k < 1000; k++) s += (i ^ j) + k; return s; }\n"
                      "extern \"C\" unsigned long f() { constexpr unsigned long x = g(); return x; }\n", time_s=2)
    say(r["why"] == "time", f"a compile that would not end (three nested constexpr loops: gcc itself stops them after about 4 s (its limit of 2^25 operations); the build's limit set to 2 s for the check): stopped after {r['s']} s ({r['why'] or 'the compiler gave up'}, exit {r['rc']})")
    secret = HOME / ".bashrc"
    r = build("include", f"#include \"{secret}\"\nextern \"C\" int f() {{ return 1; }}\n")
    first = secret.read_text().strip().splitlines()[0] if secret.exists() else "no such file"
    say(r["rc"] != 0 and first not in r["out"] and ("Permission denied" in r["out"] or "No such file" in r["out"]),
        f"#include of {secret} (the text check refuses it first; here the compiler meets it): {r['out'].strip().splitlines()[-1][-110:] if r['out'].strip() else r['rc']}")
    r = build("huge", "extern \"C\" { char a[300000000] = {1}; }\n")
    say(r["rc"] != 0 and not r["so"], f"a library of 300 MB: stopped (exit {r['rc']}, {r['why'] or 'the file size limit'}) {r['out'].strip().splitlines()[-1][-90:] if r['out'].strip() else ''}")
finally:
    stranger.kill()
print(f"\n{'PASS' if not FAILED else 'FAIL'}: {n_case[0]} runs, {len(FAILED)} failed" + (f": {FAILED}" if FAILED else ""))
sys.exit(1 if FAILED else 0)
