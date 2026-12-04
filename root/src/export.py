"""
export.py — build the shareable game package: one zip with everything needed to play,
and everything needed to rebuild or modify the game.

    python3 src/export.py                   the print set for 120 players
    python3 src/export.py --players 60      the print set for 60 players
    python3 src/export.py --source-only     no print set: build it later for any head count

Writes dist/trans-american-209-<N>-players.zip (or dist/trans-american-209-source.zip):

    trans-american-209/
      README.md     from export/README.md
      LICENSE       CC BY 4.0 legal text
      NOTICE        (c) 2026 EUROCONTROL, attribution
      play/         briefing slides, runbook (PDF), and unless --source-only the cards,
                    stations, cheatsheet and answer key for the head count
      source/       run.sh and the pipeline, data, deck.json, card art (JPEG)

The package is built from its own copy of the source, exactly as the person receiving
it will build it, so the PDFs in play/ and the print checks come from what ships.
GitHub runs this from .github/workflows/export.yml ("Export game package") and
export-source.yml ("Export source package").
Needs pandoc for the runbook, plus what run.sh needs.
"""
from __future__ import annotations
import argparse, glob, os, re, shutil, subprocess, sys, zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
NAME = "trans-american-209"

# what the package needs: run.sh, including --regenerate. Left out on purpose: the
# validation app (registrar.py), the art-generation helpers and this script.
SCRIPTS = ["model", "generate", "players", "render", "makepdf", "assertions", "metarcheck",
           "make_pilots", "tighten", "sanity", "polish", "names", "cardnums", "artprompts"]
PRINT = ["cards_front", "cards_back", "stations", "cheatsheet_simple", "answer_key"]

RUNBOOK_CSS = """
@page { size: A4; margin: 16mm 15mm; }
body { font-family: "Liberation Sans", Arial, sans-serif; font-size: 10pt; line-height: 1.4;
       color: #1a1a1a; max-width: none; margin: 0; padding: 0; }
header#title-block-header { display: none; }
h1 { font-size: 20pt; margin: 0 0 6mm; border-bottom: 1.5pt solid #1a1a1a; padding-bottom: 2mm; }
h2 { font-size: 13pt; margin: 6mm 0 2mm; break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 2mm 0 3mm; break-inside: avoid; }
th, td { border: .5pt solid #999; padding: 1.2mm 2mm; text-align: left; vertical-align: top; }
th { background: #eee; }
code { font-family: "Liberation Mono", monospace; font-size: 9pt; }
li { margin: 1mm 0; }
"""


def step(msg):
    print(f"--- {msg}", flush=True)


def stage_source(src):
    os.makedirs(os.path.join(src, "src"))
    for f in ("run.sh", "run.bat", "setup-linux.sh"):
        shutil.copy2(os.path.join(ROOT, f), src)
    for s in SCRIPTS:
        shutil.copy2(os.path.join(ROOT, "src", s + ".py"), os.path.join(src, "src"))
    shutil.copytree(os.path.join(ROOT, "data"), os.path.join(src, "data"),
                    ignore=shutil.ignore_patterns("*.pyc", "__pycache__"))
    os.makedirs(os.path.join(src, "build", "print", "art"))
    shutil.copy2(os.path.join(ROOT, "build", "deck.json"), os.path.join(src, "build"))


def stage_art(src):
    """JPEG card art: indistinguishable in print, and the card PDFs drop from ~120 MB to
    ~10 MB. render.py reads .png or .jpg. The card back stays PNG (colours are read from it)."""
    from PIL import Image
    art_in, art_out = os.path.join(ROOT, "build", "print", "art"), os.path.join(src, "build", "print", "art")
    n = 0
    for f in sorted(os.listdir(art_in)):
        if f == "BACK.png":
            shutil.copy2(os.path.join(art_in, f), art_out)
        elif f.endswith(".png"):
            Image.open(os.path.join(art_in, f)).convert("RGB").save(
                os.path.join(art_out, f[:-4] + ".jpg"), quality=92, optimize=True)
            n += 1
    print(f"  {n} card pictures as JPEG, plus BACK.png")


def build(src, players):
    r = subprocess.run(["bash", "run.sh", "--players", str(players)], cwd=src,
                       stdin=subprocess.DEVNULL, capture_output=True, text=True)
    tail = [l for l in r.stdout.splitlines()
            if re.search(r"GAME FOR|cards in play|no card|checks passed|aerodromes clean|VERIFY", l)]
    print("\n".join("  " + l.strip() for l in tail))
    if r.returncode != 0:
        print(r.stdout[-4000:], r.stderr[-4000:], sep="\n")
        sys.exit("ABORT: the package does not build or does not pass its print checks")


def runbook_pdf(out_pdf, tmp):
    """The facilitator runbook as a PDF, with its file paths pointing into the package."""
    md = open(os.path.join(ROOT, "briefing", "RUNBOOK.md")).read()
    md = md.replace("PDFs from `build/pdf/` (built by `./run.sh`):",
                    "PDFs in `play/` (or rebuilt into `source/build/pdf/` by `./run.sh`):")
    md = md.replace("88 images in `build/print/art/`", "88 images in `source/build/print/art/`")
    open(os.path.join(tmp, "runbook.md"), "w").write(md)
    open(os.path.join(tmp, "runbook.css"), "w").write(RUNBOOK_CSS)
    subprocess.run(["pandoc", "runbook.md", "-s", "-o", "runbook.html", "-c", "runbook.css",
                    "--metadata", "title=Facilitator runbook"], cwd=tmp, check=True)
    from weasyprint import HTML
    HTML(os.path.join(tmp, "runbook.html"), base_url=tmp).write_pdf(out_pdf)


