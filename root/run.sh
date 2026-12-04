#!/bin/bash
# AVIATION CTF 2026 — build the printable deck.
#
#   ./run.sh                 asks how many people are playing, then builds that game
#   ./run.sh --players 60    the same without the question
#   ./run.sh --regenerate    re-solve the puzzle FROM SCRATCH (see the warning below)
#
# The default is the one you want. It reads build/deck.json, which holds the proven
# unique solution for 120 players, cuts it down to the head count (players.py), and
# builds the HTML and the PDFs for that game. It never touches the solver, so the
# answer key, every card and the art-to-card mapping stay as they are.
cd "$(dirname "$0")"
set -u

regen=0; players=""
args=("$@")
for ((i = 0; i < ${#args[@]}; i++)); do
  case "${args[$i]}" in
    --regenerate) regen=1 ;;
    --players)    players="${args[$((i + 1))]:-}" ;;
    --players=*)  players="${args[$i]#*=}" ;;
  esac
done

if [ "$regen" = 1 ]; then
  cat <<'WARN'
================================================================================
  STOP AND READ.

  --regenerate re-runs the solver and produces a DIFFERENT DECK with a DIFFERENT
  solution. Every card changes. The answer key changes. Your 88 art files stay
  keyed to the ids, so the pictures survive, but nothing else does.

  Only do this if you intend to build a brand new puzzle. If you just want the
  printable PDFs, press Ctrl-C and run ./run.sh with no arguments.
================================================================================
WARN
  read -r -p "Type REGENERATE to continue: " confirm
  [ "$confirm" = "REGENERATE" ] || { echo "Cancelled."; exit 1; }
  # Keep the deck that was tested. tighten.py no longer overwrites deck.json when it
  # fails, but later steps rewrite it in place, so take a copy first.
  if [ -f build/deck.json ]; then
    bak="build/deck.$(date +%Y%m%d-%H%M%S).json"
    cp build/deck.json "$bak" && echo "backed up the current deck to $bak"
  fi
  python3 src/make_pilots.py   || exit 1   # 1. pilot roster
  python3 src/tighten.py       || exit 1   # 2. solve and drive to a unique solution
  python3 src/sanity.py        || exit 1   # 3. restore realism to nudged values
  python3 src/polish.py        || exit 1   # 4. widen margins, verdicts unchanged
  python3 src/names.py         || exit 1   # 5. assign the easter-egg names
  python3 src/cardnums.py      || exit 1   # 6. scramble the printed badge numbers
  python3 src/artprompts.py    || exit 1   # 7. prompts follow the new names/portraits
  # The shipped deck also had one-off review fixes and decoy aerodrome briefings applied
  # by hand-tuned scripts that are no longer in the repo; a new deck will not have them.
  echo "NOTE: the shipped deck's one-off review fixes and decoy briefings are not re-applied."
  echo "NOTE: the pilot portraits in build/print/art/ were drawn for the OLD names."
fi

echo "--- players"
full=$(python3 -c "import json; d = json.load(open('build/deck.json')); print(3 * len(d['aircraft']) + len(d['first_officers']))") || exit 1
if [ -z "$players" ] && [ -t 0 ]; then
  read -r -p "How many people are playing? [$full] " players
fi
players="${players:-$full}"
case "$players" in
  ''|*[!0-9]*) echo "The number of players must be a whole number, not '$players'."; exit 1 ;;
esac
python3 src/players.py "$players" || exit 1

echo "--- art"
python3 src/checkart.py 2>/dev/null || true

echo "--- render"
python3 src/render.py   || exit 1          # HTML for cards, signs, checklists, key
python3 src/makepdf.py  || exit 1          # PDFs, with the 9-up and row checks

echo "--- verify"
ok=1
python3 src/assertions.py || ok=0
python3 src/metarcheck.py || ok=0
if [ "$ok" = 0 ]; then
  echo "VERIFY FAILED: do not print until the failures above are fixed."
  exit 1
fi

echo
echo "Done: a game for $players players. Files to print are in build/pdf/ :"
echo "   cards_front.pdf + cards_back.pdf   A4 sheets, 9 cards each (or cards_duplex.pdf)"
echo "   stations.pdf                       one page per runway (sign + checklist)"
echo "   cheatsheet_simple.pdf              1 page, one copy per player"
echo "   answer_key.pdf                     facilitators only"
echo "   (signs, checklists, checklists_simple and cheatsheet are older/partial versions)"
echo
echo "Card trim is 63 x 88 mm. The short crop marks in the margin show every cut."
echo "Print at 100% — no 'fit to page', no scaling."

