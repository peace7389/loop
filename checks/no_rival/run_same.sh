#!/bin/bash
# Proof 9.1 of the no-rival plan, the texts: the harness of this tree against main's (10db5fd), on the same input, with the flag off.
#   run_same.sh SCRATCH_DIR [OLD_HARNESS_DIR]
# SCRATCH_DIR (its path must contain "scratch") gets: copies/ (session.json and ledger.jsonl of every stored session, without the
# records of type draft or scratch), h_old/ and h_new/ (scratch homes), old.json and new.json (the dumps); the comparison is printed.
# OLD_HARNESS_DIR: main's harness unpacked (default: SCRATCH_DIR/old/harness, made with git archive 10db5fd harness).
set -e
S=$(realpath "$1"); [[ "$S" == *scratch* ]] || { echo "SCRATCH_DIR must be a scratch folder"; exit 2; }
HERE=$(cd "$(dirname "$0")" && pwd); TREE=$(cd "$HERE/../.." && pwd)
OLD=${2:-$S/old/harness}
if [ ! -d "$OLD" ]; then mkdir -p "$S/old"; git -C "$TREE" archive 10db5fd harness | tar -x -C "$S/old"; OLD=$S/old/harness; fi
if [ ! -d "$S/copies" ]; then python3 -I "$HERE/same_texts.py" copies "$HOME/project/sessions" "$S/copies"; chmod -R a-w "$S/copies"; fi
for v in old new; do
  rm -rf "$S/h_$v"; mkdir -p "$S/h_$v/home/project"
  ln -s "$TREE/briefs" "$S/h_$v/home/project/briefs"; ln -s "$S/copies" "$S/h_$v/home/project/sessions"
done
cp -r "$OLD" "$S/h_old/home/project/harness"
cp -r "$TREE/harness" "$S/h_new/home/project/harness"; rm -rf "$S/h_new/home/project/harness/__pycache__"
if [ ! -f "$S/old.json" ] || [ "$OLD" != "$S/old/harness" ]; then
  HOME=$S/h_old/home PYTHONDONTWRITEBYTECODE=1 python3 -I "$HERE/same_texts.py" dump "$S/old.json" &
fi
HOME=$S/h_new/home PYTHONDONTWRITEBYTECODE=1 python3 -I "$HERE/same_texts.py" dump "$S/new.json" &
wait
python3 -I "$HERE/same_texts.py" compare "$S/old.json" "$S/new.json"
