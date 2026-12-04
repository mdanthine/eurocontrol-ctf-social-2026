"""
artprompts.py — one ready-to-paste Abacus prompt per card.

Writes build/prompts/<CARD_ID>.txt for all 88 art cards (32 aircraft + 56 pilots)
plus build/prompts/ALL_PROMPTS.md for batch pasting.

These prompts generate the PHOTOGRAPH ONLY — the 55 x 31 mm window in the upper third
of the card. render.py draws the border, banner, number circle, name bar and stats table
around it in CSS, so every printed figure is exact. Never ask the image model for a whole
card: it cannot render numbers reliably and the result would be a card inside a card.

Aircraft art must be TYPE-ACCURATE, so each prompt carries explicit shape cues and an
acceptance test. An ATM audience spots a three-engine 737 instantly.
"""
from __future__ import annotations
import os, json, hashlib

BUILD = os.path.join(os.path.dirname(__file__), "..", "build")

# Resolution is a TOOL SETTING, not something prompt text controls. It goes in a header
# above the prompt so it is visible when the file is opened, and is fenced off so it is
# never pasted — this prompt forbids text and numbers in the image.
HEADER = """=============================================================================
SETTINGS — set these in Abacus. DO NOT PASTE THIS BLOCK.
  File format    PNG or JPG  (not WebP — the renderer reads .png, then .jpg)
  Aspect ratio   16:9 landscape  (the card window is close to 16:9; a 3:2
                 image still works but loses a little off the top and bottom)
  Output size    1600 x 900 px or larger  (the card window is 55 x 32 mm for
                 aircraft and 55 x 28 mm for pilots; 1600 px wide clears 300 dpi
                 for both — bigger is always safe)
  Save as        build/print/art/{cid}.png   exact name, capital letters, lowercase .png
  Then run       python3 src/checkart.py   to verify before printing
=============================================================================
PASTE EVERYTHING BELOW THIS LINE
-----------------------------------------------------------------------------

"""
OUT = os.path.join(BUILD, "prompts")
CAPNAME = {0: "VISUAL", 1: "NON-PRECISION", 2: "CAT I", 3: "CAT II", 4: "CAT IIIB"}

# Shape cues that force the right airframe. Keep them about silhouette, not livery.
# Eight fictional operators. Assigned by aircraft role so the deck reads as a real
# diversion rather than one airline's fleet. The livery never encodes a game value —
# everything that matters is printed in the stats table.
OPERATORS = {
 # Nine fictional carriers, each a near-miss of a real one. The fleet always matches a
 # real operator pattern, noted here so any of them can be defended if asked.
 # Airbus widebody flag carrier (Lufthansa, Air France and Qatar all fly A380+A330+A350)
 "TRANS AMERICANA": "white upper fuselage, bare metal belly, a red and dark blue\n      cheatline along the windows, navy titles, deep blue tail fin with a white star",
 # Boeing widebody legacy carrier (United and Delta both flew 777+787+767+757)
 "PAN OCEANIC": "all-white fuselage, a single mid-blue cheatline at the window line,\n      deep blue titles, deep blue tail fin carrying a white globe with meridian lines",
 # A320-family short-haul operator (easyJet, Vueling, Iberia Express)
 "LUFTHAVEN": "pale grey fuselage with a white roof, a thin navy stripe at the window\n      line, navy titles, navy tail fin with a mustard-yellow disc and a stylised white\n      bird inside it",
 # All-737NG low cost (Ryanair 737-800, Southwest 737-700, Lion Air 737-900ER)
 "RYANJET": "bright orange fuselage with a white belly, enormous white titles filling\n      the side, plain orange tail, deliberately cheap-looking low-cost scheme",
 # Mixed-manufacturer freight (FedEx flew A310Fs, UPS flies 747-400Fs)
 "FEDUP FREIGHT": "white upper fuselage over a bare metal belly, very large two-tone\n      titles in deep purple and burnt orange, matching purple tail fin, NO CABIN\n      WINDOWS and a large forward cargo door outline",
 # Mixed Embraer and Bombardier regional (SkyWest, Air Nostrum)
 "EMBRAERLY REGIONAL": "white fuselage, two thin burgundy pinstripes along the windows,\n      burgundy titles, burgundy tail with a white feather motif",
 # Regional turboprop plus the RJ85 (CityJet flew Avro RJ85s alongside ATR 72s)
 "LOGANBERRY AIR": "cream upper fuselage over a deep plum-berry belly band that rises\n      at the tail, plum titles, plum fin with a small white thistle",
 # Island and commuter utility (Tropic Air flies Caravans, PlaneSense flies PC-12s)
 "TROPIC THUNDERBIRD": "sun-faded white fuselage with a broad turquoise and sand stripe\n      along the belly, hand-painted-looking turquoise titles, small turquoise tail with\n      a palm motif, visibly weathered and well used",
 # Fractional and managed light fleet (Wheels Up flies King Air 350i and Citations)
 "NETJETLAG": "glossy midnight-blue fuselage with a single thin gold pinstripe, small\n      gold titles aft, plain midnight-blue tail, corporate rather than airline",
}

