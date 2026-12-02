from pathlib import Path
from playwright.sync_api import sync_playwright
import http.cookiejar, urllib.request, urllib.error, subprocess, os, time, tempfile, socket, sys, json
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(os.environ.get('NOEMA_CAPTURE_DIR',Path(__file__).resolve().parent/'previews'));OUT.mkdir(exist_ok=True,parents=True)
with tempfile.TemporaryDirectory() as tmp:
 with socket.socket() as so:
  so.bind(('127.0.0.1',0));port=so.getsockname()[1]
 url=f'http://127.0.0.1:{port}'
 p=subprocess.Popen([sys.executable,str(ROOT/'backend/server.py'),'--port',str(port)],env={**os.environ,'NOEMA_DATA':tmp},cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
 try:
  for i in range(100):
   try:
    j=json.loads(urllib.request.urlopen(url+'/api/health',timeout=.5).read());assert j['ok'];break
   except Exception:time.sleep(.1)
  else:raise RuntimeError('backend not ready: '+p.stderr.read().decode())
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('NOEMA_CHROME','/usr/bin/chromium'),args=['--no-sandbox'])
   for width,height in [(1440,960),(390,844)]:
    page=browser.new_page(viewport={'width':width,'height':height},device_scale_factor=1)
    errs=[];page.on('pageerror',lambda e:errs.append(str(e)))
    opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def relay(_,path,opts):
     req=urllib.request.Request(url+path,data=opts['body'].encode() if 'body' in opts else None,headers=opts.get('headers',{}),method=opts.get('method','GET'))
     try:res=opener.open(req)
     except urllib.error.HTTPError as e:res=e
     return {'code':res.code,'body':res.read().decode()}
    page.expose_binding('localApi',relay)
    s=(ROOT/'frontend/index.html').read_text()
    shim='<script>window.fetch=async(path,opts={})=>{const r=await window.localApi(path,opts);return {ok:r.code>=200&&r.code<300,json:async()=>JSON.parse(r.body)}};</script>'
    page.set_content(s.replace('<script>',shim+'<script>',1))
    page.wait_for_function("document.getElementById('who').textContent==='体验分析员'")
    assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),f'entry overflow {width}'
    page.screenshot(path=str(OUT/f'entry-{width}.png'),full_page=True)
    page.locator('#start-question').click();assert not page.locator('#work').is_hidden()
    page.wait_for_function("document.getElementById('current').textContent==='38,150.20'")
    assert '-7.48%' in page.locator('#delta').inner_text()
    page.screenshot(path=str(OUT/f'workspace-{width}.png'),full_page=True)
    assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),f'workspace overflow {width}'
    page.locator('#evidence').click();assert '来源' in page.locator('#dialog-body').inner_text();page.locator('#detail form button').click()
    page.locator('#project-drawer summary').click();page.locator('#analysis-title').fill('零售分析专题');page.locator('#create-analysis').click()
    page.wait_for_function("document.querySelector('#analysis-select').value !== ''")
    page.locator('#question-form button[type=submit]').click()
    page.wait_for_function("document.querySelector('#steps').children.length > 0")
    page.locator('#save-report').click()
    page.wait_for_function("document.getElementById('detail').open")
    assert 'PDF' in page.locator('#dialog-body').inner_text()
    page.locator('#detail form button').click()
    page.locator('#theme').click();assert page.evaluate('document.documentElement.dataset.theme')=='dark'
    assert not page.evaluate('document.documentElement.scrollWidth>innerWidth'),f'dark overflow {width}'
    if width==1440:page.screenshot(path=str(OUT/'workspace-dark-1440.png'),full_page=True)
    assert not errs,errs
    page.close()
   browser.close()
  print('PASS: real API via test bridge + visual screenshots at 1440/390; 38,150.20 & -7.48%, provenance, projects, reports, theme, no overflow, no JS errors')
 finally:
  p.terminate();p.wait(timeout=5)
