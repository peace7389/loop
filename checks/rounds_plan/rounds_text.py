"""The rounds mode's instruction text, drafted by replacing whole blocks of the bundle's instructions as sent (s116's flags + the eight).
Prints the sizes. Draft wording only."""
import os
HERE = os.path.dirname(os.path.abspath(__file__))
t = open(HERE + "/instructions_bundle.txt").read()
def cut(a, b):   # the text from a up to (not including) b
    i, j = t.index(a), t.index(b)
    return t[i:j]
SUP_OLD = cut("A supervisor works apart from you", "The ledger is the complete record")
LOOK_OLD = cut("Before you explain a result, look at each run", "A supervisor works apart from you")
ITEMS_OLD = cut("4. hypotheses:", "7. report:")
BUDGET_OLD = "The budget counts simulations. When they run out you get two more turns to look and to test on simulations already run, then one last turn for the report.\n\n"
FIND_OLD = t[t.index("FINDINGS. A finding"):]
OQ_OLD = 'open_questions (what you could not settle: each hypothesis never tested, by its id, for example "H4: ..."; when another hypothesis that was tested states the same claim, "H4: same claim as H9")'
REASON_OLD = "reasons (two to four, each an idea that explains part of it: idea (its Y id), share"
OBS_OLD = "1. observations: what you read this turn; an unexplained result goes in findings (below), once."
SHOWN_OLD = "shows (holds or wrong) and how (one sentence);"
REQ_OLD = "The brief says what each tool reads."
SUP_NEW = ("A supervisor works apart from you: it sees what you state and what was measured, not your notes or reasons. Once a turn, after your answer, it "
           "reviews each question of the last round (does its result decide the idea it names, a part of it, or only the expectation?), rules on the flagged "
           "rows (a fact or not), answers each removal yes or no, and may re-open one parked fact. The harness reads each row's direction; you do not rule "
           "on your own questions.\n\n")
ITEMS_NEW = ("4. questions: the next round's simulations, at most 16 new ones, in questions. Each: q (one sentence: what it asks), idea (the Y id it tests, or "
             "null), facts (the F ids it works on), base (the run it compares with: a run id, or defaults), vary (each setting to change with its values, for "
             "example {\"ccMode\": [\"dctcp\", \"hpcc\"]}: each combination is one run with base's other settings; a fixed setting also needs why) and expect "
             "(up, down or same: what goodput_frac does against base; same is within 0.01). A run with the settings of an earlier one is not run again.\n"
             "5. drop: ideas you give up (id, and why in one sentence).\n"
             "6. main_reasons: in the answer that designs the last round, the two to four ideas your report will rest on; each question of that round tests one.\n"
             "Next turn each run comes back as one row (the turn explains its columns). Rows against your expectation come first, marked !, and go to the "
             "supervisor. For any run ask detail (per flow and per port) or series, probe or an instrument (over time).\n")
BUDGET_NEW = "The session has 6 rounds; the last is for testing your report's main reasons. Then one turn for the report.\n\n"
FIND_NEW = ("FACTS. A fact is one measured result that nothing on record explains yet. The list at the end of every turn shows the open facts (at most 8) "
            "and names the parked ones.\n"
            "- facts: each new one, once: about (the ids of the records it rests on), text (one sentence with its numbers) and name (at most 5 words). The "
            "harness numbers them F1, F2, ... The supervisor adds facts too. At most 3 new facts enter in a turn; the others wait, in order, for the next.\n"
            "- park: facts you set aside for now (id, reason). A parked fact is still owed in the report. When a new fact would make more than 8 open, park "
            "one; if you do not, the harness parks the oldest open fact that no question of the latest round names.\n"
            "- remove: id, refs (what explains it: a question that passed, a reading, a confirmed idea) and reason. The supervisor answers yes or no; only a "
            "yes removes it. A passed question that names a fact, a reading the supervisor agrees with, and a confirmed idea propose removal by themselves.\n"
            "- In the report, account for every open or parked fact once: in a reason of the tree that explains it, or in a line of open_questions that leaves "
            "it unexplained, each naming its F ids.\n")
OQ_NEW = 'open_questions (what you could not settle: each fact left unexplained, by its F ids, for example "F4, F7: ...")'
REASON_NEW = "reasons (two to four, each an idea that explains part of it: idea (its Y id), facts (the F ids it explains), share"
OBS_NEW = "1. observations: what you read this turn; an unexplained result goes in facts (below), once."
SHOWN_NEW = "shows (holds or wrong), how (one sentence) and facts (the F ids it explains);"
REQ_NEW = "The brief says what each tool reads; detail gives one run's tables per flow and per port."
n = t
for old, new in ((SUP_OLD, SUP_NEW), (LOOK_OLD, ""), (ITEMS_OLD, ITEMS_NEW), (BUDGET_OLD, BUDGET_NEW), (FIND_OLD, FIND_NEW), (OQ_OLD, OQ_NEW),
                 (REASON_OLD, REASON_NEW), (OBS_OLD, OBS_NEW), (SHOWN_OLD, SHOWN_NEW), (REQ_OLD, REQ_NEW)):
    assert n.count(old) == 1, old[:60]
    n = n.replace(old, new)
for name, old, new in (("supervisor paragraph", SUP_OLD, SUP_NEW), ("look-for paragraph", LOOK_OLD, ""), ("items 4-6 -> questions", ITEMS_OLD, ITEMS_NEW),
                       ("budget line -> rounds line", BUDGET_OLD, BUDGET_NEW), ("FINDINGS -> FACTS", FIND_OLD, FIND_NEW), ("open_questions", OQ_OLD, OQ_NEW),
                       ("reasons", REASON_OLD, REASON_NEW), ("observations", OBS_OLD, OBS_NEW), ("shown_by_reading", SHOWN_OLD, SHOWN_NEW), ("requests", REQ_OLD, REQ_NEW)):
    print(f"{name:28} {len(old):6} -> {len(new):6} ({len(new) - len(old):+})")
print("instructions:", len(t), "->", len(n))
open(HERE + "/instructions_rounds_draft.txt", "w").write(n)
print("FACTS text:", len(FIND_NEW))
