import sys, os, json; sys.path.insert(0, os.getcwd())
from harness import *
from PIL import Image, ImageDraw, ImageFont
INIT = "const _c = URL.createObjectURL.bind(URL); URL.createObjectURL = (b) => { window.__lastBlob = b; return _c(b); }; HTMLAnchorElement.prototype.click = function () { window.__dl = window.__lastBlob; };"
res = {}
def ok(n, c, x=''): res[n] = bool(c); print(('PASS ' if c else 'FAIL ') + n + (f'  [{x}]' if x else ''))
infl = '''n => { let v = null; window.__app.avatar.root.traverse(o => { if (o.morphTargetDictionary && v === null && n in o.morphTargetDictionary) v = o.morphTargetInfluences[o.morphTargetDictionary[n]]; }); return v; }'''
logs=[]; tiles=[]; F = ImageFont.load_default(size=15)
with sync_playwright() as p:
    b, ctx, pg = open_page(p, logs, w=1400, h=860); ctx.add_init_script(INIT); pg.on('dialog', lambda d: d.accept()); load_app(pg)
    pg.click('#blankBtn')
    for ch, val in [('browDownLeft', '-0.5'), ('browDownRight', '1.8'), ('mouthFrownLeft', '5'), ('mouthFrownRight', '-3')]:
        n = pg.locator(f'.ch[data-channel="{ch}"] input[type=number]'); n.fill(val); n.dispatch_event('change')
    v = pg.evaluate('window.__app.state.session.expressions[0].values')
    ok('-0.5 and 1.8 accepted', v['browDownLeft'] == -0.5 and v['browDownRight'] == 1.8)
    ok('entries beyond range clamp to -1 / 2', v['mouthFrownLeft'] == 2 and v['mouthFrownRight'] == -1, f"{v['mouthFrownLeft']}, {v['mouthFrownRight']}")
    ok('avatar receives extended values', abs(pg.evaluate(infl, 'browDownLeft') + 0.5) < 1e-6 and abs(pg.evaluate(infl, 'browDownRight') - 1.8) < 1e-6)
    ok('slider position reflects 1.8', pg.locator('.ch[data-channel="browDownRight"] input[type=range]').input_value() == '1.8')
    ok('out-of-standard values highlighted', pg.locator('.ch[data-channel="browDownRight"] input[type=number].extended').count() == 1 and pg.locator('.ch[data-channel="browInnerUp"] input[type=number].extended').count() == 0)
    pg.click('#downloadBtn'); txt = pg.evaluate('async () => await window.__dl.text()'); d = json.loads(txt); open('work_ext.json', 'w').write(txt)
    ok('JSON v2 keeps extended values', d['formatVersion'] == 2 and d['expressions'][0]['values']['browDownLeft'] == -0.5 and d['expressions'][0]['values']['mouthFrownLeft'] == 2)
    pg.click('#newSessionBtn'); pg.set_input_files('#fileInput', 'work_ext.json'); pg.wait_for_function('window.__app.state.session.expressions.length === 1')
    pg.click('#downloadBtn'); d2 = json.loads(pg.evaluate('async () => await window.__dl.text()'))
    ok('round trip exact with extended values', d['expressions'] == d2['expressions'])
    pg.set_input_files('#fileInput', 'docs/example-session.json'); pg.wait_for_function('window.__app.state.session.expressions.length === 2')
    ok('formatVersion 1 file still loads without warnings', 'warning' not in pg.evaluate('document.getElementById("status").textContent'))
    pg.locator('#snapList li').nth(0).click(); pg.wait_for_timeout(200); pg.screenshot(path='shots/ext_ui.png')
    for lab, val in [('browDown = -1', -1), ('browDown = 0', 0), ('browDown = 1', 1), ('browDown = 2', 2)]:
        pg.evaluate('v => window.__app.avatar.setValues({browDownLeft: v, browDownRight: v})', val); pg.wait_for_timeout(250)
        pg.locator('#viewer').screenshot(path='shots/_t.png'); im = Image.open('shots/_t.png').convert('RGB')
        w, h = im.size; s = int(min(w, h) * 0.5); x0 = (w - s)//2; y0 = int(h * 0.2)
        im = im.crop((x0, y0, x0 + s, y0 + s)).resize((330, 330)); dr = ImageDraw.Draw(im); dr.rectangle((0, 0, 330, 24), fill=(20, 22, 26)); dr.text((6, 4), lab, fill=(240, 240, 240), font=F); tiles.append(im)
    b.close()
sheet = Image.new('RGB', (4 * 330, 330)); [sheet.paste(t, (i * 330, 0)) for i, t in enumerate(tiles)]; sheet.save('shots/browdown_gain.png')
print(f"{sum(res.values())}/{len(res)} passed; page errors: {[l for l in logs if 'PAGEERROR' in l][:3]}")
