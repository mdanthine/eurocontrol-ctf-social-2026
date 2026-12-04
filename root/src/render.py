"""
render.py — turn the game (build/game.json, sized by players.py) into everything that goes on paper.

Outputs into build/print/:
  aircraft.html   32 aircraft cards, 63 x 88 mm, art window + typeset stats
  captains.html   32 captain cards
  fos.html        24 first officer cards
  signs.html      32 runway signs (headline panel + detail sheet)
  checklists.html 32 acceptance checklists, thresholds pre-filled per runway
  answer_key.html facilitator answer key
  cheatsheet.html one-page participant glossary
  allcards.html, backs.html, duplex.html, duplex_nolines.html   9-up card sheets

Print to PDF from a browser. Every number is computed from the game file —
nothing here is retyped.
"""
from __future__ import annotations
import re
import sys, os, json, html
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model import CAT_ORDER

BUILD = os.path.join(os.path.dirname(__file__), "..", "build")
OUT = os.path.join(BUILD, "print")
# Where the card images live, and how the HTML in OUT refers to them.
ART_DIR = os.path.join(OUT, "art")
ART_URL = "art"


def game_file():
    """The game being printed: build/game.json, written by players.py for the head count.
    Falls back to the full deck (build/deck.json) when no game has been sized yet."""
    g = os.path.join(BUILD, "game.json")
    return g if os.path.exists(g) else os.path.join(BUILD, "deck.json")
ART_H_AIRCRAFT = 31     # mm — height of the picture window on an aircraft card
BLEED_MM = 3            # mm of printed skirt outside the cut lines, both sides
CUT_W = 0.25            # mm, stroke width of a crop mark
GUIDES = True           # set False for a sheet with no crop marks at all
MARK_GAP_MM, MARK_LEN_MM = 0.8, 3.5   # crop marks sit in the page margin, off the sheet
# 189x264 of cards + 3mm of skirt on every side = 195x270, centred on A4.
SHEET_PAGE_CSS = "@page { size: A4 portrait; margin: 13.5mm 7.5mm; }"
ART_H_PILOT = 31        # mm — pilot picture window (currently the same as the aircraft one)

CAPNAME = {0: "VISUAL", 1: "NON-PRECISION", 2: "CAT I", 3: "CAT II", 4: "CAT IIIB"}

CSS = """
@page { size: A4 portrait; margin: 9mm 10.5mm; }
body { font-family: "Helvetica Neue", Arial, sans-serif; background:#e8e4d9; margin:0; padding:8mm; }
.grid { display:flex; flex-wrap:wrap; gap:0; }
.sheet { position:relative; display:block; width:__SW__mm; height:__SH__mm;
         overflow:visible; background:__NAVY__; box-sizing:border-box;
         page-break-after:always; page-break-inside:avoid; break-inside:avoid; }
.sheet:last-child { page-break-after:auto; }
.cell { position:absolute; width:63mm; height:88mm; overflow:hidden; font-size:6.4pt; }
/* CROP MARKS. Short solid lines in the white margin OUTSIDE the sheet, one in line with
   every 63 x 88 mm trim edge. Nothing is drawn on the cards themselves. */
.cut { position:absolute; z-index:9; }
.cut.v { width:0; border-left:__CUTW__mm solid #000; }
.cut.h { height:0; border-top:__CUTW__mm solid #000; }
.cell > .card, .cell > .bk { display:flex; flex-direction:column; }
@media print {
  body { background:#fff; padding:0; margin:0; }
  .grid { gap:0; }
  .card { margin:0 !important; box-shadow:none; }
}
.card { width:63mm; height:88mm; box-sizing:border-box; background:__CREAM__;
        border:4mm solid __NAVY__; display:flex; flex-direction:column;
        page-break-inside:avoid; overflow:hidden; position:relative;
        }
.card.ac { border-color:__RED__; }
.banner { flex:0 0 4.6mm; background:__RED__; color:#fff; font-weight:800; font-size:7.5pt;
          letter-spacing:.14em; text-align:center; text-transform:uppercase;
          line-height:4.6mm; }
.card.ac .banner { background:__NAVY__; }
.num { position:absolute; top:.8mm; right:.8mm; width:5mm; height:5mm; border-radius:50%;
       background:#fff; color:#111; font-weight:800; font-size:6.5pt; display:flex;
       align-items:center; justify-content:center; border:.25mm solid #111; z-index:3; }
.art { flex:0 0 __ARTAC__mm; min-height:0; overflow:hidden;
       background-color:#cfc9b8; background-size:cover; background-position:center;
       background-repeat:no-repeat; }
.art.ph { display:flex; align-items:center; justify-content:center; color:#6a6250;
          font-size:5.5pt; padding:1mm; }
.art.ph div { text-align:center; line-height:1.5; }
.name { flex:0 0 5.4mm; background:__GOLD__; color:#111; font-weight:800; font-size:7.5pt;
        text-align:center; line-height:5.4mm; white-space:nowrap; overflow:hidden;
        padding:0 1mm; }
.name.long { font-size:6pt; }
.stats { flex:1 1 0; min-height:0; overflow:hidden; display:flex; }
table.st { height:100%; }
table.st { width:100%; border-collapse:collapse; font-size:6.4pt; table-layout:fixed; }
table.st td { padding:1.0mm 1.6mm; border-bottom:.2pt solid #aaa; line-height:1.15;
              overflow:hidden; text-overflow:ellipsis; }
table.st tr:nth-child(odd) { background:#e7e2d2; }
table.st td.k { width:56%; }
table.st td.k i { font-style:normal; opacity:.62; }
table.st td.v { text-align:right; font-weight:800; }
.card.p .art { flex:0 0 __ARTP__mm; background-position:center 22%; }
.card.tagged table.st td { padding:.7mm 1.6mm; font-size:6pt; }
table.st td.nw { white-space:nowrap; }
span.nw { white-space:nowrap; }   /* a type rating is one word and must not break */
.rt { font-size:5.4pt; font-weight:700; }
.tags { position:absolute; left:0; right:0; bottom:0; background:__RED__; color:#fff; font-size:5pt; font-weight:800;
        letter-spacing:.04em; text-transform:uppercase; padding:.6mm 1.4mm;
        line-height:1.25; }
.tags span { display:block; }
.card.t1 .stats { padding-bottom:3.6mm; }
.card.t2 .stats { padding-bottom:5.9mm; }
.sign { width:190mm; border:4px solid __NAVY__; margin-bottom:6mm; page-break-inside:avoid;
        background:#fff; }
.sign h1 { background:__NAVY__; color:#fff; margin:0; padding:3mm; font-size:18pt; }
.head { display:flex; gap:0; border-bottom:3px solid __NAVY__; }
.head div { flex:1; text-align:center; padding:3mm 1mm; border-right:1px solid #ccc; }
.head .k { font-size:8pt; color:#555; letter-spacing:.08em; }
.head .v { font-size:26pt; font-weight:900; line-height:1; white-space:nowrap; }
.head .v .ad { font-size:8pt; font-weight:600; color:#777; margin-top:1.2mm;
               white-space:normal; line-height:1.2; }
.detail { display:flex; }
.detail table { width:50%; border-collapse:collapse; font-size:9pt; }
.detail td { padding:1.5mm 3mm; border-bottom:.4pt solid #ccc; }
.detail td.v { text-align:right; font-weight:700; }
.slot { background:__GOLD__; text-align:center; font-weight:900; padding:2mm;
        font-size:11pt; line-height:1.45; }
.slot .caution { font-size:8.6pt; font-weight:700; display:inline-block; padding-top:.6mm; }
.slot .unable { font-size:8.6pt; font-weight:700; color:__NAVY__; }
.chk { width:190mm; border:2px solid #111; margin-bottom:6mm; page-break-inside:avoid;
       background:#fff; }
.chk h2 { background:#111; color:#fff; margin:0; padding:2mm 3mm; font-size:13pt; }
.chk table { width:100%; border-collapse:collapse; font-size:10pt; }
.chk td { padding:1.32mm 3mm; border-bottom:.4pt solid #bbb; }
.chk td.n { width:8mm; font-weight:800; }
.chk td.box { width:16mm; text-align:center; border-left:1px solid #bbb; }
.key table { border-collapse:collapse; font-size:9pt; width:100%; }
.key td, .key th { border:1px solid #999; padding:1mm 2mm; }
"""


