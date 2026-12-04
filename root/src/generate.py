"""
generate.py — build the deck, prove uniqueness, tighten.

Run on its own it only does steps 1-2 and prints the first assignment found:
  1. enumerate every valid (aircraft, runway, captain, F/O) tuple
  2. ask CP-SAT for a perfect assignment; if none, report why
The rest (fix an intended solution, tighten to uniqueness, write build/deck.json) is
done by tighten.py, which imports the functions here.

Rule for nudges: move the AERODROME or the PILOTS, never the AIRCRAFT.
Aerodrome data is arbitrary and unfalsifiable; pilots are fictional; aircraft
specs are checkable by anyone with a phone.
"""
from __future__ import annotations
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from model import load, validate, CODE_ORDER, CAT_ORDER
from ortools.sat.python import cp_model

NOFO = -1


def enumerate_tuples(acs, caps, fos, rwys):
    """All valid tuples. Pruned aircraft->runway first, which kills most of
    the 32*32*32*25 space before touching crew."""
    T = []
    for ai, ac in enumerate(acs):
        for ri, rw in enumerate(rwys):
            # cheap aircraft/runway prefilter (crew-independent checks only)
            if validate_ar(ac, rw):
                continue
            for ci, cpt in enumerate(caps):
                if ac.sp:
                    if not validate(ac, rw, cpt, None):
                        T.append((ai, ri, ci, NOFO))
                else:
                    for fi, fo in enumerate(fos):
                        if not validate(ac, rw, cpt, fo):
                            T.append((ai, ri, ci, fi))
    return T


def validate_ar(ac, rw) -> bool:
    """True if aircraft/runway are incompatible on crew-independent axes."""
    if CODE_ORDER.index(ac.code) > CODE_ORDER.index(rw.max_code): return True
    if CODE_ORDER.index(ac.code) < CODE_ORDER.index(rw.min_code): return True
    if ac.rffs > rw.rffs: return True
    if CAT_ORDER.index(ac.cat) > CAT_ORDER.index(rw.max_cat): return True
    if rw.steep and not ac.steep: return True
    if rw.xw > ac.xw_limit(rw.surface): return True
    if rw.tw > ac.tw_max: return True
    if ac.ldr[rw.surface] + rw.tw_pen_m + rw.hot_m > rw.lda_m: return True
    cap = min(ac.cap, rw.cap)
    if ac.sp: cap = min(cap, 2)
    if cap < rw.req_cap + (1 if ac.min_fuel else 0): return True
    return False


def solve(T, n_ac, n_rw, n_cp, n_fo, limit=2, forbid=None):
    """Return (status, assignments) with at most `limit` assignments.

    THE STATUS MATTERS. With enumerate_all_solutions the solver returns OPTIMAL only
    when the search was exhausted. If it stops on the time limit, or because the
    collector called StopSearch after hitting `limit`, it returns FEASIBLE. A caller
    that sees one solution and ignores the status cannot tell "there is exactly one"
    from "we ran out of time after finding one", which is not a proof of uniqueness.
    Use prove_unique() rather than counting the list yourself.
    """
    m = cp_model.CpModel()
    R = [m.NewIntVar(0, n_rw - 1, f"r{a}") for a in range(n_ac)]
    C = [m.NewIntVar(0, n_cp - 1, f"c{a}") for a in range(n_ac)]
    F = [m.NewIntVar(NOFO, n_fo - 1, f"f{a}") for a in range(n_ac)]
    m.AddAllDifferent(R)
    m.AddAllDifferent(C)
    by_ac = {}
    for (a, r, c, f) in T:
        by_ac.setdefault(a, []).append((r, c, f))
    for a in range(n_ac):
        if a not in by_ac:
            return cp_model.INFEASIBLE, []  # aircraft with nowhere to go
        m.AddAllowedAssignments([R[a], C[a], F[a]], by_ac[a])
    # every real F/O used exactly once
    two_pilot = [a for a in range(n_ac) if any(f != NOFO for (_, _, f) in by_ac[a])]
    for j in range(n_fo):
        m.AddExactlyOne([m.NewBoolVar("") if False else b
                         for b in [_eq(m, F[a], j) for a in two_pilot]])
    if forbid:
        for sol in forbid:
            lits = []
            for a in range(n_ac):
                lits += [_ne(m, R[a], sol[a][0]), _ne(m, C[a], sol[a][1]),
                         _ne(m, F[a], sol[a][2])]
            m.AddBoolOr(lits)

    class Collector(cp_model.CpSolverSolutionCallback):
        def __init__(self):
            super().__init__(); self.sols = []
        def on_solution_callback(self):
            self.sols.append([(self.Value(R[a]), self.Value(C[a]), self.Value(F[a]))
                              for a in range(n_ac)])
            if len(self.sols) >= limit:
                self.StopSearch()

    s = cp_model.CpSolver()
    s.parameters.enumerate_all_solutions = True
    s.parameters.max_time_in_seconds = 120
    s.parameters.num_workers = 1
    col = Collector()
    status = s.Solve(m, col)
    return status, col.sols


def prove_unique(T, n_ac, n_rw, n_cp, n_fo):
    """Two independent proofs that the puzzle has exactly one solution.

    1. Enumerate with a cap of 2. Exactly one solution AND an exhausted search.
    2. Forbid that solution and assert the residual problem is INFEASIBLE.

    Returns (ok, status, sols, forbid_status). Proof 2 is not redundant: it fails
    loudly if the enumeration was silently truncated.
    """
    status, sols = solve(T, n_ac, n_rw, n_cp, n_fo, limit=2)
    exhausted = status == cp_model.OPTIMAL
    if len(sols) != 1 or not exhausted:
        return False, status, sols, None
    fstat, fsols = solve(T, n_ac, n_rw, n_cp, n_fo, limit=1, forbid=[sols[0]])
    return fstat == cp_model.INFEASIBLE, status, sols, fstat


def status_name(st):
    return cp_model.CpSolver().StatusName(st)


def _eq(m, var, val):
    b = m.NewBoolVar("")
    m.Add(var == val).OnlyEnforceIf(b)
    m.Add(var != val).OnlyEnforceIf(b.Not())
    return b


def _ne(m, var, val):
    return _eq(m, var, val).Not()


def diagnose(acs, caps, fos, rwys, T):
    """Which aircraft have no valid tuple, and why."""
    have = {a for (a, _, _, _) in T}
    for i, ac in enumerate(acs):
        if i not in have:
            reasons = {}
            for rw in rwys:
                fails = validate(ac, rw, caps[0], None if ac.sp else fos[0])
                for f in fails:
                    reasons[f] = reasons.get(f, 0) + 1
            print(f"  DEAD {ac.id} {ac.type}: {sorted(reasons.items(), key=lambda x:-x[1])[:4]}")
    return have


if __name__ == "__main__":
    acs, caps, fos, rwys, ads = load()
    print("enumerating…")
    T = enumerate_tuples(acs, caps, fos, rwys)
    print(f"valid tuples: {len(T):,}")
    diagnose(acs, caps, fos, rwys, T)
    print("solving…")
    _st, sols = solve(T, len(acs), len(rwys), len(caps), len(fos), limit=2)
    print(f"solutions found (cap 2): {len(sols)}")
    if sols:
        for a, (r, c, f) in enumerate(sols[0]):
            print(f"  {acs[a].id} {acs[a].type:26s} -> {rwys[r].ad_id} {rwys[r].desig:4s} "
                  f"{caps[c].name:15s} {'(single-pilot)' if f == NOFO else fos[f].name}")
