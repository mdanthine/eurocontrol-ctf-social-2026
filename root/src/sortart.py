"""
sortart.py — rename a folder of manually downloaded images to the card filenames.

For when you generate in the Abacus web UI rather than through the API. Download
each batch in order, point this at the folder, and it renames by modification time
to match the order of the batch file.

    python3 src/sortart.py ~/Downloads --batch 1 --dry-run
    python3 src/sortart.py ~/Downloads --batch 1

It only ever touches image files, oldest first, and refuses to run if the count
does not match the batch — so a missing or extra download cannot silently shift
every name by one.
"""
import argparse, json, os, shutil, sys

BUILD = os.path.join(os.path.dirname(__file__), "..", "build")
ART = os.path.join(BUILD, "print", "art")
EXT = (".png", ".jpg", ".jpeg", ".webp")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", help="folder holding the downloads")
    ap.add_argument("--batch", type=int, required=True, help="which batch of 20")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--move", action="store_true", help="move instead of copy")
    a = ap.parse_args()

    d = json.load(open(os.path.join(BUILD, "deck.json")))
    ids = ([x["id"] for x in d["aircraft"]] + [x["id"] for x in d["captains"]]
           + [x["id"] for x in d["first_officers"]])
    want = ids[(a.batch - 1) * 20:a.batch * 20]

    files = [f for f in os.listdir(a.folder) if f.lower().endswith(EXT)]
    files.sort(key=lambda f: os.path.getmtime(os.path.join(a.folder, f)))
    print(f"batch {a.batch}: {len(want)} cards, {len(files)} images in {a.folder}")
    if len(files) != len(want):
        print("\nCounts do not match. Renaming by order would shift every name, so\n"
              "nothing has been changed. Put exactly the batch's downloads in a clean\n"
              "folder and try again.")
        return 1

    os.makedirs(ART, exist_ok=True)
    for cid, f in zip(want, files):
        src = os.path.join(a.folder, f)
        dst = os.path.join(ART, cid + ".png")
        print(f"  {f}  ->  {cid}.png")
        if not a.dry_run:
            (shutil.move if a.move else shutil.copy2)(src, dst)
    if a.dry_run:
        print("\ndry run — nothing written. Drop --dry-run to apply.")
    else:
        print("\nNow run:  python3 src/checkart.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
