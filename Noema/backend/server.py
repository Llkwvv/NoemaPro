"""Noema isolated development slice. Standard-library only; no external calls."""
import argparse, csv, io, json, os, re, secrets, sqlite3, uuid
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import features

ROOT=Path(__file__).resolve().parents[1]
DATA=Path(os.environ.get('NOEMA_DATA',ROOT/'runtime')).resolve()
ACCOUNTS={'analyst':('体验分析员',('1109','1110')),'viewer':('体验观察员',('1109',)),'guest':('未授权体验身份',())}
METRICS={'net':'净记录金额','sales':'销售记录金额','returns':'退货记录金额','count':'记录数'}
MONTHS=['2026-02','2026-03']; VERSION='synthetic-retail-v1'
FIXTURES=[('1109','2026-02',4423500,-300000),('1109','2026-03',4215020,-400000),('1110','2026-02',4800000,-270000),('1110','2026-03',5100000,-310000)]
class Problem(Exception):
 def __init__(self,status,code,message): self.status,self.code,self.message=status,code,message

def init():
 DATA.mkdir(parents=True,exist_ok=True)
 with closing(sqlite3.connect(DATA/'source.sqlite')) as db, db:
  db.execute('CREATE TABLE IF NOT EXISTS sales(id INTEGER PRIMARY KEY, store TEXT NOT NULL, month TEXT NOT NULL, kind INTEGER NOT NULL CHECK(kind IN (0,1)), cents INTEGER NOT NULL)')
  if not db.execute('SELECT 1 FROM sales LIMIT 1').fetchone():
   db.executemany('INSERT INTO sales(store,month,kind,cents) VALUES(?,?,?,?)',[(s,m,k,v) for s,m,a,b in FIXTURES for k,v in [(0,a),(1,b)]])
 with closing(sqlite3.connect(DATA/'state.sqlite')) as db, db:
  db.executescript('''CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user TEXT NOT NULL); CREATE TABLE IF NOT EXISTS results(id TEXT PRIMARY KEY, owner TEXT NOT NULL, created TEXT NOT NULL, current_version INTEGER NOT NULL); CREATE TABLE IF NOT EXISTS executions(result_id TEXT NOT NULL, version INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(result_id,version));''')
  features.migrate(db)

def state():
 db=sqlite3.connect(DATA/'state.sqlite',timeout=5);db.row_factory=sqlite3.Row;return db

