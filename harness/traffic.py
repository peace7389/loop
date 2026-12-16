"""Who opened the page and what they did (2026-12-14, the operator: "I want to track who accessed the address and performed what actions,
like a Google Analytics style dashboard, and only I can view that"; then, of everything that can be known: "Do it all for maximum clarity").

checks/traffic.jsonl (mode 600: this account only; not in git, never served over HTTP) has two kinds of line.
  A request (record(), every request but the page's static files):
    ts, ip, via, country, who, m (method), path, q, sid, code, ua, ref, vid, lang
  - via: "public link" (through the Cloudflare tunnel: it connects from this machine's own network address and names the visitor in
    Cf-Connecting-IP), "campus or VPN" (any other address), "this machine" (127.0.0.1: a browser here or an SSH tunnel), "this machine
    (network address)" (a program here that used the machine's own address).
  - ip and country: for the public link, the visitor's own address and Cloudflare's country code. These headers are believed for the
    log only, and only on a connection from this machine's own address: they never decide what a request may do (control.py's local()).
  - path; q: of the address's query only the page's own view (session, tab, brief, item, from): a personal link's key is never written.
  - sid: the session a request concerned (files the page reads by itself, with the page as referrer, are not written: Home alone reads
    every session's); ref: the site the visitor came from (no query); lang: the browser's Accept-Language;
    vid: the page's visitor cookie (loop_vid, a random number control.py gives a browser on its first page: the same browser on
    another network is the same visitor).
  An event (events(), m "EV": what the page itself reports through POST /api/beacon, viewer/track.js), with ev and e:
    env (screen, window, pixel ratio, time zone, dark mode, touch, languages, and from Chrome its device model, system and browser
    versions), view (a view of the page opened: its address), time (seconds that view was in front, how far down it was seen),
    item (an item picked in a view), click (the visible name of what was clicked; nothing typed is ever sent), hide / back (the tab
    put away, and back). The beacon is rate-limited per address and its texts are cut short; past MAX_LOG no event is written.
summary() reads that log (and, for the time before it, checks/visits.jsonl, which kept the first request of each hour and every page opened)
and adds up what the dashboard (viewer/visitors.html, GET /api/visitors, the owner's alone) shows. It adds, never storing them in the log:
  - place and network of an address from the free offline DB-IP Lite databases in ~/tools/geoip (no address leaves this machine for them;
    "IP Geolocation by DB-IP", CC BY 4.0); the city is approximate (often the provider's nearest hub);
  - the address's own name for itself (reverse DNS through the campus resolver, kept in checks/rdns.json, mode 600), with whether that
    name leads back to the address (anyone can give their address any name: an unconfirmed one is marked)."""
import concurrent.futures, functools, ipaddress, json, os, re, socket, subprocess, threading, time, urllib.parse
from collections import Counter, defaultdict, deque
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path.home() / "project"   # as tools.py and loop.py: a test server with another HOME keeps its own checks/
TRAFFIC = ROOT / "checks" / "traffic.jsonl"
VISITS = ROOT / "checks" / "visits.jsonl"
PEOPLE = ROOT / "checks" / "people.jsonl"
RDNS = ROOT / "checks" / "rdns.json"
MINE = ROOT / "checks" / "visitors_mine.json"   # visitors the owner marked as themselves (their phone, their laptop): mode 600, not in git
GEOIP = Path(os.environ.get("TRAFFIC_GEOIP") or Path.home() / "tools" / "geoip")
LOCK = threading.Lock()
STATIC = (".js", ".css", ".png", ".svg", ".ico", ".jpg", ".jpeg", ".gif", ".woff", ".woff2", ".ttf", ".map")
GAP = timedelta(minutes=30)      # a visit ends after 30 minutes without a request (as Google Analytics counts)
NOW_WINDOW = timedelta(minutes=5)
MAX_LOG = 500 * 2 ** 20          # past this size the page's own reports are no longer written (requests still are)
BEACON_MAX = 16384               # bytes of one report
BEACON_RATE = 60                 # reports a minute from one address
SAFE_Q = ("session", "tab", "brief", "item", "from")
VID = re.compile(r"[0-9a-f]{16,32}")
PAGE_PATHS = ("/", "/viewer", "/viewer/", "/viewer/index.html")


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


def _text(v, n):
    """A text from a visitor, on one line and at most n characters; None if it is not a text or is empty."""
    if not isinstance(v, str):
        return None
    v = re.sub(r"\s+", " ", re.sub(r"[\x00-\x1f\x7f]", " ", v)).strip()
    return v[:n] or None


def where(h):
    """(ip, via, country) of the request handler h's visitor (see the module's text)."""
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
    return ip, via, country


def vid_of(h):
    """The page's visitor cookie of this browser, if it has a well-formed one."""
    for c in (h.headers.get("Cookie") or "").split(";"):
        k, _, v = c.strip().partition("=")
        if k == "loop_vid" and VID.fullmatch(v):
            return v
    return None


def safe_query(query):
    """Of an address's query, only the page's own view (no key, nothing else)."""
    q = [(k, v[:120]) for k, v in urllib.parse.parse_qsl(query or "") if k in SAFE_Q and v]
    return urllib.parse.urlencode(q) or None


def _line(h, who):
    ip, via, country = where(h)
    lang = re.sub(r"[^A-Za-z0-9,;=.*\- ]", "", h.headers.get("Accept-Language") or "")[:80] or None
    return {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "ip": ip, "via": via, "country": country, "who": who, "ua": (h.headers.get("User-Agent") or "")[:200],
            "vid": vid_of(h), "lang": lang}


def _write(lines):
    with LOCK:
        if not TRAFFIC.exists():
            private(TRAFFIC)
        with TRAFFIC.open("a") as f:
            f.write("".join(json.dumps(x) + "\n" for x in lines))


