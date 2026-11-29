"""Stage 21g (2026-11-29): the operator's brief 4_hosts (made after stage 21b ran): the builder's sentence "On r's side a scheduler divides
it between ..." (the link of the sentence before it) says where the scheduler is; "the part of link lc for flow fa" its part of r's device's
rate. Its fa.type listed 11 choices, 6 different (stage 21f): each once, in the order they stood. Session s068 keeps the brief it was given."""
import json, re
from pathlib import Path
f = Path(__file__).resolve().parent.parent / "briefs" / "4_hosts.json"; s0 = s = f.read_text()
s, n1 = re.subn(r"Link (\w+) joins ((?:(?!Link ).)*?)\. On (\w+)'s side a scheduler divides it between", r"Link \1 joins \2. In \3, in front of its device on \1, a scheduler divides that device's rate between", s)
s, n2 = re.subn(r"the part of link (\w+) for flow (\w+) \(", r"the part of r's device on link \1 for flow \2 (", s)
assert n1 == 1 and n2 == 1, (n1, n2)
b = json.loads(s); assert len(b["knobs"]["fa.type"]["choices"]) == len(set(b["knobs"]["fa.type"]["choices"]))
f.write_text(s)
(f.parent.parent / "v2" / "texts_stage21g_4hosts.md").write_text("# Stage 21g: the brief 4_hosts\n\n" + "".join(f"- `{a}`\n  -> `{c}`\n" for a, c in [
    ("On r's side a scheduler divides it between", "In r, in front of its device on lc, a scheduler divides that device's rate between"),
    ("the part of link lc for flow fa (", "the part of r's device on link lc for flow fa ("),
    ("fa.type choices: 11 (TcpCubic, TcpNewReno, TcpLinuxReno, TcpBbr, TcpVegas, TcpBic, TcpCubic, TcpNewReno, TcpLinuxReno, TcpBbr, TcpVegas)", "6 (TcpCubic, TcpNewReno, TcpLinuxReno, TcpBbr, TcpVegas, TcpBic)")]))
print("4_hosts: done")
