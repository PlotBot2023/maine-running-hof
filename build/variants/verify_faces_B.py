"""Check every Hall page of build/variants/badges_B.html at 1920x1080 and 1366x768 (both filters): no medal, pin or
lanyard box touches a face box, and no class bib covers a photo. Face boxes are mapped to the page here, on their own,
from the photo's natural size and the tile's computed object-fit cover and object-position, not from the page's
placer.

Run: python -X utf8 build/variants/verify_faces_B.py
"""
from __future__ import annotations

import json
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent
PAGE = (OUT / "badges_B.html").as_uri()

CHECK = r"""
() => {
  const res = {plates: 0, photos: 0, faces: 0, medalHits: [], pinHits: [], lanyHits: [], rawHits: 0, bibOnPhoto: [],
               modes: {}, shareMin: 1, medalMin: 999, pinMin: 999};
  const inter = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
  for (const pl of document.querySelectorAll('#grid .plate')) {
    res.plates++;
    const p = D.plates.find(x => x.id === +pl.dataset.id);
    const img = pl.querySelector('.ph img');
    pl.querySelectorAll('.medal').forEach(m => res.medalMin = Math.min(res.medalMin, m.getBoundingClientRect().width));
    pl.querySelectorAll('.pin,.more').forEach(m => res.pinMin = Math.min(res.pinMin, m.getBoundingClientRect().width));
    if (!img) continue;
    res.photos++;
    const a = pl.getBoundingClientRect(), ph = pl.querySelector('.ph').getBoundingClientRect();
    res.shareMin = Math.min(res.shareMin, ph.width * ph.height / (a.width * a.height));
    const r = img.getBoundingClientRect(), iw = img.naturalWidth, ih = img.naturalHeight;
    const [px, py] = getComputedStyle(img).objectPosition.split(' ').map(v => parseFloat(v) / 100);
    const s = Math.max(r.width / iw, r.height / ih), dw = iw * s, dh = ih * s;
    const ox = r.left + (r.width - dw) * px, oy = r.top + (r.height - dh) * py;
    const map = f => { const L = Math.max(r.left, ox + f[0] * dw), T = Math.max(r.top, oy + f[1] * dh),
                             R = Math.min(r.right, ox + (f[0] + f[2]) * dw), B = Math.min(r.bottom, oy + (f[1] + f[3]) * dh);
                       return R > L && B > T ? {left: L, top: T, right: R, bottom: B} : null; };
    const faces = (p.faces || []).map(map).filter(Boolean), raw = (p.rawFaces || []).map(map).filter(Boolean);
    res.faces += faces.length;
    const mode = pl.dataset.place || 'none'; const key = mode.split(' ')[0] + (mode.includes('medals-on-band') ? ' medals-on-band' : '');
    res.modes[key] = (res.modes[key] || 0) + 1;
    const marks = [...pl.querySelectorAll('.medal')].map(e => ['medal', e]).concat([...pl.querySelectorAll('.pin,.more')].map(e => ['pin', e]));
    for (const [kind, e] of marks) {
      const b = e.getBoundingClientRect();
      for (const f of faces) if (inter(b, f)) (kind === 'medal' ? res.medalHits : res.pinHits).push(p.name);
      for (const f of raw) if (inter(b, f)) res.rawHits++;
    }
    const lany = pl.querySelector('.lany').getBoundingClientRect();
    for (const f of faces) if (inter(lany, f)) res.lanyHits.push(p.name);
    const bib = pl.querySelector('.cbib');
    if (bib && inter(bib.getBoundingClientRect(), r)) res.bibOnPhoto.push(p.name);
  }
  return res;
}
"""


def main():
    out = {}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for w, h in ((1920, 1080), (1366, 768)):
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.goto(PAGE, wait_until="networkidle")
            for filt in ("fAll", "fMed"):
                pg.click("#" + filt)
                pg.wait_for_timeout(150)
                tot = {"pages": 0, "plates": 0, "photos": 0, "faces": 0, "medalHits": [], "pinHits": [], "lanyHits": [],
                       "rawHits": 0, "bibOnPhoto": [], "modes": {}, "shareMin": 1, "medalMin": 999, "pinMin": 999}
                while True:
                    pg.wait_for_function("[...document.images].every(i => i.complete)")
                    r = pg.evaluate(CHECK)
                    tot["pages"] += 1
                    for k in ("plates", "photos", "faces", "rawHits"):
                        tot[k] += r[k]
                    for k in ("medalHits", "pinHits", "lanyHits", "bibOnPhoto"):
                        tot[k] += r[k]
                    for k, v in r["modes"].items():
                        tot["modes"][k] = tot["modes"].get(k, 0) + v
                    for k in ("shareMin", "medalMin", "pinMin"):
                        tot[k] = round(min(tot[k], r[k]), 3)
                    if pg.is_disabled("#gNext"):
                        break
                    pg.click("#gNext")
                    pg.wait_for_timeout(120)
                out[f"{w}x{h} {'Everyone' if filt == 'fAll' else 'Medal holders'}"] = tot
                pg.click("#fAll")
            pg.close()
        b.close()
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
