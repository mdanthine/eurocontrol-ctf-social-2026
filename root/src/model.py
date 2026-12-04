"""
model.py — derivation and the validity predicate V().

Everything printed on a card is computed here from the physical data in data/.
Nothing is hand-authored twice. Change a wingspan and the code letter, the
card, the station sign and the acceptance checklist all move together.
"""
from __future__ import annotations
import math, yaml, os
from dataclasses import dataclass, field
from typing import Optional

DATA = os.path.join(os.path.dirname(__file__), "..", "data")

# ---------------------------------------------------------------- derivation

def code_letter(span_m: float) -> str:
    """ICAO Annex 14 aerodrome reference code letter, by wingspan.

    Annex 14 Table 1-1 actually takes the MORE DEMANDING of wingspan and outer main
    gear wheel span. For every type in this deck the wingspan is the binding one, so
    carrying OMGWS data would add a column that never changes an answer.
    """
    for lim, ltr in ((15, "A"), (24, "B"), (36, "C"), (52, "D"), (65, "E"), (80, "F")):
        if span_m < lim:
            return ltr
    raise ValueError(f"wingspan {span_m} beyond code F")


def rffs_category(length_m: float, fus_w_m: float) -> int:
    """ICAO Annex 14 Table 9-1. Length sets the category; fuselage width
    can force it one higher (this is what puts the A380 in cat 10)."""
    bands = [(9, 1), (12, 2), (18, 3), (24, 4), (28, 5),
             (39, 6), (49, 7), (61, 8), (76, 9), (90, 10)]
    cat = next(c for lim, c in bands if length_m < lim)
    max_w = {1: 2, 2: 2, 3: 3, 4: 4, 5: 4, 6: 5, 7: 5, 8: 7, 9: 7, 10: 8}
    while cat < 10 and fus_w_m > max_w[cat]:
        cat += 1
    return cat


def approach_category(vat_kt: float) -> str:
    """Approach category by threshold speed VAT."""
    for lim, c in ((91, "A"), (121, "B"), (141, "C"), (166, "D")):
        if vat_kt < lim:
            return c
    return "E"


def ldr_columns(ldr_dry_m: int) -> dict:
    """Wet +15% (CAT.POL.A.235), contaminated +40%. Rounded up to 10 m."""
    r = lambda x: int(math.ceil(x / 10.0) * 10)
    return {"DRY": r(ldr_dry_m), "WET": r(ldr_dry_m * 1.15), "CONTAM": r(ldr_dry_m * 1.40)}


def wind_components(wind_dir: int, wind_kt: int, rwy_hdg: int) -> tuple[int, int]:
    """Resolve wind onto a runway. Returns (crosswind kt, tailwind kt).
    Tailwind is 0 when the component is a headwind. Both rounded to nearest kt."""
    d = math.radians((wind_dir - rwy_hdg + 540) % 360 - 180)
    xw = round(abs(wind_kt * math.sin(d)))
    along = wind_kt * math.cos(d)          # positive = headwind
    tw = round(-along) if along < 0 else 0
    return xw, tw


def tailwind_penalty_m(tw_kt: int) -> int:
    """+100 m per 5 kt of tailwind, rounded up. Poster strip."""
    return int(math.ceil(tw_kt / 5.0)) * 100


STEEP_GROUPS = {"BAE146", "DHC8", "E-JET", "E-JET-E2"}   # the E195-E2 card is steep-approved
CODE_ORDER = "ABCDEF"
CAT_ORDER = "ABCDE"

# Type rating groups. A320 covers A319/A320/A321neo, etc.
TYPE_GROUP = {
    "AC01": "A380", "AC02": "B777", "AC03": "B747", "AC04": "A330",
    "AC05": "B787", "AC06": "A350", "AC07": "B757/B767", "AC08": "B757/B767",
    "AC09": "A300/A310", "AC10": "A321", "AC11": "B737-900", "AC12": "B737NG",
    "AC13": "A320", "AC14": "A320", "AC15": "B737NG", "AC16": "E-JET",
    "AC17": "E-JET-E2", "AC18": "CRJ900", "AC19": "CRJ200", "AC20": "BAE146",
    "AC21": "ATR72", "AC22": "ATR42", "AC23": "DHC8", "AC24": "SF340",
    "AC25": "PC12", "AC26": "C208", "AC27": "BE300", "AC28": "C525",
    "AC29": "TBM", "AC30": "SF50", "AC31": "PA46", "AC32": "C525",
}

