"""Check of briefs/long-cable-multi-flow.json on the branch (the operator, 2026-12-30 ~23:00, item 3: "Check that it loads and that its default run
completes on the branch build"; check_fan_in_brief.py's steps). In a scratch home with the branch's harness and briefs: the brief loads (the harness's own check); what its
researcher reads about traffic (the setting's line, the allowed values when fixed settings may change), its task and description as the harness
fills them, its outputs and limits; then its default run (every setting at the brief's value or its knob's default) through the harness's own
command line (rdma.command) with the branch's program (fanin_build/branch_mf, built by build.sh), as a session runs it: it must end and write its
64 flows, exactly those of checks/keys/multi-flow/flows/flows4.txt, and its measures. Nothing of the live tree is changed or run.
    python3 -I check_multi_flow_brief.py      (writes result_multi_flow_brief.txt beside it)"""
import json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = HERE.parent.parent
BRANCH_BIN = Path("/research/silbmark/chunguck.kim/tools/fanin_build/branch_mf/ns3.43-longcable-optimized")
LIST = Path("/home/chunguck.kim/project/checks/keys/multi-flow/flows/flows4.txt")
LIVE_LIB = Path("/home/chunguck.kim/rdma/ns3-rdma/build/lib")
OUT = HERE / "result_multi_flow_brief.txt"
NAME = "long-cable-multi-flow"


def main():
    t0 = time.time()
    scr = Path(tempfile.mkdtemp(prefix="scr_fan_in_brief_"))
    lines, ok = [f"{time.strftime('%Y-%m-%d %H:%M')} check_multi_flow_brief.py: {WT}/briefs/{NAME}.json, branch harness, branch program {BRANCH_BIN}"], True
    try:
        sim = scr / "sim"
        (sim / "build/scratch/longcable").mkdir(parents=True)
        os.symlink(BRANCH_BIN, sim / "build/scratch/longcable/ns3.43-longcable-optimized")
        os.symlink(LIVE_LIB, sim / "build/lib")
        os.environ["RDMA_SIM"] = str(sim)
        h = scr / "home"
        (h / "project/sessions").mkdir(parents=True)
        (h / "project/checks/sessions").mkdir(parents=True)
        shutil.copytree(WT / "harness", h / "project/harness", ignore=shutil.ignore_patterns("__pycache__", "loop.log"))
        shutil.copytree(WT / "briefs", h / "project/briefs")
        os.symlink("/home/chunguck.kim/project/ns-3.49", h / "project/ns-3.49")
        os.environ["HOME"] = str(h)
        sys.path.insert(0, str(h / "project/harness"))
        sys.argv = sys.argv[:1]
        import loop, rdma, tools  # noqa: E402
        b = tools.load_brief(NAME)
        lines.append(f"loads: yes (the harness's own check); traffic {b['system']['traffic']}, traffic_choices {b['traffic_choices']}, the choices it allows "
                     f"{list(rdma.traffic_choices(b))}; knobs {list(b['knobs'])}; limits {b['limits']}")
        loop.FIXED.update(on=True, open=loop.fixed_open(b))
        line = next((l for l in loop.settings_part(b).splitlines() if l.startswith("  traffic (")), "")
        good = "multi_flow: every server sends flowsInSite" in line and "permutation: every server" in line and "all_to_all" not in line and "fan_in" not in line
        ok &= good
        lines.append(f"{'ok  ' if good else 'FAIL'} the researcher's line about traffic (multi_flow's and permutation's):{line[len('  traffic (traffic pattern):'):]}")
        sp = loop.settings_part(b)
        good = all(f"  {k} (" in sp for k in ("flowsInSite", "flowsCrossSite")) and b["knobs"].get("crossSiteReceivers", {}).get("choices") == ["8", "4", "2", "1"]
        ok &= good
        lines.append(f"{'ok  ' if good else 'FAIL'} flowsInSite and flowsCrossSite fixed at {b['system'].get('flowsInSite')} and {b['system'].get('flowsCrossSite')} with their lines; "
                     f"the knob crossSiteReceivers {b['knobs'].get('crossSiteReceivers', {}).get('choices')} (default {b['knobs'].get('crossSiteReceivers', {}).get('default')})")
        good = loop.fixed_open(b).get("traffic") == "multi_flow or permutation" and "flowsInSite" not in loop.fixed_open(b) and "flowsCrossSite" not in loop.fixed_open(b)
        ok &= good
        lines.append(f"{'ok  ' if good else 'FAIL'} with fixed settings that may change: traffic allowed {loop.fixed_open(b).get('traffic')!r}")
        acc, bad = rdma.fixed_ok([{"setting": "traffic", "value": "fan_in", "why": "a check"}], rdma.values(b), loop.FIXED["open"], b)
        good = not acc and bad == ["traffic='fan_in' is not one of its allowed values: multi_flow or permutation"]
        ok &= good
        lines.append(f"{'ok  ' if good else 'FAIL'} a change to fan_in is refused: {bad}")
        lines.append(f"the task (the brief's own, as the harness keeps it): {b['task']}")
        lines.append(f"the description, filled: ... {b['description'][b['description'].find('The servers send'):][:200]} ...")
        lines.append(f"outputs: {', '.join(rdma.outputs(b))}")
        v = rdma.values(b)
        out = scr / "run_default"
        out.mkdir()   # as tools.py runs a simulation: the folder, the command (it writes params.json there), the program with cwd there and only LD_LIBRARY_PATH
        cmd = [str(x) for x in rdma.command(v, out)]
        t1 = time.time()
        r = subprocess.run(["nice", "-n", "19"] + cmd, cwd=out, env={"LD_LIBRARY_PATH": str(rdma.LIB)}, capture_output=True, text=True, timeout=3600)
        fl = [x for x in (out / "flows.txt").read_text().splitlines() if x.strip() and not x.startswith("#")] if (out / "flows.txt").is_file() else []
        m = json.loads((out / "metrics.json").read_text()) if (out / "metrics.json").is_file() else {}
        want = [x for x in LIST.read_text().splitlines() if x.strip() and not x.startswith("#")]
        good = r.returncode == 0 and fl == want and len(fl) == 65 and "goodput_frac" in m and "--traffic=multi_flow" in cmd
        ok &= good
        lines.append(f"{'ok  ' if good else 'FAIL'} the default run (crossSiteKm {v['crossSiteKm']}, routing {v['routing']}, ccMode {v['ccMode']}, {v['simTimeMs']} ms, "
                     f"measured from {v['measureFromMs']} ms, crossSiteReceivers {v['crossSiteReceivers']}) with the branch's program: exit {r.returncode}, "
                     f"{time.time() - t1:.0f} s, {len(fl) - 1} flows, the same as flows4.txt: {fl == want}; "
                     + ", ".join(f"{k} {m[k]}" for k in ("goodput_frac", "local_frac", "cross_site_frac", "slowest_flow_frac", "drops") if k in m)
                     + ("" if good else f"; {' '.join(r.stderr.split())[-300:]}"))
    finally:
        shutil.rmtree(scr, ignore_errors=True)
    lines.append(f"check_multi_flow_brief: {'PASS' if ok else 'FAIL'} ({time.time() - t0:.0f} s)")
    OUT.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
