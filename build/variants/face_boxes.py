"""Find the faces in each inductee photo, so the medals and pins of the Pins and medals design never cover one.

OpenCV's bundled Haar cascades (frontal, alternative frontal and profile, the profile also on the mirrored image) run
on the equalised grey photo at two sizes; the photos are old, grainy black and white, so the grey is also smoothed
and contrast-limited (CLAHE). A detection narrower than 4 percent of the photo's width is dropped; overlapping boxes
merge. Boxes are kept as fractions of the photo (x, y, w, h) and cached in data/variants/face_boxes.json keyed by the
photo's URL or path, beside the photo's own pixel size, so the page can map them through its cover crop.

Corrections a person made after looking at the boxes live in data/variants/face_review.json: drop (the centre of a
box that is not a face) and add (a face the cascades missed).

Run alone to refresh every photo: python -X utf8 build/variants/face_boxes.py [--force]
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.request
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
CACHE = DATA / "variants" / "face_boxes.json"
REVIEW = DATA / "variants" / "face_review.json"
RAW = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "SportsAnalytics" / "mrhof" / "face_src"
VERSION = 5
MIN_W = 0.04

_CASCADES = None


def cascades():
    global _CASCADES
    if _CASCADES is None:
        base = Path(cv2.data.haarcascades)
        _CASCADES = {n: cv2.CascadeClassifier(str(base / f)) for n, f in (
            ("frontal", "haarcascade_frontalface_default.xml"),
            ("frontal_alt2", "haarcascade_frontalface_alt2.xml"),
            ("profile", "haarcascade_profileface.xml"))}
    return _CASCADES


def fetch(key: str) -> Path | None:
    """The photo's bytes on disk: a local path under data/, or a download kept in the raw cache."""
    if not key.startswith("http"):
        p = DATA / key
        return p if p.exists() else None
    RAW.mkdir(parents=True, exist_ok=True)
    ext = Path(key.split("?")[0]).suffix or ".jpg"
    dest = RAW / (hashlib.sha1(key.encode()).hexdigest()[:16] + ext)
    if not dest.exists():
        for url in (key + "?w=1200", key, key + "?w=400"):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "mrhof-dashboard/1.0"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    dest.write_bytes(r.read())
                break
            except OSError as e:
                print(f"  {url}: {e}")
        else:
            return None
    return dest


def _iou(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    ix = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0, min(ay + ah, by + bh) - max(ay, by))
    inter = ix * iy
    small = min(aw * ah, bw * bh)
    return inter / small if small else 0


def _eyes(grey, box) -> int:
    """How many eyes the eye cascades find in the upper two thirds of a face box (0 on a knee, a shoe or a car)."""
    x, y, w, h = (int(round(v)) for v in box)
    crop = grey[max(0, y):max(0, y) + int(h * .65), max(0, x):max(0, x) + w]
    if crop.size == 0 or crop.shape[1] < 4:
        return 0
    crop = cv2.equalizeHist(cv2.resize(crop, (160, max(8, int(160 * crop.shape[0] / crop.shape[1]))),
                                       interpolation=cv2.INTER_CUBIC))
    base = Path(cv2.data.haarcascades)
    n = 0
    for f in ("haarcascade_eye.xml", "haarcascade_eye_tree_eyeglasses.xml"):
        n = max(n, len(cv2.CascadeClassifier(str(base / f)).detectMultiScale(crop, 1.05, 3, minSize=(14, 14),
                                                                              maxSize=(80, 80))))
    return n


