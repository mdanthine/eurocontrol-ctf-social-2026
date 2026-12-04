"""
tighten.py — drive the deck to exactly one solution.

Fixes one intended assignment M, then repeatedly finds an alternative solution
and applies the smallest nudge that kills it without breaking M. Nudge
magnitudes are COMPUTED FROM THE TARGET rather than fixed, which is what makes
this converge: to exclude a 900 m aircraft from a 1100 m runway you need the
exact LDA, not a generic -50 m step.

Nudges touch AERODROMES and PILOTS only. Aircraft specs are checkable by anyone
with a phone; aerodrome data is arbitrary and the pilots are fictional.
"""
from __future__ import annotations
import sys, os, json, math, re
sys.path.insert(0, os.path.dirname(__file__))
from model import load, CODE_ORDER, CAT_ORDER
from generate import enumerate_tuples, solve, prove_unique, status_name, NOFO
from ortools.sat.python import cp_model

MIN_RATINGS = 1          # a line pilot normally holds exactly one type rating, so 1 is both
                         # realistic and the only lever that breaks a captain-for-captain
                         # swap once two captains are otherwise identical. 2 stalled; 3
                         # starved the tightener entirely.
LADDER = {"rffs", "maxcode", "mincode", "maxcat"}   # preferred: novice-checkable axes


def margins(ac, rw):
    need = ac.ldr[rw.surface] + rw.tw_pen_m + rw.hot_m
    return rw.lda_m - need, ac.xw_limit(rw.surface) - rw.xw


def fcap(ac, rw, cpt, fo):
    c = min(ac.cap, rw.cap, cpt.cap, fo.cap if fo else 99)
    return min(c, 2) if ac.sp else c


