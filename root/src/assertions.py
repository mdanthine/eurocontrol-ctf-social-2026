"""
assertions.py — everything that must be true before the deck goes to print.

Run: python3 src/assertions.py
Exit code 0 == safe to print.
"""
from __future__ import annotations
import sys, os, json, random, statistics
sys.path.insert(0, os.path.dirname(__file__))
from model import Aircraft, Pilot, Runway, validate, CODE_ORDER, CAT_ORDER
from generate import enumerate_tuples, prove_unique, status_name, NOFO

BUILD = os.path.join(os.path.dirname(__file__), "..", "build")
def game_file():
    """The game being printed: build/game.json, written by players.py for the head count.
    Falls back to the full deck (build/deck.json) when no game has been sized yet."""
    g = os.path.join(BUILD, "game.json")
    return g if os.path.exists(g) else os.path.join(BUILD, "deck.json")


RESULTS = []


def check(n, ok, detail=""):
    RESULTS.append((n, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {n}" + (f" — {detail}" if detail else ""), flush=True)
    return ok


def info(n, ok, detail=""):
    """A puzzle-quality target tuned for the full 120-player room. On a smaller game it
    is reported, not enforced: fewer cards always means fewer options."""
    print(f"  [{'ok  ' if ok else 'info'}] {n}" + (f" — {detail}" if detail else "")
          + ("" if ok else "  (full-room target; fine for a smaller game)"), flush=True)
    return ok


def rebuild(d):
    acs = [Aircraft(id=a["id"], type=a["type"], span_m=a["span_m"], length_m=a["length_m"],
                    fus_w_m=0.1, vat_kt=a["vat_kt"], ldr_dry_m=a["ldr"]["DRY"], xw=a["xw"],
                    tw_max=a["tw_max"], cap=a["cap"], steep=a["steep"], sp=a["sp"],
                    min_fuel=a["min_fuel"]) for a in d["aircraft"]]
    for x, a in zip(acs, d["aircraft"]):
        x.code, x.rffs, x.cat, x.ldr, x.group = a["code"], a["rffs"], a["cat"], a["ldr"], a["group"]
    caps = [Pilot(id=p["id"], name=p["name"], age=p["age"], ht=p["ht"], htype=p["htype"],
                  cap=p["cap"], ratings=p["ratings"], catc=p["catc"], sp=p["sp"]) for p in d["captains"]]
    fos = [Pilot(id=p["id"], name=p["name"], age=p["age"], ht=p["ht"], htype=p["htype"],
                 cap=p["cap"], ratings=p["ratings"], catc=p.get("catc", []), sp=False) for p in d["first_officers"]]
    rwys = []
    for r in d["runways"]:
        rw = Runway(id=r["id"], desig=r["desig"], hdg=r["hdg"], lda_m=r["lda_m"],
                    width_m=r["width_m"], max_code=r["max_code"], cap=r["cap"],
                    max_cat=r["max_cat"], steep=r["steep"], min_code=r["min_code"],
                    ad_id=r["ad_id"], ad_name=r["ad_name"], elev_ft=r["elev_ft"],
                    rffs=r["rffs"], aerodrome_cat=r["aerodrome_cat"],
                    hot_penalty_m=r["hot_m"], metar=r["metar"], wind_dir=r["wind_dir"],
                    wind_kt=r["wind_kt"], surface=r["surface"], temp=r["temp"],
                    req_cap=r["req_cap"])
        rw.finalise()
        rw.hot_m = r["hot_m"]
        rwys.append(rw)
    return acs, caps, fos, rwys


def main():
    d = json.load(open(game_file()))
    master = json.load(open(os.path.join(BUILD, "deck.json")))
    full = len(d["aircraft"]) == len(master["aircraft"])
    q = check if full else info          # quality targets only gate the full game
    print(f"Checking the {'full' if full else 'smaller'} game: {len(d['aircraft'])} flights\n")
    acs, caps, fos, rwys = rebuild(d)
    ai = {a.id: i for i, a in enumerate(acs)}
    ri = {r.id: i for i, r in enumerate(rwys)}
    ci = {p.id: i for i, p in enumerate(caps)}
    fi = {p.id: i for i, p in enumerate(fos)}
    M = [(ai[s["aircraft"]], ri[s["runway"]], ci[s["captain"]],
          NOFO if s["first_officer"] is None else fi[s["first_officer"]])
         for s in d["solution"]]
    print("Rebuilding tuple set…", flush=True)
    T = enumerate_tuples(acs, caps, fos, rwys)
    print(f"{len(T)} valid tuples\n", flush=True)

    # 0 card count
    two_pilot = sum(1 for a in acs if not a.sp)
    check("0  card counts: one runway and one captain per aircraft, one F/O per two-pilot aircraft"
          + (", 120 in all" if full else ""),
          len(rwys) == len(caps) == len(acs) and len(fos) == two_pilot
          and (not full or len(acs) + len(rwys) + len(caps) + len(fos) == 120),
          f"{len(acs)}ac + {len(rwys)}rwy + {len(caps)}cpt + {len(fos)}fo")

    # 1 solution exists and every intended flight is legal
    bad = [(acs[a].id, validate(acs[a], rwys[r], caps[c], None if f == NOFO else fos[f]))
           for a, r, c, f in M]
    bad = [x for x in bad if x[1]]
    check(f"1  intended solution: all {len(M)} flights legal", not bad, str(bad[:3]))

    # 2 uniqueness, by TWO independent proofs. Counting one solution is not enough:
    # the search must also have been exhausted, and forbidding the intended solution
    # must leave the problem infeasible.
    ok, st, sols, fstat = prove_unique(T, len(acs), len(rwys), len(caps), len(fos))
    check("2  solution unique: enumeration exhausted AND forbid-solution infeasible",
          ok, f"status {status_name(st)}, {len(sols)} found"
               + (f", forbid {status_name(fstat)}" if fstat is not None else ""))

    # 3 no aircraft trivially forced
    cand = {}
    for (a, r, c, f) in T: cand.setdefault(a, set()).add(r)
    forced = [acs[a].id for a in range(len(acs)) if len(cand.get(a, ())) < 2]
    q("3  at most 2 aircraft are forced (deliberate on-ramp)", len(forced) <= 2,
          f"{len(forced)} forced: {forced}")
    # report-only: an aircraft with exactly one legal captain is a forced card in the
    # crew dimension even when it has several runway options
    cpt_opt = {}
    for (a, r, c, f) in T: cpt_opt.setdefault(a, set()).add(c)
    one_cpt = [acs[a].id for a in range(len(acs)) if len(cpt_opt.get(a, ())) == 1]
    print(f"         (report only) {len(one_cpt)} aircraft have a single legal "
          f"captain: {one_cpt}")

    # 4 local plausibility band
    sizes = [len(cand.get(a, ())) for a in range(len(acs))]
    mean = statistics.mean(sizes)
    q("4  mean candidate runways per aircraft in [2.0, 9.0]", 2.0 <= mean <= 9.0,
          f"mean {mean:.2f}, min {min(sizes)}, max {max(sizes)}")

    # 5 no dead cards
    used_r = {t[1] for t in T}; used_c = {t[2] for t in T}
    used_f = {t[3] for t in T if t[3] != NOFO}
    dead = ([rwys[i].id for i in range(len(rwys)) if i not in used_r] +
            [caps[i].id for i in range(len(caps)) if i not in used_c] +
            [fos[i].id for i in range(len(fos)) if i not in used_f])
    check("5  every card appears in at least one legal flight", not dead, str(dead))

    # 6 no idle stations
    idle = [rwys[r].id for r in range(len(rwys))
            if len({t[0] for t in T if t[1] == r}) < 2]
    q("6  at most 4 runways have a single candidate aircraft", len(idle) <= 4,
          f"{len(idle)}: {idle}")

    # 7 pairing must be easy — measured as partners per F/O, not as a share of all pairs
    partners = {}
    for f in fos:
        partners[f.id] = sum(1 for c in caps
                             if set(c.ratings) & set(f.ratings)
                             and not (c.low_exp and f.low_exp))
    lo = min(partners.values()); med = statistics.median(partners.values())
    q("7  every F/O has >= 2 legal captains, median >= 5", lo >= 2 and med >= 5,
          f"min {lo}, median {med:.0f}, max {max(partners.values())}")
    lonely = [c.id for c in caps if not any(set(c.ratings) & set(f.ratings) for f in fos)]
    q("7b every captain has an F/O partner or single-pilot privileges",
          all(caps[[p.id for p in caps].index(x)].sp for x in lonely),
          f"{len(lonely)} captains fly single-pilot only")

    # 8 difficulty ramp — axes that reject a wrong runway without even looking at crew
    ramp = []
    for a, r0, c0, f0 in M:
        ac = acs[a]
        for r in range(len(rwys)):
            if r == r0: continue
            rw = rwys[r]
            if CODE_ORDER.index(ac.code) > CODE_ORDER.index(rw.max_code): continue
            if ac.rffs > rw.rffs: continue          # already dead on the cheapest axis
            n = 0
            if CODE_ORDER.index(ac.code) < CODE_ORDER.index(rw.min_code): n += 1
            if CAT_ORDER.index(ac.cat) > CAT_ORDER.index(rw.max_cat): n += 1
            if rw.steep and not ac.steep: n += 1
            if rw.xw > ac.xw_limit(rw.surface): n += 1
            if rw.tw > ac.tw_max: n += 1
            if ac.ldr[rw.surface] + rw.tw_pen_m + rw.hot_m > rw.lda_m: n += 1
            cap = min(ac.cap, rw.cap)
            if ac.sp: cap = min(cap, 2)
            if cap < rw.req_cap + (1 if ac.min_fuel else 0): n += 1
            ramp.append(n)          # 0 == only crew scarcity rules it out
    shallow = sum(1 for x in ramp if 1 <= x <= 2)
    deep = sum(1 for x in ramp if x == 0 or x >= 3)
    q("8  difficulty ramp: 35-80% of wrong candidates die on 1-2 axes",
          ramp and 0.35 <= shallow / len(ramp) <= 0.80,
          f"{shallow} shallow / {deep} deep of {len(ramp)}; histogram "
          f"{ {k: ramp.count(k) for k in sorted(set(ramp))} }")

    # 9 contention topology: longest alternating cycle in the aircraft/runway graph.
    # Edge a -> b means "aircraft a could also use the runway b is assigned to".
    owner = {r: a for (a, r, c, f) in M}
    edge = {a: {owner[r] for r in cand[a] if r in owner and owner[r] != a}
            for a in range(len(acs))}
    longest = 0

    def walk(start, node, path):
        nonlocal longest
        if len(path) > 11: return
        for nxt in edge[node]:
            if nxt == start and len(path) >= 2:
                longest = max(longest, len(path))
            elif nxt not in path and nxt > start:
                walk(start, nxt, path | {nxt})

    sys.setrecursionlimit(10000)
    for a0 in range(len(acs)):
        if longest >= 12: break
        walk(a0, a0, {a0})
    q("9  longest alternating cycle in [4, 12] (needs cross-room reasoning)",
          4 <= longest <= 12,
          f"longest = {longest}, edges = {sum(len(v) for v in edge.values())}, "
          f"owner keys = {len(owner)}")

    # 10 room simulation — agents prefer runways where they are a scarce candidate,
    # which is what a room with shared situational awareness actually does
    random.seed(7)
    by_ac = {}
    for t in T: by_ac.setdefault(t[0], []).append(t)
    demand = {}
    for t in T: demand[t[1]] = demand.get(t[1], 0) + 1
    runs = []
    for _ in range(2000):
        free_r, free_c, free_f = set(range(len(rwys))), set(range(len(caps))), set(range(len(fos)))
        placed, attempts = 0, 0
        order = sorted(range(len(acs)), key=lambda a: len(cand[a]) + random.random() * 3)
        for a in order:
            opts = [t for t in by_ac[a]
                    if t[1] in free_r and t[2] in free_c and (t[3] == NOFO or t[3] in free_f)]
            attempts += 1
            if not opts: continue
            opts.sort(key=lambda t: demand[t[1]] + random.random() * 200)
            t = opts[0]
            free_r.discard(t[1]); free_c.discard(t[2]); free_f.discard(t[3])
            placed += 1
        runs.append((placed, attempts + (len(acs) - placed) * 2))
    mean_att = statistics.mean(r[1] for r in runs)
    mean_placed = statistics.mean(r[0] for r in runs)
    q("10 simulated filing attempts per full room in [32, 90]",
      32 <= mean_att <= 90,
      f"mean {mean_att:.0f} attempts, {mean_placed:.1f}/{len(acs)} flights placed")

    # ---- 11 no intended flight sits exactly on a wind or distance limit.
    # A flight decided by "is 21 more than 21" is decided by an argument, not a rule.
    exact = []
    for a, r, c, f in M:
        ac, rw = acs[a], rwys[r]
        if rw.xw and rw.xw == ac.xw_limit(rw.surface):
            exact.append(f"{ac.id}@{rw.id} crosswind {rw.xw}")
        if rw.tw and rw.tw == ac.tw_max:
            exact.append(f"{ac.id}@{rw.id} tailwind {rw.tw}")
        if ac.ldr[rw.surface] + rw.tw_pen_m + rw.hot_m == rw.lda_m:
            exact.append(f"{ac.id}@{rw.id} landing distance {rw.lda_m} m")
    check("11 no intended flight passes a wind or distance check at exact equality",
          not exact, str(exact[:4]))

    # ---- 12 every derived field on a card equals its own derivation. A card that
    # prints a code letter its span does not produce is a card nobody can check.
    from model import (code_letter, rffs_category, approach_category, ldr_columns,
                       wind_components, tailwind_penalty_m, STEEP_GROUPS)
    drift = []
    import yaml as _yaml
    _src = {x["id"]: x for x in _yaml.safe_load(
        open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "..", "data", "aircraft.yaml")))}
    for ac in d["aircraft"]:
        if ac["code"] != code_letter(ac["span_m"]):
            drift.append(f"{ac['id']} code {ac['code']} vs span {ac['span_m']}")
        _w = _src.get(ac["id"], {}).get("fus_w_m")
        if _w and ac["rffs"] != rffs_category(ac["length_m"], _w):
            drift.append(f"{ac['id']} RFFS {ac['rffs']} vs length {ac['length_m']} "
                         f"and width {_w}")
        if ac["cat"] != approach_category(ac["vat_kt"]):
            drift.append(f"{ac['id']} cat {ac['cat']} vs V_AT {ac['vat_kt']}")
        _exp = ldr_columns(ac["ldr"]["DRY"])
        if dict(ac["ldr"]) != dict(_exp):
            drift.append(f"{ac['id']} landing distances {ac['ldr']} vs {_exp}")
    for rw in d["runways"]:
        xw, tw = wind_components(rw["wind_dir"], rw["wind_kt"], rw["hdg"])
        if (rw["xw"], rw["tw"]) != (xw, tw):
            drift.append(f"{rw['id']} wind {rw['xw']}/{rw['tw']} vs computed {xw}/{tw}")
        if rw["tw_pen_m"] != tailwind_penalty_m(rw["tw"]):
            drift.append(f"{rw['id']} tailwind penalty {rw['tw_pen_m']}")
    for p in d["captains"] + d["first_officers"]:
        if p["steep"] != any(g in STEEP_GROUPS for g in p["ratings"]):
            drift.append(f"{p['id']} steep flag disagrees with its ratings")
    check("12 every derived card field equals its derivation", not drift, str(drift[:4]))

    # ---- 13 the PRINTED checklist agrees with validate(). The checklist is generated
    # prose; if a threshold drifts from the code, the deck still proves unique and every
    # other assertion still passes, and the error only surfaces as an argument at a desk.
    import re as _re
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    try:
        from render import checklists as _chk
        html = _chk(d)
        blocks = _re.split(r"(?=<div class='chk')", html)
        mism = []
        for rw in d["runways"]:
            blk = next((b for b in blocks if f"({rw['id']})" in b), None)
            if blk is None:
                mism.append(f"{rw['id']} no checklist block found"); continue
            txt = _re.sub(r"<[^>]+>", " ", blk)
            txt = " ".join(txt.split())
            # the accept range must be exactly [min_code, max_code]
            m = _re.search(r"Accept ([A-F]) to ([A-F])|Accept ([A-F]) only", txt)
            if not m:
                mism.append(f"{rw['id']} no code range printed")
            else:
                lo, hi = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(3))
                if (lo, hi) != (rw["min_code"], rw["max_code"]):
                    mism.append(f"{rw['id']} prints {lo}-{hi}, deck says "
                                f"{rw['min_code']}-{rw['max_code']}")
            # every threshold the sheet states must be the deck's own figure
            for label, pat, want in (
                    ("RFFS", r"provides category (\d+)", rw["rffs"]),
                    ("LDA", r"more than ([\d,]+) m", rw["lda_m"]),
            ):
                mm = _re.search(pat, txt)
                if mm and int(mm.group(1).replace(",", "")) != want:
                    mism.append(f"{rw['id']} {label} printed {mm.group(1)} vs {want}")
            if rw["xw"] and f"less than {rw['xw']}" not in txt and "NO RESTRICTION" not in txt:
                mism.append(f"{rw['id']} crosswind {rw['xw']} not stated as a threshold")
            if rw["tw"] and str(rw["tw"]) not in txt:
                mism.append(f"{rw['id']} tailwind {rw['tw']} not stated")
        check("13 printed checklist thresholds match the deck validate() uses",
              not mism, str(mism[:4]))
    except Exception as e:
        check("13 printed checklist thresholds match the deck validate() uses",
              False, f"could not parse: {type(e).__name__}: {e}")

    print()
    bad = [n for n, ok, _ in RESULTS if not ok]
    print(f"{len(RESULTS) - len(bad)}/{len(RESULTS)} checks passed")
    if bad: print("FAILED:", bad)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
