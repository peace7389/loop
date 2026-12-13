# Ideas free and tracked, and the final report's rulings and ideas (2026-12-12)

The operator's three decisions of 2026-12-12 ("Build all; no session to test them"): 1 rivals off, 2 ideas free and tracked, 3 the final
report's (a) rulings beside each claim and (b) ideas with their standing. This file covers 2 and 3, the scoring rule, and where I think the
decisions are wrong or I am unsure. Code: branch `ideas` (cf84ae5), not merged yet. It merges after s084 ends, behind stage 1.

## What was built

A switch, `--ideas on`, for a new session with a supervisor (`--arm supervised`). It works like `--no-rival`: a continued session keeps
the setting it started with. With the switch off, every stored request is the same, byte for byte (checked below). On the New session form
the box "ideas" sits between "a rival in each test" and "the researcher's notebook" on all three forms. It is ticked by default and can be
unticked there.

With the switch on:

- **No chain rule.** A guess may be written in any turn and may cite any record: new, old, a finding, or the brief. The harness no longer
  refuses a guess for citing nothing new. The supervisor is no longer offered the defect `not_from_what_was_learned`, no record is marked
  NEW for it, and the paragraph asking "would the researcher have made this same guess without them?" is gone.
- **Repeats are joined, not refused.**
  - A guess whose words match a guess on the list exactly is joined by the harness. The supervisor is not asked.
  - A guess the supervisor reads as `repeats`, naming the earlier guess (or a hypothesis drawn from it), is joined to that guess.
  - A joined guess gets no Y id of its own. It is kept as a note that holds its full text. The list shows "said again and joined to it in
    turn N".
  - A guess can be joined only to one that is still standing: not given up, not replaced by a revision, and not the guess it revises
    itself. A repeat of a given-up guess therefore stands as a new guess, and the supervisor's reading is kept with it.
- **Guesses can be given up.** `drop` now takes guess ids too (it took hypotheses only), with a one-sentence reason.
- **IDEAS at the top of every turn**, under the findings. Each guess shows the result it explains, what it cites, the guess itself, and
  one of three standings:
  - not tested;
  - tested: each hypothesis drawn from it held, failed, or was not decided, with its ruling;
  - given up, with the reason, or "replaced by Yk".

  A guess that lost as the competing guess in another hypothesis's test (sessions with rivals) shows as "failed as the competing guess".
  Given-up guesses are shortened to 120 characters (the full text stays in the ledger).
- **The final report** gets two parts, computed from the ledger:
  - (a) beside each claim, every ruling (V id) it cites, with its hypothesis and the rules that decided it, each held or failed with
    its numbers;
  - (b) the ideas with their standing.

  Both go into report.json and the ledger's report record. The page shows (a) under each claim and (b) as a part of its own in the full
  report on the right; the report card (Full view) shows "cites V2 supported, its rule held" and the ideas not tested. A report
  without them, which is every session before, shows nothing new.

What the researcher's instructions say differently with the switch on (no rival, brief long-cable-compare-3):

| | before | with ideas on |
|---|---|---|
| the chain sentence | "The work is a chain: your first guesses start from the baseline; every later guess names in about a record made since your last guesses (…) and says in result what it showed, or competes with an earlier guess." | "A guess may be written in any turn. Every turn lists your guesses under IDEAS with their standing (not tested; tested, held or failed; given up); testing one is your choice." |
| what about may name | "…an objection of the supervisor G4; the word brief only when nothing is measured yet)" | "…an objection of the supervisor G4, a finding F2, or the word brief: any record, old or new)" |
| what the supervisor checks in a guess | "does it start from what the records show, and is it more than an earlier guess said again? A guess it does not accept comes back to you once…" | "does it start from what the records show? A guess it does not accept comes back to you once…; one that says again what an earlier guess says is joined to that guess" |
| drop | "open hypotheses you give up before they were tested" | "…, and guesses you give up" |
| findings | "A guess of why whose about names a finding (for example F2) works on it (the chain's rule still holds for the records it rests on)." | the bracket removed |

