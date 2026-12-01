import sys, os, json; sys.path.insert(0, os.getcwd())
from harness import *
from PIL import Image
import numpy as np
logs=[]
with sync_playwright() as p:
    b, ctx, pg = open_page(p, logs, w=1280, h=900); load_app(pg)
    pg.evaluate("() => { const a = window.__app.avatar; a.setValues({mouthSmileLeft:1, mouthSmileRight:1, browInnerUp:.6, eyeBlinkLeft:.0}); a.frame('face'); }")
    pg.wait_for_timeout(300); pg.locator('#viewer').screenshot(path='shots/_cam.png'); b.close()
im = Image.open('shots/_cam.png').convert('RGB'); w, h = im.size
tw, th = 640, 480; s = min(w / tw, h / th); cw, ch = int(tw * s), int(th * s)
im = im.crop(((w - cw)//2, (h - ch)//2, (w - cw)//2 + cw, (h - ch)//2 + ch)).resize((tw, th))
yuv = np.asarray(im.convert('YCbCr')).astype(np.uint8)
Y = yuv[..., 0]; U = yuv[::2, ::2, 1]; V = yuv[::2, ::2, 2]
with open('work/fakecam.y4m', 'wb') as f:
    f.write(b'YUV4MPEG2 W640 H480 F30:1 Ip A1:1 C420jpeg\n')
    for _ in range(30): f.write(b'FRAME\n'); f.write(Y.tobytes()); f.write(U.tobytes()); f.write(V.tobytes())
print('y4m', os.path.getsize('work/fakecam.y4m'))
