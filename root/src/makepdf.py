"""
makepdf.py — turn the HTML into files a print shop will actually accept.

    python3 src/makepdf.py      the game sized by players.py (build/game.json)

Writes build/pdf/:
  cards_front.pdf            A4 sheets, 9 cards each at 63 x 88 mm, crop marks in the margin
  cards_back.pdf             the shared card back, same grid
  cards_duplex.pdf           front and back sheets interleaved
  cards_duplex_nolines.pdf   the same with no crop marks
  signs.pdf                  A4, two runway station signs per page
  checklists.pdf             A4, one acceptance checklist per page
  cheatsheet.pdf             A4, one page
  answer_key.pdf             A4, facilitators only

Card trim is 63 x 88 mm — standard poker/trading-card size, so cutting dies,
sleeves and boxes all exist off the shelf. Each 9-up sheet carries a 3 mm printed
skirt outside the cut lines.
"""
from __future__ import annotations
import sys, os, json
from weasyprint import HTML, CSS

BUILD = os.path.join(os.path.dirname(__file__), "..", "build")
TRIM_W, TRIM_H, BLEED = 63, 88, 3

CARD_PAGE = """
@page { size: A4 portrait; margin: 13.5mm 7.5mm; }   /* 3mm narrower each side: the
   sheet now carries a 3mm printed bleed skirt outside the cut lines */
body { margin: 0; padding: 0; background: #fff; }
.card, .bk { margin: 0 !important; }
"""

SHEET = {"signs": "A4 portrait", "checklists": "A4 portrait",
         "checklists_simple": "A4 portrait",
         "stations": "A4 portrait",
         "cheatsheet": "A4 portrait",
         "cheatsheet_simple": "A4 portrait",
         "answer_key": "A4 portrait"}


# The card art is 1024 px across a 55 mm window: about 470 dpi, embedded losslessly that
# made each card PDF ~180 MB. 300 dpi is what a print shop needs, so images are
# resampled to that and stored as high-quality JPEG.
IMAGE_OPTS = {"dpi": 300, "jpeg_quality": 92, "optimize_images": True}


def pdf(src_html, out_pdf, extra_css):
    base = os.path.dirname(src_html)
    doc = HTML(filename=src_html, base_url=base)
    try:
        doc.write_pdf(out_pdf, stylesheets=[CSS(string=extra_css)], **IMAGE_OPTS)
    except TypeError:                  # WeasyPrint older than 53: no image options
        doc.write_pdf(out_pdf, stylesheets=[CSS(string=extra_css)])
    print(f"  wrote {os.path.relpath(out_pdf, BUILD)}")


def game_file():
    """The game being printed: build/game.json from players.py, else the full deck."""
    g = os.path.join(BUILD, "game.json")
    return g if os.path.exists(g) else os.path.join(BUILD, "deck.json")


def main():
    src = os.path.join(BUILD, "print")
    out = os.path.join(BUILD, "pdf")
    os.makedirs(out, exist_ok=True)
    if not os.path.isdir(src):
        sys.exit(f"no {src} — run render.py first")

    # --- cards: one continuous run so front and back paginate identically
    front = os.path.join(src, "allcards.html")
    if not os.path.exists(front):
        sys.exit("no allcards.html — re-run render.py")
    pdf(front, os.path.join(out, "cards_front.pdf"), CARD_PAGE)

    for name, out_name in (("duplex.html", "cards_duplex.pdf"),
                           ("duplex_nolines.html", "cards_duplex_nolines.pdf")):
        dx = os.path.join(src, name)
        if os.path.exists(dx):
            pdf(dx, os.path.join(out, out_name), CARD_PAGE)

    bk = os.path.join(src, "backs.html")
    if os.path.exists(bk):
        pdf(bk, os.path.join(out, "cards_back.pdf"), CARD_PAGE)
    d = json.load(open(game_file()))
    print(f"  {len(d['aircraft']) + len(d['captains']) + len(d['first_officers'])}"
          " cards front and back")

    verify_rows(out, game_file())
    verify_pages(out)

    for name, size in SHEET.items():
        f = os.path.join(src, name + ".html")
        if os.path.exists(f):
            pdf(f, os.path.join(out, name + ".pdf"),
                f"@page {{ size: {size}; margin: 10mm; marks: crop; bleed: 3mm; }}")


def verify_pages(out):
    """Front and back must paginate identically or duplex printing misaligns."""
    try:
        from pypdf import PdfReader
    except ImportError:
        return
    for name, markers in (("cards_front.pdf", ("Code letter", "Age")),
                          ("cards_back.pdf", ("EATM",)),
                          ("cards_duplex.pdf", ("Code letter", "Age", "EATM"))):
        f = os.path.join(out, name)
        if not os.path.exists(f):
            continue
        pages = PdfReader(f).pages
        counts = [sum(p.extract_text().count(m) for m in markers) for p in pages]
        tail = -2 if name.endswith("duplex.pdf") else -1   # duplex ends front, back
        bad = [i + 1 for i, c in enumerate(counts[:tail]) if c != 9]
        print(f"  {name}: {len(pages)} pages, cards per page {counts}"
              + (f"  <-- pages {bad} are NOT 9-up" if bad else ""))
        if bad:
            sys.exit(f"ABORT: {name} imposed {counts[bad[0]-1]}-up on page {bad[0]}, "
                     "expected 9. Do not send this to the printer.")


def verify_rows(out, deck):
    """Every card must show every one of its rows. overflow:hidden can clip the last
    row silently, and a missing CAP value would break the puzzle in the room."""
    try:
        from pypdf import PdfReader
    except ImportError:
        print("  (pip install pypdf to enable the row check)"); return
    import json
    d = json.load(open(deck))
    txt = " ".join(" ".join(p.extract_text().split())
                   for p in PdfReader(os.path.join(out, "cards_front.pdf")).pages)
    AC = ("Code letter", "RFFS cat.", "Approach cat.", "Landing dist",
          "Crosswind", "Max tailwind", "Type rating", "CAP")
    PL = ("Age", "Total hours", "Hours on type", "Type ratings", "CAP",
          "Approvals", "Aerodrome")
    bad = []
    for item, labels, key in ([(a, AC, "type") for a in d["aircraft"]]
                              + [(p, PL, "name") for p in d["captains"] + d["first_officers"]]):
        seg = txt.split(item[key].upper())
        if len(seg) < 2:
            bad.append(f"{item['id']} missing from PDF"); continue
        body = seg[1][:300]
        bad += [f"{item['id']}: {l}" for l in labels if l not in body]
    if bad:
        print(f"  WARNING: {len(bad)} clipped rows — {bad[:5]}")
    else:
        print("  row check: every card shows all its rows")


if __name__ == "__main__":
    main()
