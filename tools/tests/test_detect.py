import sys, os, json; sys.path.insert(0, os.getcwd())
from harness import *
CASES = [
 ('neutral', {}, None),
 ('eyeBlinkLeft=1', {'eyeBlinkLeft':1}, None),
 ('eyeBlinkRight=1', {'eyeBlinkRight':1}, None),
 ('jawOpen=0.6', {'jawOpen':.6}, None),
 ('mouthSmileLeft=1', {'mouthSmileLeft':1}, None),
 ('browDown=1', {'browDownLeft':1,'browDownRight':1}, None),
 ('yaw +20', {}, {'yaw':20,'pitch':0,'roll':0}),
 ('pitch +15', {}, {'yaw':0,'pitch':15,'roll':0}),
 ('roll +15', {}, {'yaw':0,'pitch':0,'roll':15}),
]
KEYS = ['eyeBlinkLeft','eyeBlinkRight','jawOpen','mouthSmileLeft','mouthSmileRight','browDownLeft','browDownRight','browInnerUp','mouthFrownLeft']
logs=[]
with sync_playwright() as p:
    b, ctx, pg = open_page(p, logs, w=1500, h=900); load_app(pg)
    pg.evaluate('async () => { await window.__app.capture.init(); }'); print('delegate', pg.evaluate('window.__app.capture.delegate'))
    for name, vals, head in CASES:
        r = pg.evaluate('''([v, h]) => { const a = window.__app.avatar; a.setReference(null); a.setValues(v); a.setHeadPose(h); a.frame('face');
            const c = a.snapshotCanvas(); return window.__app.capture.detect(c); }''', [vals, head])
        if not r: print(f'{name:18s} NO FACE'); continue
        v = r['values']; print(f"{name:18s} " + ' '.join(f"{k.replace('mouth','m').replace('eye','e').replace('brow','b')}={v[k]:.2f}" for k in KEYS) + f"  head={r['head']}")
    b.close()
print('\n'.join(l for l in logs if 'GPU stall' not in l and 'INFO' not in l)[:1500])
