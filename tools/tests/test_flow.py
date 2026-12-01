import sys, os, json; sys.path.insert(0, os.getcwd())
from harness import *
CAM = os.path.abspath('work/fakecam.y4m')
INIT = """
window.__downloads = [];
const _c = URL.createObjectURL.bind(URL); URL.createObjectURL = (b) => { window.__lastBlob = b; return _c(b); };
const _click = HTMLAnchorElement.prototype.click;
HTMLAnchorElement.prototype.click = function () { if (this.download) { const b = window.__lastBlob; window.__downloads.push({ name: this.download, blob: b }); return; } return _click.call(this); };
"""
logs=[]; reqs=[]; results={}
def ok(name, cond, extra=''):
    results[name] = bool(cond); print(('PASS ' if cond else 'FAIL ') + name + (f'  [{extra}]' if extra else ''))
with sync_playwright() as p:
    b, ctx, pg = open_page(p, logs, w=1400, h=860, args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream', f'--use-file-for-fake-video-capture={CAM}'])
    ctx.grant_permissions(['camera'], origin=ORIGIN); ctx.add_init_script(INIT)
    pg.on('request', lambda r: reqs.append((r.method, r.url)))
    dialogs = []; pg.on('dialog', lambda d: (dialogs.append(d.message), d.accept()))
    load_app(pg)
    # --- capture ---
    pg.fill('#nextLabel', 'warm smile')
    pg.click('#cameraBtn'); pg.wait_for_function('window.__app.capture.cameraOn', timeout=60000)
    pg.wait_for_function('document.getElementById("video").videoWidth > 0', timeout=20000)
    ok('camera starts', True, pg.evaluate('document.getElementById("status").textContent'))
    pg.click('#captureBtn'); pg.wait_for_function('window.__app.state.session.expressions.length === 1 || document.getElementById("status").className.includes("warn")', timeout=20000)
    st = pg.evaluate('window.__app.state'); e = st['session']['expressions'][0] if st['session']['expressions'] else None
    ok('capture creates snapshot', e is not None, pg.evaluate('document.getElementById("status").textContent')[:90])
    ok('camera stopped after capture', not pg.evaluate('window.__app.capture.cameraOn') and pg.evaluate('document.getElementById("video").srcObject === null'))
    ok('label applied', e and e['label'] == 'warm smile')
    ok('detected values present (smile > 0.1)', e and e['detected']['mouthSmileLeft'] > 0.1 and e['detected']['mouthSmileRight'] > 0.1, e and f"smileL={e['detected']['mouthSmileLeft']} smileR={e['detected']['mouthSmileRight']} head={e['head']}")
    pg.screenshot(path='shots/flow_after_capture.png')
    # --- edit via UI ---
    num = pg.locator('.ch[data-channel="browDownLeft"] input[type=number]'); num.fill('0.7'); num.dispatch_event('change')
    e = pg.evaluate('window.__app.state.session.expressions[0]')
    ok('slider edit updates snapshot', e['values']['browDownLeft'] == 0.7 and e['detected']['browDownLeft'] != 0.7)
    ok('edited badge shown', pg.locator('#snapList li .badge').first.text_content() == 'edited')
    pg.check('#linkChk'); num2 = pg.locator('.ch[data-channel="mouthFrownLeft"] input[type=number]'); num2.fill('0.4'); num2.dispatch_event('change')
    e = pg.evaluate('window.__app.state.session.expressions[0]')
    ok('Link L/R mirrors partner', e['values']['mouthFrownRight'] == 0.4)
    pg.uncheck('#linkChk')
    jl = pg.locator('.ch[data-channel="jawLeft"] input[type=number]'); pg.check('#linkChk'); jl.fill('0.3'); jl.dispatch_event('change'); pg.uncheck('#linkChk')
    e = pg.evaluate('window.__app.state.session.expressions[0]')
    ok('Link L/R ignores directional jawLeft/jawRight', e['values']['jawLeft'] == 0.3 and e['values']['jawRight'] == e['detected']['jawRight'])
    # --- blank, duplicate, rename, select earlier, delete ---
    pg.fill('#nextLabel', 'manual anger'); pg.click('#blankBtn')
    pg.fill('.ch[data-channel="browDownRight"] input[type=number]', '0.9'); pg.locator('.ch[data-channel="browDownRight"] input[type=number]').dispatch_event('change')
    pg.click('#dupBtn'); pg.fill('#labelInput', 'manual anger v2')
    n = pg.evaluate('window.__app.state.session.expressions.length'); ok('blank + duplicate -> 3 snapshots', n == 3)
    pg.locator('#snapList li').nth(0).click()
    ok('select earlier snapshot loads its values into sliders', pg.locator('.ch[data-channel="browDownLeft"] input[type=range]').input_value() == '0.7')
    infl = pg.evaluate('''() => { let v = null; window.__app.avatar.root.traverse(o => { if (o.morphTargetDictionary && v === null && 'browDownLeft' in o.morphTargetDictionary) v = o.morphTargetInfluences[o.morphTargetDictionary.browDownLeft]; }); return v; }''')
    ok('avatar shows selected snapshot', abs(infl - 0.7) < 1e-6, f'influence={infl}')
    pg.locator('#snapList li').nth(1).click(); pg.click('#delBtn')
    labels = pg.evaluate('window.__app.state.session.expressions.map(e => e.label)')
    ok('delete removes only selected', labels == ['warm smile', 'manual anger v2'], str(labels))
    pg.locator('#snapList li').nth(1).click(); pg.click('#resetDetectedBtn') if not pg.locator('#resetDetectedBtn').is_disabled() else None
    ok('reset-to-detected disabled for manual snapshot', pg.locator('#resetDetectedBtn').is_disabled())
    # --- download ---
    pg.click('#downloadBtn'); dl = pg.evaluate('async () => { const d = window.__downloads.at(-1); return { name: d.name, text: await d.blob.text() }; }')
    doc = json.loads(dl['text']); open('work/session1.json', 'w').write(dl['text'])
    ok('download file name', dl['name'].startswith('arkit-expressions-') and dl['name'].endswith('.json'), dl['name'])
    ok('download schema', doc['format'] == 'arkit-expression-session' and doc['formatVersion'] == 2 and doc['valueRange'] == [-1, 2] and len(doc['channelOrder']) == 52 and len(doc['expressions']) == 2)
    ok('each expression has 52 values', all(len(x['values']) == 52 for x in doc['expressions']))
    ok('no image data in JSON', 'data:image' not in dl['text'] and len(dl['text']) < 30000, f'{len(dl["text"])} bytes')
    # --- new session then upload round trip ---
    pg.click('#newSessionBtn'); ok('new session clears', pg.evaluate('window.__app.state.session.expressions.length') == 0)
    pg.set_input_files('#fileInput', 'work/session1.json'); pg.wait_for_function('window.__app.state.session.expressions.length === 2')
    pg.click('#downloadBtn'); dl2 = pg.evaluate('async () => await window.__downloads.at(-1).blob.text()'); doc2 = json.loads(dl2)
    strip = lambda d: [{k: v for k, v in x.items()} for x in d['expressions']]
    ok('upload -> download round trip preserves expressions exactly', strip(doc) == strip(doc2))
    # edit after upload
    pg.locator('#snapList li').nth(0).click(); pg.fill('.ch[data-channel="cheekPuff"] input[type=number]', '0.25'); pg.locator('.ch[data-channel="cheekPuff"] input[type=number]').dispatch_event('change')
    pg.click('#downloadBtn'); doc3 = json.loads(pg.evaluate('async () => await window.__downloads.at(-1).blob.text()'))
    ok('edit after upload is saved', doc3['expressions'][0]['values']['cheekPuff'] == 0.25 and doc3['expressions'][1] == doc['expressions'][1])
    # --- bad files ---
    open('work/bad.json', 'w').write('{not json'); pg.set_input_files('#fileInput', 'work/bad.json'); pg.wait_for_timeout(300)
    ok('invalid JSON rejected, session kept', 'Could not load' in pg.evaluate('document.getElementById("status").textContent') and pg.evaluate('window.__app.state.session.expressions.length') == 2)
    weird = json.loads(dl['text']); weird['expressions'][0]['values']['fooBar'] = 0.5; weird['expressions'][0]['values']['jawOpen'] = 2.7
    open('work/weird.json', 'w').write(json.dumps(weird)); pg.set_input_files('#fileInput', 'work/weird.json'); pg.wait_for_timeout(300)
    s = pg.evaluate('document.getElementById("status").textContent'); v = pg.evaluate('window.__app.state.session.expressions[0].values')
    ok('unknown channel + out-of-range value reported and clamped', 'fooBar' in s and 'clamped' in s and v['jawOpen'] == 2 and 'fooBar' not in v)
    ok('no replace prompt when session already downloaded', not any('Replace' in m for m in dialogs), str(dialogs[:3]))
    ft = {'version':1,'label':'from FacialTest','channels':doc['channelOrder'],'frames':[{'time':0,'weights':[0.5]*52,'present':[True]*52,'hasHead':False,'headEuler':[0,0,0]}]}
    open('work/facetake.json','w').write(json.dumps(ft)); pg.set_input_files('#fileInput', 'work/facetake.json'); pg.wait_for_timeout(300)
    ok('FacialTest FaceTake JSON imports', pg.evaluate('window.__app.state.session.expressions[0].values.jawOpen') == 0.5)
    # --- privacy audit ---
    store = pg.evaluate('async () => ({ ls: localStorage.length, ss: sessionStorage.length, idb: (await indexedDB.databases()).length, caches: (await caches.keys()).length })')
    ok('nothing written to browser storage', store == {'ls': 0, 'ss': 0, 'idb': 0, 'caches': 0}, str(store))
    ext = [u for m, u in reqs if not u.startswith(ORIGIN) and not u.startswith('blob:') and not u.startswith('data:')]
    posts = [u for m, u in reqs if m != 'GET']
    ok('no requests leave the site origin', not ext, str(ext[:3]))
    ok('no uploads (non-GET requests)', not posts, str(posts[:3]))
    pg.locator('#snapList li').nth(0).click(); pg.wait_for_timeout(200); pg.screenshot(path='shots/flow_final.png')
    b.close()
print(f"\n{sum(results.values())}/{len(results)} passed")
print('\n'.join(l for l in logs if ('error' in l.lower() or 'PAGEERROR' in l) and 'GPU stall' not in l)[:1200])
