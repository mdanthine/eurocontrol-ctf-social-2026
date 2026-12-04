"""
sanity.py — pull cosmetic values back to realistic ones WITHOUT changing the puzzle.

Two things drift during generation:

  * polish.py widens crosswind margins and can move a limit away from the authored
    figure. Here every limit is moved back toward the figure authored in
    data/aircraft.yaml, accepting a value only if the whole validity matrix is
    bit-identical afterwards.
  * tighten.py marks pilots low-experience by setting hours-on-type to a token value,
    which leaves captains with fewer hours than their first officers.

ORDER: run.sh runs this BEFORE polish.py on purpose, so the crosswind limits polish.py
moves (within +/- 3 kt of the authored figure) are kept: they halve the number of
near-limit crosswind checks. On a fresh build the crosswind step here therefore finds
nothing to restore. Running it after polish would put back the authored limits and
roughly double the near-limit checks (33 -> 65 on the shipped deck).

Flight-hour totals are never read by validate(); only the under-100-hours test matters.
So hours can be rewritten freely as long as each pilot stays on the same side of that
line. Uniqueness is preserved by construction.
"""
from __future__ import annotations
import sys, os, json, yaml
sys.path.insert(0, os.path.dirname(__file__))
from assertions import rebuild
from generate import enumerate_tuples, prove_unique, status_name

BUILD = os.path.join(os.path.dirname(__file__), "..", "build")
DATA = os.path.join(os.path.dirname(__file__), "..", "data")
XW_FLOOR, XW_CEIL = 10, 38           # nothing outside this is credible on a card


def verdicts(acs, rwys):
    return {(a.id, r.id): (a.ldr[r.surface] + r.tw_pen_m + r.hot_m <= r.lda_m,
                           r.xw <= a.xw_limit(r.surface))
            for a in acs for r in rwys}


def fix_crosswind(acs, rwys, d):
    authored = {a["id"]: a["xw"] for a in yaml.safe_load(open(os.path.join(DATA, "aircraft.yaml")))}
    base = verdicts(acs, rwys)
    moved = 0
    for ac in acs:
        tgt = authored[ac.id]
        for col in (2, 1, 0):
            lo = ac.xw[col + 1] if col < 2 else XW_FLOOR
            hi = ac.xw[col - 1] if col > 0 else XW_CEIL
            orig = ac.xw[col]
            # candidates inside the credible band, nearest to the authored figure first
            cands = sorted(range(max(XW_FLOOR, lo), min(XW_CEIL, hi) + 1),
                           key=lambda v: (abs(v - tgt[col]), -v))
            for v in cands:
                ac.xw[col] = v
                if verdicts([ac], rwys) == {k: base[k] for k in verdicts([ac], rwys)}:
                    break
            else:
                ac.xw[col] = orig
            if ac.xw[col] != orig:
                moved += 1
    assert verdicts(acs, rwys) == base, "crosswind fix changed a verdict"
    worst = max(a.xw[0] for a in acs)
    print(f"  crosswind: {moved} values restored, highest dry limit now {worst} kt")
    for x, a in zip(acs, d["aircraft"]):
        a["xw"] = x.xw


def fix_hours(d):
    """Plausible flight times. Captains out-hour their own first officers, and the
    under-100-on-type flag is preserved exactly."""
    for i, p in enumerate(d["captains"]):
        age = p["age"]
        p["ht"] = 7000 + (age - 30) * 420 + (i * 137) % 700         # 7k-22k
        p["htype"] = (30 + (i * 7) % 60) if p["low_exp"] else 600 + (i * 211) % 5200
    for i, p in enumerate(d["first_officers"]):
        age = p["age"]
        p["ht"] = 1200 + (age - 24) * 170 + (i * 91) % 400          # 1.2k-6k
        p["htype"] = (12 + (i * 5) % 70) if p["low_exp"] else 180 + (i * 97) % 2200
    cmin = min(p["ht"] for p in d["captains"])
    fmax = max(p["ht"] for p in d["first_officers"])
    print(f"  hours: captains {cmin:,}+, first officers up to {fmax:,}")
    assert cmin > fmax, "a first officer still out-hours the most junior captain"


def main():
    path = os.path.join(BUILD, "deck.json")
    d = json.load(open(path))
    acs, caps, fos, rwys = rebuild(d)
    before = len(enumerate_tuples(acs, caps, fos, rwys))
    fix_crosswind(acs, rwys, d)
    fix_hours(d)
    json.dump(d, open(path, "w"), indent=1)

    # re-verify from the written file
    acs, caps, fos, rwys = rebuild(json.load(open(path)))
    T = enumerate_tuples(acs, caps, fos, rwys)
    ok, st, sols, _f = prove_unique(T, len(acs), len(rwys), len(caps), len(fos))
    print(f"  tuples {before} -> {len(T)}; solutions: {len(sols)} ({status_name(st)})")
    assert len(T) == before, "tuple set changed — the puzzle moved"
    assert ok, "solution is not provably unique"
    print("  OK: same tuple set, still exactly one solution")


if __name__ == "__main__":
    main()