# role -> operator
FLEET = {
 "AC01": "TRANS AMERICANA", "AC02": "PAN OCEANIC", "AC03": "FEDUP FREIGHT",
 "AC04": "TRANS AMERICANA", "AC05": "PAN OCEANIC", "AC06": "TRANS AMERICANA",
 "AC07": "PAN OCEANIC", "AC08": "PAN OCEANIC", "AC09": "FEDUP FREIGHT",
 "AC10": "LUFTHAVEN", "AC11": "RYANJET", "AC12": "RYANJET",
 "AC13": "LUFTHAVEN", "AC14": "LUFTHAVEN", "AC15": "RYANJET",
 "AC16": "EMBRAERLY REGIONAL", "AC17": "EMBRAERLY REGIONAL", "AC18": "EMBRAERLY REGIONAL",
 "AC19": "EMBRAERLY REGIONAL", "AC20": "LOGANBERRY AIR",
 "AC21": "LOGANBERRY AIR", "AC22": "LOGANBERRY AIR", "AC23": "LOGANBERRY AIR",
 "AC24": "LOGANBERRY AIR",
 "AC25": "TROPIC THUNDERBIRD", "AC26": "TROPIC THUNDERBIRD", "AC27": "TROPIC THUNDERBIRD",
 "AC28": "NETJETLAG", "AC29": "NETJETLAG", "AC30": "NETJETLAG",
 "AC31": "NETJETLAG", "AC32": "NETJETLAG",
}

# Deterministic variation. Every axis is drawn with a DIFFERENT prime divisor from a
# stable hash of the card id — using one index for all of them, as an earlier version
# did, locks build to hair and makes half the roster look like siblings.
BUILDS = ["lean", "heavy-set", "broad-shouldered", "slight", "tall and angular",
          "stocky", "rangy", "compact and square-jawed", "soft-bodied", "wiry"]
HAIR_M = ["close-cropped grey hair", "thick dark hair combed back",
          "receding sandy hair", "very short hair, greying at the temples",
          "silver hair, neatly parted", "short black hair", "a salt-and-pepper crew cut",
          "curly brown hair cut short", "thinning fair hair", "tight black curls"]
HAIR_F = ["dark hair pinned up under the cap", "short natural hair",
          "greying hair tied back", "black hair in a low bun",
          "close-cropped grey hair", "dark braids gathered at the nape",
          "auburn hair in a short bob", "straight black hair tucked behind the ears",
          "silver hair cropped short", "chestnut hair twisted and pinned"]
FACIAL = ["clean-shaven", "a neat clipped moustache", "a short greying beard",
          "a day of stubble", "long sideburns and no beard", "clean-shaven",
          "a thick moustache", "a close-trimmed goatee", "clean-shaven",
          "a full beard, well kept"]
EYEWEAR = ["no glasses", "gold wire-framed glasses", "no glasses",
           "heavy horn-rimmed glasses", "no glasses",
           "aviator sunglasses pushed up on the cap", "reading glasses low on the nose",
           "no glasses", "thin steel-framed glasses", "no glasses"]
