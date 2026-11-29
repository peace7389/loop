# stage 21f, the page (2026-11-29): a setting's choices are saved once each
Every text changed in this stage, before and after (exact). `why` names the item of the audit or of the plan.

## (page, builder) the ticked TCP types: the clicked group, each once

`viewer/brief_net.js`

before:

```
list = [...N.node.querySelectorAll(`[data-choice="${a}"]`)].filter(x => x.checked).map(x => x.value);
```

after:

```
grp = t.closest('[data-choices]') || N.node, on = new Set([...grp.querySelectorAll(`[data-choice="${a}"]`)].filter(x => x.checked).map(x => x.value)), list = N.TCP.filter(c => on.has(c));
```

## (page, builder) a brief is saved with each choice once

`viewer/brief_net.js`

before:

```
knobs[k] = q.choices ? { choices: q.choices, default:
```

after:

```
knobs[k] = q.choices ? { choices: [...new Set(q.choices)], default:
```
