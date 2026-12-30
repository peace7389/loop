"""Start one exploratory session of the professor's directions (the operator, 2026-12-30 ~20:39, part F: "Order F2, F1, F2, F1 until I say
stop"; "If the control page's own start call takes the new names with no file change, use that"). It uses the page server's own start call
(POST /api/session, as the runner sends it) with checks/autopilot/current_setup.json's body and only "brief" replaced, then starts the
committer as the runner does (snap.sh in tmux snap-<sid>). Nothing is filed or scored: the runner (held by PAUSE) never files a session of
another brief, and this script files nothing. It refuses to start unless PAUSE is there, no session is running, and the model server
serves Qwen3.8-Flash-Next.
    python3 -I start_session.py long-cable-explore|long-cable-many-flows|long-cable-fan-in"""
import json, shlex, subprocess, sys, time, urllib.request
from pathlib import Path

P = Path(__file__).resolve().parents[2]
SERVER, MODEL_SERVER = "http://127.0.0.1:8600", "http://127.0.0.1:18000/v1"
BRIEFS = ("long-cable-explore", "long-cable-many-flows", "long-cable-fan-in")   # long-cable-fan-in: the operator, 2026-12-30 22:20, item 7
LOG = Path(__file__).resolve().parent / "started.jsonl"


def get(url):
    with urllib.request.urlopen(url, timeout=15) as r:
        return json.loads(r.read())


def main(brief):
    if brief not in BRIEFS:
        sys.exit(f"brief must be one of {BRIEFS}")
    if not (P / "checks/autopilot/PAUSE").is_file():
        sys.exit("checks/autopilot/PAUSE is not there: the runner could start an ordinary session beside this one")
    served = [m["id"] for m in get(MODEL_SERVER + "/models")["data"]]
    if "Qwen/Qwen3.8-Flash-Next-FP8" not in served:
        sys.exit(f"the model server serves {served}, not Qwen3.8-Flash-Next")
    st = get(SERVER + "/api/status")
    sess = st.get("session") or {}
    if sess.get("running"):
        sys.exit(f"a session is running: {sess.get('id')}")
    body = {**json.loads((P / "checks/autopilot/current_setup.json").read_text()), "brief": brief}
    req = urllib.request.Request(SERVER + "/api/session", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        got = json.loads(r.read())
    sid, pid = got.get("id"), got.get("pid")
    if not (isinstance(sid, str) and isinstance(pid, int)):
        sys.exit(f"the server's answer has no session id and pid: {got}")
    snap = subprocess.run(["tmux", "new-session", "-d", "-s", f"snap-{sid}", f"{P}/checks/autopilot/snap.sh {sid} {pid}"], capture_output=True, text=True)
    row = {"started": time.strftime("%Y-%m-%dT%H:%M:%S"), "sid": sid, "pid": pid, "brief": brief, "model": "Qwen/Qwen3.8-Flash-Next-FP8",
           "body": body, "committer": snap.returncode == 0, "recorded_as": "exploratory, not scored"}
    with open(LOG, "a") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps({k: row[k] for k in ("started", "sid", "pid", "brief", "committer")}))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) == 2 else "")
