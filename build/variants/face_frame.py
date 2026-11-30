"""Face-aware photo framing, shared by the Badges and Eras pages (the owner, 2026-11-30: "stop covering his face and
important other features"; then asked for it on "the Badges tiles and the two other Eras styles").

A page gives each photo its faces (`faces_attr`, from mrhof/faces.py: found on the PC when the page is built, or marked
by hand in data/photo_faces.json) as `<img data-faces="x,y,w,h;...">` and includes FRAME_JS. The script then frames
every such photo so that no head is cut off by its box and as little face as possible sits under anything laid over
the photo (a year tag, a crest, a medal, a name band). A photo with no faces keeps the page's usual framing.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from mrhof.faces import faces_of  # noqa: E402


def faces_attr(url: str | None) -> str:
    """The faces of a photo kept under data/ as the data-faces value; "" for none or for a photo not on the PC."""
    if not url or url.startswith("http"):
        return ""
    return ";".join(",".join(f"{v:g}" for v in box) for box in faces_of(ROOT / "data" / url))


FRAME_JS = r"""
/* face-aware framing (face_frame.py): for each img[data-faces], try a set of framings and keep the one that hides the
   least face, counting both what the photo's own box cuts off and what the things laid over it cover */
(function () {
  const over = (a, b) => Math.max(0, Math.min(a[0]+a[2], b[0]+b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[1]+a[3], b[1]+b[3]) - Math.max(a[1], b[1]));
  function frame(img) {
    if (!img.dataset.faces || img.dataset.framed === img.currentSrc + img.clientWidth + 'x' + img.clientHeight) return;
    if (!img.complete || !img.naturalWidth) { img.addEventListener('load', () => frame(img), { once: true }); return; }
    const M = img.getBoundingClientRect(); if (M.width < 8 || M.height < 8) return;
    const faces = img.dataset.faces.split(';').map(f => f.split(',').map(Number));
    const s = Math.max(M.width / img.naturalWidth, M.height / img.naturalHeight), dw = img.naturalWidth * s, dh = img.naturalHeight * s;
    /* whatever is laid over the photo: positioned elements in its box (or the box named by data-box) that touch it */
    const box = (img.dataset.box && img.closest(img.dataset.box)) || (img.parentElement && img.parentElement.parentElement) || img.parentElement;
    const lids = [...box.querySelectorAll('*')].filter(e => { if (e === img || e.contains(img)) return false;
      const cs = getComputedStyle(e); if (cs.position !== 'absolute' && cs.position !== 'fixed') return false;
      if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity < 0.2) return false;
      const r = e.getBoundingClientRect(); return r.width > 4 && r.height > 4 && r.width * r.height < 0.6 * M.width * M.height; })
      .map(e => { const r = e.getBoundingClientRect(); return [r.left - M.left, r.top - M.top, r.width, r.height]; })
      .filter(r => over(r, [0, 0, M.width, M.height]) > 0);
    const usual = getComputedStyle(img).objectPosition.split(' ').map(v => parseFloat(v) / 100);
    const ux = isNaN(usual[0]) ? 0.5 : usual[0], uy = isNaN(usual[1]) ? 0.5 : usual[1];
    let best = null;
    for (const py of [uy, 0, 0.1, 0.22, 0.35, 0.5, 0.7, 0.9]) for (const px of [ux, 0.5, 0.25, 0.75, 0, 1]) {
      let hid = 0;
      faces.forEach(([x, y, w, h]) => { const gx = w*dw*0.3, gt = h*dh*0.45, gb = h*dh*0.25;      /* a head is more than its face */
        const f = [(M.width - dw)*px + x*dw - gx, (M.height - dh)*py + y*dh - gt, w*dw + 2*gx, h*dh + gt + gb];
        hid += f[2]*f[3] - over(f, [0, 0, M.width, M.height]); lids.forEach(b => hid += over(f, b)); });
      const score = hid * 1000 + (py !== uy) + (px !== ux);
      if (!best || score < best.score) best = { score, px, py };
    }
    img.style.objectPosition = (best.px * 100) + '% ' + (best.py * 100) + '%';
    img.dataset.framed = img.currentSrc + img.clientWidth + 'x' + img.clientHeight;
  }
  const all = () => document.querySelectorAll('img[data-faces]').forEach(frame);
  let t; const soon = () => { clearTimeout(t); t = setTimeout(all, 60); };
  new MutationObserver(soon).observe(document.documentElement, { childList: true, subtree: true });
  addEventListener('resize', soon); addEventListener('load', soon); soon();
  window.frameFaces = all;
})();
"""