def _full_sheets(n, per=9):
    """Round a card count up to whole sheets, so a part-filled page of backs still
    covers every slot its fronts can land on after the duplex flip."""
    return -(-n // per) * per


def sheet_list(cards, per=9, cols=3, w=63, h=88):
    """Fixed sheets of `per` cards, each placed at an exact offset inside the sheet.
    Inline-block and flex both leave row spacing to the renderer, which is why the
    same file came out 9-up on one engine and 6-up on another."""
    rows = -(-per // cols)
    gw, gh = cols * w, rows * h
    bl = BLEED_MM
    # CENTRE each stroke on its trim line. A border-left paints the whole 0.25mm to the
    # RIGHT of the given position; duplex printing mirrors the back, so that stroke then
    # falls on the other side and every line but the mirror axis sits a stroke-width out.
    # Offsetting by half the stroke makes the sheet symmetric, so front and back agree.
    half = CUT_W / 2
    sw, sh = gw + 2 * bl, gh + 2 * bl          # the sheet, skirt included
    gap, ln = MARK_GAP_MM, MARK_LEN_MM         # marks start this far outside the sheet
    guides = ("".join(f"<div class='cut v' style='left:{bl + x - half}mm;top:{-gap - ln}mm;"
                      f"height:{ln}mm'></div>"
                      f"<div class='cut v' style='left:{bl + x - half}mm;top:{sh + gap}mm;"
                      f"height:{ln}mm'></div>" for x in range(0, gw + 1, w))
              + "".join(f"<div class='cut h' style='top:{bl + y - half}mm;left:{-gap - ln}mm;"
                        f"width:{ln}mm'></div>"
                        f"<div class='cut h' style='top:{bl + y - half}mm;left:{sw + gap}mm;"
                        f"width:{ln}mm'></div>" for y in range(0, gh + 1, h)))
    if not GUIDES:
        guides = ""
    out = []
    for i in range(0, len(cards), per):
        cells = "".join(
            f"<div class='cell' style='left:{bl + (j % cols) * w}mm;"
            f"top:{bl + (j // cols) * h}mm'>{c}</div>"
            for j, c in enumerate(cards[i:i + per]))
        out.append(f"<div class='sheet'>{cells}{guides}</div>")
    return out


# No marks at all (GUIDES=False). The cards themselves no longer carry any outline.
NOLINES_CSS = ".card, .bk { outline:none !important; }"


def _duplex(every):
    """Front and back sheets interleaved, one pair per card sheet."""
    return "".join(x for pair in zip(
        sheet_list(every), sheet_list([back_card()] * _full_sheets(len(every))))
        for x in pair)


def sheets(cards, per=9):
    return "".join(sheet_list(cards, per))


def page(title, body, extra=""):
    css = (CSS.replace("__ARTAC__", str(ART_H_AIRCRAFT))
              .replace("__ARTP__", str(ART_H_PILOT))
              .replace("__BLEED__", str(BLEED_MM))
              .replace("__CUTW__", str(CUT_W))
              .replace("__SW__", str(189 + 2 * BLEED_MM))
              .replace("__SH__", str(264 + 2 * BLEED_MM))
)
    css += extra                       # the extra sheet needs the palette too
    for k, v in palette().items():
        css = css.replace(f"__{k}__", v)
    return (f"<!doctype html><meta charset='utf-8'><title>{title}</title>"
            f"<style>{css}</style><body>{body}</body>")


ART_FOUND = []


def art_window(kind, cid):
    """CSS background rather than <img>: WeasyPrint ignores object-fit and never runs
    the onerror fallback, so an <img> silently letterboxes or disappears. The file is
    checked here, so a missing image prints a visible placeholder instead of a blank."""
    # .png or .jpg: the shareable export ships JPEG art to keep the card PDFs small
    for ext in ("png", "jpg"):
        if os.path.exists(os.path.join(ART_DIR, f"{cid}.{ext}")):
            ART_FOUND.append(cid)
            return (f"<div class='art' style=\"background-image:url('{ART_URL}/{cid}.{ext}')\">"
                    f"</div>")
    return (f"<div class='art ph'><div>ART WINDOW<br><b>{cid}.png</b><br>"
            f"not found in art/</div></div>")


def aircraft_cards(d):
    out = []
    for i, a in enumerate(d["aircraft"], 1):
        tags = []
        if a["min_fuel"]: tags.append("No alternate &middot; needs +1 CAP margin")
        if a["sp"]: tags.append("Single pilot &middot; no F/O &middot; max CAP 2")
        if a["steep"]: tags.append("Steep approach approved")
        rows = [(f"Code letter <i>from span {a['span_m']:.1f} m</i>", a["code"]),
                (f"RFFS cat. <i>length {a['length_m']:.1f} m</i>", a["rffs"]),
                (f"Approach cat. <i>from V<sub>AT</sub> {a['vat_kt']} kt</i>", a["cat"]),
                ("Landing dist D/W/C",
                 f"{a['ldr']['DRY']}/{a['ldr']['WET']}/{a['ldr']['CONTAM']}"),
                ("Crosswind D/W/C", " / ".join(str(x) for x in a["xw"]) + " kt"),
                ("Max tailwind", f"{a['tw_max']} kt"),
                ("Type rating", f"<b>{a['group']}</b>"),
                ("CAP <i>its equipment</i>", f"{a['cap']} &middot; {CAPNAME[a['cap']]}")]
        tr = "".join(f"<tr><td class='k'>{k}</td><td class='v'>{v}</td></tr>"
                     for k, v in rows)
        nm = html.escape(a["type"]).upper()
        out.append(f"<div class='card ac{' tagged t' + str(len(tags)) if tags else ''}'>"
                   f"<div class='num'>{a.get('card_no', i)}</div>"
                   f"<div class='banner'>Aircraft</div>{art_window('ac', a['id'])}"
                   f"<div class='name{' long' if len(nm) > 20 else ''}'>{nm}</div>"
                   f"<div class='stats'><table class='st'>{tr}</table></div>"
                   + (f"<div class='tags'>"
                      + "".join(f"<span>{t}</span>" for t in tags) + "</div>" if tags else "")
                   + "</div>")
    return page("Aircraft cards", sheets(out)), out


def pilot_cards(d, key, label):
    rank = "CPT" if key == "captains" else "F/O"
    out = []
    for i, p in enumerate(d[key], 1):
        rows = [("Age", p["age"]), ("Total hours", f"{p['ht']:,}"),
                ("Hours on type", f"{p['htype']:,}"),
                # A rating is matched as ONE WORD, so it must never break across lines:
                # "B757/" on one line and "B767" on the next reads as two ratings, and
                # "E- JET-E2" reads as neither. nowrap each one and separate with a dot
                # so the boundary between ratings is unmistakable.
                ("Type ratings", "<span class='rt'>"
                 + " &middot; ".join(f"<span class='nw'>{x}</span>" for x in p["ratings"])
                 + "</span>"),
                ("CAP <i>its training</i>", f"{p['cap']} &middot; "
                                 f"<span class='nw'>{CAPNAME[p['cap']]}</span>"),
                ("Approvals", " &middot; ".join(
                    [f"<span class='nw'>{x}</span>" for x in
                     (("steep" if p["steep"] else ""),
                      ("single-pilot" if key == "captains" and p["sp"] else ""))
                     if x]) or "&mdash;"),
                ("Aerodrome", " &middot; ".join(
                    f"<span class='nw'>{x}</span>" for x in p["catc"]) or "&mdash;")]
        tr = "".join(f"<tr><td class='k'>{k}</td><td class='v'>{v}</td></tr>"
                     for k, v in rows)
        tags = []
        if p["low_exp"]: tags.append("Low experience &middot; under 100 h on type")
        if key == "captains" and p["sp"]: tags.append("Single-pilot privileges")
        nm = f"{rank} {html.escape(p['name']).upper()}"
        out.append(f"<div class='card p{' tagged t' + str(len(tags)) if tags else ''}'>"
                   f"<div class='num'>{p.get('card_no', i)}</div>"
                   f"<div class='banner'>{label}</div>{art_window('p', p['id'])}"
                   f"<div class='name{' long' if len(nm) > 20 else ''}'>{nm}</div>"
                   f"<div class='stats'><table class='st'>{tr}</table></div>"
                   + (f"<div class='tags'>"
                      + "".join(f"<span>{t}</span>" for t in tags) + "</div>" if tags else "")
                   + "</div>")
    return page(label, sheets(out)), out


MET_RULES = [
    (r"\b(?:VRB|\d{3})\d{2}(?:G\d{2,3})?KT\b", "wind"),
    (r"\bR\d{2}[LCR]?/[PM]?\d{4}(?:V[PM]?\d{4})?(?:[UDN])?\b", "cap"),
    (r"\b(?:FEW|SCT|BKN|OVC)\d{3}\b|\bVV\d{3}\b|\b(?:SKC|CAVOK|NSC)\b", "cap"),
    (r"\bM?\d{2}/M?\d{2}\b", "temp"),
    (r"(?<![/\d])[-+]?(?:SH|FZ|TS)?(?:RA|SN|DZ|GR|GS|PL|FG|BR|HZ)\b", "surf"),
    (r"(?<![\d/QA])\d{4}(?![/\d])", "cap"),      # bare visibility, not Q1004
]


def metar_html(raw):
    """Wrap each METAR field in a span tinted by the value it drives."""
    spans, taken = [], [False] * len(raw)
    for pat, kind in MET_RULES:
        for m in re.finditer(pat, raw):
            if any(taken[m.start():m.end()]):
                continue
            for i in range(m.start(), m.end()):
                taken[i] = True
            spans.append((m.start(), m.end(), kind))
    out, pos = [], 0
    for a, b, kind in sorted(spans):
        out.append(html.escape(raw[pos:a]))
        out.append(f"<span class='mt {kind}'>{html.escape(raw[a:b])}</span>")
        pos = b
    out.append(html.escape(raw[pos:]))
    return "".join(out)


MET_CSS = """
.mt { padding:0 .6mm; border-radius:.6mm; font-weight:700; }
.mt.wind { background:#d8efe2; color:#1f7a4d; }
.mt.cap  { background:#f7e9c6; color:#9a6b00; }
.mt.surf { background:#d6e7f5; color:#1b5e9e; }
.mt.temp { background:#eddcf2; color:#7a2f8a; }
tr.wind td:first-child { border-left:1.4mm solid #1f7a4d; }
tr.cap  td:first-child { border-left:1.4mm solid #9a6b00; }
tr.surf td:first-child { border-left:1.4mm solid #1b5e9e; }
tr.temp td:first-child { border-left:1.4mm solid #7a2f8a; }
.metkey { font-size:7.5pt; margin-top:1.5mm; }
.metkey span { padding:.3mm 1mm; border-radius:.6mm; margin-right:2mm; font-weight:700; }
"""


def sign_blocks(d):
    """One station sign per runway, as markup blocks in deck order."""
    out = []
    for r in d["runways"]:
        # The header has to carry the WHOLE code rule, because this is the panel people
        # read from across the room. "4F" alone looks like a single value next to a box
        # explicitly labelled MAX CAT, and hides the wake-separation floor in small print
        # at the bottom of the detail table.
        rng = (r["max_code"] if r["min_code"] == r["max_code"]
               else f"{r['min_code']}&ndash;{r['max_code']}")
        add_m = r["tw_pen_m"] + r["hot_m"]
        why = " + ".join(w for w, m in (("tailwind", r["tw_pen_m"]),
                                        ("hot &amp; high", r["hot_m"])) if m)
        head = [("LDA", f"{r['lda_m']} m"
                 + (f"<div class='ad'><span class='nw'>{r['lda_m'] - add_m} m "
                    f"(&minus;{add_m} m)</span><br>after {why}</div>" if add_m else "")),
                ("CODE", rng), ("RFFS", r["rffs"]), ("REQUIRED CAP", r["req_cap"]),
                ("MAX CAT", r["max_cat"])]
        hd = "".join(f"<div><div class='k'>{k}</div><div class='v'>{v}</div></div>" for k, v in head)
        left = [("Runway", f"{r['desig']}  (hdg {r['hdg']:03d})"),
                ("Aerodrome", f"{r['ad_name']} &middot; {r['ad_id']}"),
                ("Elevation", f"{r['elev_ft']:,} ft"),
                ("Runway CAP", f"{r['cap']} &middot; {CAPNAME[r['cap']]}"),
                ("Aerodrome category", r["aerodrome_cat"]),
                ("Steep approach", "REQUIRED" if r["steep"] else "not required"),
                ("Minimum code letter", r["min_code"]
                 + ("  (reserved for larger aircraft)" if r["min_code"] != "A" else "")),
                ("Hot &amp; high", f"<b>YES</b> &middot; +{r['hot_m']} m landing distance"
                 if r["hot_m"]
                 else "no &middot; no correction")]
        right = [("", "METAR", f"<span style='font-family:monospace;font-size:8pt'>"
                                f"{metar_html(r['metar'])}</span>"),
                 ("surf", "Surface", f"<b>{r['surface']}</b>"),
                 ("temp", "Temperature band", f"<b>{r['temp']}</b>"
                  + (f" &middot; hot &amp; high +{r['hot_m']} m" if r["hot_m"] else "")),
                 ("cap", "REQUIRED CAP", f"<b>{r['req_cap']}</b> &middot; {CAPNAME[r['req_cap']]}"),
                 ("wind", "CROSSWIND on this runway", f"<b>{r['xw']} kt</b>"),
                 ("wind", "TAILWIND on this runway", f"<b>{r['tw']} kt</b>"),
                 ("", "Landing distance to ADD",
                  f"<b>+{r['tw_pen_m'] + r['hot_m']} m</b>"
                  f" (tailwind {r['tw_pen_m']}, hot &amp; high {r['hot_m']})")]
        lt = "".join(f"<tr><td>{k}</td><td class='v'>{v}</td></tr>" for k, v in left)
        rt = "".join(f"<tr class='{c}'><td>{k}</td><td class='v'>{v}</td></tr>"
                     for c, k, v in right)
        rt += ("<tr class='mk'><td colspan=2><div class='metkey'>"
               "<span class='mt wind'>wind</span><span class='mt cap'>visibility, RVR, cloud"
               "</span><span class='mt surf'>precipitation</span>"
               "<span class='mt temp'>temperature</span>"
               "</div></td></tr>")
        out.append(f"<div class='sign'><h1>{r['ad_name']} &middot; {r['ad_id']} &middot; "
                   f"RUNWAY {r['desig']}</h1><div class='head'>{hd}</div>"
                   f"<div class='detail'><table>{lt}</table><table>{rt}</table></div>"
                   f"<div class='slot'>&#9658; THIS RUNWAY ACCEPTS ONE AIRCRAFT &#9668;</div></div>")
    return out


def signs(d):
    return page("Station signs", "".join(sign_blocks(d)), MET_CSS)


def checklists(d):
    """The gate. It must stay fast — a holder with no aviation background runs it under
    social pressure — so every threshold is pre-filled. What it adds is the WHY: each
    line names the term in full and says which card the number comes from, so a holder
    who runs it five times has learned the vocabulary by the end."""
    out = []
    for r in d["runways"]:
        add = r["tw_pen_m"] + r["hot_m"]
        surf_word = {"DRY": "DRY", "WET": "WET",
                     "CONTAM": "CONTAMINATED"}[r["surface"]]
        surf_col = {"DRY": "FIRST", "WET": "SECOND", "CONTAM": "THIRD"}[r["surface"]]
        # Only name letters some aircraft in this deck actually carries. Listing
        # "UNABLE E" when no aircraft is category E teaches a rule that never applies.
        live_code = sorted({a["code"] for a in d["aircraft"]})
        live_cat = sorted({a["cat"] for a in d["aircraft"]})
        # A threshold that no card in the deck can fail is not a check. Printing one
        # invites a holder to hunt for a failure that cannot exist, which costs time
        # at the desk and teaches nothing.
        _si = {"DRY": 0, "WET": 1, "CONTAM": 2}[r["surface"]]
        max_rffs = max(a["rffs"] for a in d["aircraft"])
        min_xw = min(a["xw"][_si] for a in d["aircraft"])
        min_tw = min(a["tw_max"] for a in d["aircraft"])
        rffs_live = r["rffs"] < max_rffs
        xw_live = r["xw"] > min_xw
        tw_live = r["tw"] > min_tw
        toobig = [c for c in live_code if c > r["max_code"]]
        toosmall = [c for c in live_code if c < r["min_code"]]
        badcat = [c for c in live_cat
                  if CAT_ORDER.index(c) > CAT_ORDER.index(r["max_cat"])]
        # Wording follows ICAO Doc 9432 practice: short declaratives, one idea each,
        # the standard words UNABLE / CLEARED / CHECKED / AFFIRM / NEGATIVE, and no
        # idiom, contraction or figure of speech that a second-language reader must
        # unpack under time pressure.
        rows = [
            ("CODE LETTER",
             "<i>ICAO aerodrome reference code letter, A to F, set by WINGSPAN. A is "
             "smallest. F is largest.</i> Read <b>Code letter</b> on "
             "the aircraft card. "
             + (f"Accept <b>{r['min_code']} only</b>. "
                if r["min_code"] == r["max_code"]
                else f"Accept <b>{r['min_code']} to {r['max_code']}</b>. ")
             + (f"<b>UNABLE {', '.join(toobig)}</b> &mdash; too wide for this runway. "
                if toobig else "No aircraft is too wide for this runway. ")
             + (f"<b>UNABLE {', '.join(toosmall)}</b> &mdash; this runway has a minimum "
                f"code letter and is reserved for larger aircraft."
                if toosmall else "There is no lower limit.")),
            ("RFFS CATEGORY",
             "<i>Rescue and Fire Fighting Service. The fire cover this aerodrome holds. "
             "The category an aircraft requires is set by its LENGTH and fuselage width. "
             "Wingspan is not used.</i> This aerodrome provides category "
             f"<b>{r['rffs']}</b>. Read <b>RFFS cat.</b> on the aircraft card. "
             + (f"<b>UNABLE if the card figure is more than {r['rffs']}.</b>"
                if rffs_live else
                "No aircraft in this exercise exceeds that. NO RESTRICTION. CHECKED.")),
            ("APPROACH CATEGORY",
             "<i>A speed band, A to D, set by threshold speed V<sub>AT</sub>. A is "
             "slowest. D is fastest. A faster aircraft requires more room to manoeuvre, "
             "so every approach publishes a maximum.</i> This runway accepts up to "
             f"<b>{r['max_cat']}</b>. Read <b>Approach cat.</b> on the aircraft card. "
             + (f"<b>UNABLE {', '.join(badcat)}</b>." if badcat
                else "All categories are accepted.")),
            ("STEEP APPROACH",
             ("<i>The approach path to this runway is steeper than the standard 3 "
              "degrees. It requires an approved aircraft and trained pilots.</i> "
              "The aircraft card must show <b>Steep approach approved</b>. <b>Every</b> "
              "pilot card must show <b>steep</b> under Approvals. <b>UNABLE</b> if any "
              "one of them does not."
              if r["steep"] else
              "<i>Not required. This runway has the standard 3 degree approach "
              "path.</i> NO RESTRICTION. CHECKED.")),
            ("CAP INTERLOCK",
             "<i>CAP says how bad the weather may be before you cannot land: <b>0</b> "
             "visual, <b>1</b> non-precision, <b>2</b> CAT I, <b>3</b> CAT II, <b>4</b> "
             "autoland. It needs equipment in the aircraft, equipment on the ground and "
             "trained pilots, so each carries a CAP.</i> Read the <b>CAP</b> row on the "
             "aircraft card, the captain's and the first officer's, and take this runway "
             f"as <b>{r['cap']}</b>. <b>The LOWEST is what this flight can do.</b> The "
             f"cloud base and visibility in the METAR above are what make <b>REQUIRED "
             f"CAP {r['req_cap']}</b> today. <b>UNABLE if the lowest is less than "
             f"{r['req_cap']}.</b> One exception: <b>NO ALTERNATE</b> on the aircraft "
             f"card means nowhere to divert, so it needs <b>{r['req_cap'] + 1}</b>."),
            ("CROSSWIND",
             (f"<i>The component of the wind across the runway. Resolved on the sign: "
              f"<b>{r['xw']} kt</b>.</i> The surface is <b>{r['surface']}</b>. Read the "
              f"<b>{surf_col}</b> of the three crosswind figures on the aircraft card. "
              f"The three run DRY, WET, CONTAMINATED, in that order. "
              + (f"<b>UNABLE if the card figure is less than {r['xw']}.</b> "
                 f"<b>{r['xw']} exactly is acceptable.</b>" if xw_live else
                 "Every aircraft in this exercise is cleared for that much. "
                 "NO RESTRICTION. CHECKED.")
              if r["xw"] else
              "<i>The wind is aligned with this runway. There is no crosswind "
              "component.</i> NO RESTRICTION. CHECKED.")),
            ("TAILWIND",
             (f"<i>The component of the wind from behind. It increases groundspeed at "
              f"touchdown and lengthens the landing roll. Most types are certified to 10 "
              f"or 15 kt only. This runway has <b>{r['tw']} kt</b>.</i> "
              + ("Read <b>Max tailwind</b> on the aircraft card. <b>UNABLE if Max "
                 f"tailwind is less than {r['tw']}.</b> <b>{r['tw']} exactly is "
                 "acceptable.</b>" if tw_live else
                 "Every aircraft in this exercise is certified for that much, so "
                 "nothing fails here &mdash; but item 8 still adds its penalty to the "
                 "landing distance. NO RESTRICTION. CHECKED.")
              if r["tw"] else
              "<i>The wind has no component from behind on this runway.</i> "
              "NO RESTRICTION. CHECKED.")),
            ("LANDING DISTANCE",
             ("<i>LDA is Landing Distance Available. The usable runway length. "
              f"<b>{r['lda_m']} m</b> on this runway, shown on the sign.</i> Read the "
              f"<b>{surf_col}</b> of the three landing distance figures on the aircraft "
              f"card, which is the {surf_word} figure"
              + ((f". Then <b>ADD {add} m</b>"
                  + (" for the tailwind" if r["tw_pen_m"] and not r["hot_m"] else "")
                  + (" for hot and high, where thin air raises groundspeed"
                     if r["hot_m"] and not r["tw_pen_m"] else "")
                  + (f": {r['tw_pen_m']} m for the tailwind and {r['hot_m']} m for hot "
                     "and high, where thin air raises groundspeed"
                     if r["tw_pen_m"] and r["hot_m"] else "")
                  + f". <b>UNABLE if the total is more than {r['lda_m']} m.</b> "
                    f"<b>{r['lda_m']} m exactly is acceptable.</b>") if add else
                 ". Nothing is added on this runway. "
                 f"<b>UNABLE if the figure is more than {r['lda_m']} m.</b> "
                 f"<b>{r['lda_m']} m exactly is acceptable.</b>"))),
            ("TYPE RATING",
             "<i>The licence endorsement that permits a pilot to fly this aircraft. "
             "In this game each rating is ONE WORD. A320 and A321 are different "
             "ratings. B737NG and B737-900 are different ratings. E-JET and E-JET-E2 "
             "are different ratings.</i> The aircraft card states its rating under "
             "<b>Type rating</b>. <b>Every</b> pilot on board must show the <b>same "
             "word</b> under <b>Type ratings</b>. <b>UNABLE</b> if any one does not."),
            ("CREW PAIRING",
             "<i>Which pilots may legally fly together. Read the aircraft card first, "
             "then apply one rule or the other. Never both.</i><br>"
             "<b>Aircraft card shows Single pilot:</b> captain only, no first officer. "
             "The captain must show <b>single-pilot</b> under Approvals and must not "
             "show LOW EXP.<br>"
             "<b>Aircraft card does not show Single pilot:</b> one captain and one "
             "first officer. <b>UNABLE only if BOTH</b> show LOW EXP. "
             "<b>One LOW EXP pilot is acceptable.</b>"),
            ("AERODROME COMPETENCE",
             "<i>Some aerodromes are demanding enough, through terrain or procedures, "
             "that crews must be briefed on them before operating there.</i> "
             + ("This aerodrome is <b>category A</b>. No briefing is required. "
                "NO RESTRICTION. CHECKED." if r["aerodrome_cat"] == "A"
                else f"This aerodrome is <b>category {r['aerodrome_cat']}</b>. "
                     f"<b>Every</b> pilot must list <b>{r['ad_id']}</b> under "
                     f"<b>Aerodrome</b>. <b>UNABLE</b> if any one does not.")),
            ("LOW EXPERIENCE",
             "<i>LOW EXP states under 100 hours on this type.</i> "
             + ("This aerodrome is <b>category C</b>, the most demanding. <b>UNABLE</b> "
                "if either pilot shows LOW EXP." if r["aerodrome_cat"] == "C"
                else (f"REQUIRED CAP on this runway is <b>{r['req_cap']}</b>, which is "
                      "CAT II conditions or worse. <b>UNABLE</b> if either pilot shows "
                      "LOW EXP." if r["req_cap"] >= 3
                      else "NO RESTRICTION. CHECKED."))),
        ]
        tr = "".join(f"<tr><td class='n'>{i}</td><td><b>{k}</b> &mdash; {t}</td>"
                     f"<td class='box'>&#9744;</td></tr>"
                     for i, (k, t) in enumerate(rows, 1))
        out.append(
            f"<div class='chk'><h2>ACCEPTANCE CHECKLIST &mdash; {r['ad_id']} "
            f"RUNWAY {r['desig']} &nbsp;({r['id']})</h2>"
            f"<div class='chkmet'><span style='font-family:monospace'>"
            f"{metar_html(r['metar'])}</span>"
            f"<div class='metkey'><span class='mt wind'>wind &rarr; checks 6, 7 and 8</span>"
            f"<span class='mt cap'>visibility, RVR, cloud &rarr; checks 5 and 12</span>"
            f"<span class='mt surf'>precipitation &rarr; checks 6 and 8</span>"
            f"<span class='mt temp'>temperature &rarr; check 8</span></div></div>"
            f"<table>{tr}</table>"
            f"<div class='slot'>ALL ITEMS CHECKED &rarr; <b>CLEARED TO LAND</b>. "
            f"<br>"
            f"<span class='caution'>CAUTION &mdash; THIS RUNWAY IS NOW CLOSED. "
            f"ANOTHER AIRCRAFT MAY NEED IT MORE THAN YOU DO.</span></div></div>")
    return page("Acceptance checklists", "".join(out),
                MET_CSS + ".chkmet { padding:2mm 3mm; border-bottom:.4mm solid #999; }")


def _scale(values, ok, na=lambda v: False):
    """A row of chips: accepted values green, failing ones struck through, and values
    that cannot occur here (na) drawn as empty outlines."""
    return "<span class='sc'>" + "".join(
        f"<span class='ch {'z' if na(v) else 'y' if ok(v) else 'x'}'>{v}</span>"
        for v in values) + "</span>"


def _surf(surface):
    """The three surface columns of the aircraft card, the one to read highlighted."""
    return "<span class='sf'>" + "".join(
        f"<span class='{'on' if k == surface else ''}'>{lab}</span>"
        for k, lab in (("DRY", "DRY"), ("WET", "WET"), ("CONTAM", "CONTAM"))) + "</span>"


def checklist_blocks(d):
    """The short acceptance checklist: one line per check and this runway's limits drawn
    as scales. Vocabulary is on the cheatsheet; the crew rules are spelt out because the
    cheatsheet does not carry them."""
    out = []
    for r in d["runways"]:
        add = r["tw_pen_m"] + r["hot_m"]
        lo, hi = CODE_LETTERS.index(r["min_code"]), CODE_LETTERS.index(r["max_code"])
        cap_need = r["req_cap"]
        if r["aerodrome_cat"] == "C" or cap_need >= 3:
            lowexp = ("<span class='tag no'>NOT ALLOWED</span> no pilot may show LOW EXP"
                      + (f" (required CAP {cap_need})" if cap_need >= 3 else
                         " (category C aerodrome)"))
        else:
            lowexp = "<span class='tag ok'>ALLOWED</span> LOW EXP pilots may land here"
        if r["aerodrome_cat"] in ("B", "C"):
            comp = (f"<span class='tag no'>CATEGORY {r['aerodrome_cat']}</span> every pilot "
                    f"must list <b>{r['ad_id']}</b> under Aerodrome")
        else:
            comp = ("<span class='tag ok'>CATEGORY A</span> no briefing needed: any crew "
                    "may land")
        rows = [
            ("Code letter", _scale(CODE_LETTERS, lambda v: lo <= CODE_LETTERS.index(v) <= hi)),
            ("RFFS category", _scale(range(1, 11), lambda v: v <= r["rffs"])
             + " <span class='nt'>RFFS on the aircraft card</span>"),
            ("Approach category", _scale("ABCD", lambda v: v <= r["max_cat"])),
            ("Steep approach",
             "<span class='tag no'>REQUIRED</span> aircraft approved and every pilot "
             "shows <b>steep</b>" if r["steep"] else "<span class='tag ok'>NOT REQUIRED</span>"),
            ("CAP", _scale(range(0, 5), lambda v: v >= cap_need, lambda v: v > r["cap"])
             + f"<div class='nt2'><b>Lowest</b> CAP of aircraft, captain and F/O (and this "
               f"runway: <b>{r['cap']}</b>) must be green.<br>"
             + (f"<b>NO ALTERNATE</b> aircraft: {cap_need + 1} or more."
                if cap_need + 1 <= r["cap"] else
                "<b>NO ALTERNATE</b> aircraft cannot land here.")
             + "</div>"),
            ("Crosswind", f"{_surf(r['surface'])} aircraft's crosswind limit "
             f"<span class='big'>&ge; {r['xw']} kt</span>"
             if r["xw"] else "<span class='tag ok'>NONE</span>"),
            ("Tailwind", f"Max tailwind <span class='big'>&ge; {r['tw']} kt</span>"
             if r["tw"] else "<span class='tag ok'>NONE</span>"),
            ("Landing distance", f"{_surf(r['surface'])} aircraft's landing distance"
             + (f" <b>+ {add} m</b>" if add else "")
             + f" <span class='big'>&le; {r['lda_m']} m</span>"),
            ("Type rating", "every pilot lists the aircraft's type rating"),
            ("Crew pairing", "<b>2 pilots:</b> not both LOW EXP &middot; <b>1 pilot:</b> "
             "captain with <b>single-pilot</b> privileges, not LOW EXP"),
            ("Aerodrome competence", comp),
            ("Low experience", lowexp),
        ]
        grp = {1: "AIRCRAFT CARD <span>(checks 4 and 5 also need the pilot cards)</span>",
               9: "PILOT CARDS"}
        tr = "".join((f"<tr class='gh'><td colspan=4>{grp[i]}</td></tr>" if i in grp else "")
                     + f"<tr><td class='n'>{i}</td><td class='c'>{k}</td><td>{v}</td>"
                     f"<td class='box'>&#9744;</td></tr>"
                     for i, (k, v) in enumerate(rows, 1))
        out.append(
            f"<div class='qc'><h2>{r['ad_name']} &middot; {r['ad_id']} &middot; RUNWAY "
            f"{r['desig']}</h2><table>{tr}</table>"
            f"<div class='go'><b>CLEARED TO LAND</b></div></div>")
    return out


def checklists_simple(d):
    return page("Acceptance checklists (short)", "".join(checklist_blocks(d)), QC_CSS)


def stations(d):
    """One A4 page per runway: its sign on top, its short checklist below."""
    pages = "".join(f"<div class='station'>{s}{c}</div>"
                    for s, c in zip(sign_blocks(d), checklist_blocks(d)))
    return page("Runway stations", pages, MET_CSS + QC_CSS + STATION_CSS)


STATION_CSS = """
.station { page-break-after:always; break-after:page; }
.station:last-child { page-break-after:auto; break-after:auto; }
.station .sign { margin-bottom:5mm; }
.station .qc { margin-bottom:0; }
.station .sign .head div { padding-top:2mm; padding-bottom:2mm; }
.station .sign .detail td { padding-top:1.1mm; padding-bottom:1.1mm; }
.station .sign .slot { padding:1.4mm; }
.station .qc h2 { display:none; }            /* the sign right above names the runway */
"""


CODE_LETTERS = "ABCDEF"
QC_CSS = """
.qc { width:190mm; border:2px solid #111; margin:0 0 5mm 0; page-break-inside:avoid;
      background:#fff; }
.qc h2 { background:#111; color:#fff; margin:0; padding:2mm 3mm; font-size:13pt; }
.qc table { width:100%; border-collapse:collapse; font-size:10.5pt; }
.qc td { padding:1.15mm 2.5mm; border-bottom:.4pt solid #bbb; vertical-align:middle; }
.qc td.n { width:6mm; font-weight:800; }
.qc td.c { width:40mm; font-weight:700; }
.qc td.box { width:11mm; text-align:center; font-size:15pt; border-left:1px solid #bbb; }
.qc .sc { white-space:nowrap; }
.qc .ch { display:inline-block; min-width:5.6mm; text-align:center; font-weight:800;
          margin-right:.6mm; padding:.25mm 0; border-radius:.8mm; font-size:9.5pt; }
.qc .ch.y { background:#2e7d32; color:#fff; }
.qc .ch.x { background:#e6e6e6; color:#9a9a9a; text-decoration:line-through; }
.qc .sf span { display:inline-block; padding:.25mm 1.3mm; margin-right:.5mm; font-size:8pt;
               border:.3mm solid #bbb; color:#9a9a9a; border-radius:.8mm; }
.qc .sf span.on { background:#1b5e9e; border-color:#1b5e9e; color:#fff; font-weight:800; }
.qc .big { font-weight:800; font-size:11.5pt; }
.qc .nt { font-size:8.5pt; color:#444; }
.qc .nt2 { font-size:9pt; color:#222; margin-top:.8mm; line-height:1.25; }
.qc tr.gh td { background:#e9e9e9; font-size:8pt; font-weight:800; letter-spacing:.12em;
               padding:.7mm 2.5mm; border-bottom:.6pt solid #111; }
.qc tr.gh td span { font-weight:400; letter-spacing:0; }
.qc .tag { display:inline-block; font-weight:800; font-size:8.5pt; padding:.3mm 1.6mm;
           border-radius:.8mm; margin-right:1.2mm; color:#fff; }
.qc .tag.ok { background:#2e7d32; }
.qc .tag.no { background:#b3202b; }
.qc .go { background:__GOLD__; text-align:center; padding:2mm; font-size:10.5pt; }
.qc .ch.z { background:#fff; color:#bbb; border:.3mm dashed #ccc; padding:0; }
"""


def answer_key(d):
    """Two tables in the same order (by aircraft badge): the IDs alone, for the clerk to
    check a filing at a glance, then the same flights by name."""
    ac = {a["id"]: a for a in d["aircraft"]}
    rw = {r["id"]: r for r in d["runways"]}
    cp = {p["id"]: p for p in d["captains"]}
    fo = {p["id"]: p for p in d["first_officers"]}
    no = lambda x: x.get("card_no", "?")
    sol = sorted(d["solution"], key=lambda x: no(ac[x["aircraft"]]))
    ids, names = [], []
    for k, s in enumerate(sol, 1):
        a, r, c = ac[s["aircraft"]], rw[s["runway"]], cp[s["captain"]]
        f = fo.get(s["first_officer"])
        ids.append(f"<tr><td class='i'>{k}</td><td class='n'>{no(a)}</td>"
                   f"<td class='n'>{r['id']}</td><td>{r['ad_id']} {r['desig']}</td>"
                   f"<td class='n'>{no(c)}</td>"
                   f"<td class='n'>{no(f) if f else '&mdash;'}</td></tr>")
        names.append(f"<tr><td class='i'>{k}</td><td>{a['type']}</td>"
                     f"<td>{r['ad_name']} &middot; runway {r['desig']}</td>"
                     f"<td>{c['name']}</td>"
                     f"<td>{f['name'] if f else '<i>single pilot</i>'}</td></tr>")
    return page("ANSWER KEY",
                "<div class='key'><h1>ANSWER KEY &mdash; FACILITATORS ONLY</h1>"
                "<p class='lead'>Badge numbers are the ones printed on the cards; they are "
                "scrambled on purpose. The runway ID (R01, R02&hellip;) is the internal runway "
                "number. Both tables list the same flights in the same order.</p>"
                "<h2>1 &middot; IDs</h2>"
                "<table><tr><th></th><th>Aircraft</th><th>Runway ID</th><th>Runway</th>"
                "<th>Captain</th><th>First officer</th></tr>"
                f"{''.join(ids)}</table>"
                "<h2 class='pb'>2 &middot; Names</h2>"
                "<table><tr><th></th><th>Aircraft</th><th>Runway</th><th>Captain</th>"
                "<th>First officer</th></tr>"
                f"{''.join(names)}</table></div>", KEY_CSS)


KEY_CSS = """
.key .n { font-weight:800; text-align:center; }
.key .i { width:7mm; color:#777; text-align:right; }
.key h2 { font-size:11pt; margin:4mm 0 1.5mm; color:#13263f; }
.key h2.pb { page-break-before:always; }
.key .lead { font-size:8.5pt; margin:0 0 3mm 0; }
.key table { border-collapse:collapse; width:100%; font-size:8.5pt; }
.key td, .key th { border-bottom:.4pt solid #bbb; padding:1.2mm 2mm; text-align:left; }
.key th { background:#13263f; color:#fff; }
"""


ROSE = """<svg viewBox="0 0 200 200" xmlns="http://www.w3.org/2000/svg">
<g transform="translate(100,100)">
<circle r="92" fill="none" stroke="#e8b93b" stroke-width="1.2"/>
<circle r="86" fill="none" stroke="#e8b93b" stroke-width=".6"/>
%s
%s
<circle r="62" fill="none" stroke="#e8b93b" stroke-width=".6"/>
<circle r="7" fill="none" stroke="#e8b93b" stroke-width="1.2"/>
</g></svg>"""


def _rose():
    """Eight-point aeronautical wind rose, drawn as vector so it prints crisp."""
    pts = []
    for i in range(8):
        a = i * 45
        col = "#f4f0e4" if i % 2 == 0 else "#b3202b"
        pts.append(f'<g transform="rotate({a})">'
                   f'<path d="M0,-62 L9,0 L0,8 Z" fill="{col}" stroke="#e8b93b" stroke-width=".5"/>'
                   f'<path d="M0,-62 L-9,0 L0,8 Z" fill="#123a6b" stroke="#e8b93b" stroke-width=".5"/>'
                   f'</g>')
    for i in range(8):
        a = i * 45 + 22.5
        pts.append(f'<g transform="rotate({a})">'
                   f'<path d="M0,-40 L5,0 L0,5 Z" fill="#e8b93b" opacity=".55"/>'
                   f'<path d="M0,-40 L-5,0 L0,5 Z" fill="#e8b93b" opacity=".3"/></g>')
    ticks = []
    for d in range(0, 360, 10):
        ln = 7 if d % 30 == 0 else 3.5
        ticks.append(f'<g transform="rotate({d})">'
                     f'<line x1="0" y1="-86" x2="0" y2="{-86 + ln}" '
                     f'stroke="#e8b93b" stroke-width=".8"/></g>')
    return ROSE % ("".join(ticks), "".join(pts))


BACK_CSS = """
.bk { width:63mm; height:88mm; box-sizing:border-box; background:#123a6b; color:#e8b93b;
      display:flex; flex-direction:column; align-items:center; justify-content:space-between;
      page-break-inside:avoid; position:relative; overflow:hidden;
      }
.bk .top { font-size:11pt; font-weight:800; letter-spacing:.22em; margin-top:5.5mm; }
.bk .bot { font-size:8.5pt; font-weight:700; letter-spacing:.18em; margin-bottom:5.5mm;
           text-align:center; line-height:1.5; }
.bk .bot { font-size:9pt; }
.bk .mid { width:53mm; height:53mm; display:flex; align-items:center;
           justify-content:center; }
.bk .mid svg { width:100%; height:100%; }
.bk .medal { width:100%; height:100%; background-size:contain;
             background-position:center; background-repeat:no-repeat; }
.bk .rule { position:absolute; left:3mm; right:3mm; height:.3mm; background:#b3202b; }
.bk .r1 { top:12mm; } .bk .r2 { bottom:12mm; }
"""


def palette():
    """Take the card colours from BACK.png when it is present, so the fronts match the
    back exactly. Each colour is the most common well-saturated pixel in its hue band —
    quantising first merges the small red areas into the navy and yields mud."""
    out = {"NAVY": "#123a6b", "RED": "#b3202b", "GOLD": "#e8b93b", "CREAM": "#f4f0e4"}
    f = os.path.join(ART_DIR, "BACK.png")
    if not os.path.exists(f):
        return out
    try:
        import colorsys
        from collections import Counter
        from PIL import Image
        im = Image.open(f).convert("RGB").resize((240, 240))
        bands = {"NAVY": (190, 250, 0.25, 0.08), "GOLD": (25, 55, 0.40, 0.45),
                 "RED": (340, 20, 0.40, 0.25)}
        hits = {k: Counter() for k in bands}
        for r, g, b in im.getdata():
            h, sat, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            deg, key = h * 360, None
            for k, (lo, hi, smin, vmin) in bands.items():
                inband = (lo <= deg <= hi) if lo < hi else (deg >= lo or deg <= hi)
                if inband and sat >= smin and v >= vmin:
                    key = k
                    break
            if key:
                hits[key][(r // 8 * 8, g // 8 * 8, b // 8 * 8)] += 1
        for k, c in hits.items():
            if c:
                r, g, b = c.most_common(1)[0][0]
                out[k] = f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        pass
    return out


def corner_colour(path):
    """Top-left pixel of the artwork, so the card field matches it exactly and the
    medallion does not sit in a visible box."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            r, g, b = im.convert("RGB").getpixel((2, 2))
        return f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        return None


def back_card(title="EATM-CERT", sub="AVIATION CTF 2026"):
    """One card back as markup. card_backs() repeats it; duplex interleaves it."""
    back_png = os.path.join(ART_DIR, "BACK.png")
    field = "#123a6b"
    if os.path.exists(back_png):
        art = f"<div class='medal' style=\"background-image:url('{ART_URL}/BACK.png')\"></div>"
        field = corner_colour(back_png) or field   # kill the seam around the medallion
    else:
        art = _rose()
    return (f"<div class='bk' style='background:{field}'><div class='rule r1'></div>"
            f"<div class='rule r2'></div><div class='top'>{title}</div>"
            f"<div class='mid'>{art}</div><div class='bot'>{sub}</div></div>")


def card_backs(n, **kw):
    """One back per card, same grid as the fronts."""
    return page("Card backs", sheets([back_card(**kw)] * n), BACK_CSS + SHEET_PAGE_CSS)


CHEAT_CSS = """
@page { size: A4 portrait; margin: 9mm; }
.cs { width:192mm; font-size:6.9pt; line-height:1.17; color:#1a1a1a; }
.cs .hd { display:flex; align-items:center; background:__NAVY__; color:__GOLD__;
          padding:2.5mm 4mm; margin-bottom:2.5mm; }
.cs .hd .medal { width:19mm; height:19mm; flex:0 0 19mm; margin-right:4mm;
                 background-size:contain; background-position:center;
                 background-repeat:no-repeat; }
.cs .hd h1 { margin:0; font-size:15pt; letter-spacing:.06em; }
.cs .hd .sub { font-size:7.5pt; letter-spacing:.22em; color:#fff; margin-top:1mm; }
.cs .task { background:__GOLD__; padding:2.2mm 3mm 2mm; margin-bottom:2.2mm; }
.cs .tl { font-size:10pt; font-weight:800; letter-spacing:.16em; color:__NAVY__;
          margin-bottom:1.2mm; }
.cs .tb { font-size:8.2pt; line-height:1.32; margin-bottom:1.8mm; }
.cs .tw { font-size:8pt; font-weight:700; font-style:italic;
          margin-top:1.8mm; text-align:center; }
.cs .steps { display:flex; gap:3mm; }
.cs .st { flex:1 1 0; font-size:7.0pt; line-height:1.28; background:rgba(255,255,255,.45);
          padding:1.8mm 2mm; position:relative; }
.cs .st span { display:inline-block; width:4.4mm; height:4.4mm; border-radius:50%;
               background:__NAVY__; color:__GOLD__; font-weight:800; text-align:center;
               line-height:4.4mm; margin-right:1.4mm; font-size:6.6pt; }
.cs .note { font-size:6.6pt; line-height:1.25; margin-top:1mm; opacity:.85; }
.cs .cols { display:flex; gap:3mm; margin-bottom:1.2mm; }
.cs .col { flex:1 1 0; }
.cs h2 { background:__RED__; color:#fff; font-size:7.8pt; margin:0 0 1.1mm 0;
         padding:.8mm 2mm; letter-spacing:.12em; text-transform:uppercase; }
.cs table { width:100%; border-collapse:collapse; }
.cs td { padding:0.62mm 1.3mm; border-bottom:.2pt solid #bbb; vertical-align:top; }
.cs .gl td.t { width:16mm; }
.cs .sw td.t { width:19mm; }
.cs .wide { flex:1.9 1 0; }
.cs td.t { width:23mm; font-weight:800; color:__NAVY__; }
.cs tr:nth-child(odd) { background:#efeadb; }
.cs ol { margin:0; padding-left:4.5mm; }
.cs ol li { margin-bottom:1.1mm; }
.cs .box { border:.4mm solid __NAVY__; padding:2mm; margin-bottom:3mm; }
.cs .metar { font-family:monospace; font-size:6.1pt; background:__NAVY__; color:#fff;
             padding:1mm 2mm; margin-bottom:1mm; }
.cs .ft { margin-top:3mm; background:__NAVY__; color:#fff; padding:2mm 4mm; font-size:6.8pt; }
.cs .ft b { color:__GOLD__; }
.cs .warn { color:__RED__; font-weight:800; }
"""


def cheatsheet():
    """One page, handed to every participant. The station sheets carry the rules; this
    explains what the words mean, for the half of the room that has never seen a METAR."""
    f = os.path.join(ART_DIR, "BACK.png")
    medal = (f"<div class='medal' style=\"background-image:url('{ART_URL}/BACK.png')\"></div>"
             if os.path.exists(f) else f"<div class='medal'>{_rose()}</div>")

    gloss = [
        ("LDA", "<b>Landing Distance Available.</b> The usable length of runway, in metres, "
                "printed in large type on every runway sign."),
        ("Landing distance", "What the aircraft needs against the LDA. Three figures per "
                             "type: dry / wet / contaminated."),
        ("DRY / WET / CONTAM", "Reported surface state. <b>Contaminated</b> = snow, slush or ice. Wet "
                               "adds about 15% to the distance required, contaminated about 40%. "
                               "Both reduce the crosswind limit."),
        ("CODE<br>e.g. <b>C&ndash;F</b>",
         "The range of ICAO code letters (set by wingspan) this runway accepts. <b>Your "
         "card already shows your letter. You do not calculate it.</b> Your letter must "
         "fall inside the range: above it you are too wide, below it the runway has a "
         "minimum code letter and is reserved for larger aircraft."),
        ("RFFS 1&ndash;10", "<b>Rescue and Fire Fighting Service</b> &mdash; the fire cover an aerodrome "
                            "keeps on station. Set by aircraft length and fuselage width. The "
                            "aerodrome's category must meet or exceed the aircraft's."),
        ("Approach cat A&ndash;D", "<b>Approach category</b>, a speed band set by V<sub>AT</sub>: "
                                   "<b>A</b> under 91 kt, <b>B</b> 91&ndash;120, <b>C</b> "
                                   "121&ndash;140, <b>D</b> 141&ndash;165. Every approach "
                                   "publishes the fastest category it accepts."),
        ("V<sub>AT</sub>", "<b>Velocity AT threshold</b> &mdash; the speed the aircraft crosses the "
                           "threshold at 50 ft, 1.3 &times; its landing stall speed. Printed on the "
                           "aircraft card beside the approach category it produces."),
        ("CAP 0&ndash;4", "<b>Approach CAPability</b> &mdash; how poor the weather may be before "
                          "this aircraft, runway or pilot can no longer land. The flight is limited "
                          "by the <b>lowest</b> of aircraft, runway, captain and first officer."),
        ("CAT I / II / IIIB", "<b>Category</b> of precision approach, each needing better equipment "
                              "and training than the last. They are the rungs of the CAP ladder "
                              "below."),
        ("DH", "<b>Decision Height.</b> The height at which the crew must either see the runway or "
               "go around. CAT IIIB has none &mdash; the autopilot lands."),
        ("RVR", "<b>Runway Visual Range.</b> How far along the runway a pilot can see, measured at "
                "the runway itself. Replaces general visibility in bad weather, and it is RVR that "
                "decides a low-visibility approach."),
        ("METAR", "<b>Aerodrome routine meteorological report</b> &mdash; the standard hourly "
                  "weather report, in a worldwide code. Every runway sign carries one."),
        ("QNH", "The pressure setting that makes the altimeter read height above sea level. In the "
                "report as <b>Q</b> followed by four digits, in hectopascals."),
        ("kt", "<b>Knots</b> &mdash; nautical miles per hour. One knot is about 1.85 km/h."),
        ("Crosswind", "The component of the wind across the runway, resolved on each "
                      "sign. Type limits reduce on wet and contaminated surfaces."),
        ("Tailwind", "The component of the wind from behind. It raises groundspeed at "
                     "touchdown, so most types are certified to 10 or 15 kt only, and it adds "
                     "to the landing distance required."),
        ("Type rating", "The licence endorsement that lets a pilot fly an aircraft. Issued per "
                        "<b>family</b>, not per model: the aircraft card prints its family (B737NG, "
                        "E-JET, A320) and every pilot aboard must list that word."),
        ("LOW EXP", "<b>Low experience</b> &mdash; under 100 hours on type. Barred from runways "
                    "requiring CAP 3 or above."),
        ("Aerodrome cat", "<b>Aerodrome category</b> (EASA). <b>A</b>: nothing required. "
                          "<b>B</b>: every pilot on board must be briefed on that "
                          "specific aerodrome."),
        ("Steep approach", "A path steeper than the normal 3&deg;. Needs an approved aircraft "
                           "and trained pilots."),
        ("NO ALTERNATE", "No alternate aerodrome to divert to, so this flight requires "
                         "one CAP level in hand above the runway requirement. (ICAO "
                         "reserves MINIMUM FUEL for a different thing &mdash; a fuel "
                         "state needing priority &mdash; so this tag does not use it.)"),
        ("Slot", "One aircraft per runway &mdash; declared capacity after the diversion."),
    ]

    cap = [("0", "Visual only", "cloud 1,500 ft, vis 5 km"),
           ("1", "Non-precision", "cloud 400 ft, RVR 1,500 m"),
           ("2", "CAT I", "decision height 200 ft, RVR 550 m"),
           ("3", "CAT II", "decision height 100 ft, RVR 300 m"),
           ("4", "CAT IIIB", "no decision height, RVR 75 m")]
    capt = "".join(f"<tr><td class='t'>CAP {a}</td><td><b>{b}</b> &mdash; {c}</td></tr>"
                   for a, b, c in cap)

    # Split the glossary by rendered HEIGHT, not by entry count. Splitting by count put
    # every long definition in the left column, which left the right column short and
    # pushed the whole page over onto a second sheet.
    # Split the glossary across three columns by rendered HEIGHT, not by entry count.
    # Two columns split by count put every long definition on the left, left the right
    # column short, and pushed the sheet onto a second page.
    cost = [len(re.sub(r"<[^>]+>", "", v)) + 48 for _, v in gloss]
    want, cuts, run = sum(cost) / 3, [], 0
    for i, c in enumerate(cost):
        run += c
        if len(cuts) < 2 and run >= want * (len(cuts) + 1):
            cuts.append(i + 1)
    a, b = (cuts + [len(gloss), len(gloss)])[:2]
    gcols = "".join(
        "<div class='col'><table>"
        + "".join(f"<tr><td class='t'>{k}</td><td>{v}</td></tr>" for k, v in part)
        + "</table></div>"
        for part in (gloss[:a], gloss[a:b], gloss[b:]))

    body = f"""<div class='cs'>
<div class='hd'>{medal}<div><h1>AVIATION CTF 2026</h1>
<div class='sub'>EATM-CERT &nbsp;&middot;&nbsp; CREW CHEATSHEET</div></div></div>

<div class='task'>
<div class='tl'>YOUR TASK</div>
<div class='tb'><b>Traffic situation.</b> Thirty-two aircraft are airborne, and every
one of them has to be brought down <b>safely</b>. Several runways can legally take more
than one of them &mdash; but only one arrangement lands all thirty-two. Your job is to
work with the room and find it.</div>
<div class='steps'>
<div class='st'><span>1</span><b>Crew up.</b> A flight is one aircraft, one runway, one
captain, one first officer. Eight aircraft are single pilot: captain only, no first
officer. <b>Every</b> pilot on board must hold the type rating printed on the aircraft
card.</div>
<div class='st'><span>2</span><b>Find a runway and ask.</b> Every runway sign carries
LDA, CODE, RFFS, CAP and MAX CAT in large type. Ask the <b>runway operator</b> whether
you are safe to land there, and work through the acceptance checklist with them, item by
item. All items checked: <b>CLEARED TO LAND</b>. Otherwise <b>UNABLE</b>, and ask which
item failed.</div>
<div class='st'><span>3</span><b>Be ready to move.</b> A runway you fit may be the only
one another aircraft can use, and the same goes for pilots. If another flight cannot land safely, they may
need your runway &mdash; but you have to land safely too. Talk to each other.</div>
</div></div>

<h2>What the words mean</h2>
<div class='cols gl'>{gcols}</div>

<div class='cols'>
<div class='col'><h2>The approach capability ladder</h2><table>{capt}</table>
<div class='note'>Four cards carry a CAP: <b>aircraft, runway, captain, first
officer</b>. The flight does what the <b>lowest</b> can do, and it must reach the
REQUIRED CAP the weather sets.</div></div>

<div class='col wide'><h2>How to read a METAR</h2>
<div class='metar'>METAR KSHK 231250Z 31021KT 0500 R22/0450 +DZ BKN001 12/12 Q1004</div>
<div class='cols' style='margin-bottom:0'>
<div class='col'><table>
<tr><td class='t'>KSHK</td><td>the aerodrome's four-letter ICAO code</td></tr>
<tr><td class='t'>231250Z</td><td>23rd at 12:50 UTC (<b>Z</b> = Zulu = UTC)</td></tr>
<tr><td class='t'>31021KT</td><td>wind from 310&deg;, 21 <b>kt</b> (knots)</td></tr>
<tr><td class='t'>0500</td><td>visibility 500 m. <b>9999</b> = 10 km or more</td></tr>
<tr><td class='t'>R22/0450</td><td><b>R</b>unway 22, <b>RVR</b> 450 m</td></tr>
</table></div>
<div class='col'><table>
<tr><td class='t'>+DZ</td><td><b>D</b>ri<b>Z</b>zle, <b>+</b> = heavy &rarr; wet surface</td></tr>
<tr><td class='t'>BKN001</td><td><b>BKN</b> broken cloud, base 100 ft (add two noughts)</td></tr>
<tr><td class='t'>12/12</td><td>temperature 12&deg;C / dewpoint 12&deg;C. <b>M</b> = minus</td></tr>
<tr><td class='t'>Q1004</td><td><b>QNH</b> 1004 hPa, the altimeter setting</td></tr>
<tr><td class='t'>also</td><td><b>FEW SCT OVC VV</b> cloud, <b>CAVOK NSC</b> clear &middot; <b>FG</b> fog
    <b>BR</b> mist <b>HZ</b> haze <b>RA</b> rain <b>SN</b> snow</td></tr>
</table></div></div>
</div>
</div>
</div>"""

    return page("Cheatsheet", body, CHEAT_CSS)


# ------------------------------------------------------------ simple cheatsheet
_SVG_STEEP = """<svg viewBox="0 0 130 44" class="ill"><line x1="2" y1="38" x2="128" y2="38"
stroke="#999" stroke-width="1"/><rect x="84" y="36" width="44" height="4" fill="#333"/>
<line x1="10" y1="32" x2="86" y2="37" stroke="#1b5e9e" stroke-width="1.6" stroke-dasharray="3 2"/>
<line x1="40" y1="6" x2="86" y2="37" stroke="#b3202b" stroke-width="2"/>
<text x="2" y="27" font-size="8.5" fill="#1b5e9e">normal</text>
<text x="46" y="10" font-size="8.5" fill="#b3202b" font-weight="bold">steep</text></svg>"""

_SVG_WIND = """<svg viewBox="0 0 132 96" class="ill wind"><rect x="96" y="4" width="18"
height="88" fill="#444"/><line x1="105" y1="8" x2="105" y2="88" stroke="#fff" stroke-width="1"
stroke-dasharray="4 3"/><polygon points="105,30 99,44 111,44" fill="#e8b93b"/>
<text x="126" y="90" font-size="10" fill="#333"
transform="rotate(-90 126 90)">landing &#8594;</text>
<line x1="10" y1="78" x2="60" y2="78" stroke="#b3202b" stroke-width="2.4"/>
<polygon points="68,78 58,73 58,83" fill="#b3202b"/>
<line x1="68" y1="78" x2="68" y2="34" stroke="#c77700" stroke-width="2.4"/>
<polygon points="68,26 63,36 73,36" fill="#c77700"/>
<line x1="10" y1="78" x2="62" y2="32" stroke="#1f7a4d" stroke-width="2.8"/>
<polygon points="68,26 55,31 63,39" fill="#1f7a4d"/>
<text x="12" y="50" font-size="10.5" fill="#1f7a4d" font-weight="bold">wind</text>
<text x="8" y="93" font-size="10" fill="#b3202b" font-weight="bold">crosswind</text>
<text x="82" y="74" font-size="10" fill="#c77700" font-weight="bold"
transform="rotate(-90 82 74)">tailwind</text></svg>"""


def _chips(vals, cls=""):
    return "".join(f"<span class='cx {cls}'>{v}</span>" for v in vals)


def cheatsheet_simple(n=32):
    """One page that, with the cards, is enough to play: what a flight is, how to play,
    and every check in plain words, with small pictures where they help."""
    f = os.path.join(ART_DIR, "BACK.png")
    medal = (f"<div class='medal' style=\"background-image:url('{ART_URL}/BACK.png')\"></div>"
             if os.path.exists(f) else f"<div class='medal'>{_rose()}</div>")
    span = "".join(f"<span class='sp' style='width:{3 + i * 1.6:.1f}mm'></span>"
                   f"<b>{c}</b>" for i, c in enumerate("ABCDEF"))
    checks = [
        ("Code letter", "Size class, set by wingspan.",
         f"<div class='span'>{span}</div>Aircraft letter must be inside the runway's range.",
         "A"),
        ("RFFS", "Fire and rescue cover. A longer (or very wide) aircraft needs more.",
         "Aircraft number &le; runway number.", "A"),
        ("Approach category", "Speed class: A slow &rarr; D fast.",
         "Aircraft letter &le; runway's max.", "A"),
        ("Steep approach", "Some runways need a steeper descent than normal.",
         f"{_SVG_STEEP}If required: aircraft approved <b>and</b> every pilot shows "
         f"<b>steep</b>.", "AP"),
        ("CAP", "<b>Approach capability</b>: how bad the weather may be."
         "<table class='lad'>"
         "<tr><td><b>0</b> visual &middot; 1,500 ft &middot; 5 km</td><td><b>3</b> CAT II &middot; 100 ft &middot; 300 m</td></tr>"
         "<tr><td><b>1</b> non-precision &middot; 400 ft &middot; 1,500 m</td><td><b>4</b> CAT IIIB &middot; fog &middot; 75 m</td></tr>"
         "<tr><td><b>2</b> CAT I &middot; 200 ft &middot; 550 m</td><td class='lk'>ft: lowest cloud &middot; m: visibility &middot; 4: autoland</td></tr>"
         "</table>",
         "<div class='chain'><span>aircraft 3</span><span>captain <b>2</b></span>"
         "<span>F/O 3</span><span>runway 3</span><i>&rarr; flight = <b>2</b></i></div>"
         "The <b>lowest</b> of the four must reach the runway's <b>required CAP</b>. "
         "<b>NO ALTERNATE</b> aircraft need one more.", "AP"),
        ("Crosswind", "The part of the wind blowing <b>perpendicular</b> to the runway "
         "(straight across it).",
         f"{_SVG_WIND}Aircraft limit (column for the surface) &ge; runway crosswind.", "A"),
        ("Tailwind", "The part of the wind blowing <b>along</b> the runway, from behind the "
         "landing aircraft.",
         "Aircraft max tailwind &ge; runway tailwind.", "A"),
        ("Landing distance", "Runway needed to stop. The runway has <b>LDA</b> metres.",
         "<div class='bar'><span class='a'>distance needed by aircraft</span>"
         "<span class='p'>+ metres the runway adds</span></div>"
         "must be &le; LDA. The runway adds metres for <b>tailwind</b> and for <b>hot &amp; "
         "high</b> (thin air, longer landing).", "A"),
        ("Type rating", "The pilot's licence for an aircraft family.",
         "Every pilot lists the aircraft's rating word exactly (A320 &ne; A321).", "P"),
        ("Crew pairing", "Who may fly together.",
         "<b>2 pilots:</b> not both LOW EXP. <b>Single-pilot aircraft:</b> captain only, "
         "with <b>single-pilot</b> privileges, not LOW EXP.", "P"),
        ("Aerodrome competence", "Some aerodromes need a briefing first.",
         "Category <b>A</b>: anyone. Category <b>B</b>: every pilot lists that aerodrome's "
         "code (e.g. KSHK).", "P"),
        ("Low experience", "<b>LOW EXP</b> = under 100 hours on this type.",
         "Not allowed where the runway requires CAP 3 or more.", "P"),
    ]
    who = {"A": "<span class='w a'>aircraft</span>", "P": "<span class='w p'>pilots</span>",
           "AP": "<span class='w a'>aircraft</span><span class='w p'>pilots</span>"}
    rows = "".join(f"<tr><td class='n'>{i}</td><td class='k'>{k}<div>{who[w]}</div></td>"
                   f"<td class='m'>{m}</td><td class='r'>{r}</td></tr>"
                   for i, (k, m, r, w) in enumerate(checks, 1))
    body = f"""<div class='cs2'>
<div class='hd'>{medal}<div><h1>AVIATION CTF 2026 &middot; CREW CHEATSHEET</h1>
<div class='sub'>{n} aircraft must land. Each runway takes one. Only one arrangement lands them all.</div></div></div>

<div class='flight'>
<div class='fc ac'>AIRCRAFT</div><b>+</b><div class='fc pc'>CAPTAIN</div><b>+</b>
<div class='fc pc'>FIRST OFFICER</div><b>&rarr;</b><div class='fc rw'>RUNWAY</div>
<div class='fn'>A flight = 1 aircraft, its crew, 1 runway. <b>Single pilot</b> aircraft:
captain only, no first officer.</div></div>

<div class='steps'>
<div><span>1</span><b>Crew up.</b> Every pilot on board must hold the aircraft's type rating.</div>
<div><span>2</span><b>Find a runway</b> where you can land safely: check its numbers and its
weather (METAR). The runway holder runs the 12 checks; all pass &rarr; <b>CLEARED TO LAND</b>.</div>
<div><span>3</span><b>Be ready to move.</b> Your runway may be the only one another aircraft
can use. Talk to each other.</div></div>



<div class='cards'><div class='mc'><div class='mh ac'>AIRCRAFT CARD <i>example &middot; badge = check number</i></div><table><tr><td class='l'>Code letter</td><td class='v'>C</td><td class='c'><b>1</b></td></tr><tr><td class='l'>RFFS cat.</td><td class='v'>6</td><td class='c'><b>2</b></td></tr><tr><td class='l'>Approach cat.</td><td class='v'>C</td><td class='c'><b>3</b></td></tr><tr><td class='l'>Landing dist D/W/C</td><td class='v'>1370 / 1580 / 1920</td><td class='c'><b>8</b></td></tr><tr><td class='l'>Crosswind D/W/C</td><td class='v'>33 / 25 / 21 kt</td><td class='c'><b>6</b></td></tr><tr><td class='l'>Max tailwind</td><td class='v'>10 kt</td><td class='c'><b>7</b></td></tr><tr><td class='l'>Type rating</td><td class='v'>E-JET</td><td class='c'><b>9</b></td></tr><tr><td class='l'>CAP</td><td class='v'>3 &middot; CAT II</td><td class='c'><b>5</b></td></tr></table><div class='sfn'><b>D / W / C</b> = DRY / WET / CONTAM: read the runway's surface column (WET: 1580 m, 25 kt).</div><div class='mt'><span>NO ALTERNATE</span><span>SINGLE PILOT</span><span>STEEP APPROACH APPROVED</span></div></div><div class='mc'><div class='mh pc'>CAPTAIN / F/O CARD <i>example</i></div><table><tr><td class='l'>Hours on type</td><td class='v'>1,240</td><td class='c'><b>12</b></td></tr><tr><td class='l'>Type ratings</td><td class='v'>ATR72 &middot; DHC8</td><td class='c'><b>9</b></td></tr><tr><td class='l'>CAP</td><td class='v'>3 &middot; CAT II</td><td class='c'><b>5</b></td></tr><tr><td class='l'>Approvals</td><td class='v'>steep</td><td class='c'><b>4</b><b>10</b></td></tr><tr><td class='l'>Aerodrome</td><td class='v'>KOTT</td><td class='c'><b>11</b></td></tr></table><div class='sfn'><b>Approvals</b>: <b>steep</b> = may fly steep approaches &middot; <b>single-pilot</b> = may fly a single-pilot aircraft alone. <b>Aerodrome</b> = aerodromes this pilot is briefed on.</div><div class='mt'><span>LOW EXP</span><em>under 100 h on type</em><span>SINGLE-PILOT PRIVILEGES</span></div></div></div>

<table class='ck'><tr><th style='width:7mm'></th><th style='width:29mm'>Check</th><th style='width:70mm'>What it is</th><th>Passes when</th></tr>
{rows}</table>

<div class='ft'><table class='gl'><tr><td colspan=3 class='fh'>WORDS ON THE RUNWAYS</td></tr><tr><td><b>LDA</b> usable runway length (m)</td><td><b>kt</b> knots: wind speed</td><td><b>METAR</b> the weather report</td></tr><tr><td><b>Runway CAP</b> the runway's equipment</td><td><b>Required CAP</b> for today's weather</td><td><b>NO ALTERNATE</b> needs +1 CAP</td></tr><tr><td><b>Hot &amp; high</b> thin air, longer landing</td><td><b>RFFS</b> fire &amp; rescue service</td><td><b>F/O</b> first officer (co-pilot)</td></tr><tr><td><b>DRY</b> nothing on the runway</td><td><b>WET</b> water on the runway (rain, drizzle, fog)</td><td><b>CONTAM</b> snow, slush or ice on the runway</td></tr></table></div>
</div>"""
    return page("Cheatsheet", body, CHEAT2_CSS)


CHEAT2_CSS = """
@page { size: A4 portrait; margin: 9mm; }
.cs2 { width:192mm; font-size:8.3pt; line-height:1.24; color:#1a1a1a; }
.cs2 .hd { display:flex; align-items:center; background:__NAVY__; color:__GOLD__;
           padding:2mm 3.5mm; margin-bottom:2mm; }
.cs2 .hd .medal { width:15mm; height:15mm; flex:0 0 15mm; margin-right:3.5mm;
                  background-size:contain; background-position:center; background-repeat:no-repeat; }
.cs2 .hd h1 { margin:0; font-size:13pt; letter-spacing:.05em; }
.cs2 .hd .sub { color:#fff; font-size:8.5pt; margin-top:.8mm; }
.cs2 .flight { display:flex; align-items:center; flex-wrap:wrap; gap:1.6mm;
               margin-bottom:2mm; font-size:10pt; }
.cs2 .flight .fc { padding:1.2mm 2.4mm; font-size:7.5pt; font-weight:800; color:#fff;
                     border-radius:1mm; letter-spacing:.08em; }
.cs2 .fc.ac { background:__RED__; } .cs2 .fc.pc { background:__NAVY__; }
.cs2 .fc.rw { background:#fff; color:__NAVY__; border:.5mm solid __NAVY__; }
.cs2 .fn { font-size:8.4pt; margin-left:2mm; flex:1 1 60mm; }
.cs2 .steps { display:flex; gap:2mm; margin-bottom:2mm; }
.cs2 .steps div { flex:1 1 0; background:__GOLD__; padding:1.3mm 2mm; font-size:7.8pt; line-height:1.2; }
.cs2 .steps span { display:inline-block; width:4mm; height:4mm; border-radius:50%;
                   background:__NAVY__; color:__GOLD__; text-align:center; line-height:4mm;
                   font-weight:800; margin-right:1mm; font-size:6.8pt; }
.cs2 .surf { border:.4mm solid #1b5e9e; padding:1.4mm 2mm; margin-bottom:2mm; }
.cs2 .tabs span { display:inline-block; padding:.2mm 1.2mm; margin-left:.6mm; font-size:6.6pt;
                  border:.3mm solid #bbb; color:#999; border-radius:.6mm; }
.cs2 .tabs span.on { background:#1b5e9e; border-color:#1b5e9e; color:#fff; font-weight:800; }
.cs2 table.ck { width:100%; border-collapse:collapse; table-layout:fixed; }
.cs2 .ck th { text-align:left; font-size:6.8pt; color:#fff; background:__NAVY__;
              padding:.9mm 1.6mm; }
.cs2 .ck td { padding:.7mm 1.8mm; border-bottom:.3pt solid #bbb; vertical-align:middle; }
.cs2 .ck tr:nth-child(even) td { background:#f2efe6; }
.cs2 .ck td.n { width:4mm; font-weight:800; color:__NAVY__; font-size:9pt; }
.cs2 .ck td.k { width:28mm; font-weight:800; font-size:8.8pt; }
.cs2 .ck td.m { width:62mm; }
.cs2 .w { display:inline-block; font-size:5.6pt; font-weight:700; padding:0 1mm;
          border-radius:.6mm; margin:.3mm .6mm 0 0; color:#fff; letter-spacing:.04em; }
.cs2 .w.a { background:__RED__; } .cs2 .w.p { background:__NAVY__; }
.cs2 .ill { float:right; width:29mm; height:auto; margin-left:2mm; }
.cs2 .ill.wind { width:26mm; margin-top:-.6mm; margin-bottom:-.6mm; }
.cs2 .span { display:flex; align-items:center; gap:1mm; margin-bottom:.6mm; }
.cs2 .span .sp { display:inline-block; height:1.2mm; background:#777; border-radius:.6mm; }
.cs2 .span b { margin-right:1.4mm; font-size:7pt; }
.cs2 .chain { display:flex; gap:1mm; align-items:center; margin-bottom:.6mm; font-size:6.8pt; }
.cs2 .chain span { border:.3mm solid #999; padding:.2mm 1.2mm; border-radius:.6mm; }
.cs2 .chain span b { color:__RED__; }
.cs2 .chain i { font-style:normal; }
.cs2 .bar { display:flex; font-size:6.6pt; margin-bottom:.6mm; }
.cs2 .bar span { padding:.4mm 1.4mm; color:#fff; }
.cs2 .bar .a { background:#555; flex:3 1 0; } .cs2 .bar .p { background:#999; flex:2 1 0; }
.cs2 .ft { margin-top:2mm; background:__NAVY__; color:#fff; padding:1.6mm 3mm;
           font-size:7.3pt; line-height:1.2; display:flex; gap:4mm; }
.cs2 .ft b { color:__GOLD__; }
.cs2 .ft .fh { color:__GOLD__; font-weight:800; letter-spacing:.14em; font-size:7.4pt;
               padding-bottom:.6mm; }
.cs2 .ft table { border-collapse:collapse; }
.cs2 .ft td { padding:.15mm 1.4mm .15mm 0; vertical-align:top; white-space:nowrap; }
.cs2 .ft .gl { width:100%; } .cs2 .ft .gl td { width:33%; }
.cs2 .ft .gr { width:32%; border-left:.4mm solid __GOLD__; font-weight:700; }
.cs2 .ft .gr td { padding-left:2.6mm; }
.cs2 .lad { margin-top:.5mm; font-size:6.9pt; border-collapse:collapse; width:100%; }
.cs2 .ck .lad td { padding:.15mm 1.2mm .15mm 0; border:0; background:none !important; width:50%; white-space:nowrap; }
.cs2 .lad span { display:block; line-height:1.15; margin-bottom:.3mm; white-space:nowrap; }
.cs2 .ck .lad td.lk { white-space:normal; color:#555; font-size:6.3pt; }
.cs2 .lad b { display:inline-block; width:3.6mm; height:3.6mm; line-height:3.6mm; text-align:center;
              background:__NAVY__; color:#fff; border-radius:.6mm; margin-right:1mm; font-size:7pt; }
.cs2 .cards { display:flex; gap:2.5mm; margin-bottom:2mm; align-items:flex-start; }
.cs2 .mc { flex:1 1 0; border:.6mm solid __NAVY__; border-radius:1mm; overflow:hidden;
           background:__CREAM__; }
.cs2 .mh { color:#fff; font-weight:800; font-size:7.8pt; letter-spacing:.1em; padding:.8mm 2mm; }
.cs2 .mh.ac { background:__RED__; } .cs2 .mh.pc { background:__NAVY__; }
.cs2 .mh i { font-style:normal; font-weight:400; letter-spacing:0; opacity:.8; margin-left:1.5mm; font-size:7pt; }
.cs2 .mc table { width:100%; border-collapse:collapse; font-size:8.2pt; line-height:1.2; }
.cs2 .mc td { padding:.5mm 2mm; border-bottom:.2pt solid #d6d0bd; }
.cs2 .mc tr:nth-child(odd) td { background:#e7e2d2; }
.cs2 .mc td.l { color:#222; } .cs2 .mc td.v { text-align:right; font-weight:800; }
.cs2 .mc td.c { width:9mm; text-align:right; padding-left:0; }
.cs2 .mc td.c b { display:inline-block; min-width:3.2mm; height:3.1mm; line-height:3.1mm;
                  text-align:center; font-size:6.4pt; border-radius:50%; background:__NAVY__;
                  color:#fff; margin-left:.5mm; }
.cs2 .sfn { font-size:7pt; padding:.7mm 2mm; color:#1b5e9e; border-top:.3mm solid #1b5e9e; }
.cs2 .mt { background:__RED__; color:#fff; font-size:6.6pt; padding:.7mm 2mm; }
.cs2 .mt span { font-weight:800; margin-right:1.8mm; letter-spacing:.03em; }
.cs2 .mt em { font-style:normal; opacity:.85; margin-right:1.8mm; }
"""

def main():
    d = json.load(open(game_file()))
    os.makedirs(os.path.join(OUT, "art"), exist_ok=True)
    ac_html, ac_cards = aircraft_cards(d)
    cp_html, cp_cards = pilot_cards(d, "captains", "CAPTAIN")
    fo_html, fo_cards = pilot_cards(d, "first_officers", "FIRST OFFICER")
    every = ac_cards + cp_cards + fo_cards
    files = {"aircraft.html": ac_html,
             "captains.html": cp_html,
             "fos.html": fo_html,
             # one continuous run of all 88 cards, so the fronts and backs paginate
             # identically and duplex printing lines up
             "allcards.html": page("All cards", sheets(every), SHEET_PAGE_CSS),
             "signs.html": signs(d), "checklists.html": checklists(d),
             "checklists_simple.html": checklists_simple(d),
             "stations.html": stations(d),
             "cheatsheet.html": cheatsheet(), "answer_key.html": answer_key(d),
             "cheatsheet_simple.html": cheatsheet_simple(len(d["aircraft"])),
             "backs.html": card_backs(_full_sheets(len(every))),
             # front sheet, back sheet, front sheet ... for a shop that wants one file
             "duplex.html": page("Cards duplex", _duplex(every), BACK_CSS + SHEET_PAGE_CSS)}

    # A second duplex with NO crop marks. If a printer's duplex registration is a
    # fraction out, lines on both faces make it obvious; with no lines there is
    # nothing to betray it, and the card borders hide a small drift.
    global GUIDES
    GUIDES = False
    files["duplex_nolines.html"] = page("Cards duplex, no crop marks", _duplex(every),
                                        BACK_CSS + SHEET_PAGE_CSS + NOLINES_CSS)
    GUIDES = True
    for n, c in files.items():
        with open(os.path.join(OUT, n), "w") as f:
            f.write(c)
        print(f"wrote {os.path.relpath(os.path.join(OUT, n), BUILD)}")
    total = len(d["aircraft"]) + len(d["captains"]) + len(d["first_officers"])
    found = len(set(ART_FOUND))
    print(f"art: {found}/{total} card images found in {os.path.relpath(OUT, BUILD)}/art/")
    if found < total:
        print("     cards without art print a labelled placeholder — "
              "run python3 src/checkart.py to see which")


if __name__ == "__main__":
    main()
