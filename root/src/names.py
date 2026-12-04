"""
names.py — put easter eggs in the pilot names, and make the portraits match them.

Names are cosmetic: validate() never reads them. This rewrites build/deck.json and
re-proves uniqueness anyway.

    python3 src/names.py            apply
    python3 src/names.py --list     show the assignment, write nothing

THE RULES
  * Captains holding SINGLE-PILOT PRIVILEGES are named for aviation pioneers, most of
    them famous for a solo flight (not all: Rutan's Voyager had two pilots, and Willa
    Brown is honoured for her licence and her training work).
  * Surnames are near-misses, never exact, and the FIRST INITIAL is always one the
    real person did not use — nobody on a card is quite the real individual.
  * Airmanship names are PLACES, and each one commemorates a specific event in which
    NOBODY DIED. The rule is about the event on the card, not about the aviators: a
    number of the people honoured elsewhere in the deck died flying, which is not the
    same thing as putting a disaster on a card.
  * No real aviator's name sits on a card marked LOW EXPERIENCE. Those take the
    Airplane! names and real waypoints, so nobody real is called a rookie.
  * Each entry carries sex and heritage, written onto the card as `portrait`, so the
    generated face matches the person being honoured. A card named for Bessie Coleman
    showing a white man would defeat the point of putting her on it.

Fields: (surname, note, initial the real person used, sex, heritage)
"""
from __future__ import annotations
import argparse, json, os, sys

BUILD = os.path.join(os.path.dirname(__file__), "..", "build")

SOLO = [
    ("Lindberg",  "Lindbergh — New York to Paris alone, 1927", "C", "m", "white"),
    ("Earhardt",  "Amelia Earhart — first woman across the Atlantic solo, 1932", "A", "f", "white"),
    ("Battin",    "Jean Batten — England to Australia and to Brazil, solo", "J", "f", "white"),
    ("Postt",     "Wiley Post — first solo circumnavigation, 1933", "W", "m", "white"),
    ("Markam",    "Beryl Markham — first solo east-to-west Atlantic crossing, 1936", "B", "f", "white"),
    ("Johnsson",  "Amy Johnson — England to Australia solo, then ferried Spitfires", "A", "f", "white"),
    ("Browne",    "Willa Brown — first Black woman with a US commercial licence, and "
                  "she trained the men who became the Tuskegee Airmen", "W", "f", "black"),
    ("Mockk",     "Jerrie Mock — first woman to fly solo around the world, 1964", "J", "f", "white"),
    ("Scotte",    "Sheila Scott — first solo light-aircraft flight over the North Pole", "S", "f", "white"),
    ("Rutann",    "Dick Rutan — Voyager, round the world unrefuelled", "D", "m", "white"),
    ("Fossitt",   "Steve Fossett — first solo balloon circumnavigation", "S", "m", "white"),
    ("Quimbie",   "Harriet Quimby — first woman across the English Channel, 1912", "H", "f", "white"),
]

PLACES = [
    ("Hudson",    "US Airways 1549, 2009 — ditched, everyone out", "", "", ""),
    ("Gimli",     "Air Canada 143, 1983 — out of fuel at FL410, glided to a drag strip", "", "", ""),
    ("Jakarta",   "BA009, 1982 — all four engines out in volcanic ash, all four relit", "", "", ""),
    ("Azores",    "Air Transat 236, 2001 — glided 120 km with both engines out", "", "", ""),
    ("Changi",    "QF32, 2010 — uncontained failure, 650 checklist messages, landed", "", "", ""),
    ("Shannon",   "the North Atlantic diversion field — where the long-haul fleet goes "
                  "when something is wrong", "", "", ""),
    ("Keflavik",  "the other North Atlantic diversion field", "", "", ""),
    ("Toronto",   "Air France 358, 2005 — overran in a storm and burned, all 309 out", "", "", ""),
    ("Goosebay",  "the transatlantic staging field", "", "", ""),
]