def clean_built(src):
    """The receiver rebuilds these; shipping them would only go stale."""
    shutil.rmtree(os.path.join(src, "build", "pdf"), ignore_errors=True)
    for f in glob.glob(os.path.join(src, "build", "print", "*.html")) + \
             [os.path.join(src, "build", "game.json")]:
        if os.path.exists(f):
            os.remove(f)
    for d in glob.glob(os.path.join(src, "**", "__pycache__"), recursive=True):
        shutil.rmtree(d)


SOURCE_PLAY = """## Running the game

This package has no printable cards yet: build them for the number of people who turn up
(next section), in about two minutes. `run.sh` writes them to `source/build/pdf/`.

| File | What it is | Print |
|---|---|---|
| `play/briefing_slides.pptx` | 10-minute briefing, with speaker notes. Slide 2 is animated (PowerPoint) | project it |
| `play/runbook.pdf` | Room setup, timeline, the pre-written hints, what to coach, debrief | facilitators |
| `cards_front.pdf` + `cards_back.pdf` | The cards: aircraft, captains, first officers | A4 sheets, 9 cards each (10 + 10 for 120 players), 300 gsm, front and back. Cut to 63 × 88 mm along the crop marks |
| `stations.pdf` | One page per runway: its details above its 12-item checklist | one A4 per runway table |
| `cheatsheet_simple.pdf` | Every check in plain words | one A4 per player |
| `answer_key.pdf` | The solution, by badge number and runway | **facilitators only** |

"""


def readme(pkg, players, full, source_only=False):
    text = open(os.path.join(ROOT, "export", "README.md")).read()
    if source_only:
        text = text.replace(
            "play/     the full 120-player game, ready to print\n"
            "source/   code and data to build a game for any number of players, or modify it",
            "play/     briefing slides and facilitator runbook (the same for any head count)\n"
            "source/   code and data: build the cards for your head count, or modify the game")
        a = text.index("## Running the game (`play/`)")
        b = text.index("Print at 100%")
        text = text[:a] + SOURCE_PLAY + text[b:]
    elif players != full:
        text = text.replace(
            "play/     the full 120-player game, ready to print",
            f"play/     the game for {players} players, ready to print")
        text = text.replace(
            "The PDFs in `play/` are the full game for 120 players. For fewer players, build your own\n"
            "set in two minutes (next section).",
            f"The PDFs in `play/` are built for **{players} players**. For another head count, build\n"
            "your own set in two minutes (next section). The card, station and page counts in the\n"
            "table below are those of the full 120-player game.")
    open(os.path.join(pkg, "README.md"), "w").write(text)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--players", type=int, default=None, help="head count the print set is built for")
    ap.add_argument("--source-only", action="store_true",
                    help="no print set: the receiver builds it for their own head count")
    ap.add_argument("--out", default=os.path.join(ROOT, "dist"), help="where the zip is written")
    a = ap.parse_args()

    import json
    d = json.load(open(os.path.join(ROOT, "build", "deck.json")))
    full = 3 * len(d["aircraft"]) + len(d["first_officers"])
    players = a.players or full
    if a.source_only and a.players:
        sys.exit("--source-only builds no print set, so --players does not apply")

    work = os.path.join(a.out, "_work")
    pkg = os.path.join(work, NAME); src = os.path.join(pkg, "source"); play = os.path.join(pkg, "play")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(play)

    step("source"); stage_source(src)
    step("card art"); stage_art(src)
    # the source-only package is built and checked too (full game), then shipped unbuilt
    step(f"build the game for {players} players from the package's own source"); build(src, players)
    step("play/")
    for f in ([] if a.source_only else PRINT):
        shutil.copy2(os.path.join(src, "build", "pdf", f + ".pdf"), play)
    shutil.copy2(os.path.join(ROOT, "briefing", "briefing_slides.pptx"), play)
    runbook_pdf(os.path.join(play, "runbook.pdf"), work)
    clean_built(src)
    readme(pkg, players, full, a.source_only)
    for f in ("LICENSE", "NOTICE"):                            # CC BY 4.0, (c) EUROCONTROL
        shutil.copy2(os.path.join(ROOT, "..", f), pkg)

    zpath = os.path.join(a.out, f"{NAME}-source.zip" if a.source_only else f"{NAME}-{players}-players.zip")
    step(f"zip {os.path.relpath(zpath, ROOT)}")
    if os.path.exists(zpath):
        os.remove(zpath)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for base, _dirs, files in os.walk(pkg):
            for f in sorted(files):
                p = os.path.join(base, f)
                z.write(p, os.path.relpath(p, work))
    shutil.rmtree(work)
    print(f"  {os.path.getsize(zpath) / 1e6:.0f} MB: {zpath}")


if __name__ == "__main__":
    main()
