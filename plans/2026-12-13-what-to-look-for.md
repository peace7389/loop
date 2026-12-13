# What to look for: built on its own branch, checked, not merged (2026-12-13)

## The operator's decisions (2026-12-13, pasted)

1. Build "what to look for" on its own branch, run its checks and stop there. Use these general sentences, not a pointer at the first 100 ms:
   "Before you explain a result, look at each run in four ways. Over time, from its very start: is it settled or still changing? By group:
   does the total hide groups that differ? By single flow or server: is one far from the rest? For bad events: when and where, and did any
   happen before measuring began? Ask for the rows over time, not one number." Say where you put it and how many characters the
   instructions have afterwards.
2. Ideas and no-rival stay on. I decided that on 12-12, with no session of their own. The next session runs with the picture, ideas,
   no-rival and "what to look for" together, and is compared with s083 and s084. I accept that the three cannot be told apart.
3. Scoring: a key point that was tested and held but is not in the report's explanation counts as partly.
4. The two parked items stay parked (the coarser-step reuse of a kept probe record; the change-fixed branch).

## Where it stands

Branch `look-for` (ef1d933, pushed, **not merged**), switch `--look-for on` (the arm supervised only; a continued session keeps its own;
session.json flags.look_for). On the New session page every form has a box "what to look for", right after "the researcher's notebook":
**unticked by default**, as the picture is (its line: "default: unticked · ticked: the researcher's instructions say what to look at in
each run before explaining a result ... · only with a supervisor"; pointing at the box shows the paragraph). "New session from this setup"
copies it from the session. For the next session, tick both "each simulation's picture" and "what to look for" (no rival and ideas are
ticked already).

**Where the sentences stand:** the operator's words exactly (345 characters), as a paragraph of their own in the researcher's
instructions, right after the work's purpose ("... and test that guess. Stop when you can say both.") and before "A supervisor works
apart from you." Nothing else in any text changes; the supervisor's texts do not change; the answer format does not change.

**The instructions' length** (long-cable-compare-3, as the next session starts: no rival, ideas on): **9,667 characters off, 10,014
on** (+347: the paragraph and its blank line), under the limit of 10,500. The same on every RDMA brief. With a rival (no rival unticked)
the paragraph takes 25 briefs over the limit (10,407 -> 10,754 with ideas off, 10,310 -> 10,657 with ideas on); nothing refuses that.
The 17 network briefs where the AI may change the structure are over the limit with the switch off already (2026-12-11).

## Checks (no model, no simulation)

| check | result |
|---|---|
| s080 to s084 rebuilt by the branch's harness, every switch off (checks/picture/rebuilt_requests.sh) | 58/58, 48/48, 59/59, 66/66, 82/82 requests byte for byte; ledgers identical |
| checks/look_for/test_look_for.py L1: off, every brief, arm and mode (258 texts and answer formats) | byte for byte main's (06993d8) |
| L2: on, every supervised text (168) | the text off with the paragraph after the purpose, once; answer format unchanged; the text is the operator's words exactly |
| L3: sizes | as above |
| L4: start | --look-for on with the arm hypotheses refused, no folder left; a copy of s084 continued with --look-for on refused |
| L5: the server (control.start_session, child process replaced) | look_for true -> --look-for on; left out -> none; with one AI or not a boolean -> 400; a continued session gets none |
| checks/look_for/ev_lf_form.py on a scratch copy (port 8617) | the box in all three forms, after the notebook, unticked; ticked -> look_for true; one AI -> not sent; the RDMA form with the picture and the box ticked sends picture, ideas, no_rival, look_for true, arm supervised; from s084 unticked, from a look_for copy ticked; no script error |
| checks/no_rival/ev_nr_form.py s044 on the same copy | PASS (the rows before the new box as they were) |

## Scoring rule 3 against the scores given

No score changes. s084's point 5 (Y10 tested and held, the losses left out of the report) was already scored partly, by judgement; it is
now partly by the rule. s080 to s083 had no key point tested and held and left out of the report (the case was first met in s084).

## Next

The merge waits for the operator. After the merge: control restarted, the page live on 8600; the session is the operator's to start
(long-cable-compare-3, the picture and "what to look for" ticked), scored both ways and compared with s083 and s084 (and s080 to s082).