DETAIL = ["a headset over the cap", "a headset resting around the neck",
          "the tie slightly loosened", "a pen clipped in the breast pocket",
          "shirtsleeves, no jacket", "a headset held in one hand",
          "the jacket on with all four stripes showing", "a clipboard on the knee",
          "sunglasses folded in the breast pocket", "a wristwatch with a large bezel"]
FACE = ["a long face with deep laugh lines", "a round face, heavy brows",
        "high cheekbones and a narrow jaw", "a broad flat face, weathered",
        "a square face with a cleft chin", "fine features, light freckles",
        "a lined face, calm around the eyes", "an open face with wide-set eyes",
        "a strong nose and a wide mouth", "soft features, half-smiling"]
LIGHT = ["warm amber instrument glow from below", "cold blue dusk light through the windscreen",
         "low golden sunlight raking across one side of the face",
         "dim green panel light with deep shadows",
         "flat grey overcast daylight through the side window",
         "hard white sunlight from directly ahead, the face half in shadow"]

# Camera position. The seat geometry below is always described relative to the SUBJECT,
# never to the frame, so these can be mixed freely without the pedestal swapping sides.
VIEWS = [
    "from the jump seat behind and slightly above, looking forward past the subject",
    "from the opposite seat, a three-quarter view across the cockpit",
    "from just outside the open cockpit side window, looking in",
    "low, from about the height of the centre pedestal, looking slightly up",
    "straight on from directly in front, level with the subject's eyes",
    "from the flight deck doorway, the whole seat and the side wall in frame",
    "over the subject's shoulder from behind, the instrument panel beyond",
    "from the far side of the centre pedestal, close and slightly below",
]
FRAMING = [
    "tight head and shoulders, the face filling much of the height",
    "head and upper torso, the top of the instrument panel visible below",
    "head and shoulders with the side window behind",
    "head and chest, one hand on the yoke in the lower part of the frame",
]


