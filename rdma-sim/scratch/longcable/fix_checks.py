# Runs the fix checks: each one = a past run's settings with named changes, on the new build.
import json, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, '/home/chunguck.kim/project/harness')
import rdma
NEW = Path('/home/chunguck.kim/rdma/ns3-rdma')
SESS = Path('/home/chunguck.kim/project/sessions')
OUT = Path(sys.argv[1])
OURS = ['--lossRecovery=ours']
CHECKS = {
  # name: (base run, setting changes, extra program flags)
  'c2_hash':   ('s074/r002', {}, OURS + ['--feedbackRouting=hash']),
  'c2_data':   ('s074/r002', {}, OURS + ['--feedbackRouting=data']),
  'c2_short':  ('s074/r002', {}, OURS + ['--feedbackRouting=short']),
  'c2_count69':('s069/r005', {'simTimeMs': 40, 'measureFromMs': 20}, ['--feedbackRouting=hash']),
  'c3_r005':   ('s074/r005', {}, OURS + ['--feedbackRouting=hash']),
  'c3_r005_timer': ('s074/r005', {}, OURS + ['--feedbackRouting=hash', '--lossThresholdMs=100000']),
  'c3_drop1':  ('s074/r002', {'simTimeMs': 120, 'measureFromMs': 60}, OURS + ['--feedbackRouting=hash', '--testDropFlow=0', '--testDropPkt=20000']),
  'c3_drop1_timer': ('s074/r005', {'simTimeMs': 150, 'measureFromMs': 60}, OURS + ['--feedbackRouting=hash', '--lossThresholdMs=100000', '--testDropFlow=0', '--testDropPkt=20000']),
  'c3_tail':   ('s074/r002', {'flowSizeMb': 10, 'simTimeMs': 150, 'measureFromMs': 60}, OURS + ['--feedbackRouting=hash', '--testDropFlow=0', '--testDropPkt=-1']),
  'c4_before': ('s074/r010', {'reorderPkts': 8192}, ['--feedbackRouting=hash']),
  'c4_hold':   ('s074/r010', {'reorderPkts': 8192}, OURS + ['--feedbackRouting=hash', '--holdSender=yes']),
  'c4_nohold': ('s074/r010', {'reorderPkts': 8192}, OURS + ['--feedbackRouting=hash', '--holdSender=no']),
  'c4_zero':   ('s074/r010', {'reorderPkts': 0}, OURS + ['--feedbackRouting=hash', '--holdSender=yes']),
  'c5_r003':   ('s074/r003', {}, OURS + ['--feedbackRouting=hash']),
  'c7_short8192': ('s074/r002', {'crossSiteKm': 1, 'reorderPkts': 8192}, OURS + ['--feedbackRouting=data']),
  'c7_short0':    ('s074/r002', {'crossSiteKm': 1, 'reorderPkts': 0}, OURS + ['--feedbackRouting=data']),
  # gap ages with the gap timer off (threshold 100 s), to set the loss threshold from data
  'm_r002':  ('s074/r002', {}, OURS + ['--feedbackRouting=data', '--lossThresholdMs=100000']),
  'm_r002h': ('s074/r002', {}, OURS + ['--feedbackRouting=hash', '--lossThresholdMs=100000']),
  'm_r005':  ('s074/r005', {}, OURS + ['--feedbackRouting=data', '--lossThresholdMs=100000']),
  'm_r005h': ('s074/r005', {}, OURS + ['--feedbackRouting=hash', '--lossThresholdMs=100000']),
  'm_r009':  ('s074/r009', {}, OURS + ['--feedbackRouting=data', '--lossThresholdMs=100000']),
  'm_r010':  ('s074/r010', {'reorderPkts': 8192}, OURS + ['--feedbackRouting=data', '--lossThresholdMs=100000']),
  'c4_zero_ecmp': ('s074/r010', {'reorderPkts': 0, 'routing': 'ecmp'}, OURS + ['--feedbackRouting=data', '--holdSender=yes']),
  # rerun with the loss threshold at 20 ms (the default after the measurements)
  'd_c2_hash':  ('s074/r002', {}, OURS + ['--feedbackRouting=hash']),
  'd_c2_data':  ('s074/r002', {}, OURS + ['--feedbackRouting=data']),
  'd_c2_short': ('s074/r002', {}, OURS + ['--feedbackRouting=short']),
  'd_c3_r005':  ('s074/r005', {}, OURS + ['--feedbackRouting=hash']),
  'd_c3_drop1': ('s074/r002', {'simTimeMs': 120, 'measureFromMs': 60}, OURS + ['--feedbackRouting=hash', '--testDropFlow=0', '--testDropPkt=20000']),
  # go-back-N repeats: one report per gap (a lost resend left to the sender timer), or a repeat after 40 ms
  'e_r005_once': ('s074/r005', {}, OURS + ['--feedbackRouting=hash', '--repeatMs=100000']),
  'e_r005_40':   ('s074/r005', {}, OURS + ['--feedbackRouting=hash', '--repeatMs=40']),
  'e_r010_once': ('s074/r010', {'reorderPkts': 8192}, OURS + ['--feedbackRouting=hash', '--holdSender=no', '--repeatMs=100000']),
  # after the fix of the sender stall (an acknowledgement past snd_nxt), Claude chat's review of the build
  'f_r005_hash':    ('s074/r005', {}, OURS + ['--feedbackRouting=hash']),
  # the program's own default feedback routing is hash (as before); the page gives a new session data: pass it
  'f_r005_default': ('s074/r005', {}, OURS + ['--feedbackRouting=data']),
  'f_r005_none':    ('s074/r005', {'ccMode': 'none'}, OURS + ['--feedbackRouting=data']),
  'f_r005_timer':   ('s074/r005', {}, OURS + ['--feedbackRouting=hash', '--lossThresholdMs=100000']),
  'f_drop_hpcc':    ('s074/r005', {'simTimeMs': 120, 'measureFromMs': 60}, OURS + ['--feedbackRouting=data', '--testDropFlow=0', '--testDropPkt=20000']),
  'f_drop_dctcp':   ('s074/r009', {'simTimeMs': 120, 'measureFromMs': 60}, OURS + ['--feedbackRouting=data', '--testDropFlow=0', '--testDropPkt=20000']),
  'f_r005_as_received': ('s074/r005', {}, []),
  'f_c5_r003':      ('s074/r003', {}, OURS + ['--feedbackRouting=hash']),
}
only = sys.argv[2:] or list(CHECKS)
procs = {}
for name in only:
    base, changes, extra = CHECKS[name]
    sess, run = base.split('/')
    opts = json.load(open(SESS / sess / 'runs' / run / 'params.json'))
    for k in changes:
        assert k in opts, (name, k)
    opts.update(changes)
    out = OUT / name
    out.mkdir(parents=True, exist_ok=True)
    cmd = rdma.command(opts, out)
    cmd[0] = str(NEW / 'build/scratch/longcable/ns3.43-longcable-optimized')
    cmd += extra
    (out / 'cmd.txt').write_text(' '.join(cmd) + '\n')
    procs[name] = subprocess.Popen(cmd, cwd=out, env={'LD_LIBRARY_PATH': str(NEW / 'build/lib')},
                                   stdout=subprocess.DEVNULL, stderr=open(out / 'stderr.txt', 'w'))
t0 = time.time()
for name, p in procs.items():
    p.wait()
    print(f'{name}: exit {p.returncode} ({time.time() - t0:.0f} s)', flush=True)
