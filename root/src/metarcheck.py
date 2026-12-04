"""
metarcheck.py — audit every aerodrome METAR for realism and internal consistency.

The METAR is the one thing on a station sign an aviation professional can check against
their own knowledge in two seconds, so it has to survive that. The solver never reads
METAR text, which means this file can be run and fixed at any time without touching the
puzzle.

    python3 src/metarcheck.py

Checks, per aerodrome:
  1  REQUIRED CAP is what the reported ceiling and visibility actually demand
  2  cloud base agrees with the temperature/dewpoint spread (base ft ~= 400 x spread)
  3  obscuration matches visibility: FG below 1000 m, BR or HZ from 1000 to 5000 m,
     and no unexplained visibility restriction
  4  FG is not reported in a strong wind, which mixes fog out
  5  snow only at or below +2 C, and a CONTAM surface only with frozen precipitation
  6  the surface state agrees with the reported precipitation
  7  the temperature band on the card agrees with the reported temperature
  8  RVR is present when visibility is below 1500 m, absent when it is not
  9  the wind group matches the wind used to resolve the runway components
 10  QNH is in a plausible range
 11  wind direction is a multiple of 10 degrees
 12  SKC is not used (CAVOK or NSC instead)
"""
from __future__ import annotations
import json, os, re, sys

BUILD = os.path.join(os.path.dirname(__file__), "..", "build")


def parse(m):
    """Pull the fields this game depends on out of a METAR."""
    o = {"ceil": None, "vis": None, "rvr": None, "t": None, "td": None,
         "qnh": None, "wind": None, "kt": None, "obsc": set(), "precip": set(),
         "clear": bool(re.search(r"\b(SKC|CAVOK|NSC|NCD)\b", m))}
    w = re.search(r"\b(VRB|\d{3})(\d{2})(?:G\d{2,3})?KT\b", m)
    if w:
        o["wind"] = w.group(1)
        o["kt"] = int(w.group(2))
    for c in re.finditer(r"\b(?:BKN|OVC|VV)(\d{3})\b", m):
        h = int(c.group(1)) * 100
        o["ceil"] = h if o["ceil"] is None else min(o["ceil"], h)
    r = re.search(r"\bR\d{2}[LCR]?/[PM]?(\d{4})\b", m)
    if r:
        o["rvr"] = int(r.group(1))
    v = re.search(r"(?<![\d/QA])(\d{4})(?![/\d])", m.replace(r.group(0), "") if r else m)
    if v:
        o["vis"] = int(v.group(1))
    td = re.search(r"\b(M?\d{2})/(M?\d{2})\b", m)
    if td:
        f = lambda x: -int(x[1:]) if x.startswith("M") else int(x)
        o["t"], o["td"] = f(td.group(1)), f(td.group(2))
    q = re.search(r"\bQ(\d{4})\b", m)
    if q:
        o["qnh"] = int(q.group(1))
    for g in re.findall(r"\b(FG|BR|HZ|FU|DU)\b", m):
        o["obsc"].add(g)
    for g in re.findall(r"[-+]?(?:SH|FZ|TS)?(RA|SN|DZ|GR|GS|PL)\b", m):
        o["precip"].add(g)
    return o


def demanded_cap(o):
    """Lowest capability that can land in these conditions, per the published ladder."""
    ceil = 99999 if (o["clear"] or o["ceil"] is None) else o["ceil"]
    v = o["rvr"] if o["rvr"] is not None else (o["vis"] if o["vis"] is not None else 9999)
    if o["clear"] and o["vis"] in (None, 9999):
        v = 9999
    if ceil >= 1500 and v >= 5000: return 0
    if ceil >= 400 and v >= 1500:  return 1
    if ceil >= 200 and v >= 550:   return 2
    if ceil >= 100 and v >= 300:   return 3
    return 4


