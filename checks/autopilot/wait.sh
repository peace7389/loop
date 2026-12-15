#!/bin/bash
# Wake Claude Code when a session ends or goes wrong (run as a Claude Code background task; re-arm from plans/autopilot.md after a restart).
#   wait.sh SID PID     exit 0: ended · 2: the ledger has not grown for 45 min · 3: a Traceback in its log
SID=$1; PID=$2; P=$HOME/project; last=0; changed=$(date +%s)
seen=$(grep -c Traceback $P/checks/sessions/$SID.log 2>/dev/null); seen=${seen:-0}   # a continued session: only a new Traceback counts (s090, 2026-12-15)
while :; do
  st=$(awk '/^State:/{print $2}' /proc/$PID/status 2>/dev/null)
  if [ -z "$st" ] || [ "$st" = Z ]; then echo "$(date +%H:%M) $SID ENDED: $(grep -m1 'stopped' $P/checks/sessions/$SID.log | cut -c1-200)"; exit 0; fi
  [ "$(grep -c Traceback $P/checks/sessions/$SID.log 2>/dev/null)" -gt "$seen" ] && { echo "$(date +%H:%M) $SID TRACEBACK in its log"; exit 3; }
  sz=$(stat -c %s $P/sessions/$SID/ledger.jsonl 2>/dev/null || echo 0); [ "$sz" != "$last" ] && { last=$sz; changed=$(date +%s); }
  [ $(( $(date +%s) - changed )) -gt 2700 ] && { echo "$(date +%H:%M) $SID STUCK: no ledger growth for 45 min"; exit 2; }
  sleep 30
done
