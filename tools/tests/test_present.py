import sys, os, json; sys.path.insert(0, os.getcwd())
from harness import *
INIT = "const _c = URL.createObjectURL.bind(URL); URL.createObjectURL = (b) => { window.__lastBlob = b; return _c(b); }; HTMLAnchorElement.prototype.click = function () { window.__dl = window.__lastBlob; };"
res = {}
def ok(n, c, x=''): res[n] = bool(c); print(('PASS ' if c else 'FAIL ') + n + (f'  [{x}]' if x else ''))
infl = '''n => { let v = null; window.__app.avatar.root.traverse(o => { if (o.morphTargetDictionary && v === null && n in o.morphTargetDictionary) v = o.morphTargetInfluences[o.morphTargetDictionary[n]]; }); return v; }'''
FACES = [('warm approval POS', 'POS', 'Duchenne smile secret-comment-1', 'mouthSmileLeft', .9), ('polite nod POS', 'POS', 'secret-comment-2', 'mouthSmileRight', .8),
         ('listening NEU', 'NEU', 'secret-comment-3', 'browInnerUp', .3), ('blank NEU', 'NEU', 'secret-comment-4', 'eyeWideLeft', .4),
         ('disapproval NEG', 'NEG', 'secret-comment-5', 'browDownLeft', 1.2), ('doubt NEG', 'NEG', 'secret-comment-6', 'mouthFrownLeft', 1.1)]
logs=[]
with sync_playwright() as p:
    b, ctx, pg = open_page(p, logs, w=1400, h=860); ctx.add_init_script(INIT); pg.on('dialog', lambda d: d.accept()); load_app(pg)
    ok('Shuffle/Present disabled with no snapshots', pg.locator('#shuffleBtn').is_disabled() and pg.locator('#presentBtn').is_disabled())
    for label, cat, note, ch, v in FACES:
        pg.fill('#nextLabel', label); pg.click('#blankBtn')
        pg.select_option('#categorySelect', cat); pg.fill('#notesInput', note)
        n = pg.locator(f'.ch[data-channel="{ch}"] input[type=number]'); n.fill(str(v)); n.dispatch_event('change')
    ok('category shown in list', pg.locator('#snapList li .cat-tag').count() == 6 and 'Negative' in pg.locator('#snapList li').nth(5).inner_text())
    before = pg.evaluate('window.__app.state.session.expressions.map(e => e.label)')
    for _ in range(5):
        pg.click('#shuffleBtn'); after = pg.evaluate('window.__app.state.session.expressions.map(e => e.label)')
        if after != before: break
    ok('shuffle reorders, same faces', after != before and sorted(after) == sorted(before), str(after))
    ok('shuffle warns to download', 'Download JSON now' in pg.evaluate('document.getElementById("status").textContent'))
    pg.click('#downloadBtn'); saved = json.loads(pg.evaluate('async () => await window.__dl.text()'))
    ok('downloaded order = shuffled order', [e['label'] for e in saved['expressions']] == after)
    ok('category + comments exported', [e['category'] for e in saved['expressions']] == [dict((f[0], f[1]) for f in FACES)[l] for l in after] and saved['expressions'][0]['notes'].count('secret-comment') == 1)
    # --- present ---
    pg.click('#presentBtn'); pg.wait_for_timeout(200)
    vis = pg.evaluate('document.body.innerText')
    leaks = [w for w in ['secret-comment', 'warm approval', 'disapproval', 'Positive', 'Negative', 'Neutral', 'POS', 'NEG', 'NEU', 'browDown', 'mouthSmile'] if w in vis]
    ok('present: no labels, comments, categories or channel names visible', not leaks, str(leaks))
    names = pg.evaluate('[...document.querySelectorAll("#snapList li .name")].map(e => e.textContent)')
    ok('present: faces shown as Face 1..6', names == [f'Face {i}' for i in range(1, 7)], str(names))
    ok('present: sliders, capture, session, category hidden', all(not pg.locator(s).is_visible() for s in ['#sliderCard', '#captureCard', '#sessionCard', '#categorySelect', '#notesInput', '#dupBtn', '#refSelect']))
    ok('present: saved-order hint says it matches', 'matches your last downloaded file' in pg.locator('#presentSaveHint').inner_text())
    ok('present: shuffle disabled', pg.locator('#shuffleBtn').is_disabled())
    pg.locator('#snapList li').nth(0).click(); ok('banner shows Face 1 of 6', pg.locator('#presentBanner').inner_text() == 'Face 1 of 6')
    pg.keyboard.press('ArrowRight'); pg.keyboard.press('ArrowRight'); pg.wait_for_timeout(150)
    third = saved['expressions'][2]; ch = [f for f in FACES if f[0] == third['label']][0]
    ok('arrow keys step to Face 3 and avatar shows it', pg.locator('#presentBanner').inner_text() == 'Face 3 of 6' and abs(pg.evaluate(infl, ch[3]) - ch[4]) < 1e-6)
    pg.keyboard.press('ArrowLeft'); ok('arrow left goes back', pg.locator('#presentBanner').inner_text() == 'Face 2 of 6')
    pg.screenshot(path='shots/present_mode.png')
    pg.keyboard.press('Escape'); pg.wait_for_timeout(150)
    ok('Esc exits; labels and sliders back', not pg.evaluate('window.__app.state.present') and pg.locator('#sliderCard').is_visible() and 'warm approval POS' in pg.evaluate('document.body.innerText'))
    # unsaved order hint
    pg.click('#shuffleBtn'); pg.click('#presentBtn')
    ok('present after unsaved shuffle warns', 'not been downloaded' in pg.locator('#presentSaveHint').inner_text())
    pg.click('#exitPresentBtn')
    # round trip
    open('work_present.json', 'w').write(json.dumps(saved)); pg.click('#newSessionBtn'); pg.set_input_files('#fileInput', 'work_present.json'); pg.wait_for_function('window.__app.state.session.expressions.length === 6')
    pg.click('#downloadBtn'); again = json.loads(pg.evaluate('async () => await window.__dl.text()'))
    ok('round trip keeps order, category, comments', saved['expressions'] == again['expressions'])
    pg.locator('#snapList li').nth(0).click(); ok('category select restored on load', pg.locator('#categorySelect').input_value() == saved['expressions'][0]['category'])
    b.close()
print(f"{sum(res.values())}/{len(res)} passed; page errors: {[l for l in logs if 'PAGEERROR' in l][:3]}")
