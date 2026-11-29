"""grab.py KEY SOURCE_PAGE IMAGE_URL  -> download logo, take colours, append to progress.log
   grab.py --none KEY "what was checked"   -> log not found"""
import colorsys, json, os, subprocess, sys, time, urllib.parse, urllib.robotparser, datetime
from pathlib import Path
import numpy as np
from PIL import Image
CURL = r"C:\Program Files\Git\mingw64\bin\curl.exe"; UA = "Mozilla/5.0 maine-running-hof/1.0"
DIR = Path(os.environ["LOCALAPPDATA"]) / "SportsAnalytics" / "mrhof" / "race_logos"; DIR.mkdir(parents=True, exist_ok=True)
LOG = DIR / "progress.log"; GROUND = (0x16, 0x20, 0x1D); KEPT = 0; PLATE = [None]
def log(rec):
    rec["logged"] = datetime.datetime.now().isoformat(timespec="seconds")
    with LOG.open("a", encoding="utf-8") as f: f.write(json.dumps(rec) + "\n")
def lum(rgb):
    c = [x / 255 for x in rgb]; c = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
def ratio(a, b=GROUND):
    la, lb = sorted([lum(a), lum(b)], reverse=True); return (la + 0.05) / (lb + 0.05)
hexs = lambda rgb: "#%02X%02X%02X" % tuple(int(round(x)) for x in rgb)
def lighten(rgb):
    h, l, s = colorsys.rgb_to_hls(*[x / 255 for x in rgb])
    while l < 1:
        l = min(1, l + 0.005); c = tuple(v * 255 for v in colorsys.hls_to_rgb(h, l, s))
        if ratio(c) >= 3: return c
    return (255, 255, 255)
def raster(path):
    if path.suffix.lower() != ".svg": return Image.open(path)
    from playwright.sync_api import sync_playwright
    png = path.with_suffix(".render.png"); import base64; b64 = base64.b64encode(path.read_bytes()).decode()
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width": 800, "height": 800})
        pg.set_content(f'<html><body style="margin:0;background:transparent"><img id=i src="data:image/svg+xml;base64,{b64}" style="width:800px;height:auto;display:block"></body></html>')
        pg.wait_for_timeout(500); pg.locator("#i").screenshot(path=str(png), omit_background=True); b.close()
    return Image.open(png)
def colours(path):
    im = raster(path); im.seek(0) if hasattr(im, "seek") else None
    im = im.convert("RGBA"); im.thumbnail((400, 400))
    arr = np.asarray(im).astype(float)
    plate = None
    if arr[..., 3].min() >= 250:                      # no transparency: a light plate filling all four corners is background
        ring = np.concatenate([arr[:3, :, :3].reshape(-1, 3), arr[-3:, :, :3].reshape(-1, 3), arr[:, :3, :3].reshape(-1, 3), arr[:, -3:, :3].reshape(-1, 3)])
        med = np.median(ring, 0)
        if (np.abs(ring - med).max(1) <= 20).mean() >= 0.9 and (med.max() + med.min()) / 510 > 0.85:
            plate = med
    a = arr.reshape(-1, 4)
    a = a[a[:, 3] >= 128][:, :3]
    opaque = len(a)
    if plate is not None: a = a[np.abs(a - plate).max(1) > 20]
    if not len(a): return {}, 0
    mx, mn = a.max(1) / 255, a.min(1) / 255; L = (mx + mn) / 2
    a = a[(L <= 0.92) & (L >= 0.08)]
    global KEPT; KEPT = len(a) / max(opaque, 1); PLATE[0] = None if plate is None else hexs(plate)
    if len(a) < 20: return {}, len(a)
    q = (a // 16).astype(int); code = q[:, 0] * 256 + q[:, 1] * 16 + q[:, 2]
    share = np.bincount(code, minlength=4096) / len(a)
    solid = a[share[code] >= 0.004]                   # drop thin anti-aliased edge colours
    if len(solid) >= 0.3 * len(a): a = solid
    from sklearn.cluster import KMeans
    k = min(4, len(np.unique(a.round(), axis=0)))
    km = KMeans(n_clusters=k, n_init=10, random_state=0).fit(a)
    cnt = np.bincount(km.labels_, minlength=k) / len(a)
    cen = km.cluster_centers_.copy()
    for i in np.argsort(-cnt):                        # fold a cluster into a bigger one it barely differs from
        for j in np.argsort(-cnt):
            if j != i and cnt[j] >= cnt[i] and cnt[i] > 0 and np.linalg.norm(cen[i] - cen[j]) < 30:
                cnt[j] += cnt[i]; cnt[i] = 0; break
    order = [i for i in np.argsort(-cnt) if cnt[i] >= 0.08]
    out = {}
    for name, i in zip(["primary", "secondary", "accent"], order):
        c = km.cluster_centers_[i]; r = ratio(c)
        d = {"hex": hexs(c), "share": round(float(cnt[i]), 3), "contrast": round(r, 2)}
        if r < 3: lc = lighten(c); d["lightened"] = hexs(lc); d["lightened_contrast"] = round(ratio(lc), 2)
        out[name] = d
    return out, len(a)
def robots_ok(url):
    p = urllib.parse.urlsplit(url); r = subprocess.run([CURL, "-sSL", "--max-time", "20", "-A", UA, "-w", "\n%{http_code}", f"{p.scheme}://{p.netloc}/robots.txt"], capture_output=True)
    body, _, code = r.stdout.rpartition(b"\n")
    if code != b"200": return True
    rp = urllib.robotparser.RobotFileParser(); rp.parse(body.decode("utf-8", "replace").splitlines()); return rp.can_fetch(UA, url)
def main():
    if sys.argv[1] == "--none":
        log({"key": sys.argv[2], "found": False, "checked": sys.argv[3]}); print("logged not found"); return
    if sys.argv[1] == "--recolour":   # recompute colours for a saved file, print only
        print(json.dumps(colours(DIR / sys.argv[2])[0], indent=1)); return
    key, page, img = sys.argv[1:4]
    slug = key.replace(" ", "_")
    if not robots_ok(img): print("robots disallows image"); sys.exit(1)
    ext = Path(urllib.parse.urlsplit(img).path).suffix.lower() or ".png"
    if ext not in (".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp"): ext = ".png"
    out = DIR / f"{slug}{ext}"
    time.sleep(1)
    r = subprocess.run([CURL, "-sSL", "--max-time", "60", "-A", UA, "-o", str(out), "-w", "%{http_code} %{content_type}", img], capture_output=True, text=True)
    print("download", r.stdout, out.stat().st_size if out.exists() else 0)
    if not r.stdout.startswith("200"): out.unlink(missing_ok=True); sys.exit(1)
    cols, n = colours(out)
    w, h = (raster(out).size)
    print(json.dumps(cols, indent=1), "pixels", n, "size", w, h)
    if "--dry" in sys.argv: return
    log({"key": key, "found": True, "file": out.name, "source_page": page, "image_url": img, "fetched": datetime.date.today().isoformat(), "colours": cols, "size": [w, h]})

if __name__ == "__main__":
    main()
