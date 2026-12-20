#!/usr/bin/env python3
"""Wall time of one long-cable simulation when N run at once (N in ROUNDS), at the lowest priority (nice 19, as the seed runs), and the
machine's free CPU and memory meanwhile (the operator 12-20 ~14:00: "Measure how long 32, 64 and 128 simulations take when run at once,
at the lowest priority, and report it"). The 12-18 measure (1, 4, 8, 16 at once, nice 0) with nice 19 added and its outputs outside the
repo. Read-only towards the project: the simulation's settings are s116 r001's (the brief's default at 1,000 km, 300 ms: the longest
usual run, ~227 s alone), the binary is called as the harness calls it, every output goes under OUT. The live session is only observed
(its simulations counted by /proc).
    python3 -I at_once.py OUT [N ...]"""
import json, os, sys, threading, time, subprocess
from pathlib import Path
sys.dont_write_bytecode = True
sys.path.insert(0, "/home/chunguck.kim/project/harness")
import rdma  # noqa: E402  (stdlib only)

OUT = Path(sys.argv[1]).resolve()
assert not str(OUT).startswith("/home/chunguck.kim/project"), "outputs stay outside the repo"
ROUNDS = [int(x) for x in sys.argv[2:]] or [32, 64, 128]
NICE = 19
PARAMS = json.loads(Path("/home/chunguck.kim/project/sessions/s116/runs/r001/params.json").read_text())
ENV = {"LD_LIBRARY_PATH": str(rdma.LIB)}
BIN = str(rdma.BIN)
NCPU = os.cpu_count()


def cpu_times():
    with open("/proc/stat") as f:
        v = [int(x) for x in f.readline().split()[1:]]
    idle = v[3] + v[4]
    return sum(v), idle


def mem_avail_gb():
    with open("/proc/meminfo") as f:
        for line in f:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) / 1048576


def sims_running(ours):
    """Simulations of this binary running now that are not ours (the live session's, if any)."""
    n = 0
    for p in os.listdir("/proc"):
        if not p.isdigit() or int(p) in ours:
            continue
        try:
            with open(f"/proc/{p}/cmdline", "rb") as f:
                a0 = f.read().split(b"\0", 1)[0].decode(errors="replace")
        except OSError:
            continue
        if a0 == BIN:
            n += 1
    return n


class Sampler(threading.Thread):
    def __init__(self, ours):
        super().__init__(daemon=True)
        self.ours, self.rows, self.stop = ours, [], False

    def run(self):
        t0, i0 = cpu_times()
        while not self.stop:
            time.sleep(2)
            t1, i1 = cpu_times()
            busy = NCPU * (1 - (i1 - i0) / max(1, t1 - t0))
            self.rows.append({"t": time.time(), "busy_cpus": busy, "mem_avail_gb": mem_avail_gb(), "other_sims": sims_running(self.ours)})
            t0, i0 = t1, i1


def summary(rows):
    if not rows:
        return {}
    b = sorted(r["busy_cpus"] for r in rows)
    return {"busy_cpus_mean": sum(b) / len(b), "busy_cpus_p95": b[int(0.95 * (len(b) - 1))], "busy_cpus_max": b[-1],
            "mem_avail_gb_min": min(r["mem_avail_gb"] for r in rows), "other_sims_max": max(r["other_sims"] for r in rows),
            "other_sims_mean": sum(r["other_sims"] for r in rows) / len(rows), "samples": len(rows)}


def one_round(n):
    rd = OUT / f"n{n:03d}"
    rd.mkdir(parents=True, exist_ok=True)
    ours, procs = set(), []
    sam = Sampler(ours)
    sam.start()
    for k in range(n):
        out = rd / f"c{k:03d}"
        out.mkdir()
        cmd = rdma.command(dict(PARAMS), out)
        p = subprocess.Popen(cmd, cwd=out, env=ENV, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, preexec_fn=lambda: os.nice(NICE))
        ours.add(p.pid)
        procs.append((p, out, time.time()))
    res, left = [], {p.pid: (p, out, t0) for p, out, t0 in procs}
    while left:
        pid, status, ru = os.wait4(-1, 0)
        if pid not in left:
            continue
        p, out, t0 = left.pop(pid)
        info = {}
        f = out / "run_info.txt"
        if f.is_file():
            for line in f.read_text().splitlines():
                k, _, v = line.partition(" ")
                if k == "wall_seconds":
                    info["wall_seconds"] = float(v)
        m = out / "metrics.json"
        met = json.loads(m.read_text()) if m.is_file() else {}
        res.append({"wall_s": time.time() - t0, "sim_wall_s": info.get("wall_seconds"), "cpu_s": ru.ru_utime + ru.ru_stime,
                    "maxrss_gb": ru.ru_maxrss / 1048576, "exit": os.waitstatus_to_exitcode(status),
                    "goodput": met.get("goodput_frac") or met.get("goodput"), "out_mb": sum(x.stat().st_size for x in out.rglob("*") if x.is_file()) / 1e6})
    sam.stop = True
    sam.join()
    for p, out, t0 in procs:   # keep only the small files
        for x in out.iterdir():
            if x.name not in ("run_info.txt", "metrics.json", "params.json"):
                x.unlink()
    w = sorted(r["wall_s"] for r in res)
    return {"n": n, "runs": res, "wall_min": w[0], "wall_mean": sum(w) / len(w), "wall_max": w[-1], "machine": summary(sam.rows), "rows": sam.rows}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pre = Sampler(set())
    pre.start()
    time.sleep(60)   # the machine before any of ours: the live session as it is
    pre.stop = True
    pre.join()
    result = {"cpus": NCPU, "nice": NICE, "loadavg_before": os.getloadavg(), "before": summary(pre.rows), "rounds": []}
    print(f"before: {json.dumps(result['before'])}", flush=True)
    for n in ROUNDS:
        la = os.getloadavg()
        r = one_round(n)
        r["loadavg_at_start"] = la
        r["loadavg_at_end"] = os.getloadavg()
        result["rounds"].append(r)
        print(f"{time.strftime('%H:%M:%S')} N={n:3d}: wall min {r['wall_min']:.1f} mean {r['wall_mean']:.1f} max {r['wall_max']:.1f} s; "
              f"exits {sorted(set(x['exit'] for x in r['runs']))}; goodput {sorted(set(round(x['goodput'] or -1, 4) for x in r['runs']))}; "
              f"rss max {max(x['maxrss_gb'] for x in r['runs']):.2f} GB; machine {json.dumps({k: round(v, 1) for k, v in r['machine'].items()})}", flush=True)
        (OUT / "result.json").write_text(json.dumps(result, indent=1))
        time.sleep(10)


main()
