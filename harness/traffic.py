"""Who opened the page and what they did (2026-12-14, the operator: "I want to track who accessed the address and performed what actions,
like a Google Analytics style dashboard, and only I can view that").

record() writes one line per request to checks/traffic.jsonl (mode 600: this account only; not in git, not served over HTTP):
  ts, ip, via, country, who, m (method), path, sid, code, ua, ref
  - via: "public link" (through the Cloudflare tunnel: it connects from this machine's own network address and names the visitor in
    Cf-Connecting-IP), "campus or VPN" (any other address), "this machine" (127.0.0.1: a browser here or an SSH tunnel), "this machine's
    (network address)" (a program here that used the machine's own address).
  - ip and country: for the public link, the visitor's own address and Cloudflare's country code. These headers are believed for the
    log only, and only on a connection from this machine's own address: they never decide what a request may do (control.py's local()).
  - path without its query (a personal link's key is never written); sid: the session a request concerned (/sessions/<id>/..., ?session=).
  - ref: the page the visitor came from (scheme, host and path; no query), when it is another site.
  Static files of the page (.js, .css, pictures, fonts) are not written; the page's minute-by-minute status check is (it gives the visit's length).
summary() reads that log (and, for the time before it, checks/visits.jsonl, which kept the first request of each hour and every page opened)
and adds up what the dashboard (viewer/visitors.html, GET /api/visitors) shows: visitors, visits, pages, sessions looked at, actions."""
import ipaddress, json, os, re, subprocess, threading, time, urllib.parse
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path.home() / "project"   # as tools.py and loop.py: a test server with another HOME keeps its own checks/
TRAFFIC = ROOT / "checks" / "traffic.jsonl"
VISITS = ROOT / "checks" / "visits.jsonl"
PEOPLE = ROOT / "checks" / "people.jsonl"
LOCK = threading.Lock()
STATIC = (".js", ".css", ".png", ".svg", ".ico", ".jpg", ".jpeg", ".gif", ".woff", ".woff2", ".ttf", ".map")
GAP = timedelta(minutes=30)      # a visit ends after 30 minutes without a request (as Google Analytics counts)
NOW_WINDOW = timedelta(minutes=5)


def own_addresses():
    """This machine's own network addresses (the tunnel connects from one of them)."""
    try:
        return set(subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=5).stdout.split())
    except Exception:
        return set()


OWN = own_addresses()


def _ip(text):
    """A visitor's address as the tunnel names it; None for no address, or for this machine's own (loopback) address, which no visitor has."""
    try:
        a = ipaddress.ip_address((text or "").strip())
    except ValueError:
        return None
    return None if a.is_loopback or a.is_unspecified else str(a)


def private(path):
    """Create the file readable by this account only, or narrow an existing one to that."""
    path = Path(path)
    if path.exists():
        os.chmod(path, 0o600)
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        os.close(os.open(path, os.O_CREAT | os.O_WRONLY, 0o600))


def record(h, code, who):
    """One line in checks/traffic.jsonl for request handler h answered with code; who: h.person (called only for a line that is written).
    It never stops a request."""
    try:
        q = urllib.parse.urlparse(h.path)
        path = urllib.parse.unquote(q.path)
        if path.lower().endswith(STATIC):
            return
        who = who() if callable(who) else who
        peer = h.client_address[0]
        ip, via, country = peer, "campus or VPN", None
        if peer == "127.0.0.1":
            via = "this machine"
        elif peer in OWN:
            shown = _ip(h.headers.get("Cf-Connecting-IP"))
            if shown:
                ip, via = shown, "public link"
                c = (h.headers.get("Cf-IPCountry") or "").strip().upper()
                country = c if re.fullmatch(r"[A-Z0-9]{2}", c) and c not in ("XX", "T1") else None
            else:
                via = "this machine (network address)"
        m = re.match(r"/sessions/(s\d+)/", path)
        sid = m.group(1) if m else (urllib.parse.parse_qs(q.query).get("session") or [None])[0]
        ref = h.headers.get("Referer") or ""
        r = urllib.parse.urlparse(ref)
        ref = f"{r.scheme}://{r.netloc}{r.path}" if r.netloc and r.netloc != (h.headers.get("Host") or "") else None
        line = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "ip": ip, "via": via, "country": country, "who": who, "m": h.command,
                "path": path[:200], "sid": sid if sid and re.fullmatch(r"s\d+", sid) else None, "code": int(code) if str(code).isdigit() else None,
                "ua": (h.headers.get("User-Agent") or "")[:200], "ref": ref[:200] if ref else None}
        with LOCK:
            if not TRAFFIC.exists():
                private(TRAFFIC)
            with TRAFFIC.open("a") as f:
                f.write(json.dumps(line) + "\n")
    except Exception:
        pass


