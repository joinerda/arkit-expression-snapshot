import sys, os, json; sys.path.insert(0, os.getcwd())
from harness import *
logs=[]; dialogs=[]
with sync_playwright() as p:
    b, ctx, pg = open_page(p, logs, w=1400, h=860)
    pg.on('dialog', lambda d: (dialogs.append((d.message, 'dismiss')), d.dismiss()))
    load_app(pg)
    pg.set_input_files('#fileInput', 'work/session1.json'); pg.wait_for_function('window.__app.state.session.expressions.length === 2')
    pg.locator('#snapList li').nth(0).click(); pg.fill('.ch[data-channel="cheekPuff"] input[type=number]', '0.33'); pg.locator('.ch[data-channel="cheekPuff"] input[type=number]').dispatch_event('change')
    pg.set_input_files('#fileInput', 'work/facetake.json'); pg.wait_for_timeout(300)
    kept = pg.evaluate('window.__app.state.session.expressions.map(e=>e.label)')
    print('PASS' if dialogs and 'Replace' in dialogs[0][0] and len(kept) == 2 else 'FAIL', 'unsaved edits -> confirm shown; cancel keeps session', dialogs, kept)
    pg.click('#newSessionBtn'); pg.wait_for_timeout(200)
    print('PASS' if len(dialogs) == 2 and pg.evaluate('window.__app.state.session.expressions.length') == 2 else 'FAIL', 'New session with unsaved edits asks; cancel keeps', dialogs[-1])
    bu = pg.evaluate('() => { const ev = new Event("beforeunload", {cancelable: true}); window.dispatchEvent(ev); return ev.defaultPrevented; }')
    print('PASS' if bu else 'FAIL', 'beforeunload guard active with unsaved edits')
    pg.screenshot(path='shots/toolbar.png', clip={'x': 300, 'y': 36, 'width': 740, 'height': 80})
    b.close()
