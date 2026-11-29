"""Every inductee photo in two versions: the original as the Hall's site serves it, and an enhanced copy for the tiles
(the owner, 2026-11-29: "fuzzy?", "enhance all photos?").

The enhanced copy starts from the best source there is: the 2024 induction programme's larger prints where they match
(data/programme_photos.json: sharp detail, with the website copy's true colour laid over it where that copy is in
colour), otherwise the full-size original. Then: enlarged to at least 1200 px on the long side (Lanczos), a light colour
denoise, local contrast on lightness only (CLAHE), and a gentle unsharp mask. Nothing is invented: no model, no
colour guessed. The card can always show the original.

    python -m mrhof.photos          writes data/media/photos/<slug>.jpg and data/photo_versions.json
"""

from __future__ import annotations

import io
import json
import re
import sys

import cv2
import numpy as np
import requests
from PIL import Image

from mrhof.paths import DATA, USER_AGENT

OUT = DATA / "media" / "photos"


# photos the upscaler changed too much, checked by eye on 2026-11-29: they keep the classical enhancement
NO_UPSCALER = {"Mike Payson": "the upscaler exaggerated his face (hollow cheeks, hard features); the classical enhancement keeps him as he looks"}


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def enhance(bgr: np.ndarray, min_long: int = 1200) -> np.ndarray:
    h, w = bgr.shape[:2]
    k = max(1.0, min_long / max(h, w))
    if k > 1:
        bgr = cv2.resize(bgr, (round(w * k), round(h * k)), interpolation=cv2.INTER_LANCZOS4)
    strength = 4 if k < 2 else 7                       # enlarged a lot means more grain to calm
    bgr = cv2.fastNlMeansDenoisingColored(bgr, None, strength, strength, 7, 21)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    lab[..., 0] = cv2.createCLAHE(clipLimit=1.6, tileGridSize=(8, 8)).apply(lab[..., 0])
    bgr = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    blur = cv2.GaussianBlur(bgr, (0, 0), 2.0 if k < 2 else 3.0)
    return cv2.addWeighted(bgr, 1.35, blur, -0.35, 0)


def finish(bgr: np.ndarray, min_long: int = 1200) -> np.ndarray:
    """After the upscaler: only resize to the tile's need and a whisper of local contrast (it is already clean)."""
    h, w = bgr.shape[:2]
    k = min_long / max(h, w)
    if k > 1:
        bgr = cv2.resize(bgr, (round(w * k), round(h * k)), interpolation=cv2.INTER_LANCZOS4)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    lab[..., 0] = cv2.createCLAHE(clipLimit=1.2, tileGridSize=(8, 8)).apply(lab[..., 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def main(argv=None) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf-8"))["cards"]
    prog = json.loads((DATA / "programme_photos.json").read_text(encoding="utf-8")) if (DATA / "programme_photos.json").exists() else {}
    sess = requests.Session()
    sess.headers["User-Agent"] = USER_AGENT
    out = {}
    for c in cards:
        if not c.get("photos"):
            continue
        ph = c["photos"][0]
        if ph.get("enhanced") and len(c["photos"]) > 1:
            ph = c["photos"][1]                         # the cards already lead with an enhanced copy: start from the original
        if ph.get("local"):
            continue                                    # Bob Payne's torch photo has its own four versions
        name = c["name"]
        src_note = "the Hall's site, full size"
        if name in prog:
            bgr = cv2.imread(str(DATA / prog[name]["file"]))
            src_note = prog[name]["source"] + " (" + prog[name]["kind"] + ")"
        else:
            r = sess.get(ph["url"], timeout=60)
            bgr = cv2.cvtColor(np.array(Image.open(io.BytesIO(r.content)).convert("RGB")), cv2.COLOR_RGB2BGR)
        h0, w0 = bgr.shape[:2]
        method = "enlarged, denoised, local contrast, sharpened"
        if max(h0, w0) < 600 and name not in NO_UPSCALER:
            # small sources go through Real-ESRGAN x4 first (tools/upscale.py; the owner's yes of 2026-11-29)
            import importlib.util
            spec = importlib.util.spec_from_file_location("upscale", str(DATA.parent / "tools" / "upscale.py"))
            up = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(up)
            # one pass only: a second pass on a tiny source invents a face (seen 2026-11-29), and these are real people
            bgr = up.upscale(bgr)
            method = "Real-ESRGAN x4 upscale (one pass), then light finishing"
        enh = enhance(bgr) if "Real-ESRGAN" not in method else finish(bgr)
        f = OUT / f"{slug(name)}.jpg"
        cv2.imwrite(str(f), enh, [cv2.IMWRITE_JPEG_QUALITY, 90])
        out[str(c["page_id"])] = {"name": name, "enhanced": f"media/photos/{f.name}", "original": ph["url"], "source": src_note,
                                  "source_size": [w0, h0], "enhanced_size": [enh.shape[1], enh.shape[0]], "method": method}
        print(f"{name}: {w0}x{h0} -> {enh.shape[1]}x{enh.shape[0]}  ({src_note[:60]})")
    (DATA / "photo_versions.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"photos enhanced: {len(out)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
