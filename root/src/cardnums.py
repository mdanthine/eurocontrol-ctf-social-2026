"""
cardnums.py — give every card a printed number that does NOT leak the solution.

Cards were numbered by their position in the deck, so the badge on aircraft card 3 was
a 3 and the badge on captain card 3 was a 3 as well. That is harmless only if the
solution does not line up with those positions, and it did: ELEVEN of the 32 flights
paired an aircraft with the captain of the same number, and eight of the 24 with the
first officer of the same number. A third of the deck could be solved by matching
badges, without reading a single figure.

This assigns a scrambled number per group (A.. for aircraft, C.. captains, F.. first
officers), searching seeds until the agreement with the solution is no better than
chance. Nothing about the puzzle changes: these are labels, and art files are still
keyed on the internal id.

    python3 src/cardnums.py
"""
from __future__ import annotations
import os, json, random, sys

BUILD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build")
DECK = os.path.join(BUILD, "deck.json")
# chance agreement for 32 flights drawn from 32 captains is 1. Allow 1, never the 11
# we had, and demand the aircraft/runway axis is clean too.
MAX_CPT, MAX_FO, MAX_RWY = 1, 1, 1


def agreement(d, nums):
    """How many flights pair cards that share a number."""
    c = f = r = 0
    rwy_no = {x["id"]: i + 1 for i, x in enumerate(d["runways"])}
    for s in d["solution"]:
        a = nums[s["aircraft"]]
        if nums[s["captain"]] == a:
            c += 1
        if s["first_officer"] and nums[s["first_officer"]] == a:
            f += 1
        if rwy_no[s["runway"]] == a:
            r += 1
    return c, f, r


def main():
    d = json.load(open(DECK))
    groups = [("A", d["aircraft"]), ("C", d["captains"]), ("F", d["first_officers"])]

    before = agreement(d, {x["id"]: i + 1 for _, g in groups for i, x in enumerate(g)})
    print(f"before: {before[0]} captains, {before[1]} first officers, "
          f"{before[2]} runways share a number with their aircraft")

    for seed in range(1, 20000):
        rng = random.Random(seed)
        nums, labels = {}, {}
        for pre, g in groups:
            order = list(range(1, len(g) + 1))
            rng.shuffle(order)
            for x, n in zip(g, order):
                nums[x["id"]] = n
                labels[x["id"]] = f"{pre}{n:02d}"
        c, f, r = agreement(d, nums)
        if c <= MAX_CPT and f <= MAX_FO and r <= MAX_RWY:
            break
    else:
        sys.exit("no seed found")

    for _, g in groups:
        for x in g:
            x["card_no"] = labels[x["id"]]
    json.dump(d, open(DECK, "w"), indent=1)
    print(f"after : {c} captains, {f} first officers, {r} runways (seed {seed})")
    print("wrote build/deck.json with card_no on every card")
    ex = [(s["aircraft"], labels[s["aircraft"]], s["captain"], labels[s["captain"]])
          for s in d["solution"][:4]]
    for a, an, cp, cn in ex:
        print(f"   {a} prints {an}   with   {cp} prints {cn}")


if __name__ == "__main__":
    main()
