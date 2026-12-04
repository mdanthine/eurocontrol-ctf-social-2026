# TRANS AMERICAN 209

A live, in-person constraint puzzle for 12 to 120 people, made for the
**2026 EUROCONTROL Cyber CTF**: up to 32 aircraft must each
land on one runway with a legal crew. Every player holds one piece: an aircraft, a
captain, a first officer or a runway. There is exactly one solution, proven unique by
exhaustive search. The full room takes 80 minutes: 10 of briefing, 70 on the floor.

```
play/     the full 120-player game, ready to print
source/   code and data to build a game for any number of players, or modify it
```

## Running the game (`play/`)

The PDFs in `play/` are the full game for 120 players. For fewer players, build your own
set in two minutes (next section).

| File | What it is | Print |
|---|---|---|
| `briefing_slides.pptx` | 10-minute briefing, with speaker notes. Slide 2 is animated (PowerPoint) | project it |
| `cards_front.pdf` + `cards_back.pdf` | 88 cards: 32 aircraft, 32 captains, 24 first officers | 10 + 10 A4 sheets, 300 gsm, front and back. Cut to 63 × 88 mm along the crop marks |
| `stations.pdf` | One page per runway: its details above its 12-item checklist | 32 A4 pages, one per runway table |
| `cheatsheet_simple.pdf` | Every check in plain words | one A4 per player |
| `answer_key.pdf` | The solution, by badge number and runway | **facilitators only** |
| `runbook.pdf` | Room setup, timeline, the pre-written hints, what to coach, debrief | facilitators |

Print at 100%, with no "fit to page". Print a second set of cards: if someone is
missing, a facilitator steps in with the identical card. Never substitute a different
card: every value matters to the unique solution.

How it plays: the runway holders stay at their tables. Aircraft find a captain (and a
first officer, except single-pilot aircraft) and walk to a runway. The runway holder
runs the 12 checks. All 12 pass: the flight is cleared and stays at that runway. At the
end, facilitators check every flight against the answer key.

## A game for any number of players (`source/`)

Needs Python 3 and three packages: `ortools`, `pyyaml`, `weasyprint`.

```bash
cd source
./setup-linux.sh     # once, on Debian/Ubuntu: system libraries and Python packages
./run.sh             # asks how many people are playing, builds that game into build/pdf/
```

`./run.sh --players 60` skips the question. On Windows, `run.bat` runs `run.sh` through
Git Bash. On macOS, install the three packages with pip (WeasyPrint also needs Pango,
e.g. `brew install pango`) and run `./run.sh`.

**How the sizing works.** The 120-player game is cut down to the head count by keeping a
group of flights from the answer key. That smaller game still has exactly one solution:
the 12 checks look at one flight at a time, so a second solution for it, added to the
flights left out, would be a second solution for the full game, which is proven unique.
`players.py` keeps the flights around the most contested runways and re-proves
uniqueness anyway. A flight is 4 people (3 if the aircraft is single-pilot): 30 players
is 8 flights, 60 is 16. A head count that does not divide leaves one or two spares, who
make good understudies. The smallest game is 12 players.

Every document is built for the game's size: cards, one station page per runway, the
cheatsheet and the answer key. Two things are not:

- **Smaller games are easier.** Each aircraft has fewer runways to try, and the
  "ask whoever is blocking you to move" chains that make the full room hard mostly
  disappear. Plan about 20-30 minutes on the floor for 30 players.
- **The briefing slides and the runbook are written for 120.** Change the numbers on
  slide 2, the final slide and the runbook's hint thresholds for a smaller room.

The print checks at the end must pass before printing. Correctness is enforced at every
size; the puzzle-quality targets tuned for the full room are only reported below 120.

## Modifying it

| Path | Holds |
|---|---|
| `build/deck.json` | **The game.** Every value and the solution for the full 120 players |
| `build/print/art/` | The 88 card pictures (`AC01.jpg`, `CP01.jpg`, … named by card id) and `BACK.png` |
| `data/*.yaml` | Raw inputs (aircraft, aerodromes, pilot roster) used only to generate a new puzzle |
| `src/` | The pipeline (below) |

**Changing values:** edit `build/deck.json`, then run `./run.sh`. The checks re-prove that
the solution is still unique and that every printed figure agrees with the rules.

**A brand new puzzle:** `./run.sh --regenerate` re-solves from `data/` and produces a
different deck and solution (it backs up the old `deck.json` first). The card pictures
are keyed to card ids, so the pilot portraits will no longer match the new names, and
`build/prompts/` gets one image prompt per card for redrawing them. Pictures can be
`.png` or `.jpg`, square, any size (1024 px is plenty).

| File | Role |
|---|---|
| `model.py` | The rules: derives code letter, RFFS, approach category, distances and wind; `validate()` is the single authority for the 12 checks |
| `generate.py` | Enumerates legal flights; CP-SAT solve and `prove_unique()` |
| `players.py` | Sizes the game to the head count and writes `build/game.json`, which everything printed reads |
| `render.py`, `makepdf.py` | HTML for cards, station sheets, cheatsheet and answer key; the PDFs |
| `assertions.py`, `metarcheck.py` | Print gate: uniqueness, card/checklist consistency, weather-report realism |
| `make_pilots.py`, `tighten.py`, `sanity.py`, `polish.py`, `names.py`, `cardnums.py`, `artprompts.py` | Generating a new puzzle (`--regenerate` only) |

Simplifications, deliberately: landing corrections are fixed metres; one reference
landing mass; crosswind limits are hard walls; wind components are pre-resolved per
runway; aerodrome competence is required of both pilots.

## License

© 2026 EUROCONTROL. Made for the 2026 EUROCONTROL Cyber CTF. Licensed under Creative
Commons Attribution 4.0 (CC BY 4.0, full text in `LICENSE`, credit line in `NOTICE`): you may use, adapt and share
it, including commercially, as long as you credit EUROCONTROL and the 2026 EUROCONTROL
Cyber CTF.
