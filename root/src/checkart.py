"""
checkart.py — verify the generated art before it goes to the printer.

    python3 src/checkart.py          report
    python3 src/checkart.py --fix    rename case-mismatched files to the exact name

Filenames are case-sensitive on Linux: ac12.png is NOT AC12.png. This reports that
explicitly rather than just calling the card missing, and --fix renames them for you.
"""
import sys, os, json, struct

BUILD = os.path.join(os.path.dirname(__file__), "..", "build")
ART = os.path.abspath(os.path.join(BUILD, "print", "art"))
MIN_W, MIN_H, RATIO, TOL = 720, 410, 16 / 9, 0.35   # the window is 55 x 31 mm
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff")


def png_size(path):
    try:
        with open(path, "rb") as f:
            head = f.read(26)
        if head[:8] != b"\x89PNG\r\n\x1a\n":
            return None
        return struct.unpack(">II", head[16:24])
    except OSError:
        return None


def main():
    fix = "--fix" in sys.argv
    d = json.load(open(os.path.join(BUILD, "deck.json")))
    ids = ([a["id"] for a in d["aircraft"]] + [p["id"] for p in d["captains"]]
           + [p["id"] for p in d["first_officers"]])
    want = {i.lower() + ".png": i + ".png" for i in ids}
    want["back.png"] = "BACK.png"

    print(f"looking in {ART}")
    if not os.path.isdir(ART):
        print("  that directory does not exist — run python3 src/render.py once first")
        return 1
    present = os.listdir(ART)

    # --- names that are right apart from case, or right apart from the extension
    renamed, wrongext, unknown = [], [], []
    for f in present:
        stem, ext = os.path.splitext(f)
        key = stem.lower() + ".png"
        if key in want:
            if ext.lower() != ".png":
                wrongext.append(f)
            elif f != want[key]:
                if fix:
                    os.rename(os.path.join(ART, f), os.path.join(ART, want[key]))
                    renamed.append(f"{f} -> {want[key]}")
                else:
                    renamed.append(f"{f} should be {want[key]}")
        elif ext.lower() in IMG_EXT:
            unknown.append(f)

    present = os.listdir(ART)
    missing, small, odd, shape, ok = [], [], [], [], 0
    for cid in ids:
        p = os.path.join(ART, cid + ".png")
        if not os.path.exists(p):
            missing.append(cid); continue
        sz = png_size(p)
        if sz is None:
            odd.append(f"{cid}.png is not a valid PNG — re-export it"); continue
        w, h = sz
        if w < MIN_W or h < MIN_H:
            small.append(f"{cid} {w}x{h}, needs {MIN_W}x{MIN_H}")
        else:
            ok += 1
            if abs(w / h - RATIO) > TOL:
                # Usable: the card crops it to the window. Reported, not refused.
                shape.append(f"{cid} {w}x{h} is {w/h:.2f}:1, the window is about 1.8:1")

    print(f"{ok}/{len(ids)} images ready")
    SIZE = 20
    for b in range((len(ids) + SIZE - 1) // SIZE):
        chunk = ids[b * SIZE:(b + 1) * SIZE]
        have = sum(1 for c in chunk if os.path.exists(os.path.join(ART, c + ".png")))
        print(f"  batch {b+1}: {have:2d}/{len(chunk):2d}  [{'#' * have}{'.' * (len(chunk) - have)}]")
    print(f"  card back: {'present' if os.path.exists(os.path.join(ART, 'BACK.png')) else 'MISSING (BACK.png)'}")

    for label, lst, hint in (
            ("WRONG CASE" + (" — RENAMED" if fix else ""), renamed,
             "" if fix else "Linux filenames are case-sensitive. Re-run with --fix to rename."),
            ("WRONG FORMAT", wrongext,
             "Only .png is read. Re-export as PNG, or convert: "
             "mogrify -format png *.jpg && rm *.jpg"),
            ("NOT A CARD NAME", unknown,
             "These do not match any card ID. Check the batch file for the exact name."),
            ("MISSING", missing, ""),
            ("TOO SMALL", small, "Regenerate at 1600x900 or larger."),
            ("NOT A VALID PNG", odd, ""),
            ("WARNING: CROPPED ON THE CARD", shape,
             "Usable: the card shows a horizontal band of the image (centre for aircraft, "
             "upper part for pilots). Generate at 16:9 to avoid the crop.")):
        if lst:
            print(f"\n{label} ({len(lst)}):")
            for x in lst[:12]:
                print("   ", x)
            if len(lst) > 12:
                print(f"    ... and {len(lst) - 12} more")
            if hint:
                print(f"    {hint}")

    if missing or small or odd or wrongext or (renamed and not fix):
        print("\nFix these, then run python3 src/render.py and python3 src/makepdf.py")
        return 1
    print("\nAll good. Run render.py then makepdf.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
