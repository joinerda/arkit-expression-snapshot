import sys, os, json; sys.path.insert(0, os.getcwd())
from harness import *
from PIL import Image, ImageDraw, ImageFont
POSES = [
 ('Neutral', {}),
 ('Smile', {'mouthSmileLeft':.85,'mouthSmileRight':.85,'cheekSquintLeft':.5,'cheekSquintRight':.5,'eyeSquintLeft':.3,'eyeSquintRight':.3}),
 ('Sad / frown', {'mouthFrownLeft':.85,'mouthFrownRight':.85,'browInnerUp':.8,'mouthShrugLower':.35,'mouthPressLeft':.2,'mouthPressRight':.2}),
 ('Anger (brow down)', {'browDownLeft':.95,'browDownRight':.95,'eyeSquintLeft':.45,'eyeSquintRight':.45,'noseSneerLeft':.35,'noseSneerRight':.35,'mouthPressLeft':.55,'mouthPressRight':.55}),
 ('Disgust', {'noseSneerLeft':.85,'noseSneerRight':.85,'mouthUpperUpLeft':.6,'mouthUpperUpRight':.6,'browDownLeft':.4,'browDownRight':.4,'mouthFrownLeft':.3,'mouthFrownRight':.3}),
 ('Contempt (one-sided)', {'mouthSmileLeft':.0,'mouthDimpleLeft':.7,'mouthPressLeft':.3,'mouthLeft':.2,'eyeSquintLeft':.2}),
 ('Surprise', {'browInnerUp':.85,'browOuterUpLeft':.85,'browOuterUpRight':.85,'eyeWideLeft':.7,'eyeWideRight':.7,'jawOpen':.35}),
 ('Fear', {'browInnerUp':.9,'browOuterUpLeft':.4,'browOuterUpRight':.4,'eyeWideLeft':.8,'eyeWideRight':.8,'mouthStretchLeft':.6,'mouthStretchRight':.6,'jawOpen':.15}),
 ('eyeBlinkLeft only', {'eyeBlinkLeft':1}),
]
logs=[]; tiles=[]
with sync_playwright() as p:
    b, ctx, pg = open_page(p, logs, w=1500, h=900); load_app(pg)
    for name, vals in POSES:
        pg.evaluate('v => window.__app.avatar.setValues(v)', vals); pg.wait_for_timeout(250)
        pg.locator('#viewer').screenshot(path='shots/_t.png'); im = Image.open('shots/_t.png').convert('RGB')
        w, h = im.size; s = min(w, h); im = im.crop(((w-s)//2, int(h*0.02), (w-s)//2+s, int(h*0.02)+s)).resize((420, 420))
        d = ImageDraw.Draw(im); d.rectangle((0,0,420,28), fill=(20,22,26)); d.text((8,7), name, fill=(240,240,240), font=ImageFont.load_default(size=16)); tiles.append(im)
    b.close()
sheet = Image.new('RGB', (3*420, 3*420), (0,0,0))
for i, t in enumerate(tiles): sheet.paste(t, ((i%3)*420, (i//3)*420))
sheet.save('shots/rocketbox_expressions.png'); print('ok', sheet.size)
print('\n'.join(l for l in logs if 'GPU stall' not in l)[:800])
