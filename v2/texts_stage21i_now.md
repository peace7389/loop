# stage 21i, the page (2026-11-29): a running session's time counts from the ledger's last line
Every text changed in this stage, before and after (exact). `why` names the item of the audit or of the plan.

## (page) the time of the ledger's last line, beside its age

`viewer/evidence_live.js`

before:

```
age: H('Date') && H('Last-Modified') ? Math.max(0, new Date(H('Date')) - new Date(H('Last-Modified'))) : null, at: performance.now() };
```

after:

```
age: H('Date') && H('Last-Modified') ? Math.max(0, new Date(H('Date')) - new Date(H('Last-Modified'))) : null, at: performance.now(), lastTs: (/"ts":\s*"([^"]+)"/.exec(text.trimEnd().split('\n').pop() || '') || [])[1] || null };
```

## (page) now: from the ledger's last line, a draft too

`viewer/evidence_live.js`

before:

```
now = lv && age != null ? last + age : null,
```

after:

```
lt = EV.live && EV.live.head && EV.live.head.lastTs ? t(EV.live.head.lastTs) : NaN, now = lv && age != null ? (Number.isFinite(lt) ? Math.max(last, lt) : last) + age : null,
```
