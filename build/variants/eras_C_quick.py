"""Quick look: screenshots of several decades at both sizes (build/variants and shots/)."""
from playwright.sync_api import sync_playwright
from pathlib import Path
HERE = Path(__file__).resolve().parent
P = HERE / 'eras_C.html'
SHOTS = HERE.parents[1] / 'shots'
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h in ((1920, 1080), (1366, 768)):
        pg = b.new_page(viewport={'width': w, 'height': h})
        pg.goto(P.as_uri()); pg.wait_for_timeout(1300)
        pg.screenshot(path=str(HERE / f'eras_C_{w}.png'))
        for q in ('d=1980', 'd=1990', 'd=2020', 'd=2000&s=founder', 'd=2020&s=honours'):
            pg.goto(P.as_uri() + '?' + q); pg.wait_for_timeout(1300)
            trunc = pg.evaluate("[...document.querySelectorAll('.nm')].filter(e => e.scrollHeight > e.clientHeight + 1).map(e => e.textContent)")
            pg.screenshot(path=str(SHOTS / f"eras_C_{w}_{q.replace('=', '').replace('&', '_')}.png"))
            print(w, q, 'truncated names:', trunc)
    b.close()
