#!/bin/bash
# Check of score_f2.py without a scorer call (2026-12-30): the whole path on a finished compare-3 session (s212) in a scratch folder with a
# stand-in scorer that answers only if the prompt names blind/KEY.md and the scratch input; a second try must be refused; blind/,
# counts.jsonl and the real log and table must stay unchanged.   bash check_score_f2.sh
set -u
PY=/home/chunguck.kim/miniforge3/bin/python3; S=$(mktemp -d /tmp/scr_f2check.XXXX); B=/home/chunguck.kim/research/tools/autopilot/blind
mkdir -p $S/blind_f2 $S/out
cat > $S/stand_in.py <<'PYEOF'
import json, re, sys
p = sys.stdin.read()
name = re.search(r"/(R\d{3})\.json :", p).group(1)
ok = "/research/tools/autopilot/blind/KEY.md :" in p and "/blind_f2/" + name + ".json :" in p and "/autopilot/blind/" + name + ".json" not in p
v = {"name": name, "points": [{"point": i, "report_only": "partly", "with_b": "yes", "quote_report": "", "quote_b": "", "why": "stand-in"} for i in range(1, 6)],
     "score": 2.5, "score_with_b": 5.0}
print(json.dumps({"type": "result", "subtype": "success" if ok else "error_prompt", "is_error": not ok, "result": json.dumps(v), "total_cost_usd": 0.0,
                  "num_turns": 1, "modelUsage": {"stand-in": {}}, "permission_denials": []}))
PYEOF
echo '{"started": "2026-12-30T15:43:49", "sid": "s212", "pid": 999999, "brief": "long-cable-compare-3"}' > $S/started.jsonl
state() { (cd $B && find . -type f -newer KEY.md | sort | md5sum; md5sum map.json; md5sum /home/chunguck.kim/project/checks/autopilot/counts.jsonl; ls -la /home/chunguck.kim/project/checks/explore_sessions/ | grep -E 'f2_scores|score_f2.log' | md5sum) | md5sum; }
before=$(state)
export SCORE_F2_BLIND=$S/blind_f2 SCORE_F2_OUT=$S/out SCORE_F2_STARTED=$S/started.jsonl SCORE_F2_BRIEF=long-cable-compare-3 FILE_SCORER="$PY -I $S/stand_in.py"
cd $S && $PY -I /home/chunguck.kim/project/checks/explore_sessions/score_f2.py s212 > $S/first.txt 2>&1; e1=$?
$PY -I /home/chunguck.kim/project/checks/explore_sessions/score_f2.py s212 > $S/second.txt 2>&1; e2=$?
ok=1
[ $e1 = 0 ] && grep -q 'scored 2.5 of 5 (with b 5.0); the 55: mean 2.62' $S/first.txt || { echo "FAIL: first try: $(cat $S/first.txt)"; ok=0; }
[ $e2 = 1 ] && grep -q 'tried already' $S/second.txt || { echo "FAIL: second try: $(cat $S/second.txt)"; ok=0; }
n=$(ls $S/blind_f2/scores | wc -l); [ "$n" = 1 ] && [ -s $S/blind_f2/map.json ] && grep -q '| sum (of 5) | 2.62 (sd 0.70) | 2.74 | 2.5 | 5.0 |' $S/out/f2_scores.md || { echo "FAIL: stored $n verdicts or the table is wrong"; ok=0; }
[ "$before" = "$(state)" ] || { echo "FAIL: blind/, counts.jsonl or the real log/table changed"; ok=0; }
rm -rf $S
[ $ok = 1 ] && echo "check_score_f2: PASS" || { echo "check_score_f2: FAIL"; exit 1; }
