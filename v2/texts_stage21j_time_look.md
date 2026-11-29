# stage 21j, the page (2026-11-29): the times, neater
Every text changed in this stage, before and after (exact). `why` names the item of the audit or of the plan.

## (page) a time as a clock

`viewer/evidence_live.js`

before:

```
  durShort(ms) {
```

after:

```
  CLOCK_ICON: '<svg class="ico-clock" viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><circle cx="8" cy="9" r="6" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8 6v3l2 1.4M6.2 1.6h3.6" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>',
  clock(ms) { const s = Math.max(0, Math.round(ms / 1000)), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, x = String(s % 60).padStart(2, '0'); return h ? `${h}:${String(m).padStart(2, '0')}:${x}` : `${m}:${x}`; },
  durShort(ms) {
```

## (page) the strip: the times as a small clock under the turn's name

`viewer/evidence_live.js`

before:

```
let head = `Turn ${now.turn}${TT && TT.turns[now.turn] != null ? ` · ${EV.durText(TT.turns[now.turn])} so far · session ${EV.durText(TT.total)}` : ''}`, steps;
```

after:

```
let head = `Turn ${now.turn}${TT && TT.turns[now.turn] != null ? `<small class="lv-tt" title="How long this turn has run, and the whole session, by the server's clock">${EV.CLOCK_ICON} ${EV.clock(TT.turns[now.turn])} this turn<br>${EV.clock(TT.total)} in all</small>` : ''}`, steps;
```

## (page) the sentence above the board goes

`viewer/evidence_find.js`

before:

```
${(TT => (TT ? `<p class="sm" id="find-time" title="From the times of the records, by the server's clock: a turn runs from the last record of the turn before it to its own last record">Time: <b>${EV.durText(TT.total)}</b> ${TT.running ? 'so far' : 'in all'}, from the start of the session${TT.running ? '' : ' to its last record'}; each turn’s time stands beside its name on the board${TT.running ? ', the turn being worked on so far' : ''}.</p>` : ''))(EV.turnTimes ? EV.turnTimes() : null)}
```

after:

```

```

## (page) the session's time: a small clock at the right of the card's title

`viewer/evidence_find.js`

before:

```
<h2>What it needed to find out</h2>
```

after:

```
<h2>What it needed to find out${(TT => (TT ? `<span class="ft" id="find-time" title="${TT.running ? 'How long the session has run so far' : 'How long the session took, from its start to its last record'}, by the server's clock. Each turn's time stands under its name on the board: a turn runs from the last record of the turn before it to its own last record${TT.running ? ', the turn being worked on so far' : ''}.">${EV.CLOCK_ICON} ${EV.durText(TT.total)}${TT.running ? ' so far' : ''}</span>` : ''))(EV.turnTimes ? EV.turnTimes() : null)}</h2>
```

## (page) the board: a turn's time lighter

`viewer/evidence_views.js`

before:

```
${TT && TT.turns[t] != null ? ` · ${EV.durShort(TT.turns[t])}` : ''}</text>
```

after:

```
${TT && TT.turns[t] != null ? `<tspan class="map-dur"> · ${EV.durShort(TT.turns[t])}</tspan>` : ''}</text>
```

## (page) the board: the baseline's time lighter

`viewer/evidence_views.js`

before:

```
>start${TT && TT.turns[0] != null ? ` · ${EV.durShort(TT.turns[0])}` : ''}</text>
```

after:

```
>start${TT && TT.turns[0] != null ? `<tspan class="map-dur"> · ${EV.durShort(TT.turns[0])}</tspan>` : ''}</text>
```

## (page) the styles of the clocks

`viewer/index.html`

before:

```
.map-now-t { fill: var(--live); font-weight: 700; }
```

after:

```
.map-now-t { fill: var(--live); font-weight: 700; }
.map-dur { fill: var(--text-muted); font-weight: 400; }
.ev-card h2 .ft { float: right; font-size: var(--f-sec); font-weight: 400; color: var(--text-secondary); font-variant-numeric: tabular-nums; white-space: nowrap; cursor: help; }
.ev svg.ico-clock { display: inline-block; vertical-align: -1px; margin-right: 3px; }
.lv-tt { display: block; font-size: 11px; font-weight: 400; line-height: 1.35; margin-top: 2px; color: var(--text-secondary); font-variant-numeric: tabular-nums; cursor: help; }
```