# ---------------------------------------------------------------- reading it back

def device(ua):
    """(kind, browser, system) from a User-Agent text."""
    u = ua or ""
    if not u:
        return "unknown", "unknown", "unknown"
    if re.search(r"bot|crawl|spider|curl|wget|python|headless|go-http|preview|WhatsApp|facebookexternalhit|Slack|Telegram|Discord|Twitter|LinkedIn|Skype", u, re.I):
        kind = "program"
    elif re.search(r"iPad|Tablet", u):
        kind = "tablet"
    elif re.search(r"Mobi|iPhone|Android", u):
        kind = "phone"
    else:
        kind = "computer"
    browser = next((name for pat, name in ((r"WhatsApp", "WhatsApp link preview"), (r"Telegram", "Telegram link preview"), (r"Slack", "Slack link preview"),
                                            (r"Discord", "Discord link preview"), (r"facebookexternalhit", "Facebook link preview"), (r"Twitter", "X link preview"),
                                            (r"LinkedIn", "LinkedIn link preview"), (r"Skype", "Skype link preview"), (r"Googlebot", "Google search"),
                                            (r"bingbot", "Bing search"), (r"Edg/", "Edge"), (r"OPR/|Opera", "Opera"), (r"Firefox/", "Firefox"), (r"HeadlessChrome", "Headless Chrome"),
                                            (r"Chrome/|CriOS", "Chrome"), (r"Safari/", "Safari"), (r"curl/", "curl"), (r"python", "Python"))
                    if re.search(pat, u)), "other")
    system = next((name for pat, name in ((r"iPhone|iPad|iOS", "iOS"), (r"Android", "Android"), (r"Mac OS X|Macintosh", "macOS"), (r"Windows", "Windows"),
                                           (r"CrOS", "ChromeOS"), (r"Linux", "Linux")) if re.search(pat, u)), "other")
    return kind, browser, system


def _rows(since):
    """Every recorded request since `since` (a datetime): the traffic log, and before its first line the older visit log."""
    rows, first = [], None
    if TRAFFIC.exists():
        for line in TRAFFIC.open():
            try:
                r = json.loads(line)
                t = datetime.fromisoformat(r["ts"])
            except Exception:
                continue
            first = first or t
            if t >= since:
                rows.append({**r, "t": t, "old": False})
    if VISITS.exists():
        for line in VISITS.open():
            try:
                r = json.loads(line)
                t = datetime.fromisoformat(r["ts"])
            except Exception:
                continue
            if t < since or (first and t >= first):
                continue
            what = r.get("what") or ""
            m = re.match(r"(?:first request this hour: )?(\w+) (\S+)", what)
            path = m.group(2) if m else ""
            who = r.get("who")
            ip = r.get("ip")
            via = "this machine" if ip == "127.0.0.1" else "older log (address not kept)" if ip in OWN else "campus or VPN"
            rows.append({"t": t, "ts": r["ts"], "ip": ip, "via": via, "country": None,
                         "who": None if (who or "").startswith(("this machine", "the network")) else who, "m": m.group(1) if m else "GET",
                         "path": path, "sid": (re.match(r"/sessions/(s\d+)/", path) or [None, None])[1], "code": None,
                         "ua": r.get("browser") or "", "ref": None, "old": True})
    rows.sort(key=lambda r: r["t"])
    return rows, first