FAME = [
    ("Andersonn", "Chief Anderson — taught the Tuskegee Airmen, and flew Eleanor "
                  "Roosevelt to settle the argument about whether Black men could fly", "C", "m", "black"),
    ("Cochrane",  "Jacqueline Cochran — first woman through the sound barrier", "J", "f", "white"),
    ("Bullards",  "Eugene Bullard — first Black military pilot, flew for France "
                  "because his own country would not have him", "E", "m", "black"),
    ("Auriole",   "Jacqueline Auriol — French test pilot, speed records", "J", "f", "white"),
    ("Jamess",    "Chappie James — 78 combat missions, first Black four-star general", "D", "m", "black"),
    ("Wideroy",   "Turi Wideroe — first woman pilot at a major Western airline, SAS, 1969", "T", "f", "white"),
    ("Blufford",  "Guion Bluford — fighter pilot, then first Black American in space", "G", "m", "black"),
    ("Warnerr",   "Emily Howell Warner — first woman captain at a US airline", "E", "f", "white"),
    ("Colemann",  "Bessie Coleman — went to France for a licence nobody at home would give her", "B", "f", "black"),
    ("Sintess",   "Yvonne Pope Sintes — first British woman airline captain", "Y", "f", "white"),
    ("Petersonn", "Frank Petersen — first Black Marine Corps aviator, later a general", "F", "m", "black"),
    ("Larocque",  "Raymonde de Laroche — the first licensed woman pilot, 1910", "R", "f", "white"),
    ("Yeger",     "Chuck Yeager — first past Mach 1", "C", "m", "white"),
    ("Jemisson",  "Mae Jemison — first Black woman in space", "M", "f", "black"),
    ("Hoovre",    "Bob Hoover — poured iced tea while barrel-rolling", "B", "m", "white"),
    ("Bastiet",   "Maryse Bastie — French long-distance records", "M", "f", "white"),
    ("Mermoze",   "Jean Mermoz — opened the South Atlantic mail route", "J", "m", "white"),
    ("Drydenn",   "Charles Dryden — Tuskegee fighter pilot, and wrote it down", "C", "m", "black"),
    ("Guillaumey", "Henri Guillaumet — walked out of the Andes for five days", "H", "m", "white"),
    ("Exupere",   "Saint-Exupery — flew the Toulouse-Dakar run, then wrote about it", "A", "m", "white"),
    ("Crossfeld", "Scott Crossfield — first to Mach 2", "S", "m", "white"),
    ("Waddel",    "Jack Waddell — first flight of the 747", "J", "m", "white"),
]

# safe for a LOW EXPERIENCE card: film names and real waypoints, nobody real.
# Rows are (surname, note) or (surname, note, initial that must NOT be used).
def _fictional(rows):
    return [(r[0], r[1], r[2] if len(r) > 2 else "", "", "") for r in rows]


ROOKIE = _fictional([
    ("Striker",   "Airplane! — Ted Striker, six hours on type and a drinking problem"),
    # Bruce Dickinson is a current airline captain, so never B. Dickinson.
    ("Dickinson", "Airplane! — Elaine Dickinson", "B"),
    ("Hammen",    "Airplane! — Hamm"),
    ("Kramer",    "Airplane! — McCroskey's man Kramer"),
    ("Pigot",     "a waypoint, not a misspelling"),
    ("Mutch",     "a waypoint"),
    ("Hazzy",     "a waypoint"),
    ("Tacos",     "a waypoint near Mexico City, obviously"),
    ("Jazzz",     "a waypoint"),
    ("Nifty",     "a waypoint"),
    ("Vixen",     "a waypoint"),
    ("Slugr",     "a waypoint, named for the bat factory below it"),
    ("Barbq",     "a waypoint, and the smell is real"),
    ("Itawt",     "one of four in a row that read as a sentence"),
    ("Pudye",     "the next one along"),
    ("Micki",     "a waypoint, and you can guess which airport"),
    ("Tinkk",     "another from the same arrival"),
    ("Breez",     "a waypoint"),
    ("Gusto",     "a waypoint"),
    ("Burrd",     "a waypoint"),
])

FILM = _fictional([
    ("Oveur",     "Airplane! — Captain Clarence Oveur"),
    ("Murdock",   "Airplane! — Roger Murdock, who is not Kareem Abdul-Jabbar"),
    ("Basta",     "Airplane! — Victor Basta"),
    ("McCroskey", "Airplane! — Steve McCroskey, picked the wrong week"),
    ("Rumack",    "Airplane! — Dr Rumack, and don't call him Shirley"),
    ("Abagnole",  "Catch Me If You Can — a con artist in an airline uniform", "F"),
    ("Whittaker", "Flight"),
    ("Demerest",  "Airport, 1970"),
    ("Kingg",     "Dr Strangelove — Major Kong rode it down"),
    ("Mitchel",   "Top Gun"),
])