def record(h, code, who):
    """One line in checks/traffic.jsonl for request handler h answered with code; who: h.person (called only for a line that is written).
    It never stops a request. The page's reports (POST /api/beacon) are written by events(), not here."""
    try:
        q = urllib.parse.urlparse(h.path)
        path = urllib.parse.unquote(q.path)
        if path.lower().endswith(STATIC) or path == "/api/beacon":
            return
        r = urllib.parse.urlparse(h.headers.get("Referer") or "")
        if (h.command == "GET" and re.match(r"/(sessions|briefs|trace)/", path) and str(code).isdigit() and int(code) < 400
                and r.netloc == (h.headers.get("Host") or "") and r.path.startswith("/viewer/")):
            return   # a file the page read by itself (Home reads every session's): not what the visitor looked at, which the page reports
        who = who() if callable(who) else who
        line = _line(h, who)
        m = re.match(r"/sessions/(s\d+)/", path)
        sid = m.group(1) if m else (urllib.parse.parse_qs(q.query).get("session") or [None])[0]
        ref = h.headers.get("Referer") or ""
        r = urllib.parse.urlparse(ref)
        ref = f"{r.scheme}://{r.netloc}{r.path}" if r.netloc and r.netloc != (h.headers.get("Host") or "") else None
        line.update({"m": h.command, "path": path[:200], "q": safe_query(q.query), "sid": sid if sid and re.fullmatch(r"s\d+", sid) else None,
                     "code": int(code) if str(code).isdigit() else None, "ref": ref[:200] if ref else None})
        _write([line])
    except Exception:
        pass


# ---------------------------------------------------------------- the page's own reports (viewer/track.js -> POST /api/beacon)

RATE = defaultdict(deque)   # address -> times of its reports in the last minute


def _view(v):
    """A view's address as the page reports it, reduced to its path and the page's own view (no key): '/viewer/?session=s088'."""
    v = _text(v, 400)
    if not v or not v.startswith("/"):
        return None
    u = urllib.parse.urlparse(v)
    q = safe_query("&".join(x for x in u.query.split("&") if not x.startswith("item=")))   # the item picked is its own event
    return (u.path[:120] + ("?" + q if q else "")) or None


def _event(e):
    """One reported event, every field checked and cut short; None if it is not one of the known kinds."""
    k = e.get("ev") if isinstance(e, dict) else None
    out = {}
    if k == "env":
        for f, n, pat in (("screen", 11, r"\d{2,5}x\d{2,5}"), ("vp", 11, r"\d{2,5}x\d{2,5}"), ("tz", 40, r"[A-Za-z0-9_/+\-]+"), ("model", 40, None),
                          ("platform", 20, r"[A-Za-z0-9 ._\-]+"), ("pver", 20, r"[0-9.]+"), ("bver", 40, r"[A-Za-z0-9 ._\-]+")):
            v = _text(e.get(f), n)
            if v and (not pat or re.fullmatch(pat, v)):
                out[f] = v
        if isinstance(e.get("dpr"), (int, float)) and 0.25 <= e["dpr"] <= 10:
            out["dpr"] = round(float(e["dpr"]), 2)
        for f in ("dark", "touch"):
            if isinstance(e.get(f), bool):
                out[f] = e[f]
        if isinstance(e.get("langs"), list):
            out["langs"] = [x for x in (_text(x, 20) for x in e["langs"][:5]) if x and re.fullmatch(r"[A-Za-z0-9\-]+", x)]
    elif k in ("view", "time"):
        out["view"] = _view(e.get("view"))
        if not out["view"]:
            return None
        if k == "time":
            out["s"] = max(0, min(86400, int(e["s"]))) if isinstance(e.get("s"), (int, float)) else 0
            out["depth"] = max(0, min(100, int(e["depth"]))) if isinstance(e.get("depth"), (int, float)) else None
    elif k == "item":
        out["item"] = _text(e.get("item"), 120)
        if not out["item"]:
            return None
    elif k == "click":
        out["label"] = _text(e.get("label"), 80) or "(no visible name)"
        if e.get("view") is not None:
            out["view"] = _view(e.get("view"))     # the view of the page the click was made on
        tag = _text(e.get("tag"), 12)
        out["tag"] = tag.lower() if tag and re.fullmatch(r"[A-Za-z0-9\-]+", tag) else None
    elif k not in ("hide", "back"):
        return None
    return k, out


def events(h, raw, who):
    """Write the events of one report from the page (viewer/track.js). Returns an HTTP code: 204 written, 429 too many from this
    address, 400 not a report, 507 the log is full. Nothing in a report decides anything: it is only written down."""
    ip = where(h)[0]
    now = time.time()
    with LOCK:
        q = RATE[ip]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= BEACON_RATE:
            return 429
        q.append(now)
        if len(RATE) > 5000:
            RATE.clear()
    try:
        if TRAFFIC.exists() and TRAFFIC.stat().st_size > MAX_LOG:
            return 507
        body = json.loads(raw)
    except (ValueError, OSError):
        return 400
    if not isinstance(body, dict) or not isinstance(body.get("ev"), list):
        return 400
    base = _line(h, who)
    pl = body.get("pl") if isinstance(body.get("pl"), str) and re.fullmatch(r"[0-9a-z]{4,16}", body["pl"]) else None
    sent = body.get("now") if isinstance(body.get("now"), (int, float)) else None
    shift = now * 1000 - sent if sent else 0            # the visitor's clock against this one
    lines = []
    for e in body["ev"][:60]:
        got = _event(e)
        if not got:
            continue
        kind, detail = got
        t = (e.get("t") + shift) / 1000 if isinstance(e.get("t"), (int, float)) else now
        t = min(now, max(now - 6 * 3600, t))
        view = detail.get("view") or ""
        sid = (urllib.parse.parse_qs(urllib.parse.urlparse(view).query).get("session") or [None])[0]
        lines.append({**base, "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t)), "m": "EV", "path": urllib.parse.urlparse(view).path or None,
                      "q": None, "sid": sid if sid and re.fullmatch(r"s\d+", sid) else None, "code": None, "ref": None, "pl": pl, "ev": kind, "e": detail})
    if lines:
        _write(lines)
    return 204


# ---------------------------------------------------------------- what an address is: place, network, its own name

