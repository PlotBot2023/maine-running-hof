"""Where the faces are in a photo, so a page can keep its overlays off them and frame a picture without cutting a head
(the owner, 2026-11-30: "stop covering his face and important other features").

OpenCV's bundled frontal-face finder, run on the PC when a page is built. An old scan it cannot read gives [] and the
page keeps its usual framing, unless the faces are marked by hand in data/photo_faces.json. Boxes are fractions of the picture: [x, y, width, height] from the top left.
"""

from __future__ import annotations

from pathlib import Path


def marked() -> dict:
    """Faces marked by hand where the finder misses (data/photo_faces.json), keyed by the photo's path under data/."""
    import json

    f = Path(__file__).resolve().parents[1] / "data" / "photo_faces.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def faces_of(path: Path | str) -> list[list[float]]:
    data = Path(__file__).resolve().parents[1] / "data"
    try:
        key = Path(path).resolve().relative_to(data.resolve()).as_posix()
    except ValueError:
        key = ""
    if key in marked():
        return marked()[key]
    try:
        import cv2
        import numpy as np

        im = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        k = 1500 / max(im.shape)           # one working size, so a photo gives the same faces on every page
        if k < 1:
            im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        h, w = im.shape
        m = max(24, int(min(h, w) * 0.05))
        det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_alt2.xml")
        boxes = det.detectMultiScale(cv2.equalizeHist(im), 1.08, 5, minSize=(m, m))
        return [[round(x / w, 4), round(y / h, 4), round(bw / w, 4), round(bh / h, 4)] for x, y, bw, bh in boxes]
    except Exception:  # noqa: BLE001 - no OpenCV, or an unreadable picture: the usual framing
        return []
