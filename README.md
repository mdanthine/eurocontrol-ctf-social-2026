# TRANS AMERICAN 209

A live, in-person puzzle for 12 to 120 people, made for the **2026 EUROCONTROL Cyber CTF**.

The flight-planning system is down. Up to 32 aircraft are holding, and each must land on
its own runway with a legal crew. Every player holds one card: an aircraft, a captain, a
first officer or a runway. Runway holders stay at their tables and run a 12-item checklist
on every crew that walks up. There is exactly one arrangement that lands everyone, proven
unique by exhaustive search, and no single card can see it.

| | Full game (120 players) |
|---|---|
| Flights | 32: 24 two-pilot, 8 single-pilot |
| Cards (63 × 88 mm) | 32 aircraft, 32 captains, 24 first officers |
| Runway stations | 32 runways at 13 aerodromes, one A4 sheet each |
| Time | 80 minutes: 10 of briefing, 70 on the floor |

## Download

The [`export` release](../../releases/tag/export) has two zips, rebuilt from this repo:

- **`trans-american-209-source.zip`**: you choose the number of players later. Code, data,
  card art, briefing slides and facilitator runbook.
- **`trans-american-209-120-players.zip`**: the same, with the 120-player print set already built.

## Build a game

```bash
cd root
./setup-linux.sh          # once, on Debian/Ubuntu: system libraries and Python packages
./run.sh                  # asks how many people are playing, writes the PDFs to build/pdf/
./run.sh --players 60     # the same without the question
```

Needs Python 3 with `ortools`, `pyyaml` and `weasyprint`. On Windows, `run.bat` runs
`run.sh` through Git Bash. The build ends with print checks: do not print if they fail.

**Any head count from 12.** A smaller game keeps a group of flights from the answer key,
and it still has exactly one solution: a second one, added to the flights left out, would
be a second solution for the full game. A flight is 4 people, 3 if single-pilot (30 players
is 8 flights, 60 is 16); one or two people left over are spares. Smaller games solve faster,
and the slides and runbook are written for 120, so adjust their numbers.

## Print

| File | How |
|---|---|
| `cards_front.pdf` + `cards_back.pdf` | 300 gsm, front and back, cut to 63 × 88 mm on the crop marks. Print a spare set: a missing player is replaced with the identical card, never a different one |
| `stations.pdf` | One A4 per runway table |
| `cheatsheet_simple.pdf` | One A4 per player |
| `answer_key.pdf` | Facilitators only |

Print at 100%. `root/briefing/` has the slides (`briefing_slides.pptx`, with speaker notes)
and the facilitator runbook (`RUNBOOK.md`: room, timeline, hints, debrief).

## Change it

| Path | What it is |
|---|---|
| `root/build/deck.json` | The game: every printed value and the solution. Edit it, then `./run.sh` re-proves uniqueness |
| `root/build/print/art/` | Card pictures (`AC01.png`, `CP01.png`… by card id, `.png` or `.jpg`) and the card back |
| `root/data/*.yaml` | Raw inputs for a brand-new puzzle: `./run.sh --regenerate` re-solves from them (new cards, new answer) |
| `root/src/` | The pipeline, below |

| Script | Role |
|---|---|
| `model.py` | The rules; `validate()` is the single authority for the 12 checks |
| `generate.py` | Enumerates legal flights, solves with CP-SAT, `prove_unique()` |
| `players.py` | Sizes the game to the head count (`build/game.json`, which everything printed reads) |
| `render.py`, `makepdf.py` | Cards, station sheets, cheatsheet, answer key; the PDFs |
| `assertions.py`, `metarcheck.py` | Print checks: uniqueness, card and checklist consistency, weather realism |
| `export.py` | Builds the zips; run by the two GitHub workflows (Actions tab) |
| `registrar.py` | Optional web app to validate flights at the end (`python3 src/registrar.py`, PIN-protected) |
| `tighten.py`, `sanity.py`, `polish.py`, `names.py`, `cardnums.py`, `make_pilots.py` | New-puzzle generation (`--regenerate`) |
| `artprompts.py`, `genart.py`, `sortart.py`, `checkart.py` | Card art: image prompts, generation, file checks |

Deliberate simplifications: fixed landing corrections and one reference mass; crosswind
limits are hard walls; wind components are pre-computed per runway; aerodrome competence
is required of both pilots.

## License

© 2026 EUROCONTROL. Made for the 2026 EUROCONTROL Cyber CTF. Licensed under
[Creative Commons Attribution 4.0](LICENSE) (CC BY 4.0): you may use, adapt and share it,
including commercially, as long as you credit EUROCONTROL and the 2026 EUROCONTROL Cyber CTF
(see [NOTICE](NOTICE)).