CLOUD = re.compile(r"amazon|\baws\b|google|microsoft|azure|digitalocean|\bovh|hetzner|linode|akamai|cloudflare|oracle|alibaba|tencent|contabo|vultr|"
                   r"choopa|scaleway|leaseweb|m247|datacamp|hostinger|godaddy|ionos|hosting|data ?cent(er|re)|\bservers?\b|colocation|fastly|zscaler|"
                   r"cdn77|packet ?hub|clouvider|psychz|quadranet|tzulo|g-core|gcore|constant|vpn|teraswitch|frantech|hivelocity|datapacket|worldstream|"
                   r"stark industries|aeza|\bcloud\b|cogent|choopa|nocix|sharktech|limestone|serverion|hostroyale|pfcloud", re.I)
_GEO = {"readers": None, "tried": 0.0, "file": None}
_GLOCK = threading.Lock()


def _readers():
    with _GLOCK:
        if _GEO["readers"] is None and time.time() - _GEO["tried"] > 600:
            _GEO["tried"] = time.time()
            try:
                import maxminddb
                city = sorted(GEOIP.glob("dbip-city-lite-*.mmdb"))
                asn = sorted(GEOIP.glob("dbip-asn-lite-*.mmdb"))
                if city or asn:
                    _GEO["readers"] = (maxminddb.open_database(str(city[-1])) if city else None, maxminddb.open_database(str(asn[-1])) if asn else None)
                    _GEO["file"] = (city or asn)[-1].name
            except Exception:
                _GEO["readers"] = None
        return _GEO["readers"] or (None, None)


def real_address(ip):
    """Whether ip is a visitor's own public address (not this machine, not the older log's stand-in, not a private one)."""
    try:
        a = ipaddress.ip_address(ip or "")
    except ValueError:
        return False
    return not (a.is_private or a.is_loopback or a.is_unspecified or a.is_link_local or str(a) in OWN)


@functools.lru_cache(maxsize=8192)
def geo(ip):
    """{city, region, country, lat, lon, org, asn, cloud} of an address from the offline databases; {} when not known. lat, lon: the place the
    database gives (degrees, 2 decimals: about a kilometre; the database's own place is a town or a provider's hub, not the visitor's house)."""
    if not real_address(ip):
        try:
            a = ipaddress.ip_address(ip or "")
        except ValueError:
            return {}
        return {"org": "a private address inside a network"} if a.is_private and not a.is_loopback and str(a) not in OWN else {}
    city, asn = _readers()
    out = {}
    try:
        c = city.get(ip) if city else None
        if c:
            out["city"] = (c.get("city") or {}).get("names", {}).get("en")
            out["region"] = ((c.get("subdivisions") or [{}])[0]).get("names", {}).get("en")
            out["country"] = (c.get("country") or {}).get("iso_code")
            loc = c.get("location") or {}
            if isinstance(loc.get("latitude"), (int, float)) and isinstance(loc.get("longitude"), (int, float)):
                out["lat"], out["lon"] = round(loc["latitude"], 2), round(loc["longitude"], 2)
        a = asn.get(ip) if asn else None
        if a:
            out["org"] = a.get("autonomous_system_organization")
            out["asn"] = a.get("autonomous_system_number")
            out["cloud"] = bool(out["org"] and CLOUD.search(out["org"]))
    except Exception:
        pass
    return {k: v for k, v in out.items() if v not in (None, "")}


_HOSTS = {"cache": None}
_PENDING = {}
_HLOCK = threading.Lock()
_POOL = concurrent.futures.ThreadPoolExecutor(max_workers=8, thread_name_prefix="rdns")


def _lookup(ip):
    """The address's own name (reverse DNS) and whether that name leads back to the address."""
    try:
        host = socket.gethostbyaddr(ip)[0].rstrip(".")[:120]
    except Exception:
        return {"h": "", "ok": False}
    try:
        ok = ip in {x[4][0] for x in socket.getaddrinfo(host, None)}
    except Exception:
        ok = False
    return {"h": host, "ok": ok}


def hosts(ips, wait=1.5):
    """{ip: {"h": name, "ok": confirmed}} for the addresses whose name is known; asks for the others in the background (waits at most
    `wait` seconds) and returns how many are still being asked. A failed answer is asked again after a day, a name after 30 days."""
    now, ips = time.time(), set(ips)
    with _HLOCK:
        if _HOSTS["cache"] is None:
            try:
                _HOSTS["cache"] = json.loads(RDNS.read_text())
            except Exception:
                _HOSTS["cache"] = {}
        cache = _HOSTS["cache"]
        for ip in ips:
            c = cache.get(ip)
            if ip not in _PENDING and (c is None or now - c.get("t", 0) > (30 * 86400 if c.get("h") else 86400)):
                _PENDING[ip] = _POOL.submit(_lookup, ip)
        waiting = [f for ip, f in _PENDING.items() if ip in ips]
    if waiting:
        concurrent.futures.wait(waiting, timeout=wait)
    with _HLOCK:
        done = [ip for ip, f in _PENDING.items() if f.done()]
        for ip in done:
            cache[ip] = {**_PENDING.pop(ip).result(), "t": now}
        if done:
            try:
                private(RDNS)
                RDNS.write_text(json.dumps(cache))
            except OSError:
                pass
        return {ip: cache[ip] for ip in ips if ip in cache and cache[ip].get("h")}, sum(1 for ip in ips if ip in _PENDING)


def domain(host):
    """The registered name a host name belongs to: 'bzq-79-180.red.bezeqint.net' -> 'bezeqint.net', 'x.technion.ac.il' -> 'technion.ac.il'."""
    parts = (host or "").lower().rstrip(".").split(".")
    if len(parts) >= 3 and len(parts[-1]) == 2 and parts[-2] in ("ac", "co", "com", "net", "org", "gov", "edu", "or", "ne", "go", "mil", "ltd", "plc", "muni", "k12"):
        return ".".join(parts[-3:])
    return ".".join(parts[-2:]) if len(parts) >= 2 else (host or None)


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


