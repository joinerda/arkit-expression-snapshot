import os, mimetypes, time
from playwright.sync_api import sync_playwright
os.environ.setdefault('PLAYWRIGHT_BROWSERS_PATH', os.path.abspath('.pw-browsers'))
ROOT = os.path.abspath(os.environ.get('SITE_ROOT', 'site')); ORIGIN = 'https://app.test'
mimetypes.add_type('application/javascript', '.mjs'); mimetypes.add_type('application/wasm', '.wasm'); mimetypes.add_type('model/gltf-binary', '.glb')
def serve(route):
    if '/__upload/' in route.request.url:
        name = route.request.url.rsplit('/', 1)[1]; data = route.request.post_data_buffer
        os.makedirs('work', exist_ok=True); open(os.path.join('work', name), 'wb').write(data)
        return route.fulfill(status=200, body='ok')
    path = route.request.url.split(ORIGIN, 1)[1].split('?')[0].split('#')[0]
    if path.endswith('/'): path += 'index.html'
    f = os.path.join(ROOT, path.lstrip('/'))
    if not os.path.isfile(f): return route.fulfill(status=404, body='not found')
    with open(f, 'rb') as fh: body = fh.read()
    route.fulfill(status=200, body=body, headers={'Content-Type': mimetypes.guess_type(f)[0] or 'application/octet-stream', 'Content-Length': str(len(body))})
def open_page(p, logs, w=1400, h=860, args=()):
    b = p.chromium.launch(headless=True, args=['--single-process','--no-zygote','--enable-unsafe-swiftshader','--ignore-gpu-blocklist', *args])
    ctx = b.new_context(viewport={'width': w, 'height': h}, accept_downloads=True)
    ctx.route(f'{ORIGIN}/**', serve)
    pg = ctx.new_page()
    pg.on('console', lambda m: logs.append(f'{m.type}: {m.text}'[:300]))
    pg.on('pageerror', lambda e: logs.append(f'PAGEERROR: {e}'[:300]))
    return b, ctx, pg
def load_app(pg, query='?test'):
    t0 = time.time(); pg.goto(f'{ORIGIN}/{query}')
    pg.wait_for_function('window.__app || document.getElementById("loading").textContent.includes("failed")', timeout=180000)
    return time.time() - t0
