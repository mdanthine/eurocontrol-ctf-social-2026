"""
genart.py — generate all 88 card images through Abacus and save them under the
exact card filenames, so no renaming is ever needed.

Abacus exposes an OpenAI-compatible endpoint (RouteLLM). Get a key from
abacus.ai/app/route-llm-apis, then:

    export ABACUS_API_KEY=sk-...
    python3 src/genart.py --dry-run          # show what it would do, no calls
    python3 src/genart.py                    # generate everything missing
    python3 src/genart.py --batch 1          # just the first batch of 20
    python3 src/genart.py --only AC12,CP07   # specific cards
    python3 src/genart.py --models           # the model ids the API really accepts

Model ids in the Abacus docs do not always match what the API takes (hyphens vs
underscores), so run --models first rather than guessing.

It is RESUMABLE: anything already present in build/print/art/ is skipped, so a
failed run costs nothing to repeat. Use --force to regenerate.

The settings header at the top of each prompt file is stripped automatically —
it is instructions for a human, not for the model.
"""
from __future__ import annotations
import argparse, base64, json, os, re, sys, time, urllib.request, urllib.error

BUILD = os.path.join(os.path.dirname(__file__), "..", "build")
PROMPTS = os.path.join(BUILD, "prompts")
ART = os.path.join(BUILD, "print", "art")
BASE = os.environ.get("ABACUS_BASE_URL", "https://routellm.abacus.ai/v1")
MARKER = "PASTE EVERYTHING BELOW THIS LINE"
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp")


def prompt_text(cid):
    """The prompt with the human-facing settings header removed."""
    p = os.path.join(PROMPTS, cid + ".txt")
    if not os.path.exists(p):
        return None
    t = open(p).read()
    if MARKER in t:
        t = re.sub(r"^[-\s]+", "", t.split(MARKER, 1)[1])
    t = t.split("ACCEPTANCE TEST")[0]      # that block is for the human, not the model
    return t.strip()