INITIALS = "ABCDEFGHJKLMNPRSTVW"
# fictional names get a varied cast of their own, so the deck is not white by default
MIX = [("m", "black"), ("f", "white"), ("m", "south asian"), ("f", "black"),
       ("m", "white"), ("f", "east asian"), ("m", "middle eastern"), ("f", "latin american"),
       ("m", "east asian"), ("f", "south asian"), ("m", "latin american"), ("f", "middle eastern")]


def assign(d):
    used, notes = set(), {}
    pool = {"solo": list(SOLO), "place": list(PLACES), "fame": list(FAME),
            "rookie": list(ROOKIE), "film": list(FILM)}

    def take(kind):
        for row in pool[kind]:
            if row[0] not in used:
                used.add(row[0]); pool[kind].remove(row); return row
        return take("film" if kind != "film" else "rookie")

    def initial(i, forbidden):
        for n in range(len(INITIALS)):
            c = INITIALS[(i + n) % len(INITIALS)]
            if c != forbidden:
                return c
        return "X"

    def place(p, i, kind, seq):
        sur, note, bad, sex, her = take(kind)
        p["name"] = f"{initial(i, bad)}. {sur}"
        if not sex:                                   # fictional: use the varied cast
            sex, her = MIX[seq % len(MIX)]
        p["portrait"] = {"sex": sex, "heritage": her}
        notes[p["id"]] = (kind, note, sex, her)

    for i, p in enumerate(d["captains"]):
        kind = ("rookie" if p["low_exp"] else "solo" if p["sp"]
                else "place" if p["cap"] == 4 else ("fame" if i % 2 else "film"))
        place(p, i, kind, i)
    for i, p in enumerate(d["first_officers"]):
        kind = "rookie" if p["low_exp"] else ("fame" if i % 3 else "place")
        place(p, i + 7, kind, i + 5)
    return notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="show the assignment, write nothing")
    a = ap.parse_args()

    path = os.path.join(BUILD, "deck.json")
    d = json.load(open(path))
    notes = assign(d)

    rows = [(p["id"], p["name"], notes[p["id"]], "LOW EXP" if p["low_exp"]
             else ("single-pilot" if p.get("sp") else ""), p["portrait"])
            for p in d["captains"] + d["first_officers"]]
    for pid, name, (kind, note, sex, her), flag, por in rows:
        who = f"{'woman' if por['sex'] == 'f' else 'man'}, {por['heritage']}"
        print(f"  {pid}  {name:16s} {flag:13s} {who:22s} {note}")

    names = [r[1] for r in rows]
    assert len(set(names)) == len(names), "duplicate pilot name"
    bad = [r[0] for r in rows if r[3] == "LOW EXP" and r[2][0] != "rookie"]
    assert not bad, f"a real aviator landed on a low-experience card: {bad}"
    tally = {}
    for _, _, _, _, por in rows:
        tally[(por["sex"], por["heritage"])] = tally.get((por["sex"], por["heritage"]), 0) + 1
    women = sum(v for (s, _), v in tally.items() if s == "f")
    black = sum(v for (_, h), v in tally.items() if h == "black")
    print(f"\n{len(rows)} pilots · {women} women · {black} Black aviators · "
          f"{len({h for (_, h) in tally})} heritages")

    if a.list:
        print("--list: nothing written")
        return 0

    json.dump(d, open(path, "w"), indent=1)
    print(f"wrote build/deck.json")

    sys.path.insert(0, os.path.dirname(__file__))
    from assertions import rebuild
    from generate import enumerate_tuples, prove_unique
    acs, caps, fos, rwys = rebuild(json.load(open(path)))
    T = enumerate_tuples(acs, caps, fos, rwys)
    ok, _st, sols, _f = prove_unique(T, len(acs), len(rwys), len(caps), len(fos))
    print(f"{len(T)} tuples, {len(sols)} solution — unchanged")
    assert ok, "solution is not provably unique"
    print("\nNow run:  python3 src/render.py && python3 src/artprompts.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