# --------------------------------------------------------------- structures

@dataclass
class Aircraft:
    id: str; type: str
    span_m: float; length_m: float; fus_w_m: float; vat_kt: int
    ldr_dry_m: int; xw: list; tw_max: int; cap: int
    steep: bool; sp: bool; min_fuel: bool
    code: str = ""; rffs: int = 0; cat: str = ""; ldr: dict = field(default_factory=dict)
    group: str = ""

    def __post_init__(self):
        self.code = code_letter(self.span_m)
        self.rffs = rffs_category(self.length_m, self.fus_w_m)
        self.cat = approach_category(self.vat_kt)
        self.ldr = ldr_columns(self.ldr_dry_m)
        self.group = TYPE_GROUP[self.id]

    def xw_limit(self, surface: str) -> int:
        return self.xw[{"DRY": 0, "WET": 1, "CONTAM": 2}[surface]]


@dataclass
class Pilot:
    id: str; name: str; age: int; ht: int; htype: int
    cap: int; ratings: list
    catc: list = field(default_factory=list)
    sp: bool = False

    @property
    def low_exp(self) -> bool:
        return self.htype < 100

    @property
    def steep(self) -> bool:
        """Steep-approach training is delivered with the type course, so a pilot
        is steep-approved iff rated on a steep-approved family."""
        return any(g in STEEP_GROUPS for g in self.ratings)


@dataclass
class Runway:
    id: str; desig: str; hdg: int; lda_m: int; width_m: int
    max_code: str; cap: int; max_cat: str; steep: bool; min_code: str
    # aerodrome-wide, denormalised onto the runway for a self-contained card
    ad_id: str = ""; ad_name: str = ""; elev_ft: int = 0; rffs: int = 0
    aerodrome_cat: str = "A"; hot_penalty_m: int = 0; metar: str = ""
    wind_dir: int = 0; wind_kt: int = 0; surface: str = "DRY"
    temp: str = "STD"; req_cap: int = 0
    xw: int = 0; tw: int = 0; tw_pen_m: int = 0; hot_m: int = 0

    def finalise(self):
        self.xw, self.tw = wind_components(self.wind_dir, self.wind_kt, self.hdg)
        self.tw_pen_m = tailwind_penalty_m(self.tw)
        self.hot_m = self.hot_penalty_m if self.temp == "HOT" else 0


# ------------------------------------------------------------------ loading

def load():
    with open(os.path.join(DATA, "aircraft.yaml")) as f:
        acs = [Aircraft(**a) for a in yaml.safe_load(f)]
    with open(os.path.join(DATA, "pilots.yaml")) as f:
        p = yaml.safe_load(f)
    caps = [Pilot(**c) for c in p["captains"]]
    fos = [Pilot(**c) for c in p["first_officers"]]
    with open(os.path.join(DATA, "aerodromes.yaml")) as f:
        ads = yaml.safe_load(f)["aerodromes"]
    rwys = []
    for a in ads:
        for r in a["runways"]:
            rw = Runway(**r, ad_id=a["id"], ad_name=a["name"], elev_ft=a["elev_ft"],
                        rffs=a["rffs"], aerodrome_cat=a["aerodrome_cat"],
                        hot_penalty_m=a["hot_penalty_m"], metar=a["metar"],
                        wind_dir=a["wind_dir"], wind_kt=a["wind_kt"],
                        surface=a["surface"], temp=a["temp"], req_cap=a["req_cap"])
            rw.finalise()
            rwys.append(rw)
    return acs, caps, fos, rwys, ads


# ------------------------------------------------------- validity predicate

