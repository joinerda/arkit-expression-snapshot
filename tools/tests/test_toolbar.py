import sys, os; sys.path.insert(0, os.getcwd())
from harness import *
logs=[]
with sync_playwright() as p:
    for w in (1280, 1400):
        b, ctx, pg = open_page(p, logs, w=w, h=800); load_app(pg)
        pg.select_option('#refSelect', 'FACS AU04 BrowLowerer'); pg.wait_for_timeout(300)
        h = pg.evaluate('document.querySelector(".toolbar").getBoundingClientRect().height')
        r = pg.evaluate('(() => { const t = document.querySelector(".toolbar").getBoundingClientRect(), a = document.getElementById("refAmount").getBoundingClientRect(); return a.right <= t.right + 0.5; })()')
        print(w, 'toolbar height', h, 'slider visible', r)
        if w == 1280: pg.screenshot(path='shots/ui_1280_reference.png')
        b.close()