class Deck:
    def __init__(self):
        self.acs, self.caps, self.fos, self.rwys, self.ads = load()
        self.T = enumerate_tuples(self.acs, self.caps, self.fos, self.rwys)
        self.M = None
        self.log = []

    def parts(self, t):
        a, r, c, f = t
        return self.acs[a], self.rwys[r], self.caps[c], (None if f == NOFO else self.fos[f])

    def ad_rwys(self, ad_id):
        return [r for r in self.rwys if r.ad_id == ad_id]

    def margins_ok(self, mv, Mset):
        """After this nudge every intended flight still clears by >= 35 m and >= 4 kt.
        Only the margins the nudge can actually move are judged (CH-V4-01): an LDA
        change cannot move a crosswind margin, and a wind change cannot move a
        landing-distance margin."""
        for (a, r, c, f) in Mset:
            ac, rw = self.acs[a], self.rwys[r]
            touched = ((mv[0] == "lda" and rw.id == mv[1])
                       or (mv[0] in ("surface", "wind") and rw.ad_id == mv[1]))
            if not touched: continue            # this nudge cannot move that margin
            lda = mv[2] if (mv[0] == "lda" and rw.id == mv[1]) else rw.lda_m
            sf = mv[2] if (mv[0] == "surface" and rw.ad_id == mv[1]) else rw.surface
            wk = mv[2] if (mv[0] == "wind" and rw.ad_id == mv[1]) else rw.wind_kt
            d = math.radians((rw.wind_dir - rw.hdg + 540) % 360 - 180)
            xw = round(abs(wk * math.sin(d)))
            if mv[0] in ("lda", "surface") and lda - (ac.ldr[sf] + rw.tw_pen_m + rw.hot_m) < 35: return False
            if mv[0] in ("wind", "surface") and ac.xw_limit(sf) - xw < 4: return False
        return True

    def breadth_ok(self, T2):
        """Every aircraft and runway keeps at least one candidate, and at most 4 aircraft
        and at most 4 runways are left with a single candidate."""
        ca, cr = {}, {}
        for (a, r, c, f) in T2:
            ca.setdefault(a, set()).add(r)
            cr.setdefault(r, set()).add(a)
        if len(ca) != len(self.acs) or len(cr) != len(self.rwys): return False
        if sum(1 for v in ca.values() if len(v) < 2) > 4: return False
        if sum(1 for v in cr.values() if len(v) < 2) > 4: return False
        return True

    def _m_crew_at(self, ad_id):
        """Every pilot rostered at this aerodrome in the intended solution."""
        out = set()
        for a, (r, c, f) in enumerate(self.M):
            if self.rwys[r].ad_id == ad_id:
                out.add(self.caps[c].id)
                if f != NOFO: out.add(self.fos[f].id)
        return out

    # ------------------------------------------------- adaptive nudge menu
    def nudges_for(self, t):
        ac, rw, cpt, fo = self.parts(t)
        n = []
        need = ac.ldr[rw.surface] + rw.tw_pen_m + rw.hot_m
        if 500 <= need - 40 < rw.lda_m:            # excluded aircraft fails by 40 m
            n.append(("lda", rw.id, need - 40))
        if 1 <= ac.rffs - 1 < rw.rffs:
            n.append(("rffs", rw.ad_id, ac.rffs - 1))
        ci = CODE_ORDER.index(ac.code)
        if 0 <= ci - 1 < CODE_ORDER.index(rw.max_code):
            n.append(("maxcode", rw.id, CODE_ORDER[ci - 1]))
        if ci + 1 <= 2 and ci + 1 > CODE_ORDER.index(rw.min_code):
            n.append(("mincode", rw.id, CODE_ORDER[ci + 1]))
        ki = CAT_ORDER.index(ac.cat)
        if 0 <= ki - 1 < CAT_ORDER.index(rw.max_cat):
            n.append(("maxcat", rw.id, CAT_ORDER[ki - 1]))
        fc = fcap(ac, rw, cpt, fo) + 1 - (1 if ac.min_fuel else 0)
        if rw.req_cap < fc <= 4:
            n.append(("reqcap", rw.ad_id, fc))
        if rw.cap > 0:
            n.append(("rwycap", rw.id, rw.cap - 1))
        d = math.radians((rw.wind_dir - rw.hdg + 540) % 360 - 180)
        sd = abs(math.sin(d))
        if sd > 0.15:
            kt = int(math.ceil((ac.xw_limit(rw.surface) + 4) / sd))   # fails by >= 4 kt
            if rw.wind_kt < kt <= 38:
                n.append(("wind", rw.ad_id, kt))
        if rw.surface != "CONTAM":
            n.append(("surface", rw.ad_id, {"DRY": "WET", "WET": "CONTAM"}[rw.surface]))
        if not rw.steep:
            n.append(("steep", rw.id, True))
        if len(cpt.ratings) > MIN_RATINGS and ac.group in cpt.ratings:
            n.append(("cptrating", cpt.id, ac.group))
        if cpt.cap > 0:
            n.append(("cptcap", cpt.id, cpt.cap - 1))
        if not cpt.low_exp:
            n.append(("cptlow", cpt.id, True))
        if ac.sp and cpt.sp:
            n.append(("cptsp", cpt.id, False))
        if rw.aerodrome_cat in ("B", "C") and rw.ad_id in cpt.catc:
            n.append(("cptcatc", cpt.id, rw.ad_id))
        nbc = len({r.ad_id for r in self.rwys if r.aerodrome_cat in ("B", "C")})
        if rw.aerodrome_cat == "A" and nbc < 15:
            n.append(("adcatb", rw.ad_id, None))
        if rw.aerodrome_cat != "C" and len({r.ad_id for r in self.rwys if r.aerodrome_cat == "C"}) < 6:
            n.append(("adcatc", rw.ad_id, None))
        if fo is not None:
            if len(fo.ratings) > MIN_RATINGS and ac.group in fo.ratings:
                n.append(("forating", fo.id, ac.group))
            if fo.cap > 0:
                n.append(("focap", fo.id, fo.cap - 1))
            if rw.aerodrome_cat in ("B", "C") and rw.ad_id in fo.catc:
                n.append(("focatc", fo.id, rw.ad_id))
            if not fo.low_exp:
                n.append(("folow", fo.id, True))
        return n

    # ---------------------------------------------------------- simulation
    def survives(self, mv, t):
        kind, key, arg = mv
        ac, rw, cpt, fo = self.parts(t)
        lda, rffs, mx, mn, mc = rw.lda_m, rw.rffs, rw.max_code, rw.min_code, rw.max_cat
        rq, rc, wk, sf, st = rw.req_cap, rw.cap, rw.wind_kt, rw.surface, rw.steep
        adc = rw.aerodrome_cat
        cr, cc, clow, csp, ccat = cpt.ratings, cpt.cap, cpt.low_exp, cpt.sp, cpt.catc
        fr = fo.ratings if fo else None
        fcat = fo.catc if fo else []
        fc_, flow = (fo.cap, fo.low_exp) if fo else (99, False)

        if   kind == "lda"      and rw.id == key: lda = arg
        elif kind == "rffs"     and rw.ad_id == key: rffs = arg
        elif kind == "maxcode"  and rw.id == key: mx = arg
        elif kind == "mincode"  and rw.id == key: mn = arg
        elif kind == "maxcat"   and rw.id == key: mc = arg
        elif kind == "reqcap"   and rw.ad_id == key: rq = arg
        elif kind == "rwycap"   and rw.id == key: rc = arg
        elif kind == "wind"     and rw.ad_id == key: wk = arg
        elif kind == "surface"  and rw.ad_id == key: sf = arg
        elif kind == "steep"    and rw.id == key: st = True
        elif kind in ("adcatb", "adcatc") and rw.ad_id == key:
            adc = "B" if kind == "adcatb" else "C"
            keep = self._m_crew_at(key)
            ccat = (list(ccat) + [key]) if cpt.id in keep else [x for x in ccat if x != key]
            if fo is not None:
                fcat = (list(fcat) + [key]) if fo.id in keep else [x for x in fcat if x != key]
        elif kind == "focatc"   and fo and fo.id == key: fcat = [x for x in fcat if x != arg]
        elif kind == "cptrating" and cpt.id == key: cr = [x for x in cr if x != arg]
        elif kind == "cptcap"   and cpt.id == key: cc = arg
        elif kind == "cptlow"   and cpt.id == key: clow = True
        elif kind == "cptsp"    and cpt.id == key: csp = False
        elif kind == "cptcatc"  and cpt.id == key: ccat = [x for x in ccat if x != arg]
        elif kind == "forating" and fo and fo.id == key: fr = [x for x in fr if x != arg]
        elif kind == "focap"    and fo and fo.id == key: fc_ = arg
        elif kind == "folow"    and fo and fo.id == key: flow = True

        d = math.radians((rw.wind_dir - rw.hdg + 540) % 360 - 180)
        xw = round(abs(wk * math.sin(d)))
        along = wk * math.cos(d)
        tw = round(-along) if along < 0 else 0
        twp = int(math.ceil(tw / 5.0)) * 100

        if CODE_ORDER.index(ac.code) > CODE_ORDER.index(mx): return False
        if CODE_ORDER.index(ac.code) < CODE_ORDER.index(mn): return False
        if ac.rffs > rffs: return False
        if CAT_ORDER.index(ac.cat) > CAT_ORDER.index(mc): return False
        if st and (not ac.steep or not cpt.steep or (fo and not fo.steep)): return False
        cap = min(ac.cap, rc, cc, fc_)
        if ac.sp: cap = min(cap, 2)
        if cap < rq + (1 if ac.min_fuel else 0): return False
        if xw > ac.xw_limit(sf): return False
        if tw > ac.tw_max: return False
        if ac.ldr[sf] + twp + rw.hot_m > lda: return False
        if ac.group not in cr: return False
        if fo is not None and ac.group not in fr: return False
        if ac.sp and (not csp or clow): return False
        if not ac.sp and clow and flow: return False
        if adc in ("B", "C") and rw.ad_id not in ccat: return False
        if adc in ("B", "C") and fo is not None and rw.ad_id not in fcat: return False
        if (clow or flow) and (adc == "C" or rq >= 3): return False
        return True

    def apply(self, mv):
        kind, key, arg = mv
        R = {r.id: r for r in self.rwys}
        C = {p.id: p for p in self.caps}
        F = {p.id: p for p in self.fos}
        if   kind == "lda":     R[key].lda_m = arg
        elif kind == "maxcode": R[key].max_code = arg
        elif kind == "mincode": R[key].min_code = arg
        elif kind == "maxcat":  R[key].max_cat = arg
        elif kind == "rwycap":  R[key].cap = arg
        elif kind == "steep":   R[key].steep = True
        elif kind == "rffs":
            for r in self.ad_rwys(key): r.rffs = arg
        elif kind == "reqcap":
            for r in self.ad_rwys(key): r.req_cap = arg
        elif kind == "wind":
            for r in self.ad_rwys(key):
                r.wind_kt = arg; r.finalise()
                r.metar = re.sub(r"\b(\d{3})\d{2}KT", lambda m: f"{m.group(1)}{arg:02d}KT", r.metar)
        elif kind == "surface":
            for r in self.ad_rwys(key): r.surface = arg
        elif kind in ("adcatb", "adcatc"):
            keep = self._m_crew_at(key)
            tgt = "B" if kind == "adcatb" else "C"
            for r in self.ad_rwys(key): r.aerodrome_cat = tgt
            for p in list(self.caps) + list(self.fos):
                if p.id in keep and key not in p.catc: p.catc.append(key)
                elif p.id not in keep and key in p.catc: p.catc.remove(key)
        elif kind == "cptrating": C[key].ratings.remove(arg)
        elif kind == "cptcap":    C[key].cap = arg
        elif kind == "cptlow":    C[key].htype = 40 + int(key[2:])
        elif kind == "cptsp":     C[key].sp = False
        elif kind == "cptcatc":   C[key].catc.remove(arg)
        elif kind == "focatc":    F[key].catc.remove(arg)
        elif kind == "forating":  F[key].ratings.remove(arg)
        elif kind == "focap":     F[key].cap = arg
        elif kind == "folow":     F[key].htype = 40 + int(key[2:])
        self.log.append(mv)

    def run(self, max_rounds=1500):
        sols = solve(self.T, len(self.acs), len(self.rwys), len(self.caps), len(self.fos), limit=1)[1]
        if not sols:
            print("INFEASIBLE at start", flush=True); return False
        self.M = sols[0]
        Mset = [(a, r, c, f) for a, (r, c, f) in enumerate(self.M)]
        print(f"start: {len(self.T)} tuples", flush=True)
        for rnd in range(max_rounds):
            st, alt = solve(self.T, len(self.acs), len(self.rwys), len(self.caps),
                            len(self.fos), limit=1, forbid=[self.M])
            if not alt:
                # No alternative found is a proof only if the search was exhausted.
                # A time-out also returns no solution, with status UNKNOWN.
                if st != cp_model.INFEASIBLE:
                    print(f"round {rnd}: solver returned {status_name(st)} without an "
                          "alternative — uniqueness NOT proven", flush=True)
                    return False
                ok, *_ = prove_unique(self.T, len(self.acs), len(self.rwys),
                                      len(self.caps), len(self.fos))
                print(f"UNIQUE after {rnd} nudges — {len(self.T)} tuples remain"
                      if ok else "uniqueness NOT proven by the second proof", flush=True)
                return ok
            S2 = [(a, r, c, f) for a, (r, c, f) in enumerate(alt[0])]
            best, best_n, best_rank = None, None, None
            for t in S2:
                if t in Mset: continue
                for mv in self.nudges_for(t):
                    if self.survives(mv, t): continue
                    if any(not self.survives(mv, m) for m in Mset): continue
                    if not self.margins_ok(mv, Mset): continue
                    killed = [x for x in self.T if not self.survives(mv, x)]
                    ks = set(killed)
                    kept = [x for x in self.T if x not in ks]
                    if not self.breadth_ok(kept): continue
                    rank = (len(killed), 0 if mv[0] in LADDER else 1)
                    if best_n is None or rank < best_rank:
                        best, best_n, best_rank = mv, killed, rank
                if best_n is not None and len(best_n) <= 2:
                    break
            if best is None:
                # fallback: no nudge kills this particular alternative, so take the
                # largest safe cut anywhere in the deck and try again next round
                pool, seen = [], set()
                for t in self.T[::3]:
                    for mv in self.nudges_for(t):
                        if mv in seen: continue
                        seen.add(mv); pool.append(mv)
                for mv in pool:
                    if any(not self.survives(mv, m) for m in Mset): continue
                    if not self.margins_ok(mv, Mset): continue
                    killed = [x for x in self.T if not self.survives(mv, x)]
                    if not killed: continue
                    ks = set(killed)
                    kept = [x for x in self.T if x not in ks]
                    if not self.breadth_ok(kept): continue
                    if best_n is None or len(killed) > len(best_n):
                        best, best_n = mv, killed
            if best is None:
                print(f"STALL round {rnd}: {len(self.T)} tuples, alternative survives", flush=True)
                for t in S2:
                    if t in Mset: continue
                    rows = []
                    for mv in self.nudges_for(t):
                        if self.survives(mv, t): rows.append(f"{mv[0]}=noeffect")
                        else:
                            bad = [m for m in Mset if not self.survives(mv, m)]
                            if bad:
                                b = bad[0]
                                rows.append(f"{mv[0]}=breaksM({self.acs[b[0]].id}@{self.rwys[b[1]].id})")
                            else: rows.append(f"{mv[0]}=OK!!")
                    print(f"  {self.acs[t[0]].id}@{self.rwys[t[1]].id}: {rows}", flush=True)
                    break
                for a in range(len(self.acs)):
                    if self.M[a] != alt[0][a]:
                        m_, s_ = self.M[a], alt[0][a]
                        fmt = lambda x: (f"{self.rwys[x[0]].id}/{self.caps[x[1]].id}/"
                                         f"{'--' if x[2] == NOFO else self.fos[x[2]].id}")
                        print(f"   {self.acs[a].id} {self.acs[a].type[:22]:22s} "
                              f"M={fmt(m_)}  S2={fmt(s_)}", flush=True)
                return False
            self.apply(best)
            ks = set(best_n)
            self.T = [x for x in self.T if x not in ks]
            if rnd % 15 == 0:
                print(f"  {rnd:3d} {str(best):42s} -{len(best_n):3d} -> {len(self.T):5d}", flush=True)
        return False


