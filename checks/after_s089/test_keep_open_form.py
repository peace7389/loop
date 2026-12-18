"""The server's field keep_open (queue item 2 after s089, 2026-12-15; loop.py's --keep-open): sent as --keep-open on when true with test_look;
refused without test_look or as a non-boolean; left out or false: not sent; a continued session never gets it. Nothing is started
(control.start_session with Popen replaced). The loop: test_keep_open.py; the form's box: form_keep_open.py.
    python3 -I test_keep_open_form.py SCRATCH_DIR"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "after_s088"))
from common import say, setup, session, server, end  # noqa: E402

loop, tools, rdma = setup(sys.argv[1])
session(loop, tools, rdma, "s089")   # a stored session to continue (its copy, no drafts)
base = {"brief": "long-cable-compare-3", "arm": "supervised", "no_rival": True, "ideas": True}
o = server({"on": {**base, "test_look": True, "keep_open": True},
            "without test_look": {**base, "keep_open": True},
            "not a boolean": {**base, "test_look": True, "keep_open": "on"},
            "false": {**base, "test_look": True, "keep_open": False},
            "left out": {**base, "test_look": True},
            "continued": {"session": "s089", "brief": "long-cable-compare-3", "arm": "supervised", "no_rival": True, "ideas": True, "test_look": True, "keep_open": True}})
cmd = lambda k: (o.get(k) or {}).get("cmd") or []
ref = lambda k: (o.get(k) or {}).get("refused", [None])[0]
c = cmd("on")
say("--keep-open" in c and c[c.index("--keep-open") + 1] == "on" and "--test-look" in c, f"true with test_look: sent ({' '.join(c[c.index('--keep-open'):][:2]) if '--keep-open' in c else '-'})")
say(ref("without test_look") == 400 and "test_look" in str(o["without test_look"]["refused"][1]), f"without test_look: refused ({o.get('without test_look')})")
say(ref("not a boolean") == 400, "\"on\" (not a boolean): refused")
say("--keep-open" not in cmd("false") and "--keep-open" not in cmd("left out") and bool(cmd("left out")), "false or left out: not sent")
cc = cmd("continued")
say(bool(cc) and "--session" in cc and "--keep-open" not in cc, f"a continued session: started without it ({' '.join(cc[cc.index('--session'):][:2]) if '--session' in cc else o.get('continued')})")
end()
