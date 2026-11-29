"""Stage 21, the briefs (2026-11-29, after the operator's professor: "a scheduler inside a link is physically absurd"). A brief's description
and its knobs' meanings are what the agents read about the network; they said "On sender's side packets wait ...", "On r's side of lc a
scheduler divides the link ...", "queue length at l1", "the link's device". Each now says where the queue is: in a host, in front of that
host's device on the link. Raw text replacements (each brief keeps its form); every change is written to v2/texts_stage21b_briefs.md.
Old sessions keep the brief they were given (session.json "given")."""
import json, re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
RULES = [
    (r"On (\w+)'s side packets wait in one queue of \{(\w+)\.queue\.length\} packets;", r"In \1, in front of its device on \2, packets wait in one queue of {\2.queue.length} packets;"),
    (r"On (\w+)'s side of (\w+), packets wait in one queue", r"In \1, in front of its device on \2, packets wait in one queue"),
    (r"On (\w+)'s side of (\w+) a scheduler divides the link between", r"In \1, in front of its device on \2, a scheduler divides that device's rate between"),
    (r"On (\w+)'s side a scheduler hands packets to the link from one queue", r"In \1, in front of its device on l1, a scheduler hands packets to that device from one queue"),
    (r"The scheduler has no second queue to divide the link with\.", r"The scheduler has no second queue to divide the device's rate with."),
    (r"packets wait in two queues in front of the link,", r"packets wait in two queues in front of its device on the link,"),
    (r"A scheduler takes packets from the two queues and hands them to the link:", r"A scheduler takes packets from the two queues and hands them to the sender's device on the link:"),
    (r"Behind the scheduler the link's device has its own transmit buffer", r"Behind the scheduler the sender's device has its own transmit buffer"),
    (r"most packets the queue on (\w+)'s side of link (\w+) holds", r"most packets the queue in \1 for link \2 holds"),
]
out, n = ["# Stage 21b: the briefs say where a queue is\n\nEvery replacement, by brief (before -> after).\n"], 0
for f in sorted((ROOT / "briefs").glob("*.json")):
    s = s0 = f.read_text(); b = json.loads(s); rows = []
    for pat, rep in RULES:
        for m in re.finditer(pat, s):
            rows.append((m.group(0), m.expand(rep)))
        s = re.sub(pat, rep, s)
    for k, v in (b.get("knobs") or {}).items():   # "queue length at l1": the host the queue stands in, from the brief's own network
        mm = re.fullmatch(r"(\w+)\.queue\.length", k)
        if mm and v.get("meaning") == f"queue length at {mm.group(1)}":
            link = next((l for l in (b.get("topology") or {}).get("links", []) if l["id"] == mm.group(1)), None)
            h = (link or {}).get("queue", {}).get("on")
            if h:
                old, new = f'"meaning": "queue length at {mm.group(1)}"', f'"meaning": "length of {h}\'s queue for {mm.group(1)}"'
                assert s.count(old) == 1, (f, old); s = s.replace(old, new); rows.append((old, new))
    if s != s0:
        json.loads(s); f.write_text(s); n += 1
        out.append(f"\n## {f.name}\n\n" + "".join(f"- `{a}`\n  -> `{c}`\n" for a, c in rows))
(ROOT / "v2" / "texts_stage21b_briefs.md").write_text("".join(out)); print(f"stage21b: {n} briefs changed")
