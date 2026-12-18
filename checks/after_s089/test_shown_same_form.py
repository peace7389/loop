"""The server's field shown_same_answer (after s089, 2026-12-15: loop.py's --shown-same-answer, merged off): sent as --shown-same-answer on when
true with shown_by_reading; refused without shown_by_reading or as a non-boolean; left out or false: not sent; a continued session never gets it.
Nothing is started (control.start_session with Popen replaced). The form's box: form_shown_same.py.
    python3 -I test_shown_same_form.py SCRATCH_DIR"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "after_s088"))
from common import say, setup, session, server, end  # noqa: E402

loop, tools, rdma = setup(sys.argv[1])
session(loop, tools, rdma, "s089")   # a stored session to continue (its copy, no drafts)
base = {"brief": "long-cable-compare-3", "arm": "supervised", "no_rival": True, "ideas": True}
o = server({"on": {**base, "shown_by_reading": True, "shown_same_answer": True},
            "without shown_by_reading": {**base, "shown_same_answer": True},
            "not a boolean": {**base, "shown_by_reading": True, "shown_same_answer": "on"},
            "false": {**base, "shown_by_reading": True, "shown_same_answer": False},
            "left out": {**base, "shown_by_reading": True},
            "continued": {"session": "s089", "brief": "long-cable-compare-3", "arm": "supervised", "no_rival": True, "ideas": True, "shown_by_reading": True, "shown_same_answer": True}})
cmd = lambda k: (o.get(k) or {}).get("cmd") or []
ref = lambda k: (o.get(k) or {}).get("refused", [None])[0]
c = cmd("on")
say("--shown-same-answer" in c and c[c.index("--shown-same-answer") + 1] == "on" and "--shown-by-reading" in c, f"true with shown_by_reading: sent ({' '.join(c[c.index('--shown-same-answer'):][:2]) if '--shown-same-answer' in c else '-'})")
say(ref("without shown_by_reading") == 400 and "shown_by_reading" in str(o["without shown_by_reading"]["refused"][1]), f"without shown_by_reading: refused ({o.get('without shown_by_reading')})")
say(ref("not a boolean") == 400, f"\"on\" (not a boolean): refused")
say("--shown-same-answer" not in cmd("false") and "--shown-same-answer" not in cmd("left out") and cmd("left out"), "false or left out: not sent")
cc = cmd("continued")
say(bool(cc) and "--session" in cc and "--shown-same-answer" not in cc, f"a continued session: started without it ({' '.join(cc[cc.index('--session'):][:2]) if '--session' in cc else o.get('continued')})")
code, err, left = (lambda r: r)(__import__("common").start(["--brief", "long-cable-compare-3", "--arm", "supervised", "--no-rival", "on", "--ideas", "on", "--shown-same-answer", "on", "--budget", "1"]))
say(code != 0 and "shown-by-reading" in err and not left, f"loop.py: --shown-same-answer on without --shown-by-reading refused, no folder left ({err.strip().splitlines()[-1][:100] if err.strip() else '-'})")
end()
