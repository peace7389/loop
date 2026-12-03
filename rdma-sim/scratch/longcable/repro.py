"""The reproduction of the long-cable problem as runs made by the program (no AI), the operator's decisions of 2026-12-02 (~/project/HISTORY.md):
the brief long-cable-realistic at its defaults (switch buffer 6 MB, headroom cap 1,024 KB, reorder buffer 8,192, go-back-N, DCQCN, plain adaptive
routing, the simulator's fixes on), three cable layouts x pause on/off x two seeds (seed 2 = other server pairs and other randomness).

    python3 repro.py OUT BIN [name ...]      runs them in parallel into OUT/<name>/ (about 4 minutes, CPU only)
    python3 repro.py --table OUT             the table (markdown) from OUT/<name>/metrics.json and summary.json
"""
import json, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path.home() / 'project' / 'harness'))
import rdma

LAYOUTS = {'all short': {'sameSiteKm': 1, 'crossSiteKm': 1}, 'mixed': {'sameSiteKm': 1, 'crossSiteKm': 1000}, 'all long': {'sameSiteKm': 1000, 'crossSiteKm': 1000}}
PAUSE = {'on': 'on', 'off': 'off'}
SEEDS = {1: {'trafficSeed': 1, 'seed': 1}, 2: {'trafficSeed': 2, 'seed': 2}}
RUNS = {f"{l.replace(' ', '_')}-pause_{p}-seed{s}": (l, p, s) for l in LAYOUTS for p in PAUSE for s in SEEDS}

def base():
    b = json.loads((Path.home() / 'project' / 'briefs' / 'long-cable-realistic.json').read_text())
    return rdma.values(b)

def run(out, binary, names):
    procs, t0 = {}, time.time()
    for n in names:
        l, p, s = RUNS[n]
        opts = {**base(), **LAYOUTS[l], **SEEDS[s]}
        d = Path(out) / n; d.mkdir(parents=True, exist_ok=True)
        cmd = rdma.command(opts, d); cmd[0] = binary; cmd.append(f'--pfc={PAUSE[p]}')
        (d / 'cmd.txt').write_text(' '.join(cmd) + '\n')
        procs[n] = subprocess.Popen(cmd, cwd=d, env={'LD_LIBRARY_PATH': str(Path(binary).parents[2] / 'lib')},
                                    stdout=subprocess.DEVNULL, stderr=open(d / 'stderr.txt', 'w'))
    for n, pr in procs.items():
        pr.wait(); print(f'{n}: exit {pr.returncode} ({time.time() - t0:.0f} s)', flush=True)

def table(out):
    rows = ['| cables | pause | seed | goodput_frac | within a site | between sites | resent_frac | drops (measured / whole run) | paused long / short / server | flows stopped |',
            '|---|---|---|---|---|---|---|---|---|---|']
    for n, (l, p, s) in RUNS.items():
        d = Path(out) / n
        if not (d / 'metrics.json').exists():
            rows.append(f'| {l} | {p} | {s} | (no result: {(d / "stderr.txt").read_text()[-120:] if (d / "stderr.txt").exists() else "not run"}) |||||||'); continue
        m, S = json.loads((d / 'metrics.json').read_text()), json.loads((d / 'summary.json').read_text())
        fr = [f['goodput_gbps'] / f['ideal_gbps'] for f in S['per_flow'] if f.get('ideal_gbps')]
        pc = lambda x: f'{100 * x:.1f} %' if isinstance(x, (int, float)) else '-'
        rows.append(f"| {l} | {p} | {s} | **{m['goodput_frac']:.3f}** | {m.get('local_frac', 0):.3f} | {m.get('cross_site_frac', 0):.3f} | {m['resent_frac']:.3f} | "
                    f"{m['drops']:,} / {S['drops_pkts']:,} | {pc(m.get('paused_long_frac'))} / {pc(m.get('paused_short_frac'))} / {pc(m.get('paused_server_frac'))} | "
                    f"{sum(x < 0.01 for x in fr)} of {len(fr)} |")
    return '\n'.join(rows)

if __name__ == '__main__':
    if sys.argv[1] == '--table':
        print(table(sys.argv[2]))
    else:
        run(sys.argv[1], sys.argv[2], sys.argv[3:] or list(RUNS))
