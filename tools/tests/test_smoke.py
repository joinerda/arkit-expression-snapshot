import sys, os; sys.path.insert(0, os.getcwd())
import json
from harness import *
logs = []
with sync_playwright() as p:
    b, ctx, pg = open_page(p, logs)
    print('load s', round(load_app(pg), 1))
    print(pg.evaluate('JSON.stringify(window.__app ? window.__app.info : document.getElementById("loading").textContent)'))
    print(pg.evaluate('''(()=>{const r=window.__app.avatar.renderer; const gl=r.getContext(); const d=gl.getExtension("WEBGL_debug_renderer_info"); return JSON.stringify({gpu: d?gl.getParameter(d.UNMASKED_RENDERER_WEBGL):"?", mem: r.info.memory, render: r.info.render})})()'''))
    pg.wait_for_timeout(800); pg.screenshot(path='shots/smoke.png')
    b.close()
print('\n'.join(logs[:20]))
