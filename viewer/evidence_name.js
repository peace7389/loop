/* One name, "idea" (2026-12-13, the operator: "With --ideas on, the agents and the page say "idea" everywhere they now say "guess", "guess of why"
   or "why""). For a session started with one name (flags.one_name) every text and hover box the page shows says "idea"; the records keep their type
   "why" and the ids Y1, Y2, so the page reads them as before. The same rules as the harness's NAME_RULES (loop.py). Other sessions: nothing changes. */
(function () {
  const like = (w, was) => was === was.toUpperCase() ? w.toUpperCase() : was[0] === was[0].toUpperCase() ? w[0].toUpperCase() + w.slice(1) : w;
  const RULES = [
    [/3\. whys: your guesses of why a result came out so\./g, '3. ideas: an idea is your proposed cause for a result.'],
    [/guess what in it \(not directly visible\) makes it so, and test that guess/g, 'propose an idea of what in it (not directly visible) makes it so, and test that idea'],
    [/\byou guess again\b/g, 'you write another idea'],
    [/ \(whys\)/g, ''],
    [/\b(a|A) (guess|Guess|GUESS)( of why| OF WHY)(?= (it|a|the|this|its|that)\b)/g, (m, a, g, o) => (a === 'A' && g === g.toUpperCase() ? 'AN' : a === 'A' ? 'An' : 'an') + ' ' + like('idea', g) + o],   /* "a guess of why it" -> "an idea of why it" */
    [/\b(guess|guesses|Guess|Guesses|GUESS|GUESSES)( of why| OF WHY)(?= (it|a|the|this|its|that)\b)/g, (m, g, o) => like(g.toLowerCase().endsWith('es') ? 'ideas' : 'idea', g) + o],
    [/\b(a|A) (guess|Guess|GUESS)(?: of why| OF WHY)?\b/g, (m, a, g) => (a === 'A' && g === g.toUpperCase() ? 'AN' : a === 'A' ? 'An' : 'an') + ' ' + like('idea', g)],
    [/\b(guess|guesses|Guess|Guesses|GUESS|GUESSES)(?: of why| OF WHY)?\b/g, (m, g) => like(g.toLowerCase().endsWith('es') ? 'ideas' : 'idea', g)],
    [/\b(whys|Whys|WHYS)\b/g, (m, g) => like('ideas', g)],
    [/\bfrom_why\b/g, 'from_idea'],
    [/\bthe why explains\b/g, 'the idea explains'],
    [/\b(a|A) why whose\b/g, (m, a) => (a === 'A' ? 'An' : 'an') + ' idea whose'],
  ];
  const ANY = /guess|whys|from_why|the why explains|why whose/i, ATTRS = ['title', 'aria-label', 'placeholder'];
  EV.named = s => { if (typeof s !== 'string' || !ANY.test(s)) return s; for (const [p, r] of RULES) s = s.replace(p, r); return s; };
  EV.oneName = () => !!((((EV.M || {}).meta || {}).flags || {}).one_name);
  const fixEl = el => { for (const a of ATTRS) { const v = el.getAttribute && el.getAttribute(a); if (v && ANY.test(v)) { const n = EV.named(v); if (n !== v) el.setAttribute(a, n); } } };
  const fix = node => {
    if (node.nodeType === 3) { const v = node.nodeValue; if (ANY.test(v)) { const n = EV.named(v); if (n !== v) node.nodeValue = n; } return; }
    if (node.nodeType !== 1) return;
    fixEl(node);
    const w = document.createTreeWalker(node, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) { if (n.nodeType === 3) { const v = n.nodeValue; if (ANY.test(v)) { const t = EV.named(v); if (t !== v) n.nodeValue = t; } } else fixEl(n); }
  };
  EV.nameAll = () => { if (document.body && EV.oneName()) fix(document.body); };   /* the whole page: the full-size view (#ev-big) is drawn outside #ev */
  const start = () => {
    const r = document.body; if (!r) return;
    new MutationObserver(list => {
      if (!EV.oneName()) return;
      for (const m of list) {
        if (m.type === 'childList') m.addedNodes.forEach(fix);
        else if (m.type === 'characterData') fix(m.target);
        else if (m.type === 'attributes') fixEl(m.target);
      }
    }).observe(r, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS });
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();
