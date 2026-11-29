# stage 21h, the page (2026-11-29): the time of each turn and of the session
Every text changed in this stage, before and after (exact). `why` names the item of the audit or of the plan.

## (page) the time of each turn and of the session, from the records' times

`viewer/evidence_live.js`

before:

```
  liveClock(ms) {
```

after:

```
  // the time of each turn and of the whole session (2026-11-29, the operator: "I also want to see accumulated time per turn, and total")
  turnTimes(m) { const M = m || EV.M; if (!M || !Array.isArray(M.recs)) return null;
    const t = x => Date.parse(x), recs = M.recs.filter(r => r && r.ts && Number.isFinite(t(r.ts))); if (!recs.length) return null;
    const st = M.meta && M.meta.started && Number.isFinite(t(M.meta.started)) ? t(M.meta.started) : t(recs[0].ts), last = Math.max(...recs.map(r => t(r.ts)));
    const lv = EV.liveNow ? EV.liveNow() : null, age = lv && EV.liveAge ? EV.liveAge() : null, now = lv && age != null ? last + age : null, cur = now != null && lv.turn ? lv.turn : null;
    const ends = {}; recs.forEach(r => { const n = r.turn || 0; ends[n] = Math.max(ends[n] || 0, t(r.ts)); });
    const ns = Object.keys(ends).map(Number).sort((a, b) => a - b); if (cur != null && !(cur in ends)) ns.push(cur);
    const turns = {}; let prev = st; ns.forEach(n => { const end = n === cur ? now : ends[n]; turns[n] = Math.max(0, end - prev); prev = Math.max(prev, end); });
    return { turns, total: Math.max(0, (now != null ? now : last) - st), running: now != null, cur }; },
  durText(ms) { const s = Math.max(0, Math.round(ms / 1000)), m = Math.floor(s / 60); return s < 60 ? `${s} s` : m < 10 ? `${m} min ${s % 60} s` : m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')} min`; },
  durShort(ms) { const s = Math.max(0, Math.round(ms / 1000)), m = Math.round(s / 60); return s < 60 ? `${s} s` : m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, '0')}`; },
  liveClock(ms) {
```

## (page) the strip of a running turn: its time so far and the session's

`viewer/evidence_live.js`

before:

```
    let head = `Turn ${now.turn}`, steps;
```

after:

```
    const TT = EV.turnTimes(); let head = `Turn ${now.turn}${TT && TT.turns[now.turn] != null ? ` · ${EV.durText(TT.turns[now.turn])} so far · session ${EV.durText(TT.total)}` : ''}`, steps;
```

## (page) the board: each turn's time beside its name

`viewer/evidence_views.js`

before:

```
>turn ${t}${now && now.turn === t ? ' · now' : ''}</text>
```

after:

```
>turn ${t}${now && now.turn === t ? ' · now' : ''}${TT && TT.turns[t] != null ? ` · ${EV.durShort(TT.turns[t])}` : ''}</text>
```

## (page) the board: the time before turn 1 (the baseline)

`viewer/evidence_views.js`

before:

```
    const heads = `<text x="6" y="${HF + 4}">start</text>
```

after:

```
    const TT = EV.turnTimes ? EV.turnTimes() : null;
    const heads = `<text x="6" y="${HF + 4}">start${TT && TT.turns[0] != null ? ` · ${EV.durShort(TT.turns[0])}` : ''}</text>
```

## (page) above the board: the session's total time

`viewer/evidence_find.js`

before:

```
<p class="sec-q">Which hypotheses did it set itself, and what did it learn?</p>${stage}
```

after:

```
<p class="sec-q">Which hypotheses did it set itself, and what did it learn?</p>${(TT => (TT ? `<p class="sm" id="find-time" title="From the times of the records, by the server's clock: a turn runs from the last record of the turn before it to its own last record">Time: <b>${EV.durText(TT.total)}</b> ${TT.running ? 'so far' : 'in all'}, from the start of the session${TT.running ? '' : ' to its last record'}; each turn’s time stands beside its name on the board${TT.running ? ', the turn being worked on so far' : ''}.</p>` : ''))(EV.turnTimes ? EV.turnTimes() : null)}${stage}
```