def _people(since):
    out = []
    if PEOPLE.exists():
        for line in PEOPLE.open():
            try:
                r = json.loads(line)
                t = datetime.fromisoformat(r["ts"])
            except Exception:
                continue
            if t >= since:
                out.append({**r, "t": t})
    return out


def is_page(r):
    p = r["path"]
    return r["m"] == "GET" and (p in ("/", "/viewer", "/viewer/") or p.endswith(".html"))


ACTION_NAMES = {"/api/session": "start a session", "/api/stop": "stop a session", "/api/brief": "save a brief", "/api/review": "save a review",
                "/api/judge": "save a judgement", "/api/run": "run a simulation", "/api/sweep": "start a sweep", "/api/export": "make an export",
                "/api/rdma": "run an RDMA simulation"}


def summary(days, owner, include_me=False, include_programs=False):
    """What the dashboard shows for the last `days` days (0: today only; None: everything). owner: the account that runs the server;
    its own requests are left out unless include_me; programs (link previews, scripts, search engines) unless include_programs."""
    now = datetime.now()
    since = datetime(2000, 1, 1) if days is None else (now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days))
    rows, first = _rows(since)
    if not include_me:
        rows = [r for r in rows if r.get("who") != owner]
    people = [p for p in _people(since) if include_me or p.get("account") != owner]

    # visitors: a person by account or link name when known, else an address and its browser
    def key(r):
        return ("person", r["who"]) if r.get("who") else ("address", r["ip"], r["ua"])

    visits, open_ = [], {}
    for r in rows:
        k = key(r)
        v = open_.get(k)
        if v is None or r["t"] - v["end"] > GAP:
            kind, browser, system = device(r["ua"])
            v = {"visitor": k, "start": r["t"], "end": r["t"], "ip": r["ip"], "via": r["via"], "country": r.get("country"), "who": r.get("who"),
                 "device": kind, "browser": browser, "system": system, "pages": 0, "requests": 0, "sessions": Counter(), "actions": [],
                 "ref": r.get("ref"), "old": r["old"]}
            visits.append(v)
            open_[k] = v
        v["end"] = r["t"]
        v["requests"] += 1
        v["pages"] += is_page(r)
        if r.get("sid"):
            v["sessions"][r["sid"]] += 1
        v["ref"] = v["ref"] or r.get("ref")
        v["country"] = v["country"] or r.get("country")
        if r["m"] == "POST":
            v["actions"].append({"ts": r["ts"], "what": ACTION_NAMES.get(r["path"], r["path"]), "path": r["path"],
                                 "result": "done" if r.get("code") and r["code"] < 400 else ("refused" if r.get("code") else "unknown")})

    programs = {v["visitor"] for v in visits if v["device"] == "program"}
    if not include_programs:   # as Google Analytics leaves out bots: counted, and named in the totals, but not in the numbers below
        visits = [v for v in visits if v["device"] != "program"]

    # the id an accepted action concerned (people.jsonl), by account and time
    for v in visits:
        for a in v["actions"]:
            if a["result"] == "done":
                t = datetime.fromisoformat(a["ts"])
                hit = next((p for p in people if p.get("account") == v["who"] and abs((p["t"] - t).total_seconds()) <= 5 and p.get("did") == a["path"]), None)
                if hit and hit.get("id"):
                    a["id"] = hit["id"]

    def label(v):
        if v["who"]:
            return v["who"]
        return "address not kept" if v["via"] == "older log (address not kept)" else v["ip"]

    def vjson(v):
        return {"start": v["start"].isoformat(timespec="seconds"), "end": v["end"].isoformat(timespec="seconds"),
                "minutes": round((v["end"] - v["start"]).total_seconds() / 60, 1), "visitor": label(v), "ip": v["ip"], "via": v["via"],
                "country": v["country"], "who": v["who"], "device": v["device"], "browser": v["browser"], "system": v["system"],
                "pages": v["pages"], "requests": v["requests"], "sessions": [s for s, _ in v["sessions"].most_common()], "actions": v["actions"],
                "ref": v["ref"], "old_log": v["old"]}

    visitors = {v["visitor"] for v in visits}
    by_day = defaultdict(lambda: {"visitors": set(), "visits": 0, "pages": 0})
    for v in visits:
        d = by_day[v["start"].date().isoformat()]
        d["visitors"].add(v["visitor"])
        d["visits"] += 1
        d["pages"] += v["pages"]
    start_day = (since if days is not None else (rows[0]["t"] if rows else now)).date()
    days_list = []
    d = start_day
    while d <= now.date():
        x = by_day.get(d.isoformat())
        days_list.append({"day": d.isoformat(), "visitors": len(x["visitors"]) if x else 0, "visits": x["visits"] if x else 0, "pages": x["pages"] if x else 0})
        d += timedelta(days=1)

    sess_views, sess_people = Counter(), defaultdict(set)
    for v in visits:
        for s, n in v["sessions"].items():
            sess_views[s] += n
            sess_people[s].add(v["visitor"])

    def top(counter_of_visitors):
        return [{"name": k, "visitors": len(vs)} for k, vs in sorted(counter_of_visitors.items(), key=lambda kv: (-len(kv[1]), str(kv[0])))]

    groups = {name: defaultdict(set) for name in ("via", "country", "device", "browser", "system", "ref")}
    for v in visits:
        for name in groups:
            groups[name][v[name] or ("unknown" if name == "country" else "none" if name == "ref" else "unknown")].add(v["visitor"])

    hours = None
    if days == 0:   # today: by the hour a visit began
        per = defaultdict(set)
        for v in visits:
            per[v["start"].hour].add(v["visitor"])
        hours = [{"hour": h, "visitors": len(per.get(h, ()))} for h in range(now.hour + 1)]

    durations = [(v["end"] - v["start"]).total_seconds() for v in visits]
    actions = sorted([{**a, "visitor": label(v), "via": v["via"]} for v in visits for a in v["actions"]], key=lambda a: a["ts"], reverse=True)
    return {
        "range_days": days, "since": since.isoformat(timespec="seconds"), "now": now.isoformat(timespec="seconds"), "include_me": include_me,
        "include_programs": include_programs, "programs_left_out": 0 if include_programs else len(programs),
        "full_log_since": first.isoformat(timespec="seconds") if first else None,
        "totals": {"visitors": len(visitors), "visits": len(visits), "pages": sum(v["pages"] for v in visits),
                   "minutes_per_visit": round(sum(durations) / len(durations) / 60, 1) if durations else 0,
                   "sessions_looked_at": len(sess_views), "refused": sum(1 for a in actions if a["result"] == "refused"),
                   "done": sum(1 for a in actions if a["result"] == "done"),
                   "now": len({v["visitor"] for v in visits if now - v["end"] <= NOW_WINDOW})},
        "days": days_list, "hours": hours,
        "sessions": [{"name": s, "visitors": len(sess_people[s]), "views": n} for s, n in sorted(sess_views.items(), key=lambda kv: (-len(sess_people[kv[0]]), -kv[1]))][:30],
        "via": top(groups["via"]), "countries": top(groups["country"]), "devices": top(groups["device"]), "browsers": top(groups["browser"]),
        "systems": top(groups["system"]), "referrers": top(groups["ref"]),
        "visits": [vjson(v) for v in sorted(visits, key=lambda v: v["end"], reverse=True)[:200]],
        "actions": actions[:200],
        "last_ts": rows[-1]["ts"] if rows else None,
    }