def find_images(obj, out):
    """Walk the response for anything that looks like image data — base64 blobs or
    URLs. Providers disagree on shape, so do not assume one."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("b64_json", "data", "image_base64") and isinstance(v, str) and len(v) > 512:
                out.append(("b64", v))
            elif k == "url" and isinstance(v, str) and v.startswith("http"):
                out.append(("url", v))
            else:
                find_images(v, out)
    elif isinstance(obj, list):
        for v in obj:
            find_images(v, out)
    elif isinstance(obj, str):
        if obj.startswith("data:image") and "," in obj:
            out.append(("b64", obj.split(",", 1)[1]))
        else:
            for m in re.findall(r"https?://\S+?(?:\.png|\.jpg|\.jpeg|\.webp)", obj):
                out.append(("url", m))
    return out


def fetch(url):
    with urllib.request.urlopen(url, timeout=180) as r:
        return r.read()


def save_png(raw, path):
    """Always write a real PNG, whatever the model returned."""
    tmp = path + ".tmp"
    open(tmp, "wb").write(raw)
    try:
        from PIL import Image
        with Image.open(tmp) as im:
            im.convert("RGB").save(path, "PNG")
        os.remove(tmp)
    except ImportError:
        os.replace(tmp, path)          # no Pillow: trust the bytes
    return os.path.getsize(path)


def generate(cid, model, key, cfg, retries=4):
    """Post one prompt. If the API rejects a config key it does not recognise, drop
    that key and try again — the accepted vocabulary varies by model and is not
    documented, and the error message names the offender."""
    cfg = dict(cfg)
    last = None
    for attempt in range(retries):
        body = {"model": model, "modalities": ["image"], "image_config": cfg,
                "messages": [{"role": "user", "content": prompt_text(cid)}]}
        try:
            req = urllib.request.Request(      # rebuilt per attempt: a consumed
                BASE.rstrip("/") + "/chat/completions",   # Request cannot be replayed
                data=json.dumps(body).encode(),
                headers={"Content-Type": "application/json",
                         "Authorization": f"Bearer {key}"})
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.loads(r.read())
            imgs = find_images(data, [])
            if not imgs:
                last = "no image in response: " + json.dumps(data)[:300]
                break
            kind, payload = imgs[0]
            raw = base64.b64decode(payload) if kind == "b64" else fetch(payload)
            return save_png(raw, os.path.join(ART, cid + ".png")), None, cfg
        except urllib.error.HTTPError as e:
            msg = e.read()[:400].decode("utf-8", "replace")
            last = f"HTTP {e.code}: {msg}"
            if e.code == 400 and "generate an image prompt" in msg and not cfg.get("rewrite_prompt", True):
                cfg["rewrite_prompt"] = True       # this model needs the rewrite step
                last += "  [enabled rewrite_prompt, retrying]"
                continue
            if e.code == 400:
                bad = [k for k in list(cfg) if re.search(rf"\b{re.escape(k)}\b", msg)]
                if bad:
                    for k in bad:
                        cfg.pop(k, None)
                    last += f"  [dropped {', '.join(bad)}, retrying]"
                    continue
                break
            if e.code in (429, 500, 502, 503) and attempt < retries - 1:
                time.sleep(5 * (attempt + 1)); continue
            break
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
            if attempt < retries - 1:
                time.sleep(5); continue
    return None, last, cfg


def list_models(key=None, quiet=False):
    """Every model id the account can actually use. The documentation and the API do
    not always agree on naming, so ask the API."""
    key = key or os.environ.get("ABACUS_API_KEY")
    if not key:
        sys.exit("set ABACUS_API_KEY first")
    req = urllib.request.Request(BASE.rstrip("/") + "/models",
                                 headers={"Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read())
    rows = data.get("data", data if isinstance(data, list) else [])
    ids = sorted(str(m.get("id", m)) for m in rows)
    if not quiet:
        print(f"{len(ids)} models available:\n")
        for i in ids:
            print("  " + i)
    return ids


def suggest(bad, key):
    """On an invalid-model error, name the closest real ids rather than leaving the
    user to guess at hyphens versus underscores."""
    try:
        ids = list_models(key, quiet=True)
    except Exception:
        return ""
    import difflib
    norm = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    near = [i for i in ids if norm(bad) in norm(i) or norm(i) in norm(bad)]
    near += [i for i in difflib.get_close_matches(bad, ids, n=5, cutoff=0.5) if i not in near]
    return ("\n  did you mean: " + ", ".join(near[:6])) if near else \
           "\n  run  python3 src/genart.py --models  to see the full list"


def show_prices():
    """Live pricing straight from the provider, so no published figure can go stale."""
    key = os.environ.get("ABACUS_API_KEY")
    if not key:
        sys.exit("set ABACUS_API_KEY first")
    req = urllib.request.Request(BASE.rstrip("/") + "/models",
                                 headers={"Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.loads(r.read())
    rows = data.get("data", data if isinstance(data, list) else [])
    hits = [m for m in rows
            if "image" in json.dumps(m).lower() or "image" in str(m.get("id", "")).lower()]
    print(f"{len(rows)} models, {len(hits)} look like image models\n")
    for m in hits:
        mid = m.get("id", "?")
        price = {k: v for k, v in m.items()
                 if any(w in k.lower() for w in ("price", "cost", "credit"))}
        print(f"  {mid:24s} {price if price else '(no price field returned)'}")
    print("\n88 cards = 88 images, plus whatever you reject and regenerate.")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=os.environ.get("ABACUS_IMAGE_MODEL", "nano_banana_pro"),
                    help="nano_banana_pro, gpt_image25, ideogram45, flux3, flux2_pro, seedream5_pro, recraft, midjourney — run --models for the full list")
    ap.add_argument("--batch", type=int, help="only batch N (20 cards)")
    ap.add_argument("--kind", choices=["aircraft", "pilots", "all"], default="all",
                    help="aircraft and pilots reward different models — run them separately")
    ap.add_argument("--only", help="comma-separated card IDs")
    ap.add_argument("--force", action="store_true", help="regenerate images that exist")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--models", action="store_true",
                    help="list every model id the API accepts, then exit")
    ap.add_argument("--prices", action="store_true",
                    help="list the image models and their live pricing, then exit")
    ap.add_argument("--bakeoff", action="store_true",
                    help="generate only the three hardest cards, into art/bakeoff/<model>/")
    ap.add_argument("--pause", type=float, default=1.5, help="seconds between calls")
    # The picture window is 55 x 31 mm. 1024 px across 55 mm is 473 dpi, well past the
    # 300 dpi a printer needs, so 2k would be paid-for detail nobody can see. Raise
    # --quality if silhouettes come out wrong; resolution will not fix that.
    ap.add_argument("--quality", default="medium", help="image_config quality")
    ap.add_argument("--resolution", default="1k", help="image_config resolution")
    ap.add_argument("--aspect", default="16:9", help="image_config aspect_ratio")
    ap.add_argument("--no-rewrite", dest="rewrite", action="store_false", default=True,
                    help="forbid the provider rewriting the prompt. Keeps the shape cues "
                         "exact, but some models then refuse to build a prompt at all")
    ap.add_argument("--show", metavar="CID",
                    help="print the exact request body for one card and exit")
    a = ap.parse_args()

    if a.models:
        list_models(); return 0
    if a.prices:
        return show_prices()
    if a.show:
        cid = a.show.upper()
        print(json.dumps({"model": a.model, "modalities": ["image"],
                          "image_config": {"aspect_ratio": a.aspect, "num_images": 1,
                                           "rewrite_prompt": a.rewrite,
                                           "quality": a.quality, "resolution": a.resolution},
                          "messages": [{"role": "user", "content": prompt_text(cid)}]},
                         indent=1)[:4000])
        return 0

    d = json.load(open(os.path.join(BUILD, "deck.json")))
    ac = [x["id"] for x in d["aircraft"]]
    pl = [x["id"] for x in d["captains"]] + [x["id"] for x in d["first_officers"]]
    ids = ac if a.kind == "aircraft" else pl if a.kind == "pilots" else ac + pl
    if a.batch:
        ids = ids[(a.batch - 1) * 20:a.batch * 20]
    if a.only:
        want = {x.strip().upper() for x in a.only.split(",")}
        ids = [i for i in ids if i in want]
    global ART
    if a.bakeoff:
        ids = ["AC20", "AC30", "AC12"]      # four engines on a high wing; V-tail; small titles
        ART = os.path.join(ART, "bakeoff", a.model.replace("/", "_"))
        a.force = True
    os.makedirs(ART, exist_ok=True)
    todo = [i for i in ids if a.force or not os.path.exists(os.path.join(ART, i + ".png"))]

    px = {"1k": 1024, "2k": 2048, "4k": 4096}.get(str(a.resolution).lower(), 1024)
    print(f"model {a.model} · {len(todo)} to generate, {len(ids) - len(todo)} already present")
    print(f"  {a.resolution} {a.aspect} quality={a.quality} "
          f"-> about {px} px across a 55 mm window = {px / (55 / 25.4):.0f} dpi")
    if a.dry_run:
        for i in todo:
            t = prompt_text(i) or ""
            m = re.search(r"The subject: (.+?)\n", t, re.S)
            cam = re.search(r"Camera: (.+?)\.", t)
            line = (m.group(1).strip() if m else t[:60]).rstrip(",")
            print(f"  {i}  {line}" + (f"\n        camera: {cam.group(1)}" if cam else ""))
        return 0

    key = os.environ.get("ABACUS_API_KEY")
    if not key:
        sys.exit("set ABACUS_API_KEY (get one at abacus.ai/app/route-llm-apis)")

    # rewrite_prompt is ON by default because some models refuse without it. Pass
    # --no-rewrite to keep the shape cues exact: providers that "improve" the prompt can
    # throw them away, and a four-engine RJ85 comes back as a twin.
    # NOTE: if the API rejects aspect_ratio it is dropped silently and the model's
    # default (often square) is returned. Check the result with checkart.py.
    cfg = {"aspect_ratio": a.aspect, "num_images": 1, "rewrite_prompt": a.rewrite,
           "quality": a.quality, "resolution": a.resolution}
    ok, fail = 0, []
    for n, cid in enumerate(todo, 1):
        size, err, cfg = generate(cid, a.model, key, cfg)
        if size:
            ok += 1
            print(f"  [{n}/{len(todo)}] {cid}.png  {size // 1024} kB")
        else:
            fail.append((cid, err))
            print(f"  [{n}/{len(todo)}] {cid}  FAILED  {err}")
            if "Invalid model" in (err or "") and n == 1:
                print(suggest(a.model, key))
                print("  stopping — fix the model name and rerun")
                return 1
        time.sleep(a.pause)

    print(f"\n{ok} generated, {len(fail)} failed  ·  image_config used: {cfg}")
    for cid, err in fail[:10]:
        print(f"  {cid}: {err}")
    print("\nNow run:  python3 src/checkart.py && python3 src/render.py && python3 src/makepdf.py")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