def dump(d, path):
    out = {"solution": [], "aircraft": [], "runways": [], "captains": [],
           "first_officers": [], "nudges": [list(map(str, m)) for m in d.log]}
    for a, (r, c, f) in enumerate(d.M):
        out["solution"].append(dict(aircraft=d.acs[a].id, runway=d.rwys[r].id,
            aerodrome=d.rwys[r].ad_id, captain=d.caps[c].id,
            first_officer=None if f == NOFO else d.fos[f].id))
    for x in d.acs:
        out["aircraft"].append(dict(id=x.id, type=x.type, code=x.code, rffs=x.rffs, cat=x.cat,
            span_m=x.span_m, length_m=x.length_m, vat_kt=x.vat_kt, ldr=x.ldr, xw=x.xw,
            tw_max=x.tw_max, cap=x.cap, steep=x.steep, sp=x.sp, min_fuel=x.min_fuel, group=x.group))
    for x in d.rwys:
        out["runways"].append(dict(id=x.id, desig=x.desig, hdg=x.hdg, lda_m=x.lda_m,
            width_m=x.width_m, max_code=x.max_code, min_code=x.min_code, cap=x.cap,
            max_cat=x.max_cat, steep=x.steep, ad_id=x.ad_id, ad_name=x.ad_name,
            elev_ft=x.elev_ft, rffs=x.rffs, aerodrome_cat=x.aerodrome_cat, metar=x.metar,
            wind_dir=x.wind_dir, wind_kt=x.wind_kt, surface=x.surface, temp=x.temp,
            req_cap=x.req_cap, xw=x.xw, tw=x.tw, tw_pen_m=x.tw_pen_m, hot_m=x.hot_m))
    for x in d.caps:
        out["captains"].append(dict(id=x.id, name=x.name, age=x.age, ht=x.ht, htype=x.htype,
            cap=x.cap, ratings=x.ratings, catc=x.catc, sp=x.sp, low_exp=x.low_exp, steep=x.steep))
    for x in d.fos:
        out["first_officers"].append(dict(id=x.id, name=x.name, age=x.age, ht=x.ht,
            htype=x.htype, cap=x.cap, ratings=x.ratings, catc=x.catc,
            low_exp=x.low_exp, steep=x.steep))
    with open(path, "w") as fh:
        json.dump(out, fh, indent=1)


if __name__ == "__main__":
    d = Deck()
    ok = d.run()
    print("unique:", ok, flush=True)
    b = os.path.join(os.path.dirname(__file__), "..", "build")
    os.makedirs(b, exist_ok=True)
    if ok:
        dump(d, os.path.join(b, "deck.json"))
        print("wrote build/deck.json", flush=True)
    else:
        # Never overwrite a good deck with a non-unique one. The failed state is kept
        # beside it for diagnosis.
        dump(d, os.path.join(b, "deck.NOT_UNIQUE.json"))
        print("NOT unique: build/deck.json left untouched, failed state written to "
              "build/deck.NOT_UNIQUE.json", flush=True)
    sys.exit(0 if ok else 1)          # a non-unique deck must stop run.sh (CH-V4-02)
