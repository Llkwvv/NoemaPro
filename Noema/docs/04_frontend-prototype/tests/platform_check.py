"""Noema platform prototype browser regression. Default: real local server.
--content-only: real Chromium DOM/events, storage shim on about:blank; not origin/navigation validation.
"""
import argparse,json,os,io,zipfile
from pathlib import Path
from playwright.sync_api import sync_playwright
parser=argparse.ArgumentParser();parser.add_argument('--base',default='http://127.0.0.1:5198');parser.add_argument('--content-only',action='store_true');parser.add_argument('--html',type=Path,default=Path(__file__).resolve().parents[1]/'index.html');parser.add_argument('--screens',type=Path);args=parser.parse_args()
passed=[];errors=[]
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox']);page=b.new_page(viewport={'width':1440,'height':900},accept_downloads=True);page.set_default_timeout(4000);page.on('pageerror',lambda e:errors.append(str(e)))
    if args.content_only:
        page.evaluate('''()=>{for(const k of ['localStorage','sessionStorage'])Object.defineProperty(window,k,{value:{data:{},getItem(k){return this.data[k]??null},setItem(k,v){this.data[k]=String(v)},removeItem(k){delete this.data[k]}}})}''');page.set_content(args.html.read_text())
    else:page.goto(args.base)
    def act(a,id=None):
        loc=page.locator(f'[data-act="{a}"]'+(f'[data-id="{id}"]' if id is not None else ''));loc.first.click()
    def nav(n):act('nav',n)
    def who(n):page.locator('#identity').select_option(n)
    def ask(s):page.locator('#question').fill(s);page.locator('#ask button').click();page.wait_for_timeout(450)
    def confirm():act('confirm');page.wait_for_timeout(450)
    def close():act('close-modal')
    def check(id,condition):
        assert condition,id;passed.append(id);print('PASS',id,flush=True)
    def txt(sel='#view'):return page.locator(sel).inner_text()
    def state():return page.evaluate('JSON.parse(localStorage.getItem("noema-platform-v3"))')
    def session():return state()['sessions'][0]
    def last():return session()['results'][-1]['versions'][-1]
    def manual(method,period='',group='',target='',dimension='group'):
        if not page.locator('#manual').evaluate('(e)=>e.open'):page.locator('#manual summary').click()
        for k,v in [('method',method),('period',period),('group',group),('target',target),('dimension',dimension)]:page.locator('#'+k).select_option(v)
        act('manual');page.wait_for_timeout(450)
    check('A01 双入口与授权目录','从业务问题开始' in txt() and '从数据开始' in txt() and '人资月度成本' not in txt())
    act('nav','analysis');check('A02 问数先选择来源','选择一个获准数据集' in txt());act('quick','retail');ask('随便看看');check('A03 模糊目标澄清','希望核查什么' in txt() and not session()['results'])
    ask('2026-03 门店1109净记录金额');check('A04 明确单步直接执行',last()['rows']==[['2026-03','1109',38150.2]] and page.locator('#pending').count()==0)
    act('evidence');check('A05 口径与来源','样例源行序号 2' in txt('#modal') and '净记录金额' in txt('#modal'));close()
    if args.screens:args.screens.mkdir(parents=True,exist_ok=True);page.screenshot(path=str(args.screens/'workbench-final.png'),full_page=True)
    act('recommend');check('A06 动态推荐可编辑','待确认' in txt() and page.locator('#pending-period').input_value()=='2026-03');page.locator('#pending-period').select_option('');confirm();check('A07 比较对账',last()['rows']==[['1109',41235,38150.2,-3084.8]])
    first=session()['results'][0]['id'];before=len(session()['results']);ask('2026-02 门店1109净记录金额');check('A08 歧义未执行',len(session()['results'])==before and '明确操作目标' in txt());ask('可以');check('A09 模糊答复仍不执行',len(session()['results'])==before and '仍需明确' in txt());page.locator('#ambiguity-target').select_option(first);act('ambiguity-update');confirm();check('A10 成功更新与依赖失效',len(session()['results'][0]['versions'])==2 and session()['results'][1]['stale'])
    act('oldversion');check('A11 回看旧版本','38,150.2' in txt('#modal') and '41,235' in txt('#modal'));close();ask('模拟查询失败');check('A12 失败保留旧结果',len(session()['results'][0]['versions'])==2 and '已有成功结果不变' in txt())
    act('result',first);act('saveasset');act('saveplan');act('report');check('A13 快照仅有效结果',len(state()['reports'][0]['results'])==1 and '待重查' in txt('#modal'))
    for action,magic in [('word',b'PK'),('pdf',b'%PDF')]:
        with page.expect_download() as dl:act(action)
        raw=Path(dl.value.path()).read_bytes();check('A14 '+action+' 文件签名',raw.startswith(magic))
        if action=='word':
            z=zipfile.ZipFile(io.BytesIO(raw));check('A15 Word 正文结构','word/document.xml' in z.namelist() and b'<w:document' in z.read('word/document.xml'))
    close();report=state()['reports'][0];manual('即席查询','2026-03','1109',first);act('confirm');act('stop');page.wait_for_timeout(450);check('A16 停止保留成功版本',len(session()['results'][0]['versions'])==2 and state()['reports'][0]==report)
    manual('即席查询','2026-03','1109');check('A17 直接操作不重复确认',page.locator('#pending').count()==0 and len(session()['results'])==3)
    with page.expect_download() as dl:act('csv')
    csv=Path(dl.value.path()).read_text(encoding='utf-8-sig');check('A18 完整 CSV','38150.2' in csv and '净记录金额' in csv)
    act('dashboard');act('save-board');check('A19 组合有效组件',len([x for x in state()['assets'] if x['kind']=='交互报表'][0]['widgets'])==2)
    a=state()['assets'][0]['id'];act('share',a);act('confirm-share',a);act('editgrant',a);page.locator('#editor').select_option('sales-zhou');act('confirm-grant',a);who('sales-zhou');nav('assets');check('A20 显式协作编辑与删除隔离',page.locator(f'[data-act=asset-edit][data-id="{a}"]').count()==1 and page.locator(f'[data-act=asset-delete][data-id="{a}"]').count()==0);act('asset-edit',a);page.locator('#asset-name').fill('协作新版本');act('confirm-edit',a);check('A21 版本与修改人',state()['assets'][0]['version']==2 and state()['assets'][0]['history'][0]['by']=='sales-zhou');act('asset-use',a);check('A22 复制不改原件',len(state()['assets'])==4 and state()['assets'][-1]['owner']=='sales-zhou');who('hr-xu');nav('assets');check('A23 跨部门资产拒绝','协作新版本' not in txt());nav('access');act('deny');check('A24 默认拒绝','默认拒绝' in txt('#toast'));act('cross');check('A25 无授权不联合','未证明可靠关联键' in txt('#toast'));who('sales-lin');nav('access');act('cross');act('confirm-cross');check('A26 授权联合样例','件/小时' in txt('#modal') and '5.2' in txt('#modal'));close()
    who('sales-chen');nav('explore');act('pick','retail');check('A27 探索不扫库','4 行' in txt() and '0 个空值' in txt());act('prepare','retail');page.locator('#prep-period').select_option('2026-03');act('prep-preview','retail');check('A28 准备规则预览',page.locator('#prep-output tbody tr').count()==2);act('prep-save','retail');d=state()['datasets'][0]['id'];check('A29 保存副本',len(state()['datasets'][0]['rows'])==2);act('refresh',d);check('A30 刷新版本',state()['datasets'][0]['version']==2);act('archive',d);check('A31 归档隐藏','归档' in txt() and state()['datasets'][0]['archived']);act('restore-dataset',d);check('A32 恢复',not state()['datasets'][0]['archived']);page.locator('#file').set_input_files({'name':'test.csv','mimeType':'text/csv','buffer':b'period,group,value\n2026-01,A,10\n2026-02,A,0'});act('import');page.wait_for_timeout(200);check('A33 CSV 导入',state()['datasets'][-1]['rows'][1][2]==0)
    nav('home');act('quick','trend');manual('统计分析');check('A34 描述统计',last()['rows'][0][0]==8);manual('分析建模');check('A35 回归及留出误差','留出 MAE' in last()['limit']);manual('时间序列与预测');check('A36 预测不确定性','下一期（估计）' in str(last()['rows']) and '非生产预测' in last()['limit']);manual('多维分析（OLAP）',dimension='period');check('A37 聚合维度',len(last()['rows'])==8);manual('业务分析方法');check('A38 构成分析','占比%' in last()['columns']);manual('深度数据排查');check('A39 数据排查','重复键 0 条' in last()['limit'])
    nav('projects');page.locator('#project-name').fill('经营复盘');act('newproject');act('project-add',state()['projects'][0]['id']);check('A40 项目归入不重算',session()['project']==state()['projects'][0]['id'] and len(session()['results'])==6)
    nav('analysis');page.locator('#mode').select_option('plan');ask('新增对比趋势');check('A41 计划先确认','计划：' in txt());act('confirm');act('pause');check('A42 暂停保留计划','已暂停' in txt());act('resume-plan');page.wait_for_timeout(900);check('A43 计划连续执行',len(session()['results'])==8);page.locator('#mode').select_option('goal');ask('新增排查趋势');check('A44 目标授权先确认','请授权当前明确目标' in txt());act('cancel');page.locator('#mode').select_option('dynamic');ask('新增2026-03 查询业务量');check('A45 动态明确低风险直接执行',len(session()['results'])==9)
    nav('industry');check('A46 行业入口存在',page.locator('a[href^="case-analysis.html"]').count()==2)
    for width in [1440,390]:
        page.set_viewport_size({'width':width,'height':900});nav('analysis');page.wait_for_timeout(100);check(f'A47 {width}px 页面无横向溢出',page.evaluate('document.documentElement.scrollWidth<=innerWidth+2'))
    if args.screens:page.screenshot(path=str(args.screens/'mobile-final.png'),full_page=True)
    check('A48 无页面脚本异常',not errors)
    if not args.content_only:
        nav('history');page.reload();nav('history');check('A49 同源刷新持久化','同条件执行记录' in txt() and '次' in txt());nav('industry');page.locator('a[href^="case-analysis.html"]').first.click();check('A50 行业页面实际跳转','case-analysis.html' in page.url)
    print(json.dumps({'passed':passed,'page_errors':errors,'mode':'content-only' if args.content_only else 'local-http'},ensure_ascii=False));b.close()
