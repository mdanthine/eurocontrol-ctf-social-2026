"""
polish.py — widen decision margins without changing a single verdict.

After tightening, some aircraft/runway pairs sit 10-20 m or 1-2 kt from the line.
Those are the pairs that produce arguments at a station desk. This pass searches a
small window around each runway's LDA and each aircraft's crosswind limits for values
that push every near-miss further from the line, and it ACCEPTS a change only if the
full validity matrix is bit-identical afterwards. Uniqueness is therefore preserved by
construction: same tuple set, same solution.
"""
from __future__ import annotations
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))
from assertions import rebuild
from model import CODE_ORDER, CAT_ORDER

BUILD = os.path.join(os.path.dirname(__file__), "..", "build")
DATA = os.path.join(os.path.dirname(__file__), "..", "data")
LEN_TARGET, XW_TARGET = 30, 4
# Realism clamp. Without it the search ratchets: every run may add 140 m, so repeated
# runs had pushed one runway to 4300 m — longer than anything in Europe. LDA is anchored
# to the authored figure and may not leave this band however good the margin would be.
MIN_LDA, MAX_LDA, MAX_DRIFT = 600, 4000, 200
# The same clamp for crosswind. Without it the search ran the dry limit to 48 kt on three
# types — no aircraft is certified anywhere near that — and let dry equal wet, which is
# physically backwards. Limits stay near the authored figure and strictly decreasing
# across dry > wet > contaminated.
MAX_XW, XW_DRIFT = 38, 3


def authored_lda():
    import yaml
    return {r["id"]: r["lda_m"]
            for a in yaml.safe_load(open(os.path.join(DATA, "aerodromes.yaml")))["aerodromes"]
            for r in a["runways"]}


def authored_xw():
    import yaml
    return {a["id"]: list(a["xw"])
            for a in yaml.safe_load(open(os.path.join(DATA, "aircraft.yaml")))}


def plausible(ac, rw):
    """Would a participant ever reach the wind/length check on this pair?"""
    return (CODE_ORDER.index(ac.code) <= CODE_ORDER.index(rw.max_code)
            and CODE_ORDER.index(ac.code) >= CODE_ORDER.index(rw.min_code)
            and ac.rffs <= rw.rffs
            and CAT_ORDER.index(ac.cat) <= CAT_ORDER.index(rw.max_cat))


def verdicts(acs, rwys):
    """Crew-independent validity matrix — what the polish must not change."""
    out = {}
    for ac in acs:
        for rw in rwys:
            out[(ac.id, rw.id)] = (
                ac.ldr[rw.surface] + rw.tw_pen_m + rw.hot_m <= rw.lda_m,
                rw.xw <= ac.xw_limit(rw.surface))
    return out


def main():
    d = json.load(open(os.path.join(BUILD, "deck.json")))
    acs, caps, fos, rwys = rebuild(d)
    base = verdicts(acs, rwys)

    def len_margin(ac, rw):
        return rw.lda_m - (ac.ldr[rw.surface] + rw.tw_pen_m + rw.hot_m)

    # --- runway LDA: search for the value that maximises the worst margin, inside the
    # realism band around the authored figure
    anchor = authored_lda()
    moved = 0
    for rw in rwys:
        base_lda = anchor.get(rw.id, rw.lda_m)
        lo = MIN_LDA
        hi = min(MAX_LDA, max(rw.lda_m, base_lda + MAX_DRIFT))
        best, best_score = rw.lda_m, None
        for cand in range(rw.lda_m - 140, rw.lda_m + 141, 10):
            if not (lo <= cand <= hi): continue
            old = rw.lda_m; rw.lda_m = cand
            if any(verdicts([a], [rw])[(a.id, rw.id)] != base[(a.id, rw.id)] for a in acs):
                rw.lda_m = old; continue
            rel = [a for a in acs if plausible(a, rw)]
            score = min([abs(len_margin(a, rw)) for a in rel], default=99)
            rw.lda_m = old
            if best_score is None or score > best_score:
                best, best_score = cand, score
        if best != rw.lda_m:
            rw.lda_m = best; moved += 1
    print(f"LDA adjusted on {moved} runways")

    # --- aircraft crosswind limits: operator limits, so +/- 3 kt is free to choose
    moved = 0
    anchor_xw = authored_xw()
    for ac in acs:
        for col in range(3):
            orig = ac.xw[col]
            anc = anchor_xw.get(ac.id, ac.xw)[col]
            best, best_score = orig, None
            # strictly decreasing: a wet runway never tolerates as much as a dry one
            lo_b = (ac.xw[col + 1] + 1) if col < 2 else 8
            hi_b = (ac.xw[col - 1] - 1) if col > 0 else MAX_XW
            lo = max(8, anc - XW_DRIFT, lo_b)
            hi = min(MAX_XW, anc + XW_DRIFT, hi_b)
            for cand in range(lo, hi + 1):
                ac.xw[col] = cand
                if any(verdicts([ac], [r])[(ac.id, r.id)] != base[(ac.id, r.id)] for r in rwys):
                    continue
                surf = ["DRY", "WET", "CONTAM"][col]
                rel = [r for r in rwys if r.surface == surf and plausible(ac, r)]
                score = min([abs(cand - r.xw) for r in rel], default=99)
                if best_score is None or score > best_score:
                    best, best_score = cand, score
            ac.xw[col] = best
            if best != orig: moved += 1
    print(f"crosswind limits adjusted on {moved} aircraft/surface columns")
    assert verdicts(acs, rwys) == base, "polish changed a verdict — aborting"

    tight_l = [f"{a.id}@{r.id}:{len_margin(a, r)}" for a in acs for r in rwys
               if plausible(a, r) and abs(len_margin(a, r)) < LEN_TARGET]
    tight_x = [f"{a.id}@{r.id}:{r.xw - a.xw_limit(r.surface)}" for a in acs for r in rwys
               if plausible(a, r) and abs(r.xw - a.xw_limit(r.surface)) < XW_TARGET]
    print(f"remaining tight: {len(tight_l)} length, {len(tight_x)} crosswind")

    for x, a in zip(acs, d["aircraft"]): a["xw"] = x.xw
    for x, r in zip(rwys, d["runways"]): r["lda_m"] = x.lda_m
    with open(os.path.join(BUILD, "deck.json"), "w") as f:
        json.dump(d, f, indent=1)
    print("wrote build/deck.json")


if __name__ == "__main__":
    for _ in range(3):          # iterate: LDA moves change which crosswind pairs are tight
        main()
