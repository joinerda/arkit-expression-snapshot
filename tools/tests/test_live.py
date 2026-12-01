import sys, os, json, time; sys.path.insert(0, os.getcwd())
from harness import *
URL = 'https://joinerda.github.io/arkit-expression-snapshot/?test'
CAM = os.path.abspath('work/fakecam.y4m')
logs=[]; bad=[]
with sync_playwright() as p:
    b = p.chromium.launch(headless=True, args=['--single-process','--no-zygote','--enable-unsafe-swiftshader','--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',f'--use-file-for-fake-video-capture={CAM}'])
    ctx = b.new_context(viewport={'width':1400,'height':860}); ctx.grant_permissions(['camera'], origin='https://joinerda.github.io')
    import urllib.request
    fetched = []
    def live(route):
        u = route.request.url
        try:
            with urllib.request.urlopen(u, timeout=60) as r:
                body = r.read(); fetched.append((r.status, u.split('arkit-expression-snapshot')[-1], len(body)))
                route.fulfill(status=r.status, body=body, headers={'Content-Type': r.headers.get('Content-Type', 'application/octet-stream')})
        except urllib.error.HTTPError as e:
            fetched.append((e.code, u, 0)); route.fulfill(status=e.code, body=b'')
    ctx.route('https://joinerda.github.io/**', live)
    pg = ctx.new_page(); pg.on('pageerror', lambda e: logs.append(str(e)))
    pg.on('response', lambda r: bad.append(f'{r.status} {r.url}') if r.status >= 400 else None)
    t0 = time.time(); pg.goto(URL); pg.wait_for_function('window.__app || document.getElementById("loading").textContent.includes("failed")', timeout=180000)
    print('live load s', round(time.time()-t0,1), json.dumps(pg.evaluate('window.__app && window.__app.info.mapped')), 'head', pg.evaluate('window.__app && window.__app.info.head'))
    pg.click('#cameraBtn'); pg.wait_for_function('window.__app.capture.cameraOn', timeout=90000); pg.wait_for_function('document.getElementById("video").videoWidth > 0', timeout=20000)
    pg.click('#captureBtn'); pg.wait_for_function('window.__app.state.session.expressions.length === 1', timeout=30000)
    e = pg.evaluate('window.__app.state.session.expressions[0]')
    print('live capture ok: smileL', e['detected']['mouthSmileLeft'], 'camera off', not pg.evaluate('window.__app.capture.cameraOn'))
    pg.screenshot(path='shots/live.png'); b.close()
print('fetched from Pages:', len(fetched), 'files,', sum(x[2] for x in fetched)//1000, 'KB; non-200:', [x for x in fetched if x[0] != 200][:5])
print('HTTP errors:', bad[:5], 'page errors:', logs[:3])