def vary(cid, pool, prime):
    """Pick deterministically, with a different prime per axis so nothing correlates."""
    h = int(hashlib.md5(cid.encode()).hexdigest(), 16)
    return pool[(h // prime) % len(pool)]


CUES = {
 "AC01": ("FOUR engines, two under each wing", "full-length DOUBLE DECK fuselage, upper deck running the whole length", "enormous 80 m wingspan with upswept wingtip fences", "four-wheel nose gear area, twenty main wheels"),
 "AC02": ("TWO engines only, the largest jet engines in the world, each nacelle nearly as wide as the fuselage", "very long single-deck fuselage", "raked wingtips, no winglets", "six-wheel main bogies"),
 "AC03": ("FOUR engines, two under each wing", "PARTIAL upper deck, a distinctive hump over the forward third only", "nose cargo door line visible on the freighter", "swept wing with no winglets"),
 "AC04": ("TWO engines under the wings", "single-deck widebody", "small upward wingtip fences", "straight, pointed nose and a tall fin"),
 "AC05": ("TWO engines with distinctive SAW-TOOTH CHEVRON trailing edges on the nacelles", "smoothly raked wingtips that curve up gradually, no discrete winglet", "four-panel windscreen with no eyebrow windows", "wings visibly flexed upward"),
 "AC06": ("TWO engines", "curved blended wingtips sweeping upward", "black 'racoon mask' panel around the cockpit windows", "single-deck widebody"),
 "AC07": ("TWO engines under the wings", "medium widebody, semi-wide fuselage", "conventional wingtips, no winglets", "tall swept fin"),
 "AC08": ("TWO engines under a low wing", "VERY long, slim, narrow single-aisle fuselage", "tall main landing gear giving a high stance", "pointed nose, wing mounted well aft"),
 "AC09": ("TWO engines", "short widebody with a noticeably stubby fuselage, FREIGHTER conversion with no cabin windows and a large forward cargo door", "small wing fences at the tips", "distinctive tall fin"),
 "AC10": ("TWO engines", "long narrowbody single aisle, stretched", "large upward-curving SHARKLET wingtips", "FOUR over-wing exits per side"),
 "AC11": ("TWO engines with FLAT-BOTTOMED intakes", "very long narrowbody", "large blended winglets", "dorsal fin fillet running forward along the spine"),
 "AC12": ("TWO engines with FLAT-BOTTOMED intakes, not circular", "narrowbody single aisle about 39 m", "large blended winglets", "pointed radome nose, dorsal fin fillet"),
 "AC13": ("TWO engines with circular intakes", "narrowbody single aisle", "upward-curving sharklet wingtips", "rounded nose, two over-wing exits per side"),
 "AC14": ("TWO engines", "SHORT narrowbody, visibly stubby", "sharklet wingtips", "one over-wing exit per side"),
 "AC15": ("TWO engines with FLAT-BOTTOMED intakes", "short narrowbody", "blended winglets", "dorsal fin fillet"),
 "AC16": ("TWO engines mounted UNDER the wings", "regional jet, narrow fuselage, four-abreast", "wings mounted LOW with a pronounced downward droop when parked", "conventional wingtips"),
 "AC17": ("TWO engines under the wings", "stretched regional jet", "long slender wings with upturned tips", "T-shaped nose profile"),
 "AC18": ("TWO engines mounted on the REAR FUSELAGE, not the wings", "T-TAIL: horizontal stabiliser at the very top of the fin", "long thin fuselage, low wing", "small winglets"),
 "AC19": ("TWO engines on the REAR FUSELAGE", "T-TAIL", "SHORT stubby regional jet fuselage", "low wing with tip fences"),
 "AC20": ("FOUR small turbofan engines slung under a HIGH wing", "T-TAIL", "high-mounted straight wing, very short landing gear", "boxy fuselage sitting low to the ground"),
 "AC21": ("TWO TURBOPROP engines with SIX-BLADE propellers", "HIGH straight wing mounted on top of the fuselage", "T-TAIL", "very short stalky landing gear, fuselage close to the ground"),
 "AC22": ("TWO TURBOPROP engines with six-blade propellers", "HIGH straight wing", "T-TAIL", "SHORT fuselage, noticeably stubbier than the 72"),
 "AC23": ("TWO TURBOPROP engines with large SIX-BLADE scimitar propellers", "HIGH wing", "T-TAIL with a tall swept fin", "long slender fuselage, main gear retracting into the engine nacelles"),
 "AC24": ("TWO TURBOPROP engines with FOUR-BLADE propellers", "LOW wing, not high", "conventional tail, NOT a T-tail", "small commuter airliner, low stance"),
 "AC25": ("ONE single turboprop engine in the nose with a FIVE-BLADE propeller", "LOW wing with large winglets", "T-TAIL", "single cargo door aft, sleek executive turboprop"),
 "AC26": ("ONE single turboprop engine in the nose with a three-blade propeller", "HIGH strut-braced wing with visible struts", "FIXED landing gear, not retractable", "boxy utility fuselage, cargo pod under the belly"),
 "AC27": ("TWO turboprop engines with four-blade propellers", "LOW wing", "T-TAIL", "WINGLETS at the tips, twin-engine business turboprop"),
 "AC28": ("TWO small turbofan engines on the REAR FUSELAGE", "straight LOW wing with winglets", "conventional swept tail, NOT a T-tail", "light business jet, airstair door forward"),
 "AC29": ("ONE single turboprop engine in the nose with a FIVE-BLADE scimitar propeller", "LOW wing with winglets", "conventional tail", "sleek fast single-engine turboprop, very clean lines"),
 "AC30": ("ONE single small jet engine mounted ON TOP of the fuselage behind the wing", "V-TAIL: two angled surfaces forming a V, no vertical fin", "low wing, very small personal jet", "large panoramic cabin windows"),
 "AC31": ("ONE single turboprop engine in the nose with a four-blade propeller", "LOW wing", "conventional tail", "small pressurised single-engine turboprop, oval cabin windows"),
 "AC32": ("TWO small turbofans on the REAR FUSELAGE", "straight LOW wing", "swept conventional tail", "very light business jet, smaller than the CJ4"),
}

TEST = {
 "AC01": "four engines AND a full-length double deck",
 "AC02": "exactly two engines, each enormous, and raked wingtips with no winglet",
 "AC03": "four engines AND a partial forward hump only",
 "AC05": "chevron saw-tooth engine nacelles and gradually raked wingtips",
 "AC12": "two engines, flat-bottomed intakes, blended winglets, pointed nose, dorsal fin fillet",
 "AC20": "four engines under a high wing plus a T-tail",
 "AC21": "high wing, T-tail, two propellers",
 "AC26": "fixed gear, high strut-braced wing, one propeller",
 "AC30": "a V-tail and one engine on top of the fuselage",
}

FRAME = """A colour press photograph of {headline}. Landscape, 16:9, filling the whole
frame edge to edge.

{picture}

Reproduced by 1980s offset lithography: visible halftone dot pattern, slightly soft
focus, muted and faded colours, a faint warm yellow cast as if the paper has aged,
fine paper grain, very slight colour misregistration, limited period palette. No
gradients, no gloss, no modern 3D rendering, no drop shadows, no lens flare.

The frame holds the photograph only: no card, no border, no banner, no caption, no
title bar, no statistics panel, no watermark.

{textrule}
"""


BACK_PROMPT = """=============================================================================
OPTIONAL — the card back works without this. render.py already draws a vector
wind rose and typesets EATM-CERT and AVIATION CTF 2026 around it. Generate this
only if you want illustrated artwork in the centre instead.

SETTINGS — set these in Abacus. DO NOT PASTE THIS BLOCK.
  File format    PNG
  Aspect ratio   1:1 SQUARE  (not 16:9 — this one is different)
  Output size    1024 x 1024 px or larger
  Save as        build/print/art/BACK.png
=============================================================================
PASTE EVERYTHING BELOW THIS LINE
-----------------------------------------------------------------------------

An aeronautical wind rose medallion, centred, filling the square frame, drawn as a
flat two-colour engraving in the style of a 1950s aviation chart.

- Eight long tapered points at the cardinal and intercardinal bearings, meeting at a
  small open circle at the exact centre
- Each point split lengthwise: one half deep navy, the other half warm mustard gold,
  so the rose reads as alternating light and dark
- A thinner secondary set of eight short points between the main ones, in deeper red
- Two concentric thin gold rings enclosing the rose
- A fine degree scale around the outer ring, ticked every 10 degrees with longer
  ticks every 30
- Perfectly symmetric: identical when rotated 180 degrees
- Background a single flat deep navy, no scenery, no gradient, no vignette

Flat offset lithography on aged paper: visible halftone texture, slightly faded ink,
fine paper grain, very slight colour misregistration. Palette limited to deep navy,
mustard gold and dark red. No gradients, no gloss, no 3D, no shadows, no perspective.

No text, numbers, letters, logos or captions anywhere in the image. The lettering is
printed separately and will collide with anything added here.

-----------------------------------------------------------------------------
ALTERNATIVE — a radar scope instead. Same settings, same no-text rule:

A circular radar PPI scope seen head on, filling the square frame. Dark navy screen,
four concentric range rings in faint green, a fine bearing graticule every 30 degrees,
a single sweep arm at the one o'clock position with a soft decaying green trail, and
about thirty small bright green blips at irregular ranges and bearings. Flat 1950s
instrument illustration, visible halftone texture, aged paper, no glow bloom, no lens
effects, no text.
"""


def aircraft_prompt(a, num):
    cues = CUES[a["id"]]
    op = FLEET[a["id"]]
    pic = ("The aircraft:\n    * "
           + "\n    * ".join(cues)
           + "\n    * landing gear extended, flaps and slats fully deployed, on short final"
             "\n    * three-quarter front view from slightly below, banking gently"
             "\n    * the aircraft centred and filling most of the frame, with clear space"
             "\n      at the top and bottom edges — the image is cropped slightly to fill the window"
             f"\n    * livery of the fictional airline \"{op}\": {OPERATORS[op]}"
             "\n    * clear pale sky, low warm afternoon light")
    art = "an" if a["type"][0] in "AEIOU" else "a"
    p = FRAME.format(headline=f"{art} {a['type']} airliner on short final",
                     picture=pic, textrule=(
        f'TEXT: the only lettering anywhere in the frame is the airline\'s own markings\n'
        f'painted on the aircraft — the "{op}" titles along the fuselage and the\n'
        f'emblem on the tail fin, both in the livery\'s own colours and correctly\n'
        f'spelled. Nothing else: no caption, no title bar, no watermark, no border, no\n'
        f'statistics, no lettering in the sky or along the edges of the image.'))
    test = TEST.get(a["id"])
    if test:
        p += f"\nACCEPTANCE TEST — reject and regenerate unless the image shows {test}.\n"
    else:
        p += ("\nACCEPTANCE TEST — reject and regenerate unless the silhouette matches every"
              " shape cue listed above.\n")
    p += (f'Also reject if the fuselage titles are misspelled, read as anything other than\n'
          f'"{op}", or if there is any lettering outside the aircraft itself.\n')
    return p


HERITAGE = {
    "black": "a Black {sx}, deep brown skin",
    "white": "a white {sx}, fair skin",
    "south asian": "a South Asian {sx}, brown skin",
    "east asian": "an East Asian {sx}",
    "middle eastern": "a Middle Eastern {sx}, olive skin",
    "latin american": "a Latin American {sx}, olive-brown skin",
}

def pilot_prompt(p, num, captain):
    cid = p["id"]
    por = p.get("portrait", {"sex": "m", "heritage": "white"})
    sx = "woman" if por["sex"] == "f" else "man"
    who = HERITAGE.get(por["heritage"], "a {sx}").format(sx=sx)
    age = p["age"]
    rank = "captain" if captain else "first officer"
    stripes = "four gold stripes" if captain else "three gold stripes"
    cap_desc = ("peaked uniform cap with gold braid on the peak" if captain
                else "peaked uniform cap with a plain black peak")

    hair = vary(cid, HAIR_F if por["sex"] == "f" else HAIR_M, 3)
    build = vary(cid, BUILDS, 7)
    face = vary(cid, FACE, 11)
    eyes = vary(cid, EYEWEAR, 13)
    extra = vary(cid, DETAIL, 17)
    light = vary(cid, LIGHT, 19)
    view = vary(cid, VIEWS, 23)
    framing = vary(cid, FRAMING, 29)
    beard = ("" if por["sex"] == "f" else ", " + vary(cid, FACIAL, 5))

    # Seat geometry is the thing image models get wrong: the captain flies from the
    # LEFT seat, so the pedestal is on their right and the side window on their left.
    side, other = ("LEFT", "RIGHT") if captain else ("RIGHT", "LEFT")
    geo = (f"    * the subject occupies the {side}-HAND seat\n"
           f"    * the control yoke directly in front of the subject\n"
           f"    * the main instrument panel and glareshield beyond the yoke, carrying\n"
           f"      round analogue dial instruments and two small early CRT screens\n"
           f"    * the centre pedestal with the thrust levers and radio panels on the\n"
           f"      subject's {other}, between the two seats\n"
           f"    * the cockpit side window immediately on the subject's {side}\n"
           f"    * the overhead panel of switches and circuit breakers above and slightly\n"
           f"      behind the head")

    pic = (f"The subject: {who}, aged {age}, {build} build, {face}, {hair}{beard},\n"
           f"    {eyes}. A fictional airline {rank} of the early 1980s: {stripes} on navy\n"
           f"    shoulder boards, white shirt, black tie, {cap_desc} worn squarely on the\n"
           f"    head, {extra}.\n"
           f"    An invented person, not resembling any real individual.\n"
           f"\n"
           f"The cockpit of an early-1980s airliner:\n{geo}\n"
           f"    * {light}\n"
           f"\n"
           f"Camera: {view}. {framing}.\n"
           f"    The ENTIRE peaked cap is visible with clear space above it — the top of\n"
           f"    the cap sits about one fifth of the way down from the top edge of the\n"
           f"    frame. Nothing important in the bottom fifth, which is cropped on the card.")

    return FRAME.format(
        headline=(f"an airline {rank}, a {sx} of about {age}, at the controls in the "
                  f"{side.lower()} seat of an airliner cockpit"),
        picture=pic, textrule=(
        "ABSOLUTELY NO TEXT, NUMBERS, LOGOS OR CAPTIONS ANYWHERE IN THE FRAME.\n"
        "A small plain cap badge is fine; no readable lettering of any kind."))


def main():
    d = json.load(open(os.path.join(BUILD, "deck.json")))
    os.makedirs(OUT, exist_ok=True)
    allp = ["# Abacus prompts — one per card\n",
            "Generate the FRAME AND PICTURE only; render.py typesets the real numbers over\n"
            "the top. Expect garbled lettering in the generated table and ignore it.\n"]
    n = 0
    for i, a in enumerate(d["aircraft"], 1):
        t = aircraft_prompt(a, i)
        open(os.path.join(OUT, f"{a['id']}.txt"), "w").write(HEADER.format(cid=a["id"]) + t)
        allp.append(f"\n\n## {a['id']} — {a['type']}\n\n```\n{t}```\n"); n += 1
    for i, p in enumerate(d["captains"], 1):
        t = pilot_prompt(p, i, True)
        open(os.path.join(OUT, f"{p['id']}.txt"), "w").write(HEADER.format(cid=p["id"]) + t)
        allp.append(f"\n\n## {p['id']} — CPT {p['name']}\n\n```\n{t}```\n"); n += 1
    for i, p in enumerate(d["first_officers"], 1):
        t = pilot_prompt(p, i, False)
        open(os.path.join(OUT, f"{p['id']}.txt"), "w").write(HEADER.format(cid=p["id"]) + t)
        allp.append(f"\n\n## {p['id']} — F/O {p['name']}\n\n```\n{t}```\n"); n += 1
    open(os.path.join(OUT, "BACK.txt"), "w").write(BACK_PROMPT)
    open(os.path.join(OUT, "ALL_PROMPTS.md"), "w").write("".join(allp))

    # --- batches of 20, so the art can be worked through in sittings
    items = ([(a["id"], a["type"], aircraft_prompt(a, i))
              for i, a in enumerate(d["aircraft"], 1)]
             + [(p["id"], "CPT " + p["name"], pilot_prompt(p, i, True))
                for i, p in enumerate(d["captains"], 1)]
             + [(p["id"], "F/O " + p["name"], pilot_prompt(p, i, False))
                for i, p in enumerate(d["first_officers"], 1)])
    SIZE = 20
    nb = (len(items) + SIZE - 1) // SIZE
    for b in range(nb):
        chunk = items[b * SIZE:(b + 1) * SIZE]
        head = (f"# Art batch {b+1} of {nb} — {len(chunk)} images\n\n"
                "## Settings — set these once in Abacus, then work down the batch\n\n"
                "| | |\n|---|---|\n"
                "| File format | **PNG** — not JPG, not WebP |\n"
                "| Aspect ratio | **16:9 landscape** (3:2 also works, cropped slightly) |\n"
                "| Output size | 1536 x 1024 px or larger |\n| Card window | 55 x 32 mm aircraft, 55 x 28 mm pilots — the image is cropped to fill, so keep the subject centred |\n"
                "| Save into | `build/print/art/` |\n\n"
                "Save each one under the exact filename in its heading: capital letters, "
                "lowercase `.png`. When the batch is done run `python3 src/checkart.py`.\n\n"
                "## Checklist\n\n"
                + "".join(f"- [ ] `{cid}.png` — {label}\n" for cid, label, _ in chunk)
                + "\n---\n")
        body = "".join(f"\n\n## {cid}.png — {label}\n\n```\n{t}```\n"
                       for cid, label, t in chunk)
        open(os.path.join(OUT, f"batch_{b+1}.md"), "w").write(head + body)
    print(f"wrote {n} prompts to build/prompts/ "
          f"({nb} batch files of up to {SIZE}, plus ALL_PROMPTS.md)")
    print("  remember BACK.png — the shared card back, not in any batch")


if __name__ == "__main__":
    main()
