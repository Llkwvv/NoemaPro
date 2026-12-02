import csv, hashlib, io, json, os, socket, subprocess, sys, tempfile, time, urllib.request, urllib.error, http.cookiejar
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def hash_file(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def start(port,env):
 p=subprocess.Popen([sys.executable,str(ROOT/'backend/server.py'),'--port',str(port)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 for i in range(60):
  try:urllib.request.urlopen(f'http://127.0.0.1:{port}/api/me',timeout=1);return p
  except OSError:time.sleep(.05)
 p.terminate();raise RuntimeError('server did not start')
def stop(p):p.terminate();p.wait(timeout=5)
with tempfile.TemporaryDirectory() as temp:
 with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 base=f'http://127.0.0.1:{port}';env=dict(os.environ,NOEMA_DATA=temp);p=start(port,env)
 try:
  def client():return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
  def call(c,path,body=None,expect=200,raw=False):
   req=urllib.request.Request(base+path,data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'} if body is not None else {})
   try:r=c.open(req)
   except urllib.error.HTTPError as e:r=e
   assert r.code==expect,(path,r.code,expect,r.read());b=r.read();return b if raw else json.loads(b)
  a=client();v=client();g=client();source=Path(temp)/'source.sqlite';before=hash_file(source)
  call(a,'/api/catalog',expect=401);call(a,'/api/login',{'user':'analyst'});call(v,'/api/login',{'user':'viewer'});call(g,'/api/login',{'user':'guest'});assert call(g,'/api/catalog',expect=403)['code']=='denied';assert call(v,'/api/catalog')['stores']==['1109'];assert len(call(a,'/api/catalog')['profile'])==4
  print('PASS T01 identity, source catalog, default deny, scoped dataset')
  assert call(a,'/api/query',{'question':'净记录金额'},422)['code']=='clarify';assert call(a,'/api/query',{'question':'2026年3月门店1109净记录金额并删除数据库'},422)['code']=='unsupported';assert not call(a,'/api/history')['results']
  q='2026年3月门店1109净记录金额对比2026年2月';r=call(a,'/api/query',{'question':q});rid=r['id'];assert (r['current'],r['previous'],r['delta'],r['pct'])==(3815020,4123500,-308480,-7.48);assert sum(i['cents'] for i in r['rows'] if i['month']=='2026-03')==r['current'];print('PASS T02 bounded text query, clarification, unsupported intent, comparison reconciliation')
  data=call(a,f'/api/results/{rid}/csv',raw=True).decode('utf-8-sig');assert len(list(csv.DictReader(io.StringIO(data))))==4;assert call(v,f'/api/results/{rid}',expect=404)['code']=='not_found';call(v,f'/api/results/{rid}/csv',expect=404);call(v,f'/api/results/{rid}/versions',expect=404);assert call(v,'/api/query',{'question':'2026年3月门店1110净记录金额'},403)['code']=='denied';print('PASS T03 authorized complete CSV, cross-account access denied on all result endpoints')
  body={'operation':'update','id':rid,'expected_version':1,'scope':{'store':'1110','metric':'net','month':'2026-03','baseline':'2026-02'}};r2=call(a,'/api/query',body);assert r2['current']==4790000 and r2['version']==2;assert call(a,f'/api/results/{rid}?version=1')['current']==3815020;call(a,'/api/query',body,409);bad=dict(body,expected_version=2,scope=dict(body['scope'],month='2030-01'));assert call(a,'/api/query',bad,422)['code']=='not_covered';assert call(a,f'/api/results/{rid}')['version']==2;assert len(call(a,f'/api/results/{rid}/versions')['versions'])==2;print('PASS T04 explicit update, immutable old version, stale-write rejection, failure preservation')
  single=call(a,'/api/query',{'question':'2026年3月门店1109记录数'});assert single['current']==2 and single['previous'] is None and single['unit']=='条';assert hash_file(source)==before;print('PASS T05 single period and count semantics, source unchanged')
  stop(p);p=start(port,env);assert call(a,f'/api/results/{rid}')['version']==2;print('PASS T06 server restart, history and source version retained')
  if '--browser' in sys.argv:
   from playwright.sync_api import sync_playwright
   with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=os.environ.get('NOEMA_CHROME','/usr/bin/chromium'),args=['--no-sandbox']);page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));
    # In constrained environments use a test-only fetch adapter to the real API.
    if '--bridge' in sys.argv:
     bridge=client()
     def relay(_,path,options):
      headers=options.get('headers',{}); body=options.get('body');req=urllib.request.Request(base+path,data=body.encode() if body is not None else None,headers=headers,method=options.get('method','GET'))
      try:response=bridge.open(req)
      except urllib.error.HTTPError as e:response=e
      return {'status':response.code,'text':response.read().decode('utf8')}
     page.expose_binding('testHttp',relay)
     html=(ROOT/'frontend/index.html').read_text(); shim="<script>window.fetch=async(p,o={})=>{const r=await window.testHttp(p,o);return {ok:r.status>=200&&r.status<300,json:async()=>JSON.parse(r.text)}};</script>"
     page.set_content(html.replace('<script>\n',shim+'<script>\n',1))
    else:page.goto(base)
    page.wait_for_function("document.getElementById('who').textContent==='体验分析员'");page.locator('#start-data').click();page.locator('#profile button').first.wait_for();page.locator('#profile button').first.click();assert page.locator('#direct').get_attribute('open') is not None;page.locator('#back').click();page.locator('#start-question').click();page.locator('#example').click();page.locator('#question-form button[type=submit]').click();page.wait_for_function("document.getElementById('current').textContent==='38,150.20'");page.locator('#evidence').click();assert 'synthetic-retail-v1' in page.locator('#dialog-body').inner_text();page.keyboard.press('Escape');page.locator('#question').fill('2030年1月门店1109净记录金额');page.locator('#update-q').click();page.wait_for_function("document.getElementById('status').textContent.includes('已保留')");assert page.locator('#current').inner_text()=='38,150.20';page.locator('#theme').click();assert page.locator('html').get_attribute('data-theme')=='dark';page.locator('#theme').click();
    for w in [1440,1280,390]:
     page.set_viewport_size({'width':w,'height':900});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),w
    page.set_viewport_size({'width':1440,'height':1000});
    if os.getenv('NOEMA_CAPTURE_DIR'):
     d=Path(os.environ['NOEMA_CAPTURE_DIR']);d.mkdir(exist_ok=True,parents=True);page.screenshot(path=str(d/'workspace.png'),full_page=True);page.locator('#back').click();page.screenshot(path=str(d/'entry.png'),full_page=True);page.locator('#start-question').click()
    page.locator('#identity').select_option('guest');page.locator('#login').click();page.wait_for_function("document.getElementById('status').textContent.includes('没有所需数据授权')");assert not page.locator('#result').is_visible();assert not errors,errors;browser.close();print('PASS T07 browser: dual entry, query, evidence, failure retention, themes, responsive widths, identity reset, no pageerror')
 finally:stop(p)
