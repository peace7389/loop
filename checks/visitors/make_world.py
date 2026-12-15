"""The world outline of the visitor dashboard's map (viewer/world.json), made once from Natural Earth's countries (public domain) as the
world-atlas package carries them (countries-50m.json, world-atlas 2.0.2, ISC; its npm checksum checked when it was fetched, 2026-12-15).
Equal Earth projection, Antarctica left out; the page puts a visitor's place on it with the same projection (viewer/visitors.html, project()).
    python3 -I make_world.py COUNTRIES_TOPOJSON OUT_JSON
Out: {"w", "h", "k", "x0", "y0", "land": one SVG path of every country, "borders": one SVG path of the borders between countries}; a point at
longitude and latitude (degrees) is at (k * X + x0, k * Y + y0), X and Y from ee() below."""
import json, math, sys

A1, A2, A3, A4, M = 1.340264, -0.081106, 0.000893, 0.003796, math.sqrt(3) / 2


def ee(lon, lat):
    """Equal Earth, unscaled; y grows southwards (as on a screen)."""
    lam, phi = math.radians(lon), math.radians(lat)
    t = math.asin(M * math.sin(phi))
    t2 = t * t
    t6 = t2 * t2 * t2
    x = lam * math.cos(t) / (M * (A1 + 3 * A2 * t2 + t6 * (7 * A3 + 9 * A4 * t2)))
    y = t * (A1 + A2 * t2 + t6 * (A3 + A4 * t2))
    return x, -y


topo = json.load(open(sys.argv[1]))
sc, tr = topo["transform"]["scale"], topo["transform"]["translate"]
arcs = []
for a in topo["arcs"]:   # quantized and delta-encoded
    x = y = 0
    pts = []
    for dx, dy in a:
        x += dx
        y += dy
        pts.append((x * sc[0] + tr[0], y * sc[1] + tr[1]))
    arcs.append(pts)


def arc(i):
    return arcs[i] if i >= 0 else arcs[~i][::-1]


def ring(idx):
    out = []
    for i in idx:
        p = arc(i)
        out.extend(p if not out else p[1:])
    return out


geoms = [g for g in topo["objects"]["countries"]["geometries"] if g.get("id") != "010" and (g.get("properties") or {}).get("name") != "Antarctica"]
W = 1000.0
xs = [ee(180, 0)[0], ee(-180, 0)[0]]
top, bottom = ee(0, 84)[1], ee(0, -58)[1]
k = W / (xs[0] - xs[1])
x0, y0 = W / 2, -top * k
H = (bottom - top) * k


def P(lon, lat):
    x, y = ee(lon, lat)
    return k * x + x0, k * y + y0


GAP = 0.3   # points closer than this to the last one kept are left out (a third of a pixel on a 1000-pixel-wide world; 2.4 px at the closest zoom)


def path(points, close):
    """An SVG path: the first point absolute, then each step relative, in tenths (the frame is 1000 wide)."""
    s, last, qs = [], None, []
    for i, (lon, lat) in enumerate(points):
        x, y = P(lon, lat)
        if last is not None and i < len(points) - 1 and math.hypot(x - last[0], y - last[1]) < GAP:
            continue
        q = (round(x * 10), round(y * 10))
        if qs and q == qs[-1]:
            continue
        qs.append(q)
        last = (x, y)
    if len(qs) < 2:
        return ""
    s.append(f"M{qs[0][0] / 10:g},{qs[0][1] / 10:g}")
    for a, b in zip(qs, qs[1:]):
        dx, dy = (b[0] - a[0]) / 10, (b[1] - a[1]) / 10
        s.append(f"l{dx:g}{'' if dy < 0 else ','}{dy:g}")
    return "".join(s) + ("z" if close else "")


land, used = [], {}
for g in geoms:
    polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]] if g["type"] == "Polygon" else []
    for poly in polys:
        for r in poly:
            land.append(path(ring(r), True))
            for i in r:
                used.setdefault(i if i >= 0 else ~i, set()).add(id(g))
borders = [path(arcs[i], False) for i, gs in used.items() if len(gs) > 1]   # an arc two countries share: the border between them
json.dump({"w": W, "h": round(H, 1), "k": k, "x0": x0, "y0": y0, "land": "".join(land), "borders": "".join(borders),
           "source": "Natural Earth (public domain), countries 1:50m, through world-atlas 2.0.2; Equal Earth projection; Antarctica left out"},
          open(sys.argv[2], "w"), separators=(",", ":"))
print(sys.argv[2], "countries", len(geoms), "rings", len(land), "border arcs", len(borders), "height", round(H, 1))