**Instructions length: 9,667 characters with ideas on, against 9,764 today** (no rival, long-cable-compare-3). That is 97 fewer, and
every one of the 42 briefs gets 97 shorter. The IDEAS list is added to each turn's request instead. For s083 it would have been 4,622
characters after turn 3 and 11,056 at the end (about 2,800 tokens; s083's last request was 53,392 tokens).

## Checks (no model, no session)

| check | result |
|---|---|
| s080, s081, s082, s083 rebuilt by the ideas harness, switch off | 58/58, 48/48, 59/59, 66/66 requests byte for byte; ledgers identical |
| checks/ideas/test_ideas.py: a scripted session, no-rival and ideas on, real 2 s ns-3 runs, batched first review as live | 20/20: no chain in the instructions; the defect never offered; exact repeat joined by the harness (the supervisor not asked); a reworded repeat joined through H1 → Y1; a guess from the old record E0 accepted; Y2 given up; a repeat of the given-up Y2 stands as Y4; given up twice and an unknown id refused; IDEAS on every turn's request with the right standings; (a) and (b) in report.json and the ledger; `--ideas off` on that session refused; `--ideas on` with one AI refused, no folder left |
| New session form (checks/no_rival/ev_nr_form.py, extended) | 21/21: the box on three forms, ticked, its line; ideas true sent; unticked not sent; one AI not sent; from s078 ticked; both unticked = s078's own request |
| control.py | `--ideas on` on the loop's command line only when asked; refused with one AI or a value that is not true/false |
| the page of every stored session, main's code against the ideas code (checks/ideas/same_page.py: every part the page draws, the report pane and card included) | 82 stored sessions, 5,440 of 5,440 parts the same (the server's port hidden in the card's share line), no drawing threw, no page error |

## s083's report rebuilt with the new code

s083 ran without the switch; only its report was recomputed here. The page with it: scratch server 8617, session `s083-ideas`.

#### a. Beside each claim, the rulings it cites (from the ledger)

| claim | rulings it cites: hypothesis, rule, outcome |
|---|---|
| 1. At 1 km adaptive dcqcn is the best measured setting, goodput_frac=0.950908586. | V2 supported on H3 (from Y5): C2 held: `goodput_frac@km1_dcqcn >= 0.85` → `0.950908586 >= 0.85` |
| 2. At 1000 km adaptive dctcp is the best tested setting, goodput_frac=0.7959786524. | V6 supported on H7 (from Y11): C6 held: `goodput_frac@km1000_ecmp_dctcp < 0.7959786524` → `0.4664587988 < 0.7959786524`<br>V7 supported on H8 (from Y14): C7 held: `goodput_frac@km1_ecmp_dctcp < 0.85` → `0.5397150292 < 0.85` |
| 3. The 1 km to 1000 km drop for adaptive dcqcn is caused by cable length and feedback delay, not by dcqcn alone. | V2 supported on H3 (from Y5): C2 held: `goodput_frac@km1_dcqcn >= 0.85` → `0.950908586 >= 0.85` |
| 4. Adaptive routing at 1000 km creates large local reorder gaps from long-short path split, while cross-site gaps remain s… | cites no ruling |
| 5. ecmp at 1000 km is limited by hot-uplink imbalance, PFC, and drops rather than by reordering. | V5 supported on H6 (from Y9): C5 held: `drops@km1_ecmp < 100 AND paused_server_frac@km1_ecmp < 0.01` → `0 < 100 AND 0 < 0.01`<br>V6 supported on H7 (from Y11): C6 held: `goodput_frac@km1000_ecmp_dctcp < 0.7959786524` → `0.4664587988 < 0.7959786524`<br>V7 supported on H8 (from Y14): C7 held: `goodput_frac@km1_ecmp_dctcp < 0.85` → `0.5397150292 < 0.85` |
| 6. hpcc/timely collapse at 1000 km adaptive, but hpcc reaches 0.880818 at 1 km, so the failure is long-cable/path-split fe… | V8 supported on H9 (from Y16): C8 held: `goodput_frac@km1_adaptive_hpcc >= 0.85` → `0.8808175806 >= 0.85` |
| 7. r008's reorder peak is a startup transient from pre-measured drops. | V11 supported on H12 (from Y24): C11 held: `pre_drop_max@r008 > 1000 AND max_reorder_pkts@r008 > 1000 AND sent_minus_goodput_mean@r008 <= 0.01 * goodput_gbps@r008` → `6080.0 > 1000 AND 25725 > 1000 AND 0.3706 <= 0.01 * 177.36076` |
| 8. r013 dctcp's 1 km shortfall versus dcqcn is underfilling: sent_gbps 334.34756 versus 361.55128 and mean max_queue 12.56… | cites no ruling |

#### b. The ideas with their standing

| idea | standing | the guess |
|---|---|---|
| Y1 (turn 1) | tested: H2 not decided (V1: inconclusive) | adaptive routing splits each local flow over the 10 us short-short path and the 10 ms long-long path, so receivers hold ~30k packets and in-order delivery is gated by th… |
| Y2 (turn 1) | given up: replaced by Y5, which revises it | The 1000 km cables make a cross-site round trip about 20 ms, so congestion feedback arrives far too late: queues overshoot the mark threshold, senders cut rate, and DCQC… |
| Y3 (turn 1) | tested: failed as the competing guess in the test of H3 (V2: it does not fit the result) | the deficit is intrinsic to dcqcn under this permutation (rate cuts during start-up that its slow ramp cannot undo in 200 ms) and does not depend on cable length, so at… |
| Y4 (turn 2) | not tested | The receiver edge is the only contended link: each flow's packets are merged at the destination leaf from four uplinks whose one-way delays differ by up to 10 ms, so arr… |
| Y5 (turn 2) | given up: replaced by Y7, which revises it (it was tested: H3 held (V2: supported); H4 failed (V3: refuted)) | The deficit is set by the congestion-control loop reacting to receiver-edge marks: with 10 ms cross-site feedback senders overshoot, cut rate, and dcqcn's 5-50 Mbps per… |
| Y6 (turn 2) | tested: H5 not decided (V4: inconclusive); failed as the competing guess in the test of H4 (V3: it does not fit the result) | The deficit at 1000 km is set by the 10 ms propagation itself (in-flight bytes and feedback age), which no choice of ccMode can remove, so dctcp, hpcc and timely should… |
| Y7 (turn 3) | given up: replaced by Y12, which revises it | With ~20 ms RTT the feedback is stale for every mode: dctcp's BDP window keeps the pipe filled, dcqcn's 5-50 Mbps/1.5 ms ramp leaves senders below fair share, and hpcc/t… |
| Y8 (turn 3) | tested: failed as the competing guess in the test of H6 (V5: it does not fit the result) | ecmp's per-flow pinning alone overflows the shared buffer and triggers pauses at any cable length; the 1000 km cable is incidental. |
| Y9 (turn 3) | tested: H6 held (V5: supported) | ecmp pins each flow to one uplink so hot uplinks grow MB queues; when they cross the pause threshold the ~31 MB still in flight on a 1000 km cable exceeds the 1024 KB he… |
| Y10 (turn 3) | tested: failed as the competing guess in the test of H7 (V6: it does not fit the result) | The ecmp collapse is specific to dcqcn's reaction to the 0.001 ms loss reports; dctcp's per-flow BDP window bounds in-flight so hot-spot queues stay within buffer, and e… |
| Y11 (turn 3) | tested: H7 held (V6: supported) | ecmp's hot-spot drops and immediate loss reporting are routing-caused and persist under dctcp, whose window cannot unpin flows from a hot uplink, so ecmp+dctcp stays bel… |
| Y12 (turn 4) | not tested | The cited records show hot ecmp uplink queues (r002 up_short qmax 1092 KB, r008 up_short qmax 1088 KB) and empty hpcc measured-part queues (r004 to_server qmax 3.205 KB)… |
| Y13 (turn 4) | not tested | leave guess |
| Y14 (turn 5) | tested: H8 held (V7: supported) | ecmp's fixed uplink hash pins several flows to some leaf uplinks and leaves others idle; hot uplink queues exceed the 100 KB ECN threshold and cut the pinned flows, whil… |
| Y15 (turn 5) | tested: failed as the competing guess in the test of H8 (V7: it does not fit the result) | r007's 0.534621 is a dcqcn-specific rate-control artifact: ECN marks on hot uplinks cut rates and dcqcn's slow ramp cannot recover in 200 ms; dctcp's BDP window at 1 km… |
| Y16 (turn 6) | tested: H9 held (V8: supported) | Adaptive routing at 1000 km lets packets of a flow take uplinks with very different queueing/propagation delays, creating persistent BDP-sized gaps that block hpcc's aut… |
| Y17 (turn 6) | not tested | Because V7/E5 show ECMP load imbalance can produce low goodput with paused_server_frac=0, r009's paused_server_frac=0.196233 is not that generic ECMP effect; it is cause… |
| Y18 (turn 6) | tested: failed as the competing guess in the test of H9 (V8: it does not fit the result) | The collapse is an adaptive+hpcc control instability from per-packet uplink choice plus hpcc's per-ACK/per-hop rate updates, not the 1000 km cable; at 1 km adaptive hpcc… |
| Y19 (turn 7) | tested: failed as the competing guess in the test of H10 (V9: it does not fit the result) | The server-pause share is caused by queue pressure on the leaf-to-server port itself, and the large leaf-spine queues are incidental. |
| Y20 (turn 7) | tested: H10 held (V9: supported) | Hot leaf-spine queues occupy the leaf's shared buffer, lowering the PFC pressure threshold on downlinks and pausing servers even though the to_server queue itself is sma… |
| Y21 (turn 8) | tested: H11 held (V10: supported) | The traffic seed's fixed endpoint and start-time assignment puts cross-site flows on later-starting or lower-rate receivers, so their in-order fraction is lower; no cabl… |
| Y22 (turn 8) | tested: failed as the competing guess in the test of H11 (V10: it does not fit the result) | hpcc's per-hop/targetUtil rate control penalizes cross-site flows at 1 km; dctcp's window would not create that cross-site gap. |
| Y23 (turn 9) | given up: replaced by Y24, which revises it | The r008 reorder-buffer peak is a startup transient: drops before the measured part leave packets ahead of a missing packet in the reorder buffer, and after 100 ms the e… |
| Y24 (turn 9) | tested: H12 held (V11: supported) | The r008 reorder peak is a startup transient caused by the pre-measured drop episode; after 100 ms the ecmp dctcp flow delivers in order, so sent and goodput rates match. |
| Y25 (turn 9) | tested: failed as the competing guess in the test of H12 (V11: it does not fit the result) | The r008 reorder peak reflects loss-recovery/holdSender state continuing into the measured part, which would keep measured sent_gbps above goodput_gbps by more than 1%. |
| Y26 (turn 10) | not tested | At 1 km dctcp's auto BDP window and low-queue ECN target keep per-flow in-flight bytes too small to smooth the 16-flow permutation, so server links are underfilled; dcqc… |
| Y27 (turn 10) | not tested | Adaptive routing empties source leaf-to-spine uplinks by queue choice, while spine-to-leaf downlinks are the first merge point for flows entering a destination leaf, so… |

## Scoring

The rule, as given: "A key point of the answer key that appears only in b, as not tested, counts as partly."

Applied to s083: point 3 (HPCC and TIMELY collapse from drops before 100 ms) appears in b as Y12, not tested: "hpcc's collapse at 1000 km
is driven by an early transient loss/feedback event before the measured part … with 73558 drops before 100 ms". Point 2 is already "partly"
from the report; Y4 (server ports the only ones that mark, 3.6%) is also not tested, so it stays partly. **s083 under the new rule: 2.0**
(it was 1.5). The baselines, read the same way: s080, s081 and s082 have 13, 3 and 4 ideas not tested. None of them is about loss before
100 ms for HPCC or TIMELY (s080's Y22 is about drops before measuring in ECMP + DCTCP), and none is about the climb or the start-up cut. So
**the baselines stay at 1, 1, 1.** The picture rule's decision does not change (2.0 is still within 1.5 to 2.5). I will score s084 both
ways.

Y12 is the point the picture showed (S3: "packets dropped: 73558 before 100 ms"). The researcher took it up as a guess, never tested it,
and the report left it out. That is the case the new rule is written for.

## Where I think this is wrong, and what I am unsure about

**What the chain rule protected against.** It came from s047 (2026-11-17): five guesses in four turns, each starting again from the
baseline, none built on what a test had shown. The rule made every later guess cite a record made since the last guesses, or compete with
an earlier guess. It guarded against three things:

1. re-guessing from the same starting picture without reading the results;
2. the same idea coming back in new words;
3. guessing as a way to avoid testing.

**Does joining cover it? Only the second.** Joining stops a reworded idea from becoming a new one. It does nothing about a stream of
*different* guesses that all start from the baseline, which is the s047 pattern; under the new rule that is allowed by design ("may rest on
any record"). It also does nothing about guessing instead of testing. What is left against (1) and (3):

- the hypothesis gate (no new hypothesis while one is untested) is kept;
- the supervisor still refuses a guess that is not in the records or that ignores a ruling;
- the IDEAS list makes the untested pile visible to the researcher every turn.

Visible is not prevented. My expectation: more guesses per session and a larger untested share.

**The chain did not do (3) well anyway.** s083 had 27 guesses in 10 turns under the chain, and 6 were never tested; s080 had 13 of 25.
The rule's checks were on what a guess cites, not on whether it is tested. The supervisor's `not_from_what_was_learned` had been a warning
only (the guess accepted) since 2026-11-22. So the part being removed was already weak; the real loss is the harness's own refusal of a
guess that cites only old records.

**Joining depends on the supervisor's judgement of "says again".** The local Qwen model decides it, except for word-for-word repeats.

- A false join hides a distinct idea inside another. Its text is kept, so it is visible, but it gets no standing of its own and a
  hypothesis written from it is filed under the guess it was joined to.
- A missed join leaves a duplicate on the list, which is harmless.

The false join is the worse error, and I cannot tell its rate without a session.

**A repeat of a guess that failed is joined to it**, so it shows as failed and cannot come back as new in other words. I think that is
the intent. But if the researcher believes the earlier test was unfair, the way back is `revises` (a guess that states the earlier one more
exactly), not restating it. The instructions say what `revises` is; they do not say this case.

**"Nothing is held back for it."** I read this as: no new gate for ideas. The existing hypothesis gate is kept. If you meant that a test
of an idea should never wait, the hypothesis gate conflicts with it.

**Ruled, but not by a "ruling".** (a) lists only the rulings (V ids) a claim cites, as the decision says. A claim that cites a check (C)
without its ruling shows "cites no ruling", even though the check has a hypothesis and a rule. In s083 every claim that cites a check also
cites its ruling, so nothing is lost there.

**Scoring, unsure.**

- The rule covers a key point found in b as *not tested*. It does not say what a key point counts as when it appears only in b as *tested
  and held* but is missing from the report, or as *given up* or *failed*. I would score held-but-unreported as partly too, and given up or
  failed as no. I have not applied either: no case has come up.
- Counting b makes scores before and after the change not comparable unless the earlier ones are rescored. Above, they are: 1, 1, 1
  and s083 2.0.

**The next session changes three things at once.** The plan is that each session adds one switch and is compared with the one before.
s083 and s084 ran with rivals (no `no_rival`) and without ideas. The next session would add no-rival (decision 1), ideas (decision 2),
and (b), the step next in the agreed order. A change in its score could not be put down to any one of them. If attribution matters,
either run one session with no-rival and ideas but without (b) first, or accept that the next comparison measures the three together.

## Merged (2026-12-13)

- After s084 ended (02:28): stage 1 merged first (after its two waiting checks and one fault fixed, plans/2026-12-12-measurement-design.md
  section 10), then ideas, both without a conflict.
- On the merged tree, no model: the requests of s080 to s084 rebuilt byte for byte with each session's own switches (the ideas off);
  checks/no_rival/test_no_rival.py PASS (decision 1: the mode still runs on the final main); checks/ideas/test_ideas.py 21 of 21;
  test_picture and stage 1's twin_check PASS; the page of all 85 stored sessions the same as main's but for the report of the two scratch
  sessions with the ideas on.
- The page server restarted so it takes `ideas`; New session has "ideas tracked" ticked by default, beside "no rival".
- No session has run with the switch on.

s084 in b (the ideas list computed from its ledger): 37 ideas, 14 tested, 16 not tested, 7 given up; key score 2.0 from the report, 2.5
with b (point 3 from Y26, not tested). First case the scoring rule does not cover: point 5 in Y10, tested and held, its losses left out of
the report (plans/2026-12-11-baseline-comparison.md).