def detect(path: Path) -> dict:
    img = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return {"w": 0, "h": 0, "faces": []}
    H, W = img.shape[:2]
    grey = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    found = []   # (x, y, w, h, weight, cascade) in source pixels
    for target in (520, 900, 1400):
        k = target / max(W, H)
        g = cv2.resize(grey, (round(W * k), round(H * k)), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
        g = cv2.GaussianBlur(g, (3, 3), 0)
        variants = (cv2.equalizeHist(g), cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8)).apply(g))
        min_px = max(18, int(MIN_W * g.shape[1]))
        for v in variants:
            for name, cc in cascades().items():
                for flip in ((False, True) if name == "profile" else (False,)):
                    src = cv2.flip(v, 1) if flip else v
                    rects, _, weights = cc.detectMultiScale3(src, scaleFactor=1.08, minNeighbors=5,
                                                             minSize=(min_px, min_px), outputRejectLevels=True)
                    for (x, y, w, h), wt in zip(rects, weights):
                        if flip:
                            x = src.shape[1] - x - w
                        found.append((x / k, y / k, w / k, h / k, float(wt), name))
    boxes = []
    for f in sorted(found, key=lambda t: -t[2] * t[3]):
        if any(_iou(f[:4], b[:4]) > 0.4 for b in boxes):
            continue
        votes = [g for g in found if _iou(f[:4], g[:4]) > 0.5]
        xs = np.median([[g[0], g[1], g[0] + g[2], g[1] + g[3]] for g in votes], axis=0)
        box = (xs[0], xs[1], xs[2] - xs[0], xs[3] - xs[1])
        eyes = _eyes(grey, box)
        hit = {g[5] for g in votes}
        upper = (box[1] + box[3] / 2) / H < 0.45
        # A face is kept when the eye cascades find an eye inside it (two runs agreeing), or, in the upper part of the
        # photo where heads are and the medals hang, when two runs agree at all (a missed face costs more there than
        # a false one), or when it is seen very often by both frontal cascades. Texture on a knee, a shoe or a car
        # rarely holds an eye.
        keep = (len(votes) >= 2 and eyes >= 1) or (upper and len(votes) >= 2) or \
               (len(votes) >= 10 and {"frontal", "frontal_alt2"} <= hit)
        if not keep:
            continue
        boxes.append((*box, len(votes), eyes, "".join(sorted({g[5][0] + ("a" if g[5].endswith("2") else "")
                                                            for g in votes}))))
    out = [b for b in boxes if b[2] / W >= MIN_W]
    faces = [[round(x / W, 4), round(y / H, 4), round(w / W, 4), round(h / H, 4)] for x, y, w, h, *_ in out]
    meta = [{"votes": b[4], "eyes": b[5], "by": b[6]} for b in out]
    return {"w": W, "h": H, "faces": faces, "meta": meta}


def reviewed(key: str, r: dict) -> dict:
    """Apply the reviewed corrections in data/variants/face_review.json: boxes a person looked at and dropped (a car,
    a sign) and faces the cascades missed, each as fractions of the photo. The cascade boxes stay in the cache."""
    rev = json.loads(REVIEW.read_text(encoding="utf8")).get(key) if REVIEW.exists() else None
    if isinstance(rev, str):
        rev = None
    if not rev:
        return r
    def dropped(f):
        cx, cy = f[0] + f[2] / 2, f[1] + f[3] / 2
        return any(abs(cx - px) <= max(.05, f[2] / 2) and abs(cy - py) <= max(.05, f[3] / 2) for px, py in rev.get("drop", []))
    faces = [f for f in r["faces"] if not dropped(f)] + [list(a) for a in rev.get("add", [])]
    return {**r, "faces": faces, "reviewed": rev.get("note", True)}


def face_boxes(keys: list[str], force: bool = False) -> dict:
    cache = json.loads(CACHE.read_text(encoding="utf8")) if CACHE.exists() else {}
    for key in keys:
        hit = cache.get(key)
        if hit and hit.get("v") == VERSION and not force:
            continue
        path = fetch(key)
        if path is None:
            continue
        r = detect(path)
        r["v"] = VERSION
        cache[key] = r
        print(f"faces {len(r['faces'])} in {key}")
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(cache, indent=1, sort_keys=True), encoding="utf8")
    return {k: reviewed(k, v) for k, v in cache.items()}


if __name__ == "__main__":
    cards = json.loads((DATA / "cards.json").read_text(encoding="utf8"))["cards"]
    face_boxes([c["photos"][0]["url"] for c in cards if c.get("photos")], force="--force" in sys.argv)
