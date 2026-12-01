import sys, os, json; sys.path.insert(0, os.getcwd())
from harness import *
from PIL import Image, ImageDraw, ImageFont
PAIRS = [
 ('browDownL+R = 1', {'browDownLeft':1,'browDownRight':1}, 'FACS AU04 BrowLowerer'),
 ('mouthFrownL+R = 1', {'mouthFrownLeft':1,'mouthFrownRight':1}, 'FACS AU15 LipCornerDepressor'),
 ('noseSneerL+R = 1', {'noseSneerLeft':1,'noseSneerRight':1}, 'FACS AU09 NoseWrinkler'),
 ('mouthSmileL+R = 1', {'mouthSmileLeft':1,'mouthSmileRight':1}, 'FACS AU12 LipCornerPuller'),
]
logs=[]; rows=[]
F = ImageFont.load_default(size=15)
def shot(pg, label):
    pg.wait_for_timeout(250); pg.locator('#viewer').screenshot(path='shots/_t.png'); im = Image.open('shots/_t.png').convert('RGB')
    w, h = im.size; s = int(min(w, h)*0.62); x0 = (w-s)//2; y0 = int(h*0.17)
    im = im.crop((x0, y0, x0+s, y0+s)).resize((360, 360)); d = ImageDraw.Draw(im); d.rectangle((0,0,360,26), fill=(20,22,26)); d.text((6,5), label, fill=(240,240,240), font=F); return im
with sync_playwright() as p:
    b, ctx, pg = open_page(p, logs, w=1500, h=900); load_app(pg)
    pg.evaluate('() => { window.__app.avatar.setReference(null); window.__app.avatar.setValues({}); }'); neutral = shot(pg, 'Neutral')
    for lab, vals, ref in PAIRS:
        pg.evaluate('() => window.__app.avatar.setReference(null)'); pg.evaluate('v => window.__app.avatar.setValues(v)', vals); a = shot(pg, 'ARKit ' + lab)
        pg.evaluate('r => window.__app.avatar.setReference(r, 1)', ref); c = shot(pg, ref + ' = 1')
        rows.append((a, c))
    # magnitude of morph displacement per target (max |delta| in cm) for a numeric comparison
    mags = pg.evaluate('''() => { const out = {}; window.__app.avatar.root.traverse(o => { if (!o.morphTargetDictionary) return; const g = o.geometry; for (const [n, i] of Object.entries(o.morphTargetDictionary)) { const a = g.morphAttributes.position[i]; let m = 0; for (let k = 0; k < a.count; k++) m = Math.max(m, Math.hypot(a.getX(k), a.getY(k), a.getZ(k))); out[n] = Math.max(out[n] || 0, m); } }); return out; }''')
    b.close()
sheet = Image.new('RGB', (3*360, len(rows)*360), (0,0,0))
for i, (a, c) in enumerate(rows): sheet.paste(neutral, (0, i*360)); sheet.paste(a, (360, i*360)); sheet.paste(c, (720, i*360))
sheet.save('shots/rocketbox_arkit_vs_facs.png')
for k in ['browDownLeft','mouthFrownLeft','noseSneerLeft','mouthSmileLeft','jawOpen','eyeBlinkLeft','FACS AU04 BrowLowerer','FACS AU15 LipCornerDepressor','FACS AU09 NoseWrinkler','FACS AU12 LipCornerPuller']:
    print(f'{k:32s} max displacement {mags[k]*100:.2f} cm' if mags[k] < 1 else f'{k:32s} {mags[k]:.4f} (units?)')