def source():
 db=sqlite3.connect((DATA/'source.sqlite').as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row;return db

def require(user,store=None):
 if not user or user not in ACCOUNTS: raise Problem(401,'identity_required','请先选择本地体验身份。')
 if not ACCOUNTS[user][1] or (store is not None and store not in ACCOUNTS[user][1]): raise Problem(403,'denied','当前身份没有所需数据授权。')

def parse(question,context=None):
 # Deliberately bounded local grammar, not an LLM; no fuzzy execution of unknown intent.
 q=question.strip().replace(' ',''); ctx=context or {}
 if not q or len(q)>300: raise Problem(422,'clarify','请输入明确的零售查询问题。')
 stores=list(dict.fromkeys(re.findall(r'门店(\d+)',q)))
 dates=[f'{y}-{int(m):02}' for y,m in re.findall(r'(20\d{2})[年\-](\d{1,2})(?:月)?',q)]
 keywords=[('净记录金额','net'),('净额','net'),('销售记录金额','sales'),('销售额','sales'),('退货记录金额','returns'),('退货金额','returns'),('记录数','count')]
 matches=list(dict.fromkeys(v for k,v in keywords if k in q));compare=bool(re.search('对比|比较|相比|环比|变化|下降|增长',q))
 # Reject unsupported requests, even when a supported phrase also appears.
 residual=re.sub(r'门店\d+|20\d{2}[年\-]\d{1,2}月?|净记录金额|净额|销售记录金额|销售额|退货记录金额|退货金额|记录数|请|查询|查看|分析|计算|的|是多少|多少|对比|比较|相比|环比|变化|下降|增长|和|与|及|、|，|。|？|\?|！|本期|上期|改为|更新|改成|一下','',q)
 if residual or len(stores)>1 or len(matches)>1 or len(dates)>2 or (len(dates)==2 and not compare): raise Problem(422,'unsupported','当前本地解析器只支持明确的单门店、单指标、单期或两期比较；复杂问题未执行。')
 store=stores[0] if stores else ctx.get('store'); metric=matches[0] if matches else ctx.get('metric'); month=dates[0] if dates else ctx.get('month'); baseline=dates[1] if len(dates)==2 else (ctx.get('baseline') if compare else None)
 missing=[n for n,v in [('门店',store),('指标',metric),('期间',month),('比较期',baseline if compare else True)] if not v]
 if missing: raise Problem(422,'clarify','还需要明确：'+'、'.join(missing)+'。可用完整问句补充。')
 return dict(store=store,metric=metric,month=month,baseline=baseline)

def calculate(user,scope):
 if not isinstance(scope,dict): raise Problem(400,'invalid','条件必须为对象。')
 s=scope.get('store');m=scope.get('metric');p=scope.get('month');b=scope.get('baseline')
 if not all(isinstance(x,str) for x in [s,m,p]) or (b is not None and not isinstance(b,str)): raise Problem(422,'clarify','需要明确门店、指标及期间。')
 require(user,s)
 if m not in METRICS: raise Problem(422,'unsupported','该指标尚未实现。')
 if p not in MONTHS or (b is not None and b not in MONTHS): raise Problem(422,'not_covered','所选期间不在样例覆盖范围。')
 if b==p: raise Problem(422,'invalid','比较期不能与本期相同。')
 with closing(source()) as db:
  rows=[dict(r) for r in db.execute('SELECT id,store,month,kind,cents FROM sales WHERE store=? AND month IN (?,?) ORDER BY month,id',(s,p,b or p))]
 def total(period):
  a=[r for r in rows if r['month']==period]
  if not a: return None
  return {'net':sum(r['cents'] for r in a),'sales':sum(r['cents'] for r in a if r['kind']==0),'returns':-sum(r['cents'] for r in a if r['kind']==1),'count':len(a)}[m]
 cur=total(p); prev=total(b) if b else None
 if cur is None or (b and prev is None): raise Problem(422,'no_records','条件下没有匹配记录，未覆盖历史有效结果。')
 return {'scope':dict(store=s,metric=m,month=p,baseline=b),'label':METRICS[m],'unit':'条' if m=='count' else '元','current':cur,'previous':prev,'delta':cur-prev if prev is not None else None,'pct':round((cur-prev)/abs(prev)*100,2) if prev not in (None,0) else None,'rows':rows,'source':VERSION,'formula':{'net':'带符号金额求和','sales':'销售标记0金额求和','returns':'退货标记1金额求和取反','count':'匹配记录数，非订单数'}[m],'synthetic':True,'created':datetime.now(timezone.utc).isoformat()}

def get_result(db,user,rid,version=None):
 r=db.execute('SELECT * FROM results WHERE id=? AND owner=?',(rid,user)).fetchone()
 if not r: raise Problem(404,'not_found','未找到可访问的分析记录。')
 v=version if version is not None else r['current_version']; e=db.execute('SELECT payload FROM executions WHERE result_id=? AND version=?',(rid,v)).fetchone()
 if not e: raise Problem(404,'not_found','未找到可访问的执行版本。')
 data=json.loads(e['payload']);require(user,data['scope']['store']);return dict(data,id=rid,version=v,current_version=r['current_version'],analysis_id=r['analysis_id'],stale=features.item_stale(db,user,rid,Problem))

def execute(user,body):
 require(user); op=body.get('operation','new'); rid=body.get('id'); expected=body.get('expected_version')
 if op not in ('new','update'): raise Problem(422,'clarify','请选择新增或更新。')
 with closing(state()) as db:
  ctx=None
  aid=body.get('analysis_id')
  dependency=body.get('depends_on')
  if aid is not None:features.analysis(db,user,aid,Problem)
  if op=='update':
   if not isinstance(rid,str) or type(expected)!=int: raise Problem(422,'clarify','更新必须明确目标及当前版本。')
   old=get_result(db,user,rid); ctx=old['scope']
   if aid is not None and aid!=old.get('analysis_id'):raise Problem(422,'invalid','更新目标必须属于所选分析。')
   if dependency is not None:raise Problem(422,'invalid','更新不能变更依赖；请新增分析步骤。')
   if old['version']!=expected: raise Problem(409,'conflict','当前结果已更新，请重新读取后操作。')
  if 'question' in body:
   if not isinstance(body['question'],str): raise Problem(400,'invalid','问句必须为文本。')
   scope=parse(body['question'],ctx)
  else: scope=body.get('scope')
  data=calculate(user,scope);data['question']=body.get('question');data['operation']=op
  parent_version=None
  if dependency is not None:
   if op!='new' or aid is None:raise Problem(422,'invalid','从已有结果继续分析，必须明确所属分析及新增操作。')
   parent=db.execute('SELECT id,owner,current_version,analysis_id FROM results WHERE id=?',(dependency,)).fetchone()
   if not parent or parent['owner']!=user or parent['analysis_id']!=aid:raise Problem(404,'not_found','未找到可以依赖的分析步骤。')
   if features.item_stale(db,user,dependency,Problem):raise Problem(409,'stale_dependency','上游分析待重查，不可直接继续。')
   parent_version=parent['current_version']
  db.execute('BEGIN IMMEDIATE')
  try:
   if op=='update':
    old=get_result(db,user,rid)
    if old['version']!=expected: raise Problem(409,'conflict','结果已更新，旧请求不能覆盖。')
    version=expected+1; db.execute('UPDATE results SET current_version=? WHERE id=?',(version,rid))
   else:
    if dependency is not None:
     parent_latest=db.execute('SELECT owner,analysis_id,current_version FROM results WHERE id=?',(dependency,)).fetchone()
     if not parent_latest or parent_latest['owner']!=user or parent_latest['analysis_id']!=aid:
      raise Problem(404,'not_found','未找到可以依赖的分析步骤。')
     if parent_latest['current_version']!=parent_version or features.item_stale(db,user,dependency,Problem):
      raise Problem(409,'stale_dependency','上游结果已发生变化，请重新检查依赖后再执行。')
    rid=uuid.uuid4().hex;version=1;db.execute('INSERT INTO results(id,owner,created,current_version,analysis_id,depends_on_id,depends_on_version) VALUES(?,?,?,?,?,?,?)',(rid,user,data['created'],version,aid,dependency,parent_version))
   db.execute('INSERT INTO executions VALUES(?,?,?)',(rid,version,json.dumps(data,ensure_ascii=False)));db.commit()
  except: db.rollback();raise
  return dict(data,id=rid,version=version,current_version=version,analysis_id=old.get('analysis_id') if op=='update' else aid,stale=False)

class Handler(BaseHTTPRequestHandler):
 def reply(self,code,obj,headers=None):
  raw=json.dumps(obj,ensure_ascii=False).encode();self.send_response(code);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)))
  for k,v in (headers or {}).items(): self.send_header(k,v)
  self.end_headers();self.wfile.write(raw)
 def user(self):
  from http.cookies import SimpleCookie
  c=SimpleCookie();c.load(self.headers.get('Cookie','')); t=c.get('noema_session')
  if not t:return None
  with closing(state()) as db:
   r=db.execute('SELECT user FROM sessions WHERE token=?',(t.value,)).fetchone();return r['user'] if r else None
 def body(self):
  if self.headers.get('Content-Type','').split(';')[0]!='application/json':raise Problem(415,'invalid','需要 JSON。')
  try:
   n=int(self.headers.get('Content-Length','0'));assert 0<n<=20000;d=json.loads(self.rfile.read(n));assert isinstance(d,dict);return d
  except (ValueError,AssertionError):raise Problem(400,'invalid','请求格式错误。')
 def handle_api(self,method):
  path=urlsplit(self.path).path;user=self.user()
  if method=='POST':
   origin=self.headers.get('Origin');host=self.headers.get('Host');
   if origin and origin!=f'http://{host}':raise Problem(403,'denied','跨来源请求被拒绝。')
   body=self.body()
   if path=='/api/analyses':
    require(user)
    with closing(state()) as db:return self.reply(201,features.create_analysis(db,user,body.get('title'),Problem))
   if re.fullmatch(r'/api/analyses/[a-f0-9]{32}/reports',path):
    require(user);aid=path.split('/')[3]
    with closing(state()) as db:return self.reply(201,features.snapshot(db,user,aid,get_result,Problem))
   if path=='/api/login':
    u=body.get('user');
    if not isinstance(u,str) or u not in ACCOUNTS:raise Problem(400,'invalid','未知体验身份。')
    t=secrets.token_urlsafe(32)
    with closing(state()) as db,db:
     if self.headers.get('Cookie'):
      from http.cookies import SimpleCookie
      cookie=SimpleCookie();cookie.load(self.headers.get('Cookie',''));old=cookie.get('noema_session')
      if old:db.execute('DELETE FROM sessions WHERE token=?',(old.value,))
     db.execute('INSERT INTO sessions VALUES(?,?)',(t,u))
    return self.reply(200,{'user':u,'name':ACCOUNTS[u][0]}, {'Set-Cookie':f'noema_session={t}; HttpOnly; SameSite=Strict; Path=/'})
   if path=='/api/query':return self.reply(200,execute(user,body))
  if method=='GET':
   if path=='/api/health':return self.reply(200,{'ok':True,'mode':'local-synthetic','models':False})
   if path=='/api/analyses':
    require(user)
    with closing(state()) as db:return self.reply(200,{'analyses':features.list_analyses(db,user)})
   m=re.fullmatch(r'/api/analyses/([a-f0-9]{32})(/reports)?',path)
   if m:
    require(user);aid,child=m.groups()
    with closing(state()) as db:
     if child:return self.reply(200,{'reports':features.list_reports(db,user,aid,Problem)})
     return self.reply(200,{'analysis':features.analysis(db,user,aid,Problem),'results':features.list_analysis_results(db,user,aid,get_result,Problem)})
   m=re.fullmatch(r'/api/reports/([a-f0-9]{32})(/download)?',path)
   if m:
    require(user);rid,child=m.groups()
    with closing(state()) as db:report=features.get_report(db,user,rid,Problem)
    if not child:return self.reply(200,report)
    fmt=parse_qs(urlsplit(self.path).query).get('format',['html'])[0]
    if fmt=='html':raw=features.render_html(report);ctype='text/html; charset=utf-8';ext='html'
    elif fmt=='docx':raw=features.render_docx(report);ctype='application/vnd.openxmlformats-officedocument.wordprocessingml.document';ext='docx'
    elif fmt=='pdf':
     try:raw=features.render_pdf(report)
     except RuntimeError as err:raise Problem(501,'dependency_missing',str(err))
     ctype='application/pdf';ext='pdf'
    else:raise Problem(422,'invalid','不支持的报告格式。')
    self.send_response(200);self.send_header('Content-Type',ctype);self.send_header('Content-Disposition',f'attachment; filename="noema-report.{ext}"');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)));self.end_headers();return self.wfile.write(raw)
   if path=='/api/me':return self.reply(200,{'user':user,'name':ACCOUNTS[user][0] if user else None,'synthetic':True,'llm':False})
   if path=='/api/explore':
    require(user)
    stores=ACCOUNTS[user][1]
    with closing(source()) as db:
     marks=','.join('?' for _ in stores)
     groups=[dict(r) for r in db.execute(f'''SELECT store,month,COUNT(*) AS records,
      SUM(CASE WHEN kind=0 THEN cents ELSE 0 END) AS sales_cents,
      -SUM(CASE WHEN kind=1 THEN cents ELSE 0 END) AS returns_cents,
      SUM(cents) AS net_cents
      FROM sales WHERE store IN ({marks}) GROUP BY store,month ORDER BY store,month''',stores)]
     quality=dict(db.execute(f'''SELECT COUNT(*) AS rows,COUNT(DISTINCT id) AS distinct_ids,
      SUM(CASE WHEN cents IS NULL THEN 1 ELSE 0 END) AS missing_amount,
      SUM(CASE WHEN cents < 0 THEN 1 ELSE 0 END) AS signed_negative_rows
      FROM sales WHERE store IN ({marks})''',stores).fetchone())
    return self.reply(200,{'source':VERSION,'synthetic':True,'fields':['id','store','month','kind','cents'],
     'coverage':groups,'quality':quality,'note':'合成数据源概览，仅展示当前身份获准的门店；金额是整数分，负值包含退货，不是质量错误。'})
   if path=='/api/catalog':
    require(user)
    with closing(source()) as db:
     rows=[dict(r) for r in db.execute('SELECT store,month,COUNT(*) AS records FROM sales WHERE store IN ('+','.join('?' for _ in ACCOUNTS[user][1])+') GROUP BY store,month ORDER BY store,month',ACCOUNTS[user][1])]
    return self.reply(200,{'stores':ACCOUNTS[user][1],'months':MONTHS,'metrics':METRICS,'profile':rows,'source':VERSION,'synthetic':True})
   if path=='/api/history':
    require(user)
    with closing(state()) as db:
     out=[]
     for r in db.execute('SELECT id FROM results WHERE owner=? ORDER BY created DESC',(user,)):
      try: out.append(get_result(db,user,r['id']))
      except Problem as e:
       if e.code!='denied':raise
    return self.reply(200,{'results':out})
   match=re.fullmatch(r'/api/results/([a-f0-9]{32})(/csv|/versions)?',path)
   if match:
    require(user);rid,action=match.groups();qs=parse_qs(urlsplit(self.path).query);v=None
    if 'version' in qs:
     try:v=int(qs['version'][0])
     except ValueError:raise Problem(400,'invalid','无效版本。')
    with closing(state()) as db:
     result=get_result(db,user,rid,v)
     if action=='/versions':
      return self.reply(200,{'versions':[get_result(db,user,rid,r[0]) for r in db.execute('SELECT version FROM executions WHERE result_id=? ORDER BY version DESC',(rid,))]})
    if action=='/csv':
     buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=['id','store','month','kind','cents']);w.writeheader();w.writerows(result['rows']);raw=buf.getvalue().encode('utf-8-sig');self.send_response(200);self.send_header('Content-Type','text/csv; charset=utf-8');self.send_header('Content-Disposition','attachment; filename="noema-result.csv"');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)));self.end_headers();return self.wfile.write(raw)
    return self.reply(200,result)
  raise Problem(404,'not_found','接口不存在。')
 def do_GET(self):
  if urlsplit(self.path).path in ('/','/index.html'):
   raw=(ROOT/'frontend/index.html').read_bytes();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw);return
  self.dispatch('GET')
 def do_POST(self):self.dispatch('POST')
 def dispatch(self,method):
  try:self.handle_api(method)
  except Problem as e:self.reply(e.status,{'code':e.code,'message':e.message})
  except Exception:self.reply(500,{'code':'query_failure','message':'服务处理失败，未发布新结果。'})
 def log_message(self,*args):pass

def main():
 p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=5199);a=p.parse_args();init();print(f'Noema local development: http://127.0.0.1:{a.port}',flush=True);ThreadingHTTPServer(('127.0.0.1',a.port),Handler).serve_forever()
if __name__=='__main__':main()
