"""Backward-compatible local state schema migration from v0.3 to v0.4."""
import json, os, socket, sqlite3, subprocess, sys, tempfile, time, http.cookiejar, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as tmp:
 state=Path(tmp)/'state.sqlite'
 with sqlite3.connect(state) as db:
  db.executescript('''CREATE TABLE sessions(token TEXT PRIMARY KEY,user TEXT NOT NULL);
    CREATE TABLE results(id TEXT PRIMARY KEY,owner TEXT NOT NULL,created TEXT NOT NULL,current_version INTEGER NOT NULL);
    CREATE TABLE executions(result_id TEXT NOT NULL,version INTEGER NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(result_id,version));''')
  result='a'*32
  d={'scope':{'store':'1109','metric':'net','month':'2026-03','baseline':None},'label':'净记录金额','unit':'元','current':3815020,'previous':None,'delta':None,'pct':None,'rows':[],'source':'synthetic-retail-v1','formula':'带符号金额求和','created':'2026-11-30T00:00:00+00:00'}
  db.execute('INSERT INTO results VALUES(?,?,?,?)',(result,'analyst',d['created'],1))
  db.execute('INSERT INTO executions VALUES(?,?,?)',(result,1,json.dumps(d,ensure_ascii=False)))
 with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 env=dict(os.environ,NOEMA_DATA=tmp)
 p=subprocess.Popen([sys.executable,str(ROOT/'backend/server.py'),'--port',str(port)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
 try:
  url=f'http://127.0.0.1:{port}'
  for _ in range(60):
   try:urllib.request.urlopen(url+'/api/health',timeout=.5);break
   except OSError:time.sleep(.05)
  else:raise RuntimeError('local server failed to start')
  client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
  r=client.open(urllib.request.Request(url+'/api/login',data=b'{"user":"analyst"}',headers={'Content-Type':'application/json'}));assert r.code==200
  old=json.loads(client.open(url+'/api/results/'+result).read());assert old['version']==1 and old['current']==3815020 and old['analysis_id'] is None
  created=json.loads(client.open(urllib.request.Request(url+'/api/analyses',data=json.dumps({'title':'老库迁移'}).encode(),headers={'Content-Type':'application/json'})).read());assert created['id']
  with sqlite3.connect(state) as db:
   names={r[1] for r in db.execute('PRAGMA table_info(results)')}
   assert {'analysis_id','depends_on_id','depends_on_version'}.issubset(names)
   assert db.execute('SELECT COUNT(*) FROM executions').fetchone()[0]==1
  print('PASS M01 v0.3 schema migration preserves old results, versions and new analyses')
 finally:
  p.terminate();p.wait(timeout=5)
