import sys, os; sys.path.insert(0, os.getcwd()); os.environ['SITE_ROOT']='conv'
from harness import *
logs=[]
with sync_playwright() as p:
    b, ctx, pg = open_page(p, logs)
    pg.goto(ORIGIN + '/convert.html')
    pg.wait_for_function('window.__done', timeout=300000)
    print('\n'.join(pg.evaluate('window.__log')))
    b.close()
print('\n'.join(l for l in logs if 'GPU stall' not in l and 'TGA' not in l)[:2000])
