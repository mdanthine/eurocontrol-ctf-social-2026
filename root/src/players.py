"""
players.py — size the game to the number of people in the room.

    python3 src/players.py 60      a game for 60 players
    python3 src/players.py         the full game (120 players)

Writes build/game.json: the cards and the solution for this game, in the same format as
build/deck.json. render.py, makepdf.py and the print checks all read game.json, so
every printed document matches the game being played. build/deck.json, the master copy
with all 120 cards, is never changed.

Why a smaller game is still a real puzzle: take any group of flights from the answer
key and keep only their cards. The 12 checks look at one flight at a time, so a second
solution of the smaller game, added to the flights left out, would be a second
solution of the full game, and that one is proven unique. The smaller game therefore
has exactly one solution too. It is re-proved below anyway.

A flight is 4 people (aircraft, captain, first officer, runway), or 3 when the aircraft
is single-pilot. Flights are chosen around the most contested runways, so even a small
game keeps aircraft competing for the same runways. When the head count cannot be met
exactly, the one or two people left over are spares: understudies, or a second pair of
hands at a busy runway.
"""
from __future__ import annotations
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from assertions import rebuild
from generate import enumerate_tuples, prove_unique, NOFO

BUILD = os.path.join(os.path.dirname(__file__), "..", "build")
MIN_PLAYERS = 12          # 3 flights: below that there is nothing left to solve
EASY_BELOW = 24           # warn: fewer than about 6 flights is quick to solve


def choose(d, players):
    """The aircraft indices (into d['aircraft']) for a game of `players` people."""
    acs, caps, fos, rwys = rebuild(d)
    ai = {a.id: i for i, a in enumerate(acs)}; ri = {r.id: i for i, r in enumerate(rwys)}
    ci = {p.id: i for i, p in enumerate(caps)}; fi = {p.id: i for i, p in enumerate(fos)}
    M = {ai[s["aircraft"]]: (ri[s["runway"]], ci[s["captain"]],
                             NOFO if s["first_officer"] is None else fi[s["first_officer"]])
         for s in d["solution"]}
    T = enumerate_tuples(acs, caps, fos, rwys)
    seats = {a: 3 if M[a][2] == NOFO else 4 for a in M}
    if players >= sum(seats.values()):
        return sorted(M), T, M

    # contention: how many aircraft could use this aircraft's runway
    rivals = {a: len({t[0] for t in T if t[1] == M[a][0]}) for a in M}
    best = lambda pool: max(pool, key=lambda a: (rivals[a], -a))
    chosen = [best([a for a in M if seats[a] <= players])]
    room = players - seats[chosen[0]]
    while room >= 3:
        # grow outward: aircraft that could take a chosen runway, or whose runway a
        # chosen aircraft could take
        mine = {M[c][0] for c in chosen}
        near = ({t[0] for t in T if t[1] in mine}
                | {a for a in M if M[a][0] in {t[1] for t in T if t[0] in chosen}})
        pool = [a for a in near - set(chosen) if seats[a] <= room] or \
               [a for a in M if a not in chosen and seats[a] <= room]
        if not pool:
            break
        a = best(pool)
        chosen.append(a)
        room -= seats[a]
    return sorted(chosen), T, M


def build_game(d, players):
    sel, T, M = choose(d, players)
    S = set(sel)
    rset = sorted({M[a][0] for a in S}); cset = sorted({M[a][1] for a in S})
    fset = sorted({M[a][2] for a in S if M[a][2] != NOFO})

    # re-prove uniqueness on the smaller game on its own
    ma = {v: i for i, v in enumerate(sel)}; mr = {v: i for i, v in enumerate(rset)}
    mc = {v: i for i, v in enumerate(cset)}; mf = {v: i for i, v in enumerate(fset)}
    sub = [(ma[a], mr[r], mc[c], NOFO if f == NOFO else mf[f]) for (a, r, c, f) in T
           if a in ma and r in mr and c in mc and (f == NOFO or f in mf)]
    ok, _st, sols, _f = prove_unique(sub, len(sel), len(rset), len(cset), len(fset))
    if not ok:
        sys.exit(f"ABORT: the {len(sel)}-flight game has {len(sols)} solutions — do not print")

    seats = sum(3 if M[a][2] == NOFO else 4 for a in S)
    game = dict(d)
    game["aircraft"] = [d["aircraft"][i] for i in sel]
    game["runways"] = [d["runways"][i] for i in rset]
    game["captains"] = [d["captains"][i] for i in cset]
    game["first_officers"] = [d["first_officers"][i] for i in fset]
    ids = {d["aircraft"][i]["id"] for i in sel}
    game["solution"] = [s for s in d["solution"] if s["aircraft"] in ids]
    game["game"] = {"players_asked": players, "seats": seats, "flights": len(sel),
                    "full": len(sel) == len(d["aircraft"])}
    return game


def main(players=None):
    d = json.load(open(os.path.join(BUILD, "deck.json")))
    full = 3 * len(d["aircraft"]) + len(d["first_officers"])
    players = full if players is None else players
    if players < MIN_PLAYERS:
        sys.exit(f"{players} players is too few: the smallest game is {MIN_PLAYERS} "
                 "(3 flights).")
    g = build_game(d, players)
    json.dump(g, open(os.path.join(BUILD, "game.json"), "w"), indent=1)

    info = g["game"]
    nfo = len(g["first_officers"]); nsp = info["flights"] - nfo
    print(f"GAME FOR {players} PLAYERS: {info['flights']} flights at "
          f"{len({r['ad_id'] for r in g['runways']})} aerodromes, solution re-proved unique")
    print(f"  {info['seats']} cards in play: {info['flights']} aircraft, {info['flights']} "
          f"runways, {info['flights']} captains, {nfo} first officers "
          f"({nsp} single-pilot aircraft)")
    if players > info["seats"]:
        spare = players - info["seats"]
        print(f"  {spare} {'person has' if spare == 1 else 'people have'} no card: "
              + (f"the full game is {full} players; " if info["full"] else "")
              + "use them as understudies or a second pair of hands at a busy runway")
    if players < EASY_BELOW:
        print("  note: a game this small is quick to solve, plan 15-20 minutes on the floor")
    print("  wrote build/game.json")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)
