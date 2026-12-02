"""Full v0.4 local integration: API, protected asset views, immutable reports, browser."""
import csv, hashlib, io, json, os, socket, sqlite3, subprocess, sys, tempfile, time
import http.cookiejar, urllib.request, urllib.error, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

def run():
 with tempfile.TemporaryDirectory() as tmp:
  with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
  url=f'http://127.0.0.1:{port}'
  env=dict(os.environ,NOEMA_DATA=tmp)
  def start():
   p=subprocess.Popen([sys.executable,str(ROOT/'backend/server.py'),'--port',str(port)],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
   for _ in range(70):
    try:urllib.request.urlopen(url+'/api/health',timeout=.5);return p
    except OSError:time.sleep(.07)
   msg=p.stderr.read().decode() if p.poll() is not None else 'server timeout'
   p.terminate();raise RuntimeError(msg)
  def stop(p):p.terminate();p.wait(timeout=5);p.stdout.close();p.stderr.close()
  p=start()
  try:
   def make_client():return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
   def req(client,path,body=None,expect=200,binary=False,origin=None):
    h={'Content-Type':'application/json'} if body is not None else {}
    if origin is not None:h['Origin']=origin
    r=urllib.request.Request(url+path,data=json.dumps(body,ensure_ascii=False).encode() if body is not None else None,headers=h)
    try:out=client.open(r,timeout=8)
    except urllib.error.HTTPError as e:out=e
    raw=out.read();assert out.code==expect,(path,out.code,expect,raw[:1000]);return raw if binary else json.loads(raw)
   a=make_client();b=make_client();g=make_client()
   req(a,'/api/login',{'user':'analyst'});req(b,'/api/login',{'user':'viewer'});req(g,'/api/login',{'user':'guest'});
   assert req(g,'/api/analyses',expect=403)['code']=='denied'
   assert req(g,'/api/explore',expect=403)['code']=='denied'
   scope=req(b,'/api/explore');assert {r['store'] for r in scope['coverage']}=={'1109'} and scope['quality']['rows']==4
   assert {r['store'] for r in req(a,'/api/explore')['coverage']}=={'1109','1110'}
   assert req(a,'/api/analyses')['analyses']==[]
   print('PASS W01 session identity and default-deny analysis access')
   assert req(a,'/api/analyses',{'title':'  '},422)['code']=='clarify'
   unsafe=req(a,'/api/analyses',{'title':'<script>alert(1)</script>'},201);assert unsafe['title']=='<script>alert(1)</script>'
   project=req(a,'/api/analyses',{'title':'3月零售经营核对'},201);aid=project['id']
   assert len(req(a,'/api/analyses')['analyses'])==2
   req(a,'/api/query',{'operation':'new','analysis_id':unsafe['id'],'question':'2026年3月门店1109净额'})
   unsafe_report=req(a,f"/api/analyses/{unsafe['id']}/reports",{},201)
   escaped=req(a,f"/api/reports/{unsafe_report['id']}/download?format=html",binary=True).decode()
   assert '&lt;script&gt;' in escaped and '<script>alert(1)</script>' not in escaped
   assert req(b,f'/api/analyses/{aid}',expect=404)['code']=='not_found'
   assert req(b,f'/api/analyses/{aid}/reports',expect=404)['code']=='not_found'
   print('PASS W02 analyses create, list, ownership, validation')
   q='2026年3月门店1109净记录金额对比2026年2月'
   parent=req(a,'/api/query',{'operation':'new','analysis_id':aid,'question':q});parent_id=parent['id']
   child=req(a,'/api/query',{'operation':'new','analysis_id':aid,'depends_on':parent_id,'scope':{'store':'1110','metric':'returns','month':'2026-03','baseline':'2026-02'}})
   d=req(a,f'/api/analyses/{aid}');assert len(d['results'])==2 and not any(x['stale'] for x in d['results']); assert child['id']!=parent_id
   assert req(b,'/api/query',{'operation':'new','analysis_id':aid,'question':'2026年3月门店1109净额'},expect=404)['code']=='not_found'
   assert req(b,'/api/query',{'operation':'new','depends_on':parent_id,'question':'2026年3月门店1109净额'},expect=422)['code']=='invalid'
   print('PASS W03 linked multi-step analysis, independent results and dependency authorization')
   pre=req(a,f'/api/analyses/{aid}/reports',{},201)
   report_id=pre['id'];snap=req(a,f'/api/reports/{report_id}');assert len(snap['results'])==2 and not snap['unfinished']
   assert req(b,f'/api/reports/{report_id}',expect=404)['code']=='not_found'
   assert req(b,f'/api/reports/{report_id}/download?format=docx',expect=404)['code']=='not_found'
   assert req(a,f'/api/reports/{report_id}/download?format=svg',expect=422)['code']=='invalid'
   print('PASS W04 snapshot captures valid versions, reports private, strict format checking')
   html=req(a,f'/api/reports/{report_id}/download?format=html',binary=True).decode()
   assert '3月零售经营核对' in html and '合成' in html and '<table>' in html
   docx=req(a,f'/api/reports/{report_id}/download?format=docx',binary=True)
   assert docx[:2]==b'PK'
   with zipfile.ZipFile(io.BytesIO(docx)) as z:
    assert z.testzip() is None
    text=z.read('word/document.xml').decode();assert '3月零售经营核对' in text and '38,150.20' in text
   pdf=req(a,f'/api/reports/{report_id}/download?format=pdf',binary=True)
   assert pdf.startswith(b'%PDF')
   from pypdf import PdfReader
   pdf_text=''.join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)
   assert 'Noema' in pdf_text and '38,150.20' in pdf_text,pdf_text[:300]
   if os.getenv('NOEMA_SAMPLE_DIR'):
    sample=Path(os.environ['NOEMA_SAMPLE_DIR']);sample.mkdir(parents=True,exist_ok=True)
    (sample/'noema-sample-report.html').write_text(html,encoding='utf-8')
    (sample/'noema-sample-report.docx').write_bytes(docx)
    (sample/'noema-sample-report.pdf').write_bytes(pdf)
   print('PASS W05 downloadable HTML, editable DOCX, searchable PDF with evidence')
   update={'operation':'update','id':parent_id,'expected_version':1,'scope':{'store':'1110','metric':'net','month':'2026-03','baseline':'2026-02'}}
   new=req(a,'/api/query',update);assert new['version']==2
   d=req(a,f'/api/analyses/{aid}');stale=[r for r in d['results'] if r['id']==child['id']][0];assert stale['stale']
   assert req(a,'/api/query',{'operation':'new','analysis_id':aid,'depends_on':child['id'],'scope':child['scope']},expect=409)['code']=='stale_dependency'
   after=req(a,f'/api/analyses/{aid}/reports',{},201)
   assert (after['steps'],after['unfinished'])==(1,1)
   before_again=req(a,f'/api/reports/{report_id}');assert len(before_again['results'])==2 and before_again['results'][0]['version']==1
   assert req(a,f'/api/reports/{after["id"]}')['unfinished'][0]['reason']
   print('PASS W06 upstream update invalidates dependent step only; old snapshots immutable')
   bad=dict(update,expected_version=2,scope=dict(update['scope'],month='2030-01'))
   assert req(a,'/api/query',bad,422)['code']=='not_covered'
   assert req(a,f'/api/results/{parent_id}')['version']==2
   assert req(a,'/api/query',dict(update,expected_version=1),409)['code']=='conflict'
   assert req(a,f'/api/results/{parent_id}/versions')['versions'][1]['version']==1
   print('PASS W07 validation and stale writes never overwrite successful results')
   # Source database must be byte-for-byte unaffected by application writes.
   source=Path(tmp)/'source.sqlite';source_checksum=hashlib.sha256(source.read_bytes()).hexdigest()
   assert req(a,'/api/query',{'scope':{'store':'1109','metric':'net','month':'2026-03','baseline':None}},expect=200)['current']==3815020
   assert hashlib.sha256(source.read_bytes()).hexdigest()==source_checksum
   assert req(a,'/api/query',{'question':'2026年3月门店1109净额并删除数据库'},422)['code']=='unsupported'
   assert req(a,'/api/query',{'question':'2026年3月门店1109净额'},403,origin='http://attacker.example')['code']=='denied'
   print('PASS W08 source remains read-only; unsupported text and cross-origin POST rejected')
   stop(p);p=start()
   assert len(req(a,f'/api/analyses/{aid}')['results'])==2
   assert req(a,f'/api/reports/{report_id}')['results'][0]['version']==1
   print('PASS W09 restart persists analyses, version dependencies and report snapshots')
   # Login rotates session; previous cookie token is no longer valid.
   jar=a.handlers[0].cookiejar if hasattr(a.handlers[0],'cookiejar') else None
   req(a,'/api/login',{'user':'viewer'})
   assert req(a,f'/api/analyses/{aid}',expect=404)['code']=='not_found'
   print('PASS W10 identity switch revokes prior data access')
   if '--browser' in sys.argv:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
     browser=pw.chromium.launch(executable_path=os.getenv('NOEMA_CHROME','/usr/bin/chromium'),args=['--no-sandbox'])
     page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
     if '--bridge' in sys.argv:
      client=make_client()
      def relay(_,path,opts):
       h=opts.get('headers',{});data=opts.get('body');request=urllib.request.Request(url+path,data=data.encode() if data is not None else None,headers=h,method=opts.get('method','GET'))
       try:resp=client.open(request)
       except urllib.error.HTTPError as e:resp=e
       return {'code':resp.code,'body':resp.read().decode()}
      page.expose_binding('testHttp',relay)
      markup=(ROOT/'frontend/index.html').read_text()
      shim="<script>window.fetch=async(p,o={})=>{const r=await window.testHttp(p,o);return {ok:r.code>=200&&r.code<300,json:async()=>JSON.parse(r.body)}};</script>"
      page.set_content(markup.replace('<script>',shim+'<script>',1))
     else:page.goto(url)
     page.wait_for_function("document.getElementById('who').textContent==='体验分析员'")
     page.locator('#start-data').click()
     page.locator('#explore-detail').click()
     page.wait_for_function("document.getElementById('detail').open")
     assert '带负号记录' in page.locator('#dialog-body').inner_text()
     page.keyboard.press('Escape')
     page.locator('#analysis-title').fill('UI 联调专题')
     page.locator('#create-analysis').click()
     page.wait_for_function("!!document.getElementById('analysis-select').value")
     page.locator('#example').click();page.locator('#question-form button[type=submit]').click()
     page.wait_for_function("document.getElementById('current').textContent==='38,150.20'")
     page.locator('#steps button').first.wait_for()
     page.locator('#link-dependency').check()
     page.locator('#direct').evaluate('(e)=>e.open=true')
     page.locator('#store').select_option('1110');page.locator('#metric').select_option('returns');page.locator('#scope-form button[type=submit]').click()
     page.wait_for_function("document.querySelectorAll('#steps button').length===2")
     page.locator('#save-report').click()
     page.wait_for_function("document.getElementById('detail').open")
     assert 'HTML' in page.locator('#dialog-body').inner_text()
     page.keyboard.press('Escape')
     page.locator('#steps button').first.click()
     page.locator('#store').select_option('1110');page.locator('#metric').select_option('net');page.locator('#update-scope').click()
     page.wait_for_function("document.querySelector('#steps').textContent.includes('待重查')")
     assert page.locator('#step-area').is_visible()
     page.locator('#theme').click()
     page.emulate_media(reduced_motion='reduce')
     assert page.locator('#theme').evaluate('(el)=>getComputedStyle(el).transitionDuration')=='0s'
     for w in [1440,1280,390]:
      page.set_viewport_size({'width':w,'height':900})
      assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),w
     assert not errors,errors
     if os.getenv('NOEMA_CAPTURE_DIR'):
      dest=Path(os.environ['NOEMA_CAPTURE_DIR']);dest.mkdir(parents=True,exist_ok=True);page.set_viewport_size({'width':1440,'height':1000});page.screenshot(path=str(dest/'workspace.png'),full_page=True)
     browser.close()
     print('PASS W11 browser: data profiling, analysis creation, linked steps, report, stale, theme and viewport checks')
  finally:
   if p.poll() is None:stop(p)

if __name__=='__main__':run()