def audit(r):
    o, bad = parse(r["metar"]), []
    v = o["vis"] if o["vis"] is not None else 9999

    want = demanded_cap(o)
    if want != r["req_cap"]:
        bad.append(f"REQUIRED CAP {r['req_cap']} but the report demands {want}")

    if o["ceil"] is not None and o["t"] is not None:
        spread = o["t"] - o["td"]
        # Cloud base rises about 400 FT per degree of spread (125 METRES per degree).
        # The ceiling is reported in feet, so the feet constant is the right one; 125
        # was understating the expected base by a factor of 3.2 and let impossible
        # reports through.
        expect = 400 * spread
        if o["ceil"] > expect * 2.2 + 400:
            bad.append(f"cloud base {o['ceil']} ft too high for a {spread} C spread "
                       f"(~{expect} ft expected)")
        if o["ceil"] < expect * 0.35 - 200:
            bad.append(f"cloud base {o['ceil']} ft too low for a {spread} C spread "
                       f"(~{expect} ft expected)")

    if v < 1000 and "FG" not in o["obsc"] and not o["precip"]:
        bad.append(f"visibility {v} m with nothing to explain it (expect FG)")
    if 1000 <= v < 5000 and not o["obsc"] and not o["precip"]:
        bad.append(f"visibility {v} m with nothing to explain it (expect BR or HZ)")
    if "BR" in o["obsc"] and v < 1000:
        bad.append(f"BR reported at {v} m; below 1000 m it is FG")
    if "FG" in o["obsc"] and v >= 1000:
        bad.append(f"FG reported at {v} m; at or above 1000 m it is BR")
    if "FG" in o["obsc"] and (o["kt"] or 0) > 10:
        bad.append(f"FG in a {o['kt']} kt wind; fog mixes out above about 10 kt")

    if "SN" in o["precip"] and (o["t"] or 0) > 2:
        bad.append(f"snow at {o['t']} C")
    if r["surface"] == "CONTAM" and "SN" not in o["precip"]:
        bad.append("surface CONTAM but no frozen precipitation reported")
    if r["surface"] == "WET" and not o["precip"] and "FG" not in o["obsc"]:
        bad.append("surface WET but no precipitation or fog reported")
    if r["surface"] == "DRY" and o["precip"]:
        bad.append(f"surface DRY but {'/'.join(sorted(o['precip']))} reported")

    band = "HOT" if (o["t"] or 0) >= 30 else ("COOL" if (o["t"] or 0) <= 10 else "STD")
    if band != r["temp"]:
        bad.append(f"temperature band {r['temp']} but {o['t']} C reads {band}")

    if v < 1500 and o["rvr"] is None:
        bad.append(f"visibility {v} m but no RVR reported")
    if v >= 1500 and o["rvr"] is not None:
        bad.append(f"RVR reported at {v} m visibility, where it is not required")

    if o["wind"] != f"{r['wind_dir']:03d}" or o["kt"] != r["wind_kt"]:
        bad.append(f"wind group {o['wind']}/{o['kt']} but components resolved from "
                   f"{r['wind_dir']:03d}/{r['wind_kt']}")
    if o["qnh"] is not None and not (960 <= o["qnh"] <= 1050):
        bad.append(f"QNH {o['qnh']} outside a plausible range")

    # 11 wind direction is reported in whole tens of degrees
    if o["wind"] not in (None, "VRB") and int(o["wind"]) % 10:
        bad.append(f"wind direction {o['wind']} is not a multiple of 10 degrees")
    # 12 SKC is a US code. ICAO reports CAVOK, or NSC with no significant cloud
    if re.search(r"\bSKC\b", r["metar"]):
        bad.append("SKC is not an ICAO code; use CAVOK or NSC")
    return bad


def game_file():
    """The game being printed: build/game.json, written by players.py for the head count.
    Falls back to the full deck (build/deck.json) when no game has been sized yet."""
    g = os.path.join(BUILD, "game.json")
    return g if os.path.exists(g) else os.path.join(BUILD, "deck.json")


def main():
    d = json.load(open(game_file()))
    seen, total = {}, 0
    for r in d["runways"]:
        seen.setdefault(r["ad_id"], r)
    for ad, r in seen.items():
        bad = audit(r)
        total += len(bad)
        mark = "ok  " if not bad else "FAIL"
        print(f"  [{mark}] {ad}  {r['metar']}")
        for b in bad:
            print(f"         - {b}")
    print(f"\n{len(seen) - sum(1 for r in seen.values() if audit(r))}/{len(seen)} "
          f"aerodromes clean, {total} problems")
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