def versions(ua, env):
    """(system with its version, browser with its version, device model) as exactly as the browser tells: Chrome's own report (env)
    first, else the User-Agent text (which hides some, e.g. every Mac says macOS 10.15.7)."""
    u, env = ua or "", env or {}
    _, browser, system = device(u)
    sysv = None
    pv, plat = env.get("pver"), env.get("platform")
    if pv and plat:
        parts = pv.split(".")
        major = int(parts[0]) if parts[0].isdigit() else 0
        if plat == "Windows":     # Chrome's platform version: 13 and above is Windows 11
            sysv = "Windows 11" if major >= 13 else "Windows 10"
        elif plat == "macOS":
            sysv = "macOS " + ".".join(parts[:2])
        else:
            sysv = plat + (f" {major}" if major else "")
    if not sysv:
        m = re.search(r"(?:iPhone|CPU) OS (\d+)_(\d+)", u) or re.search(r"Android (\d+)(?:\.(\d+))?", u) or re.search(r"Windows NT (\d+\.\d+)", u)
        if m and system == "iOS":
            sysv = f"iOS {m.group(1)}.{m.group(2)}"
        elif m and system == "Android":
            sysv = f"Android {m.group(1)}"
        elif m and system == "Windows":
            sysv = "Windows 10 or 11"
        else:
            sysv = system
    bv = env.get("bver")
    if not bv:
        m = re.search(r"(?:Edg|OPR|Firefox|Chrome|CriOS|Version)/(\d+)", u)
        bv = f"{browser} {m.group(1)}" if m and browser in ("Edge", "Opera", "Firefox", "Chrome", "Safari") else browser
    model = env.get("model") or (re.search(r"\b(iPhone|iPad)\b", u) or [None, None])[1]
    return sysv, bv, model


_BRIEF = {}


def brief_of(sid):
    """The brief a research session worked on (its session.json), for naming what a visitor opened."""
    if sid in _BRIEF:
        return _BRIEF[sid]
    b = None
    if re.fullmatch(r"s\d+", sid or ""):
        try:
            b = json.loads((ROOT / "sessions" / sid / "session.json").read_text()).get("brief")
        except Exception:
            pass
    if isinstance(b, str):
        _BRIEF[sid] = b      # remembered once known (a running session may have none yet)
    return b if isinstance(b, str) else None


def view_name(addr):
    """A plain name for an address of the page: 'Session s088 (long-cable-compare-3)', 'Compare sessions · brief x', 'Home'."""
    u = urllib.parse.urlparse(addr or "")
    q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
    p = u.path
    named = {"/viewer/visitors.html": "Visitor dashboard", "/viewer/index_runs.html": "Earlier page: runs compared",
             "/viewer/index_full.html": "Earlier page: system, packet events, older control page"}.get(p)
    if named:
        return named
    if p not in PAGE_PATHS:
        return p or "?"
    tab, sid = q.get("tab"), q.get("session")
    if tab == "compare":
        return "Compare sessions" + (f" · brief {q['brief']}" if q.get("brief") else "")
    if tab == "new":
        return "New session form" + (f" · from {q['from']}" if q.get("from") else "")
    if sid:
        b = brief_of(sid)
        return f"Session {sid}" + (f" ({b})" if b else "") + (" · Operator tab" if tab == "operator" else "")
    return "Home"


_CACHE = {"ino": None, "pos": 0, "rows": [], "first": None}
_CLOCK = threading.Lock()


def _traffic_rows():
    """Every line of the traffic log, read once: each call reads only what was added since the last."""
    with _CLOCK:
        try:
            st = TRAFFIC.stat()
        except FileNotFoundError:
            return [], None
        if _CACHE["ino"] != st.st_ino or st.st_size < _CACHE["pos"]:
            _CACHE.update(ino=st.st_ino, pos=0, rows=[], first=None)
        with TRAFFIC.open("rb") as f:
            f.seek(_CACHE["pos"])
            chunk = f.read()
        end = chunk.rfind(b"\n") + 1          # whole lines only: a line being written is read next time
        for line in chunk[:end].splitlines():
            try:
                r = json.loads(line)
                t = datetime.fromisoformat(r["ts"])
            except Exception:
                continue
            _CACHE["first"] = _CACHE["first"] or t
            _CACHE["rows"].append({**r, "t": t, "old": False})
        _CACHE["pos"] += end
        return list(_CACHE["rows"]), _CACHE["first"]


