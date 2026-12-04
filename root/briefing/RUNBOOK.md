# Facilitator runbook

TRANS AMERICAN 209, the social challenge of the 2026 EUROCONTROL Cyber CTF. Written for the
full game (120 players); for a smaller room, scale the timeline thresholds and plan less time.

## Before the day

| Item | Detail |
|---|---|
| Print | PDFs from `build/pdf/` (built by `./run.sh`): `cards_front.pdf` + `cards_back.pdf` on 300 gsm, `stations.pdf` (one A4 per runway), `cheatsheet_simple.pdf` (one per player) |
| Art | Already done: 88 images in `build/print/art/`. They are square and cropped to the card window |
| Answer key | `answer_key.pdf`. **Facilitators only** |
| Final validation | At the end, check the flight at each runway against page 1 of `answer_key.pdf` (badge numbers and runway) |
| Understudy set | Print a second complete deck. One absentee breaks a flight and the perfect matching. A staff member steps in with the identical card — never a card with different values |
| Rejection logs | Preprinted grid per station: aircraft type, failing check number, time |

## Room

- 13 aerodrome clusters (2 with four runways, 2 with three, 9 with two). Three-runway fields need a 4 m clear radius, two-runway 3 m
- One station sheet (runway details above checklist) on each runway's table. Its headline numbers
  are 26 pt: check how far away they can be read before deciding the room layout
- No public board. Players find out which runways are taken by asking at the stations

## Timeline

| Time | What |
|---|---|
| 0–5 | Briefing. Project the worked example |
| 5–10 | Everyone reads their own card. Pilots pair up. Runway holders read their checklist |
| 10–20 | Floor opens. Expect the first cleared flights around minute 12 |
| 20–55 | Main trading |
| 45 | **Decision point.** Fewer than 20 cleared → release hint 1 |
| 55 | Fewer than 26 cleared → release hint 2 |
| 65 | Release hint 3 |
| 70 | Close. Score by flights confirmed, bonus for all 32 |
| 70–80 | Debrief |

## Hints — pre-written, never improvised

Improvising a hint risks breaking uniqueness.

1. *"Two aircraft in this room can only go to one runway each. Find them and file them."*
2. *"Check the code letter before you walk anywhere. It rejects more than a third of all flights,
   more than any other item, and it is the one you can read from across the room."*
3. **The one that actually unsticks a room** (see below): *"If you are stranded, do not
   go looking for an empty runway. Go to the runway you need, and ask the crew holding
   it to move. If they cannot move, ask them to ask whoever is blocking them."*
4. Name one specific aircraft that is not yet cleared and its runway from the answer key.

## The single most important thing to coach

Simulated 20,000 times, this is how a room behaves:

| | lands | then solves |
|---|---|---|
| Everyone takes the first runway they fit | 21 of 32 | — |
| Everyone prefers the scarcest runway they fit | 25 of 32 | — |
| …then crews only swap when it costs them nothing | 30 of 32 | **9%** |
| …then crews pass the request down a chain | **32 of 32** | **91%** |

**No room has ever solved it without moving someone.** In 60,000 simulated rooms, zero landed
all 32 without moving somebody. Getting to 30 is easy and getting to 32 is not: the
last two flights need a crew to give up a slot that works for them, for the benefit of
a crew they have not met.

That chain is the whole lesson, and it is also the Network Manager analogy the event is
for. The median solve takes about **46 displacement moves** — one crew asked to shift,
46 times. With 120 people that is a few minutes of parallel negotiation, not an hour,
so a room that is stuck is almost never short of time. It is short of someone willing
to move.

Watch for the room going quiet at 29-31 cleared. That is the moment to use hint 3.

## Watch list

**Recomputed against the printed deck.** An earlier version of this section was written
before `polish.py` moved the crosswind limits, and named four runways. The real figure is
**twelve runways across eight aerodromes**, and the busiest desk is not the one previously
named.

| Runway | within 3 kt on crosswind | within 25 m on distance |
|---|---|---|
| Macho Grande 30 | 8 | — |
| Oveur 18 | 5 | — |
| Basta Bay 16 | 5 | — |
| Shanker Regional 22 | 3 | 2 |
| Otto's Field 28 | 3 | — |
| Otto's Field 31 | 3 | — |
| Striker Field 07 | 3 | — |
| Johnny's Landing 22 | 2 | — |
| Rumack Regional 05 | — | 2 |
| Striker Field 15 | — | 2 |
| Shanker Regional 27 | 1 | — |
| Rumack Regional 09 | — | 1 |

Every one is still decidable from printed numbers, and the misread test confirms no
plausible misreading flips a verdict. The risk is hesitation, not ambiguity.

**Coach the exact printed phrase.** The checklist says "**N exactly is acceptable**". It
does **not** say "or more" — that phrase appears nowhere in the deck, so do not use it when
briefing holders. Tell them: equal to the figure is a pass.

Brief these twelve holders to read the printed figure out loud and let the crew check it,
rather than argue. If you can only walk a few desks yourself, walk Macho Grande 30,
Oveur 18 and Basta Bay 16.

**Where flights actually die.** Over every aircraft/runway/captain combination, the first
check to reject is: **code letter 35.8%**, type rating 20.2%, CAP interlock 16.9%, RFFS
12.7%, steep approval 5.4% (recomputed on the shipped deck, checks in printed order). RFFS is fourth, not first — do not tell the room it is the
biggest killer.

The one claim worth repeating because it is true: at Macho Grande a single 30 kt wind
gives crosswind components of 26, 19, 10 and 28 kt across its four runway headings.

## Rules of thumb on the floor

- **Never explain why a flight was rejected beyond the check number.** The number is on the
  holder's own sheet, so nothing leaks, and the crew learns something in thirty seconds
- **Cleared crews stay at their runway.** They stay findable if another aircraft needs it
- Note the number of cleared flights every ten minutes (walk the stations). That is the debrief material
- Anyone who cannot circulate takes a runway station — it is a seated role

## Debrief

Aggregate the rejection logs and put them on screen. Thirty-two independent gatekeepers,
every rejection locally correct, and the room still could not close the problem without a
central function no individual card could see.

| Mechanic | What it actually was |
|---|---|
| One aircraft per runway | slot allocation |
| A crew giving up a runway that worked for them | the network is not the sum of its parts |
| Station rejection logs | the local view is insufficient |
| Cleared crews standing at their runways | shared situational awareness |
| A cleared crew moving elsewhere | tactical reallocation |

Then contrast it with the rest of the event: here the data was honest and the difficulty
was coordination. In the sensor-spoofing and poisoning challenges the data lies and the
difficulty is trust.
