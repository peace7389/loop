#!/bin/bash
# Proofs (b) and (c) of the change-fixed plan (plans/2026-12-11-change-fixed-settings-plan.md, section 5), the texts: the harness of this tree against
# main's (fe1e51e), on the same input, with --change-fixed off. The no-rival branch's same_texts.py (checks/no_rival/) does the work: every
# constant of loop.py, the instructions and the format of every brief in every arm, and for every stored session the ledger text at the end of
# every turn, each record's line, the guesses' and hypotheses' texts, and the supervisor's requests rebuilt from the ledger as it stood.
#   run_same.sh SCRATCH_DIR [OLD_HARNESS_DIR]
# SCRATCH_DIR (its path must contain "scratch") gets: copies/ (session.json and ledger.jsonl of every stored session, without the records of type
# draft or scratch, which are skipped by their type, unread), h_old/ and h_new/ (scratch homes), old.json and new.json (the dumps: hashes and
# lengths only); the comparison is printed (counts and keys, never a text).
# OLD_HARNESS_DIR: main's harness unpacked (default: SCRATCH_DIR/old/harness, made with git archive fe1e51e harness).
set -e
PY=/home/chunguck.kim/miniforge3/bin/python3
S=$(realpath "$1"); [[ "$S" == *scratch* ]] || { echo "SCRATCH_DIR must be a scratch folder"; exit 2; }
HERE=$(cd "$(dirname "$0")" && pwd); TREE=$(cd "$HERE/../.." && pwd); SAME=$TREE/checks/no_rival/same_texts.py
OLD=${2:-$S/old/harness}
if [ ! -d "$OLD" ]; then mkdir -p "$S/old"; git -C "$TREE" archive fe1e51e harness | tar -x -C "$S/old"; OLD=$S/old/harness; fi
if [ ! -d "$S/copies" ]; then $PY -I "$SAME" copies "$HOME/project/sessions" "$S/copies"; chmod -R a-w "$S/copies"; fi
for v in old new; do
  rm -rf "$S/h_$v"; mkdir -p "$S/h_$v/home/project"
  ln -s "$TREE/briefs" "$S/h_$v/home/project/briefs"; ln -s "$S/copies" "$S/h_$v/home/project/sessions"
done
cp -r "$OLD" "$S/h_old/home/project/harness"
cp -r "$TREE/harness" "$S/h_new/home/project/harness"; rm -rf "$S/h_new/home/project/harness/__pycache__"
HOME=$S/h_old/home PYTHONDONTWRITEBYTECODE=1 $PY -I "$SAME" dump "$S/old.json" &
HOME=$S/h_new/home PYTHONDONTWRITEBYTECODE=1 $PY -I "$SAME" dump "$S/new.json" &
wait
$PY -I "$SAME" compare "$S/old.json" "$S/new.json"
# proof (c): session_figures of every stored session, old and new (checks/no_rival/same_figures.py), on the same copies
$PY -I "$TREE/checks/no_rival/same_figures.py" "$OLD" "$TREE/harness" "$S/copies"