def _rows():
    """Every recorded request and event: the traffic log, and before its first line the older visit log."""
    rows, first = _traffic_rows()
    if VISITS.exists():
        for line in VISITS.open():
            try:
                r = json.loads(line)
                t = datetime.fromisoformat(r["ts"])
            except Exception:
                continue
            if first and t >= first:
                continue
            what = r.get("what") or ""
            m = re.match(r"(?:first request this hour: )?(\w+) (\S+)", what)
            full = m.group(2) if m else ""
            path, _, query = full.partition("?")
            who = r.get("who")
            ip = r.get("ip")
            via = "this machine" if ip == "127.0.0.1" else "older log (address not kept)" if ip in OWN else "campus or VPN"
            rows.append({"t": t, "ts": r["ts"], "ip": ip, "via": via, "country": None,
                         "who": None if (who or "").startswith(("this machine", "the network")) else who, "m": m.group(1) if m else "GET",
                         "path": path, "q": safe_query(query), "sid": (re.match(r"/sessions/(s\d+)/", path) or [None, None])[1], "code": None,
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
    p = r["path"] or ""
    return r["m"] == "GET" and (p in PAGE_PATHS or p.endswith(".html"))


ACTION_NAMES = {"/api/session": "start a session", "/api/stop": "stop a session", "/api/brief": "save a brief", "/api/review": "save a review",
                "/api/judge": "save a judgement", "/api/run": "run a simulation", "/api/sweep": "start a sweep", "/api/export": "make an export",
                "/api/rdma": "run an RDMA simulation"}


def _browsers(rows):
    """The visitor cookie of the page load around each request that carried none (a browser's first page comes before its cookie):
    the cookie of the same address and browser within 30 minutes, the nearest one before it, else after it. {row index: vid}."""
    out, last = {}, {}
    for i, r in enumerate(rows):
        k = (r.get("ip"), r.get("ua"))
        if r.get("vid"):
            last[k] = (r["t"], r["vid"])
        elif k in last and r["t"] - last[k][0] <= GAP:
            out[i] = last[k][1]
    last = {}
    for i in range(len(rows) - 1, -1, -1):
        r = rows[i]
        k = (r.get("ip"), r.get("ua"))
        if r.get("vid"):
            last[k] = (r["t"], r["vid"])
        elif i not in out and k in last and last[k][0] - r["t"] <= GAP:
            out[i] = last[k][1]
    return out


def mine():
    """The visitors the owner marked as themselves on the dashboard (2026-12-16, the operator, of their own iPhone and MacBook through the
    public link: "I dont need to check this two"): {visitor key: when it was marked}. Left out with the owner's own visits."""
    try:
        d = json.loads(MINE.read_text())
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def mark_mine(key, yes):
    """Mark a visitor (its key as the dashboard gives it, e.g. "browser|<the page's random number>") as the owner, or take the mark off."""
    if not isinstance(key, str) or not re.fullmatch(r"(browser\|[0-9a-f]{16,32}|address\|[0-9a-fA-F.:]{2,45}\|.{0,400})", key):
        return None
    with LOCK:
        d = mine()
        if yes:
            d[key] = datetime.now().isoformat(timespec="seconds")
        else:
            d.pop(key, None)
        tmp = MINE.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(d, f, indent=1)
        os.replace(tmp, MINE)
    return {"key": key, "mine": bool(yes), "marked": len(d)}


FOCUS = ("via", "country", "device", "browser", "system", "ref", "city", "org", "network", "lang", "screen", "tz", "newret", "sysv")
FOCUS_ALSO = ("visitor", "session")   # a visitor's own key; a research session the visit opened


def summary(days, owner, include_me=False, include_programs=False, focus=None):
    """What the dashboard shows for the last `days` days (0: today only; None: everything). owner: the account that runs the server;
    its own requests, and the visitors it marked as itself (mine()), are left out unless include_me; programs (link previews, scripts,
    search engines) unless include_programs.
    focus: [(field, value)] of FOCUS or FOCUS_ALSO: only the visits that match all of them are counted."""
    now = datetime.now()
    since = datetime(2000, 1, 1) if days is None else (now.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days))
    rows, first = _rows()     # everything: whether a visitor is new needs their first visit ever
    if not include_me:
        rows = [r for r in rows if r.get("who") != owner]
    linked = _browsers(rows)
    people = [p for p in _people(since) if include_me or p.get("account") != owner]

    # a visitor: a person by account or link name; else a browser by the page's cookie; else an address and its browser
    def key(i, r):
        if r.get("who"):
            return ("person", r["who"])
        vid = r.get("vid") or linked.get(i)
        return ("browser", vid) if vid else ("address", r["ip"], r["ua"])

    def vkey(k):
        return "|".join(str(x) for x in k)

    visits, open_ = [], {}
    for i, r in enumerate(rows):
        k = key(i, r)
        v = open_.get(k)
        if v is None or r["t"] - v["end"] > GAP:
            kind, browser, system = device(r["ua"])
            v = {"visitor": k, "start": r["t"], "end": r["t"], "ip": r["ip"], "ips": [], "via": r["via"], "country": r.get("country"), "who": r.get("who"),
                 "device": kind, "browser": browser, "system": system, "ua": r["ua"], "pages": 0, "views": 0, "clicks": 0, "requests": 0,
                 "sessions": Counter(), "actions": [], "ref": r.get("ref"), "old": r["old"], "lang": None, "env": None, "steps": [], "active": 0, "timed": False, "at": None,
                 "ran": False}
            visits.append(v)
            open_[k] = v
        v["end"] = max(v["end"], r["t"])
        if r["ip"] not in v["ips"]:
            v["ips"].append(r["ip"])
        v["country"] = v["country"] or r.get("country")
        v["lang"] = v["lang"] or r.get("lang")
        v["ref"] = v["ref"] or r.get("ref")
        if r.get("sid") and (r.get("ev") == "view" if r["m"] == "EV" else is_page(r) or r["old"]):   # a session opened: its page loaded or its view opened (not the page's own background reads)
            v["sessions"][r["sid"]] += 1
        if r["m"] == "EV" or r["path"].startswith("/api/"):   # the page's script reported, or the page asked the server something: it ran
            v["ran"] = True
        if r["m"] == "EV":
            ev, e = r.get("ev"), r.get("e") or {}
            if ev == "env":
                v["env"] = v["env"] or e
            elif ev == "view":
                v["views"] += 1
                v["at"] = view_name(e.get("view"))
                v["steps"].append({"t": r["t"], "kind": "view", "text": v["at"], "view": e.get("view")})
            elif ev == "time":
                v["active"] += e.get("s") or 0
                v["timed"] = True
                for s in reversed(v["steps"]):   # the page reports a view's time in parts (each time the tab is put away, and each minute)
                    if s["kind"] in ("view", "load") and s.get("view") == e.get("view"):
                        s["s"] = s.get("s", 0) + (e.get("s") or 0)
                        if e.get("depth") is not None:
                            s["depth"] = max(s.get("depth") or 0, e["depth"])
                        break
            elif ev == "item":
                v["steps"].append({"t": r["t"], "kind": "item", "text": e.get("item")})
            elif ev == "click" and e.get("tag") == "select" and not str(e.get("label") or "").startswith("chose "):
                pass   # the click that opened a list, reported before 2026-12-15 beside the choice made in it: the choice alone is the click
            elif ev == "click":
                v["clicks"] += 1
                v["steps"].append({"t": r["t"], "kind": "click", "text": e.get("label"), "tag": e.get("tag"),
                                   "on": view_name(e["view"]) if e.get("view") else v["at"]})
            elif ev in ("hide", "back"):
                if not (v["steps"] and v["steps"][-1]["kind"] == ev):
                    v["steps"].append({"t": r["t"], "kind": ev})
            continue
        v["requests"] += 1
        if is_page(r):
            v["pages"] += 1
            addr = r["path"] + ("?" + r["q"] if r.get("q") else "")
            v["at"] = view_name(addr)
            v["steps"].append({"t": r["t"], "kind": "load", "text": v["at"], "view": _view(addr)})
        if r["m"] == "POST":
            a = {"ts": r["ts"], "what": ACTION_NAMES.get(r["path"], r["path"]), "path": r["path"],
                 "result": "done" if r.get("code") and r["code"] < 400 else ("refused" if r.get("code") else "unknown")}
            v["actions"].append(a)
            v["steps"].append({"t": r["t"], "kind": "action", "text": f"{a['what']}: {a['result']}", "result": a["result"], "on": v["at"]})

    # Since the page reports itself (track.js), a visit that never ran the page (no report from it, no question to the server) is a program
    # under a browser's name: a link checker or a scanner that only downloads the page. 12-14 evening: 18 of 27 'browsers' were such
    # (data centres, Tor exits, a 2014 Firefox), arriving in a burst when the address was shared. A person by account or link stays a person.
    reported = min((r["t"] for r in rows if r["m"] == "EV"), default=None)
    # A visit from this server's own network address (not the tunnel, no account) is a program here too: no outside visitor has that address.
    for v in visits:
        if v["device"] == "program" or v["who"] or v["old"]:
            continue
        if v["via"] == "this machine (network address)":
            v["device"], v["program_why"] = "program", "server"
        elif reported and v["start"] >= reported and not v["ran"]:
            v["device"], v["program_why"] = "program", "never ran"
    marked = mine()
    for v in visits:
        v["mine"] = vkey(v["visitor"]) in marked
    if not include_me:
        visits = [v for v in visits if not v["mine"]]
    first_visit = {}
    for v in visits:
        first_visit.setdefault(v["visitor"], v["start"])
    programs = {v["visitor"] for v in visits if v["device"] == "program" and v["start"] >= since}
    visits = [v for v in visits if v["start"] >= since and (include_programs or v["device"] != "program")]

    # the id an accepted action concerned (people.jsonl), by account and time
    for v in visits:
        for a in v["actions"]:
            if a["result"] == "done":
                t = datetime.fromisoformat(a["ts"])
                hit = next((p for p in people if p.get("account") == v["who"] and abs((p["t"] - t).total_seconds()) <= 5 and p.get("did") == a["path"]), None)
                if hit and hit.get("id"):
                    a["id"] = hit["id"]

    # what each address is
    addrs = sorted({ip for v in visits for ip in v["ips"] if real_address(ip)})
    named, asking = hosts(addrs)
    for v in visits:
        g = geo(v["ip"]) if not v["old"] else {}
        v["geo"] = g
        v["country"] = v["country"] or g.get("country")
        hn = named.get(v["ip"]) or {}
        v["host"], v["host_ok"] = hn.get("h"), hn.get("ok")
        v["sysv"], v["bver"], v["model"] = versions(v["ua"], v["env"])
        v["langs"] = (v["env"] or {}).get("langs") or [x.split(";")[0].strip() for x in (v["lang"] or "").split(",") if x.split(";")[0].strip()][:5]
        v["new"] = first_visit.get(v["visitor"]) == v["start"]

    def label(v):
        if v["who"]:
            return v["who"]
        return "address not kept" if v["via"] == "older log (address not kept)" else v["ip"]

    def place(v):
        g = v["geo"]
        if v["via"] == "older log (address not kept)":
            return "address not kept"
        if g.get("city") or g.get("region"):
            return ", ".join(x for x in (g.get("city"), g.get("region") if g.get("region") != g.get("city") else None) if x) + (f" ({v['country']})" if v["country"] else "")
        return "unknown"

    def lang(v):
        return v["langs"][0].split("-")[0].lower() if v["langs"] else "unknown"

    old = "older log (address not kept)"
    for v in visits:   # what a visit is, by each breakdown of the dashboard (the same values its cards count, and a focus picks)
        v["vals"] = {"via": v["via"], "country": v["country"] or "unknown", "device": v["device"], "browser": v["browser"], "system": v["system"],
                     "ref": v["ref"] or "none", "city": place(v), "org": "address not kept" if v["via"] == old else v["geo"].get("org") or "unknown",
                     "network": "address not kept" if v["via"] == old else domain(v["host"]) if v["host"] else "no name", "lang": lang(v),
                     "screen": (v["env"] or {}).get("screen") or "not reported", "tz": (v["env"] or {}).get("tz") or "not reported",
                     "newret": "new" if v["new"] else "returning", "sysv": v["sysv"] or "unknown"}

    # a focus (2026-12-14, the operator: "select visitor or origin to focus on their behaviors"): only the visits that match every
    # field and value given; everything below (totals, days, cards, tables) is counted from those alone
    for field, value in focus or ():
        if field == "visitor":
            visits = [v for v in visits if vkey(v["visitor"]) == value]
        elif field == "session":
            visits = [v for v in visits if value in v["sessions"]]
        elif field in FOCUS:
            visits = [v for v in visits if v["vals"].get(field) == value]

    def once(v):   # a page load that the page itself also reported as a view: once
        st = v["steps"]
        return [s for i, s in enumerate(st) if not (s["kind"] == "load" and any(x["kind"] == "view" and x["text"] == s["text"]
                                                                                 and 0 <= (x["t"] - s["t"]).total_seconds() <= 30 for x in st[i + 1:i + 8]))]

    def steps(v):
        return [{k: (x.isoformat(timespec="seconds") if k == "t" else x) for k, x in s.items() if k != "view"} for s in once(v)][:150]

    def vjson(v, n):
        env = v["env"] or {}
        g = v["geo"]
        return {"id": n, "key": vkey(v["visitor"]), "start": v["start"].isoformat(timespec="seconds"), "end": v["end"].isoformat(timespec="seconds"),
                "minutes": round((v["end"] - v["start"]).total_seconds() / 60, 1), "active_s": v["active"] if v["timed"] else None,
                "visitor": label(v), "ip": v["ip"], "ips": [x for x in v["ips"] if x != v["ip"]][:5], "via": v["via"], "country": v["country"], "who": v["who"],
                "browser_id": v["visitor"][1][:6] if v["visitor"][0] == "browser" else None, "new": v["new"],
                "city": g.get("city"), "region": g.get("region"), "org": g.get("org"), "asn": g.get("asn"), "cloud": g.get("cloud", False),
                "host": v["host"], "host_ok": v["host_ok"], "device": v["device"], "program_why": v.get("program_why"), "browser": v["browser"], "system": v["system"],
                "sysv": v["sysv"], "bver": v["bver"], "model": v["model"], "langs": v["langs"], "screen": env.get("screen"), "vp": env.get("vp"),
                "dpr": env.get("dpr"), "tz": env.get("tz"), "dark": env.get("dark"), "touch": env.get("touch"),
                "pages": v["pages"], "views": v["views"], "clicks": v["clicks"], "requests": v["requests"],
                "sessions": [s for s, _ in v["sessions"].most_common()], "actions": v["actions"], "ref": v["ref"], "old_log": v["old"], "steps": steps(v), "mine": v["mine"]}

    ordered = sorted(visits, key=lambda v: v["end"], reverse=True)
    vis_json = [vjson(v, n) for n, v in enumerate(ordered[:300])]

    # who clicked what, on which view, when: every click, view opened and action of the time chosen, newest first
    log = []
    for v in visits:
        g = v["geo"]
        who = {"visitor": label(v), "who": v["who"], "key": vkey(v["visitor"]), "ip": v["ip"], "via": v["via"], "new": v["new"],
               "place": ", ".join(x for x in (g.get("city"), v["country"]) if x) or None, "org": g.get("org"), "cloud": g.get("cloud", False),
               "host": v["host"], "device": v["device"], "dev": " · ".join(x for x in (v["model"], v["sysv"], v["bver"]) if x),
               "browser_id": v["visitor"][1][:6] if v["visitor"][0] == "browser" else None}
        for s in once(v):
            if s["kind"] in ("click", "action", "view", "load"):
                log.append({"t": s["t"].isoformat(timespec="seconds"), "kind": s["kind"], "text": s["text"], "result": s.get("result"),
                            "on": s.get("on") if s["kind"] in ("click", "action") else s["text"], **who})
    log.sort(key=lambda x: x["t"], reverse=True)

    visitors = {v["visitor"] for v in visits}
    by_day = defaultdict(lambda: {"visitors": set(), "visits": 0, "pages": 0, "new": set()})
    for v in visits:
        d = by_day[v["start"].date().isoformat()]
        d["visitors"].add(v["visitor"])
        d["visits"] += 1
        d["pages"] += v["pages"]
        if v["new"]:
            d["new"].add(v["visitor"])
    start_day = (since if days is not None else (visits[0]["start"] if visits else now)).date()
    days_list = []
    d = start_day
    while d <= now.date():
        x = by_day.get(d.isoformat())
        days_list.append({"day": d.isoformat(), "visitors": len(x["visitors"]) if x else 0, "visits": x["visits"] if x else 0,
                          "pages": x["pages"] if x else 0, "new": len(x["new"]) if x else 0})
        d += timedelta(days=1)

    sess_views, sess_people = Counter(), defaultdict(set)
    for v in visits:
        for s, n in v["sessions"].items():
            sess_views[s] += n
            sess_people[s].add(v["visitor"])

    def top(counter_of_visitors):
        return [{"name": k, "visitors": len(vs)} for k, vs in sorted(counter_of_visitors.items(), key=lambda kv: (-len(kv[1]), str(kv[0])))]

    groups = {name: defaultdict(set) for name in FOCUS}
    for v in visits:
        for name, val in v["vals"].items():
            groups[name][val].add(v["visitor"])

    view_people, view_opens, view_secs, view_depth = defaultdict(set), Counter(), defaultdict(list), defaultdict(list)
    click_people, click_n = defaultdict(set), Counter()
    for v in visits:
        for s in steps(v):
            if s["kind"] in ("view", "load"):
                view_people[s["text"]].add(v["visitor"])
                view_opens[s["text"]] += 1
                if "s" in s:
                    view_secs[s["text"]].append(s["s"])
                if s.get("depth") is not None:
                    view_depth[s["text"]].append(s["depth"])
            elif s["kind"] == "click":
                click_people[s["text"]].add(v["visitor"])
                click_n[s["text"]] += 1

    # one row per visitor (as Google Analytics' user explorer): their visits in this time, newest first
    per = {}
    for n, v in enumerate(ordered):
        p = per.setdefault(vkey(v["visitor"]), {"key": vkey(v["visitor"]), "visitor": label(v), "first_ever": first_visit[v["visitor"]].isoformat(timespec="seconds"),
                                                "last": v["end"].isoformat(timespec="seconds"), "visits": 0, "minutes": 0, "active_s": 0, "views": 0, "clicks": 0,
                                                "pages": 0, "ips": set(), "visit_ids": [], "place": place(v), "org": v["geo"].get("org"), "host": v["host"],
                                                "device": v["device"], "browser": v["bver"], "system": v["sysv"], "model": v["model"],
                                                "browser_id": v["visitor"][1][:6] if v["visitor"][0] == "browser" else None, "via": v["via"],
                                                "country": v["country"], "sessions": Counter(), "mine": v["mine"]})
        p["visits"] += 1
        p["minutes"] += (v["end"] - v["start"]).total_seconds() / 60
        p["active_s"] += v["active"]
        p["views"] += v["views"] or v["pages"]
        p["clicks"] += v["clicks"]
        p["pages"] += v["pages"]
        p["ips"].update(x for x in v["ips"] if real_address(x))
        p["sessions"].update(v["sessions"])
        if n < 300:
            p["visit_ids"].append(n)
    people_rows = sorted(per.values(), key=lambda p: p["last"], reverse=True)[:200]
    for p in people_rows:
        p["ips"], p["minutes"] = len(p["ips"]), round(p["minutes"], 1)
        p["sessions"] = [s for s, _ in p["sessions"].most_common(8)]
        p["new"] = p["first_ever"] >= since.isoformat()

    # where they came from, for the map (2026-12-15, the operator: "a map showing where visitors come from"; "when I click a point it should
    # show relevant visitor information"): one point per place (the Cities card's own name for it, which is also its focus value), at the
    # address database's latitude and longitude; of each visitor there, what they did in their visits from that place
    pts, placed = {}, set()
    for n, v in enumerate(ordered):
        g = v["geo"]
        if v["via"] == old or g.get("lat") is None or g.get("lon") is None:
            continue
        placed.add(v["visitor"])
        name = v["vals"]["city"]
        pt = pts.setdefault(name, {"name": name, "city": g.get("city"), "region": g.get("region"), "country": v["country"], "lat": g["lat"], "lon": g["lon"],
                                   "visits": 0, "who": {}})
        pt["visits"] += 1
        w = pt["who"].setdefault(vkey(v["visitor"]), {"key": vkey(v["visitor"]), "visitor": label(v), "new": False, "first_ever": first_visit[v["visitor"]].isoformat(timespec="seconds"),
                                                      "last": v["end"].isoformat(timespec="seconds"), "orgs": [], "cloud": False, "hosts": [], "device": v["device"],
                                                      "dev": " · ".join(x for x in (v["model"], v["sysv"], v["bver"]) if x) or f"{v['browser']} on {v['system']}",
                                                      "browser_id": v["visitor"][1][:6] if v["visitor"][0] == "browser" else None, "via": v["via"],
                                                      "visits": 0, "minutes": 0.0, "views": 0, "clicks": 0, "sessions": Counter(), "visit_ids": []})
        w["visits"] += 1
        w["new"] = w["new"] or v["new"]
        w["minutes"] += (v["end"] - v["start"]).total_seconds() / 60
        w["views"] += v["views"] or v["pages"]
        w["clicks"] += v["clicks"]
        w["sessions"].update(v["sessions"])
        w["cloud"] = w["cloud"] or bool(g.get("cloud"))
        for f, x in (("orgs", g.get("org")), ("hosts", v["host"])):
            if x and x not in w[f]:
                w[f].append(x)
        if n < 300:
            w["visit_ids"].append(n)
    places = []
    for pt in pts.values():
        who = sorted(pt.pop("who").values(), key=lambda w: w["last"], reverse=True)
        for w in who:
            w["minutes"], w["sessions"] = round(w["minutes"], 1), [s for s, _ in w["sessions"].most_common(8)]
        places.append({**pt, "visitors": len(who), "cloud_visitors": sum(1 for w in who if w["cloud"]), "new_visitors": sum(1 for w in who if w["new"]),
                       "people": who[:60]})
    places.sort(key=lambda x: (-x["visitors"], x["name"]))

    hours = None
    if days == 0:   # today: by the hour a visit began
        ph = defaultdict(set)
        for v in visits:
            ph[v["start"].hour].add(v["visitor"])
        hours = [{"hour": h, "visitors": len(ph.get(h, ()))} for h in range(now.hour + 1)]

    durations = [(v["end"] - v["start"]).total_seconds() for v in visits if not v["old"]]
    actives = [v["active"] for v in visits if v["timed"]]
    actions = sorted([{**a, "visitor": label(v), "via": v["via"]} for v in visits for a in v["actions"]], key=lambda a: a["ts"], reverse=True)
    new_visitors = {v["visitor"] for v in visits if v["new"]}
    return {
        "range_days": days, "focus": [list(f) for f in focus or ()], "since": since.isoformat(timespec="seconds"), "now": now.isoformat(timespec="seconds"), "include_me": include_me,
        "marked_mine": len(mine()),
        "include_programs": include_programs, "programs_left_out": 0 if include_programs else len(programs),
        "full_log_since": first.isoformat(timespec="seconds") if first else None, "geo_db": _GEO["file"], "names_pending": asking,
        "totals": {"visitors": len(visitors), "new_visitors": len(new_visitors), "returning_visitors": len(visitors - new_visitors),
                   "visits": len(visits), "pages": sum(v["pages"] for v in visits), "views": sum(v["views"] or v["pages"] for v in visits),
                   "clicks": sum(v["clicks"] for v in visits),
                   "minutes_per_visit": round(sum(durations) / len(durations) / 60, 1) if durations else 0,
                   "active_minutes_per_visit": round(sum(actives) / len(actives) / 60, 1) if actives else None,
                   "sessions_looked_at": len(sess_views), "refused": sum(1 for a in actions if a["result"] == "refused"),
                   "done": sum(1 for a in actions if a["result"] == "done"),
                   "now": len({v["visitor"] for v in visits if now - v["end"] <= NOW_WINDOW and not (v["steps"] and v["steps"][-1]["kind"] == "hide")})},
        "days": days_list, "hours": hours,
        "sessions": [{"name": s, "brief": brief_of(s), "visitors": len(sess_people[s]), "views": n} for s, n in sorted(sess_views.items(), key=lambda kv: (-len(sess_people[kv[0]]), -kv[1]))][:30],
        "via": top(groups["via"]), "countries": top(groups["country"]), "devices": top(groups["device"]), "browsers": top(groups["browser"]),
        "systems": top(groups["sysv"]), "referrers": top(groups["ref"]), "cities": top(groups["city"]),
        "orgs": [{**o, "cloud": bool(CLOUD.search(o["name"]))} for o in top(groups["org"])],
        "places": places, "no_point": len({v["visitor"] for v in visits} - placed),   # visitors with no visit the map can place
        "networks": top(groups["network"]), "languages": top(groups["lang"]), "screens": top(groups["screen"]), "timezones": top(groups["tz"]),
        "newret": top(groups["newret"]),
        "views": [{"name": k, "visitors": len(vs), "opens": view_opens[k], "avg_s": round(sum(view_secs[k]) / len(view_secs[k])) if view_secs[k] else None,
                   "avg_depth": round(sum(view_depth[k]) / len(view_depth[k])) if view_depth[k] else None}
                  for k, vs in sorted(view_people.items(), key=lambda kv: (-len(kv[1]), -view_opens[kv[0]]))][:40],
        "clicks": [{"name": k, "visitors": len(vs), "clicks": click_n[k]} for k, vs in sorted(click_people.items(), key=lambda kv: (-len(kv[1]), -click_n[kv[0]]))][:40],
        "people": people_rows,
        "log": log[:3000], "log_total": len(log),
        "visits": vis_json,
        "actions": actions[:200],
        "last_ts": rows[-1]["ts"] if rows else None,
    }
