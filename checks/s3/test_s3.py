"""S3, a model server per agent (the operator, 2027-01-02 ~00:00: "GO for a server per agent (S3), parts 1 to 4 of your plan, on the trial branch
only ... Checks: the start check and the unit tests only"). No model is asked and nothing is simulated: two stand-in servers on this machine
answer /models; the model server's calls are caught where the harness makes them; the real servers on ports 18000 and 18001 are asked /models
only (read only).
    python3 -I test_s3.py SCRATCH
S1  without the options: every request (both requests of an ended thinking), every count and the researcher's request size go to the model
    server (API), with its model, as before
S2  with a server per agent: each agent's requests, counts and the researcher's request size go to its own server, with its own model
S3  the start check (s3_check, s3_servers, s3_record): a server that does not answer, or holds another window than 131,072, stops the start; a
    continued session keeps its own servers (another option is refused) and its agents' models (a server serving another model is refused);
    an agent on OpenRouter with a server of its own is refused; one model at two servers is refused
S4  the start through main(): a server outside SERVER_URLS is refused by the options; a stand-in server with a window of 32,768 stops the
    start before the session's folder is made; two right servers pass the check and the start goes on to open the session (stopped there)
S5  the real servers (read only): ports 18000 and 18001 answer /models with a model and the 131,072 window, as the start check asks"""
import argparse, contextlib, http.server, io, json, os, sys, threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
os.environ.setdefault("TRIAL_REAL", "/research/silbmark/chunguck.kim/tools/missing_trial/home/project")   # the long sessions' briefs
sys.path.insert(0, str(HERE.parent / "after_s088"))
import common  # noqa: E402
from common import say, end  # noqa: E402

SCR = Path(sys.argv[1]).resolve()
loop, tools, rdma = common.setup(SCR / "u")
API0 = loop.API


