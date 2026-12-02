"""新版原型的代表性交互验看；仅访问本地静态页面与合成数据。"""
import csv
import io
import json
import os
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
from playwright.sync_api import sync_playwright

BASE=os.environ.get('NOEMA_PREVIEW_URL','http://127.0.0.1:5198')
BROWSER=os.environ['NOEMA_BROWSER']
CAPTURE=Path(os.environ.get('NOEMA_CAPTURE_DIR',tempfile.mkdtemp(prefix='noema-check-')))
CAPTURE.mkdir(parents=True,exist_ok=True)
checks=[]
def record(name):
    checks.append(name)
    print('通过：'+name,flush=True)

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=BROWSER,headless=True,args=['--no-sandbox'])
    ctx=browser.new_context(viewport={'width':1440,'height':1000},accept_downloads=True)
    page=ctx.new_page();errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    def click(a,**kw):page.locator('[data-action="'+a+'"]').filter(**kw).first.click()
    def login(who):page.locator('[data-action="login"][data-id="'+who+'"]').click()
    def state():return page.evaluate("()=>JSON.parse(localStorage.getItem('noema-prototype-v2'))")
    def active():
        data=state();id=page.evaluate("()=>new URLSearchParams(location.search).get('analysis')")
        return next(s for s in data['sessions'] if s['id']==id)
    def ask(text):
        page.locator('#question').fill(text);page.locator('#chat-form button').click()
    def confirm():
        page.locator('#confirm-form button.primary').click()
        page.wait_for_function("()=>!document.querySelector('[data-action=stop]')")
    def capture(name):page.screenshot(path=str(CAPTURE/(name+'.png')))
    def detail(i=0):
        id=active()['layers'][i]['id'];page.locator('[data-action="detail"][data-id="'+id+'"]').first.click()
    def download(action,name):
        with page.expect_download() as info:click(action)
        path=CAPTURE/name;info.value.save_as(str(path));return path
    def fresh():click('new')
    page.goto(BASE+'/case-analysis.html',wait_until='networkidle');capture('01-login')
    login('sales-chen');assert page.locator('.sidebar [data-action=space]').count()==2
    page.locator('.sidebar [data-action=space][data-space=retail]').click()
    ask('门店1109的销售为什么下降了？');assert page.locator('#confirm-form').count()==1
    confirm();s=active();sid=s['id'];assert s['layers'][0]['versions'][0]['result']['kpis'][0]['value']=='38,150.20'
    assert len(s['layers'])==1 and len(s['layers'][0]['versions'][0]['result']['kpis'])==3
    assert page.locator('#question').input_value()==''
    capture('02-retail-overview')
    record('销售授权入口→提问→范围确认→仅展示所选指标与变化')
    page.get_by_role('button',name='看下降集中在哪些商品',exact=False).click();confirm()
    assert len(active()['layers'])==2
    detail(1);assert '燕麦饼干' in page.locator('table').inner_text()
    click('evidence');assert page.locator('#evidence[open]').count()==1;click('close-evidence')
    csvpath=download('csv','products.csv');rows=list(csv.reader(io.StringIO(csvpath.read_text(encoding='utf-8-sig'))));assert len(rows)==7
    capture('03-products-detail');click('overview')
    ask('把门店改为1110');assert page.locator('[data-action=choose-add]').count()==1
    ask('可以');assert page.locator('[data-action=choose-add]').count()==1
    page.locator('#update-target').select_option(active()['layers'][0]['id']);click('choose-update')
    assert page.locator('select[name=scope]').input_value()=='1110';confirm()
    s=active();assert len(s['layers'][0]['versions'])==2 and s['layers'][1]['status']=='stale'
    assert s['layers'][0]['versions'][-1]['result']['kpis'][0]['value']!='38,150.20'
    page.locator('[data-action=recheck]').click();assert page.locator('[name=scope]').input_value()=='1110';click('cancel')
    record('动态方向只在聊天出现；新增与更新持续澄清；前层更新后依赖层待重查')
    detail(0);page.locator('#version').select_option('0');assert '38,150.20' in page.locator('.detail-result').inner_text();page.locator('#version').select_option('latest');click('overview')
    versions=len(active()['layers'][0]['versions']);ask('更新第一个问题，连接失败');confirm()
    assert len(active()['layers'][0]['versions'])==versions and page.locator('[data-action=retry]').count()==1
    click('retry');page.wait_for_function("()=>!document.querySelector('[data-action=stop]')");assert len(active()['layers'][0]['versions'])==versions+1
    ask('更新第一个问题，门店1109');page.locator('#confirm-form button.primary').click();click('stop');page.wait_for_timeout(800);assert len(active()['layers'][0]['versions'])==versions+1
    record('旧版本可回看；失败与停止保留成功结果，重试产生新版本')
    ask('总结一下');assert page.locator('.result-scroll').inner_text().find('待重新核查')>=0
    click('report');assert len(active()['reports'][-1]['results'])==1
    pdf=download('pdf','analysis.pdf');docx=download('docx','analysis.docx');assert pdf.read_bytes().startswith(b'%PDF-1.4')
    with zipfile.ZipFile(docx) as z:
        for f in z.namelist():
            if f.endswith(('.xml','.rels')):ET.fromstring(z.read(f))
        document=z.read('word/document.xml').decode();assert '38,150.20' not in document and '待重新核查' in document and '<w:tbl>' in document
        assert any(n.startswith('word/media/') for n in z.namelist())
    report_before=active()['reports'][-1];click('overview');ask('更新第一个问题，门店1109');confirm();assert active()['reports'][-1]==report_before
    record('综合小结与PDF/DOCX下载；失效结果排除，快照后续不改写，DOCX含可编辑表与图表')
    click('logout');login('sales-zhou');assert page.locator('[data-action=reuse]').count()==1 and page.locator('#question').is_disabled()
    original=next(s for s in state()['sessions'] if s['id']==sid)
    click('reuse');page.wait_for_load_state('networkidle');assert active()['owner']=='sales-zhou' and active()['id']!=sid
    ask('更新第一个问题，门店1110');confirm();assert next(s for s in state()['sessions'] if s['id']==sid)==original
    page.goto(BASE+'/history.html');assert page.locator('[data-action=delete]').count()==1
    record('同部门第二账号只读→复用→修改副本，原分析不变；成员无他人删除入口')
    page.goto(BASE+'/case-analysis.html?workspace=hr&analysis='+sid);assert '无权访问' in page.locator('#app').inner_text()
    click('logout');login('hr-xu');assert '无权访问' in page.locator('#app').inner_text();click('home');assert page.locator('.sidebar [data-action=space]').count()==1
    page.locator('.sidebar [data-action=space][data-space=hr]').click();ask('评估人员配置是否合理');confirm()
    r=active()['layers'][0]['versions'][-1]['result'];assert sum(x['headcount'] for x in r['rows'])==600
    page.get_by_role('button',name='讨论本轮判断标准',exact=False).click();page.locator('[name=threshold]').fill('8');confirm();assert '8%' in active()['layers'][1]['versions'][-1]['result']['insight']
    ask('新增查看员工姓名薪资明细');confirm();detail(2);assert '600' in page.locator('.detail-result').inner_text();click('next');assert '第 2/75 页' in page.locator('.pagination').inner_text()
    path=download('csv','employees.csv');assert len(list(csv.reader(io.StringIO(path.read_text(encoding='utf-8-sig')))))==601
    capture('04-hr-detail');before=active()['layers'][2]['versions'];ask('简单一点');assert active()['layers'][2]['versions']==before;ask('详细解释');assert active()['layers'][2]['versions']==before
    record('部门直接地址隔离；人资600人事实→讨论确认阈值→员工明细分页及完整CSV，解释深度不改数据')
    fresh();ask('2026年6月综合人力成本');page.wait_for_function("()=>!document.querySelector('[data-action=stop]')");r=active()['layers'][0]['versions'][-1]['result'];assert len(r['kpis'])==1 and r['conditions']['compare']==''
    record('完整单步直接回答，不补比较期或额外构成卡片')
    click('logout');login('sales-lin');click('home');page.locator('.sidebar [data-action=space][data-space=ecommerce]').click()
    ask('支付金额下降了，不知道先查什么');confirm();assert active()['workspace']=='ecommerce'
    ask('新增比较零售和电商');assert len(active()['layers'])==1 and '分别分析' in page.locator('.messages').inner_text()
    fresh();ask('查看没有记录的商品');confirm();assert active()['layers'][0]['status']=='empty'
    fresh();ask('随便看看全部数据');assert len(active()['layers'])==0
    page.locator('.sidebar [data-action=space][data-space=retail]').click();ask('比较销售变化并核查库存');confirm()
    page.get_by_role('button',name='继续已提出的库存核查',exact=False).click();assert page.locator('[name=inventoryStart]').input_value()=='';confirm();detail(1);assert '-3' in page.locator('table').inner_text() and '9999-12-31' in page.locator('table').inner_text()
    assert '2026-03' not in page.locator('.detail-result>p.muted').inner_text()
    record('电商独立计算；无记录和无目的反馈；多目标承接与独立库存日期、负值和开放结束标记')
    click('overview');draft='还没有发送的内容';page.locator('#question').fill(draft);click('nav');assert page.locator('#question').input_value()==draft
    for width,height in [(1440,1000),(1280,800)]:
        page.set_viewport_size({'width':width,'height':height});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');capture('05-workspace-'+str(width))
    fresh();ask('新增2026-02-01至2026-03-31的销售明细');page.wait_for_function("()=>!document.querySelector('[data-action=stop]')");detail(0);data=active()['layers'][0]['versions'][-1]['result'];assert len(data['rows'])==24
    record('自定义日期跨月份按整个区间汇总，未继承对比期')
    for _ in range(3):
        fresh();ask('2026年3月门店1109净记录金额');page.wait_for_function("()=>!document.querySelector('[data-action=stop]')")
    page.goto(BASE+'/history.html');assert page.locator('[data-action=execution]').count()>0
    assert page.locator('[data-action=history-next]:not([disabled])').count()==1;click('history-next');assert '第 2/' in page.locator('.pagination').inner_text();capture('06-history')
    page.locator('#history-search').fill(original['title']);assert page.locator('.history-card').count()>=1
    page.on('dialog',lambda d:d.accept());card=page.locator('.history-card').filter(has_text=original['title']).first;card.locator('[data-action=delete]').click()
    record('导航折叠保留草稿；双桌面视口无整页溢出；历史搜索分页和管理员删除')
    assert not errors,errors
    record('全部代表性页面无未处理脚本异常')
    (CAPTURE/'results.json').write_text(json.dumps({'status':'PASS','checks':checks},ensure_ascii=False,indent=2))
    browser.close()
print('检查完成；临时产物：'+str(CAPTURE),flush=True)