# These names and numbers are the PRINTED checklist items, so that a failure reported
# by validate() can be read straight off the sheet the runway holder is holding. The
# code-letter ceiling and the minimum-code floor are one printed item, item 1.
CHECKS = [
    "1 code letter", "2 RFFS", "3 approach category", "4 steep approval",
    "5 CAP interlock", "6 crosswind", "7 tailwind", "8 landing distance",
    "9 type rating", "10 crew pairing", "11 aerodrome competence",
    "12 low experience",
]


def validate(ac: Aircraft, rw: Runway, cpt: Pilot, fo: Optional[Pilot]) -> list[str]:
    """Return the list of FAILED check names. Empty list == valid flight.
    This is the single authority. The station checklists are printed from it."""
    f = []

    # --- structural
    if ac.sp and fo is not None:
        f.append("0 single-pilot aircraft takes no F/O")
    if not ac.sp and fo is None:
        f.append("0 two-pilot aircraft requires an F/O")

    # 1 size: code letter ceiling
    if CODE_ORDER.index(ac.code) > CODE_ORDER.index(rw.max_code):
        f.append("1 code letter")
    # 1 (same printed item) minimum-code floor
    if CODE_ORDER.index(ac.code) < CODE_ORDER.index(rw.min_code):
        f.append("1 code letter")
    # 2 rescue and firefighting
    if ac.rffs > rw.rffs:
        f.append("2 RFFS")
    # 3 approach category
    if CAT_ORDER.index(ac.cat) > CAT_ORDER.index(rw.max_cat):
        f.append("3 approach category")
    # 4 steep approach: aircraft AND both pilots
    if rw.steep:
        crew = [cpt] + ([fo] if fo else [])
        if not ac.steep or not all(p.steep for p in crew):
            f.append("4 steep approval")

    # 5 approach capability interlock  min(aircraft, runway, cpt, fo) >= required
    caps = [ac.cap, rw.cap, cpt.cap] + ([fo.cap] if fo else [])
    flight_cap = min(caps)
    if ac.sp:
        flight_cap = min(flight_cap, 2)      # single-pilot hard ceiling
    need = rw.req_cap + (1 if ac.min_fuel else 0)   # no-alternate margin
    if flight_cap < need:
        f.append("5 CAP interlock")

    # 6 / 7 wind
    if rw.xw > ac.xw_limit(rw.surface):
        f.append("6 crosswind")
    if rw.tw > ac.tw_max:
        f.append("7 tailwind")

    # 8 landing distance
    need_m = ac.ldr[rw.surface] + rw.tw_pen_m + rw.hot_m
    if need_m > rw.lda_m:
        f.append("8 landing distance")

    # 9 type rating: every pilot on board
    crew = [cpt] + ([fo] if fo else [])
    if any(ac.group not in p.ratings for p in crew):
        f.append("9 type rating")

    # 10 crew pairing rules
    bad = False
    if ac.sp:
        if not cpt.sp:
            bad = True                       # no single-pilot privileges
        if cpt.low_exp:
            bad = True                       # low experience may not fly alone
    elif fo is None:
        bad = True                           # two-pilot aircraft filed without an F/O
    else:
        if cpt.low_exp and fo.low_exp:
            bad = True                       # ORO.FC.200(c)(2)
        # The "not both pilots 60 or over" rule (ORO.FC.100(c)) was dropped for the same
        # reason as the over-65 rule: the oldest first officer in the deck is 48, so it
        # could never fire. A line on the acceptance checklist that never changes an
        # answer is cost without teaching. Ages stay printed on the cards as flavour.
    if bad:
        f.append("10 crew pairing")

    # 11 aerodrome competence: category B and C fields need BOTH pilots familiarised
    if rw.aerodrome_cat in ("B", "C") and any(rw.ad_id not in p.catc for p in crew):
        f.append("11 aerodrome competence")
    # 12 low experience bars category C fields and CAT II/III conditions
    if any(p.low_exp for p in crew) and (rw.aerodrome_cat == "C" or rw.req_cap >= 3):
        f.append("12 low experience")

    return f


def is_valid(ac, rw, cpt, fo) -> bool:
    return not validate(ac, rw, cpt, fo)