class Fake(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"data": [{"id": self.server.model, "max_model_len": self.server.window}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def fake(model, window):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    s.model, s.window = model, window
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{s.server_address[1]}/v1"


class Refused(Exception):
    pass


class AP:
    def error(self, m):
        raise Refused(m)


def refused(f, *a):
    try:
        f(*a)
    except Refused as e:
        return str(e)
    return None


seen = []


def fake_post(url, body, timeout, *a, **k):
    seen.append(("count", url, body.get("model")))
    return {"count": 5}


def fake_stream(url, body, timeout, headers=None, draft_limit=0, before=""):
    seen.append(("ask", url, body.get("model")))
    cut = 7 if draft_limit else 0   # a thinking that reaches its limit: end_gently sends a second request
    return {"choices": [{"message": {"content": "{}", "reasoning": "." * 20}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 3, "completion_tokens": 2},
            "provider": None, "cut": cut}


loop.post, loop.post_stream = fake_post, fake_stream
SCHEMA = {"type": "object", "properties": {}}
QW, INK = "Qwen/Qwen4-35B-A3B-FP8", "thinkingmachines/Inkling-2-Mini"
G6, G7 = loop.SERVER_URLS


def calls_of(model, system):
    seen.clear()
    loop.ask(model, system, "a request", SCHEMA, True, 0.3, 32000)
    loop.count_tokens(model, "some text")
    return list(seen)


print("S1  without the options: everything at the model server, as before")
loop.SERVED.clear()
loop.LOCAL["model"] = QW
got = calls_of(QW, "the researcher's instructions")
say([u for _, u, _ in got] == [API0 + "/chat/completions"] * 2 + [API0.removesuffix("/v1") + "/tokenize"], f"the researcher's two requests and its count at {API0}: {[u for _, u, _ in got]}")
got = calls_of(QW, loop.SUPERVISOR)
say([u for _, u, _ in got] == [API0 + "/chat/completions"] * 2 + [API0.removesuffix("/v1") + "/tokenize"], f"the supervisor's two requests and its count at the model server too: {[u for _, u, _ in got]}")
seen.clear()
loop.sent_tokens(QW, "the researcher's instructions", "a request", SCHEMA, True, 32000)
say(seen == [("count", API0.removesuffix("/v1") + "/tokenize", QW)], f"sent_tokens counts with the model server's model there: {seen}")
say(loop.api_of("any model") == API0 and loop.SERVED == {}, "api_of gives the model server for every model while SERVED is empty")

print("S2  with a server per agent: each agent at its own server, with its own model")
loop.SERVED.update({QW: G7, INK: G6})
got = calls_of(QW, "the researcher's instructions")
say([u for _, u, _ in got] == [G7 + "/chat/completions"] * 2 + [G7.removesuffix("/v1") + "/tokenize"] and {m for _, _, m in got} == {QW},
    f"the researcher (Qwen4): both requests and its count at GPU 7's server: {[u for _, u, _ in got]}")
got = calls_of(INK, loop.SUPERVISOR)
say([u for _, u, _ in got] == [G6 + "/chat/completions"] * 2 + [G6.removesuffix("/v1") + "/tokenize"] and {m for _, _, m in got} == {INK},
    f"the supervisor (Inkling): both requests and its count at GPU 6's server: {[u for _, u, _ in got]}")
seen.clear()
loop.sent_tokens(QW, "the researcher's instructions", "a request", SCHEMA, True, 32000)
say(seen == [("count", G7.removesuffix("/v1") + "/tokenize", QW)], f"sent_tokens: the researcher's model at its own server: {seen}")
seen.clear()
loop.called_together([("supervisor", INK, loop.SUPERVISOR, "one", SCHEMA, True, 0, 9000, {"step": "look"}),
                      ("supervisor", INK, loop.SUPERVISOR, "two", SCHEMA, True, 0, 9000, {"step": "look"})])
say(seen and all(u == G6 + "/chat/completions" for k, u, _ in seen if k == "ask"), f"calls made together go to the agent's own server: {len(seen)} requests")
loop.SERVED.clear()

print("S3  the start check")
ok_q, ok_i, small, dead = fake(QW, 131072), fake(INK, 131072), fake(INK, 32768), "http://127.0.0.1:9/v1"
say(loop.s3_check({"researcher": ok_q, "supervisor": ok_i}, AP()) == {"researcher": QW, "supervisor": INK}, "two servers with the 131,072 window pass, each with its model")
m = refused(loop.s3_check, {"supervisor": small}, AP())
say(m is not None and "window of 32768" in m and "does not start" in m, f"a window of 32,768 stops the start: {m}")
m = refused(loop.s3_check, {"researcher": dead}, AP())
say(m is not None and "does not answer" in m, f"a server that does not answer stops the start: {m}")
say(loop.s3_servers(argparse.Namespace(session=None, researcher_server=ok_q, supervisor_server=None), AP()) == {"researcher": ok_q}, "a new session: the options given")
say(loop.s3_servers(argparse.Namespace(session=None, researcher_server=None, supervisor_server=None), AP()) == {}, "a new session without the options: none, as before")
d = tools.SESSIONS / "s3test"
d.mkdir(parents=True, exist_ok=True)
(d / "session.json").write_text(json.dumps({"flags": {"researcher": {"model": QW, "server_id": "local", "server_url": ok_q},
                                                      "supervisor": {"model": INK, "server_id": "local", "server_url": ok_i}}}))
say(loop.s3_servers(argparse.Namespace(session="s3test", researcher_server=None, supervisor_server=None), AP()) == {"researcher": ok_q, "supervisor": ok_i},
    "a continued session keeps its own servers")
m = refused(loop.s3_servers, argparse.Namespace(session="s3test", researcher_server=ok_i, supervisor_server=None), AP())
say(m is not None and "keeps its own researcher's model server" in m, f"another option for a continued session is refused: {m}")
(d / "session.json").write_text(json.dumps({"flags": {"researcher": {"model": QW, "server_id": "local"}}}))
say(loop.s3_servers(argparse.Namespace(session="s3test", researcher_server=None, supervisor_server=None), AP()) == {}, "a continued session without servers of its own: none, as before")


def record(res, sup, s3):
    loop.SERVED.clear()
    loop.RES.update(res)
    loop.SUP.update(sup)
    return refused(loop.s3_record, s3, AP().error)


m = record({"model": QW, "server": "local"}, {"model": INK, "server": "local"}, {"researcher": ok_q, "supervisor": ok_i})
say(m is None and loop.SERVED == {QW: ok_q, INK: ok_i}, f"each agent's model at its own server: {loop.SERVED}")
m = record({"model": QW, "server": "local"}, {"model": "another/model", "server": "local"}, {"researcher": ok_q, "supervisor": ok_i})
say(m is not None and "not the supervisor's model another/model" in m, f"a server serving another model than the agent's is refused: {m}")
m = record({"model": QW, "server": "local"}, {"model": "deepseek/deepseek-v4-flash", "server": "openrouter"}, {"researcher": ok_q, "supervisor": ok_i})
say(m is not None and "on OpenRouter" in m, f"an agent on OpenRouter with a server of its own is refused: {m}")
twin = fake(QW, 131072)
m = record({"model": QW, "server": "local"}, {"model": QW, "server": "local"}, {"researcher": ok_q, "supervisor": twin})
say(m is not None and "two model servers" in m, f"one model at two servers is refused: {m}")
m = record({"model": INK, "server": "local"}, {"model": INK, "server": "local"}, {"researcher": ok_i, "supervisor": ok_i})
say(m is None and loop.SERVED == {INK: ok_i}, "one model in both roles at one server passes")
m = record({"model": QW, "server": "local"}, {"model": None, "server": "local"}, {})
say(m is None and loop.SERVED == {}, "without the options nothing is recorded, as before")
loop.SERVED.clear()

print("S4  the start through main()")
before = sorted(p.name for p in tools.SESSIONS.iterdir())
loop.SERVER_URLS = (ok_q, small)


def start(*extra):
    sys.argv = ["loop.py", "--brief", "long-cable-multi-flow-30", "--arm", "supervised", "--supervisor-model", "local", *extra]
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        try:
            loop.main()
        except SystemExit as e:
            return f"exit {e.code}: {' '.join(err.getvalue().split())[-260:]}"
        except Reached:
            return "reached open_session"
    return "ran on"


class Reached(Exception):
    pass


def stop_here(*a, **k):
    raise Reached()


m = start("--researcher-server", dead)
say(m.startswith("exit 2") and "invalid choice" in m, f"a server outside SERVER_URLS is refused by the option: {m[:160]}")
m = start("--researcher-server", ok_q, "--supervisor-server", small)
say(m.startswith("exit 2") and "window of 32768" in m, f"a window of 32,768 stops the start: {m[-160:]}")
say(sorted(p.name for p in tools.SESSIONS.iterdir()) == before, "and no session folder was made")
loop.API = API0
loop.SERVER_URLS = (ok_q, ok_i)
orig_open = tools.open_session
tools.open_session = stop_here
m = start("--researcher-server", ok_q, "--supervisor-server", ok_i)
say(m == "reached open_session" and loop.API == ok_q, f"two right servers pass and the start goes on (the researcher's server is the model server): {m}, API {loop.API}")
tools.open_session = orig_open
loop.API = API0

print("S5  the real servers, read only")
real = {"GPU 6": "http://127.0.0.1:18000/v1", "GPU 7": "http://127.0.0.1:18001/v1"}
got = {}
for name, url in real.items():
    m = refused(loop.s3_check, {"researcher": url}, AP())
    got[name] = m or loop.s3_check({"researcher": url}, AP())["researcher"]
    say(m is None, f"{name} ({url}): {got[name]}")
end()
