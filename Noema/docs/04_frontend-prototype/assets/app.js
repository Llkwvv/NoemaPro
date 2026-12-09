(() => {
 const D=window.NoemaData,M=window.NoemaModel,E=window.NoemaEngine,W=window.NoemaWorkbench;
 const $=s=>document.querySelector(s),esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const uid=()=>crypto.randomUUID(),copy=E.clone,KEY='noema-prototype-v3';
 let db;try{db=JSON.parse(localStorage.getItem(KEY));}catch{}
 if(!db||db.version!==3)db={version:3,sessions:[],datasets:[]};db.datasets||=[];db.assets||=[];db.sourceGrants||={};for(const s of db.sessions){if(s.workflow?.state==='running'){s.workflow.state='paused';for(const t of s.workflow.tasks)if(t.state==='running'){t.state='pending';const l=s.layers.find(x=>x.id===t.layerId);if(l&&l.status==='running')l.status=t.previousStatus||'stopped';}}}
 let user=W.effectiveProfile(sessionStorage.getItem('noema-user'),db.sourceGrants);
 const params=new URLSearchParams(location.search);
 let space=params.get('workspace')||'',page=['data','assets','permissions'].includes(params.get('view'))?params.get('view'):document.body.dataset.page,activeId=params.get('analysis')||'',selected=params.get('problem')||null,pending=null,choice=null,job=null,failed=null,report=null;
 let browseSource=params.get('source')||'',browseTerm='',browsePage=1,homeQuestion='',homeSource='',homeError='',prepScope='all',prepCompute=false,prepNormalize=false,prepName='',dataId='',dataVersion=0,relationView=null,qualityView=null,connectionView=null,assetId='',assetVersion=0,assetTerm='',diffRequested='',exploreRequest=null;
 if(['data','assets','permissions'].includes(page)){space='';activeId='';}
 let permissionMember = '', permissionSource = '', permissionOperation = 'revoke';
 let nav=sessionStorage.getItem('noema-nav')==='1',fold=false,draft='',detailPage=1,depth='normal',overviewScroll=0;
 let historyState;try{historyState=JSON.parse(sessionStorage.getItem('noema-history'));}catch{}historyState||={term:'',page:1};historyState.expanded||=[];
 const status={ready:'已有结果',stale:'待重新核查',running:'查询中',empty:'无匹配记录',error:'查询失败',stopped:'已停止',waiting:'待查询'};
 const getDataset=id=>db.datasets.find(d=>d.id===id);
 const allowed=s=>user&&W.safeSession(s)&&s.department===user.department&&W.permitted(user,s.workspace)&&(!s.dataset||!!W.datasetVersion(user,getDataset(s.dataset.id),s.dataset.version));
 const active=()=>db.sessions.find(s=>s.id===activeId&&allowed(s)&&(!space||space===s.workspace));
 const own=s=>s?.owner===user?.id;
 let restoredViewKey = '';
 function analysisViewKey(session) {
  return 'noema-analysis-view-v3:' + user.id + ':' + session.id;
 }
 function rememberAnalysisView() {
  const session = active();
  if (!session || page !== 'analysis' || restoredViewKey !== analysisViewKey(session)) return;
  const input = $('#question');
  const scroll = $('.result-scroll');
  const view = {
   draft: own(session) ? input?.value ?? draft : '',
   selected, detailPage, overviewScroll, depth, fold,
   scroll: scroll?.scrollTop || 0,
   reportId: report?.id || null
  };
  try { sessionStorage.setItem(analysisViewKey(session), JSON.stringify(view)); } catch {}
 }
 function restoreAnalysisView(session) {
  let view = {};
  try { view = JSON.parse(sessionStorage.getItem(analysisViewKey(session))) || {}; } catch {}
  draft = own(session) && typeof view.draft === 'string' ? view.draft : '';
  const requested = params.get('analysis') === session.id ? params.get('problem') : null;
  const selectedId = requested || view.selected;
  const layer = session.layers.find(item => item.id === selectedId);
  selected = layer?.id || null;
  const version = layer?.viewVersion === undefined ? layer?.versions.at(-1) : layer?.versions[layer.viewVersion];
  const pages = Math.max(1, Math.ceil((version?.result.rows?.length || 0) / 8));
  detailPage = Number.isInteger(view.detailPage) ? Math.min(pages, Math.max(1, view.detailPage)) : 1;
  overviewScroll = Number.isFinite(view.overviewScroll) ? Math.max(0, view.overviewScroll) : 0;
  depth = ['normal', 'brief', 'detailed'].includes(view.depth) ? view.depth : 'normal';
  fold = view.fold === true;
  report = session.reports.find(item => item.id === view.reportId) || null;
  let recovered = false;
  if (own(session) && !job) {
   for (const item of session.layers) {
    if (item.status === 'running') {
     item.status = item.versions.length ? (item.runningPreviousStatus === 'ready' ? 'ready' : 'stale') : 'stopped';
     recovered = true;
    }
    if (item.runningPreviousStatus !== undefined) {
     delete item.runningPreviousStatus;
     recovered = true;
    }
   }
  }
  if (recovered) save();
  return Number.isFinite(view.scroll) ? Math.max(0, view.scroll) : 0;
 }
 function save(){try{localStorage.setItem(KEY,JSON.stringify(db));}catch{toast('浏览器存储空间不足，请下载报告后清理体验记录。');}}
 function msg(text,role='assistant',suggestions=[]){const s=active();if(s){s.chat.push({text,role,suggestions,author:user.name});s.updated=Date.now();save();}}
 function toast(text){$('#toast').textContent=text;$('#toast').classList.add('visible');setTimeout(()=>$('#toast').classList.remove('visible'),2600);}
 function url(s,sp=space){return `${s}?${new URLSearchParams({...sp?{workspace:sp}:{},...activeId?{analysis:activeId}:{}})}`;}
 function updateUrl(){history.replaceState(null,'',page==='data'?'index.html?'+new URLSearchParams({view:'data',...(browseSource?{source:browseSource}:{})}):page==='assets'?'index.html?view=assets':page==='permissions'?'index.html?view=permissions':url(page==='history'?'history.html':'index.html'));}
 function newAnalysis(dataset=null){if(!user?.spaces.includes(space))return;if(dataset&&!W.datasetVersion(user,getDataset(dataset.id),dataset.version))return;const s={id:uid(),workspace:space,department:user.department,owner:user.id,title:dataset?getDataset(dataset.id).name+' v'+dataset.version:'新的分析',created:Date.now(),updated:Date.now(),layers:[],chat:[],closed:false,reports:[],...(dataset?{dataset}:{})};db.sessions.unshift(s);activeId=s.id;selected=null;pending=choice=report=failed=null;save();updateUrl();render();}
 const currentResult=l=>l?.versions.at(-1)?.result;
 function range(c,w=space,kind){if(kind==='inventory')return `${c.product} · ${M.scopeName(w,c)} · 区间起始${c.inventoryStart?'不早于 '+c.inventoryStart:'不限'} · 库存历史`;return `${c.start?c.start+' 至 '+c.end:c.period}${c.compare?' 对比 '+c.compare:''} · ${c.stores?.length?c.stores.map(x=>'门店 '+x).join('、'):M.scopeName(w,c)} · ${c.metric}${c.product&&c.inventoryStart!==undefined&&c.intent==='inventory'?' · '+c.product:''}`;}
 const button=(action,text,data='',cls='')=>`<button class="${cls}" data-action="${action}" ${data}>${text}</button>`;
 function render(){
  const oldDraft=$('#question');if(oldDraft)draft=oldDraft.value;const home=$('#home-question');if(home)homeQuestion=home.value;
  if(!user){$('#app').innerHTML=`<main class="login"><div class="login-intro"><div class="brand-mark">N</div><p class="eyebrow">Noema · 经营分析</p><h1>从一个问题开始，<br>让每一步分析都有依据。</h1><p>以业务语言提问，在同一个工作台里讨论、核查与留存结果。</p><span class="sample">虚构体验账号 · 样例数据</span></div><section class="account-panel"><h2>选择身份进入</h2><p class="muted">只展示当前部门获准的业务空间</p>${['sales','hr'].map(dep=>`<h3>${dep==='sales'?'销售部':'人力资源部'}</h3><div class="accounts">${D.profiles.filter(p=>p.department===dep).map(p=>button('login',`<b class="avatar">${p.initial}</b><span>${p.name}<small>${p.roleName}</small></span><span>↗</span>`,`data-id="${p.id}"`)).join('')}</div>`).join('')}</section></main>`;return;}
  const s=active(),denied=(space&&!user.spaces.includes(space))||(activeId&&!s);
  const viewKey = s ? analysisViewKey(s) : '';
  const restoreScroll = s && viewKey !== restoredViewKey ? restoreAnalysisView(s) : null;
  restoredViewKey = viewKey;

  $('#app').innerHTML=`<div class="shell ${nav?'collapsed':''}">${renderNavigation()}<main class="main"><header class="topbar"><div><span class="eyebrow">${user.departmentName}</span><h1>${page==='history'?'分析历史':page==='data'?'数据':page==='assets'?'成果资产':space?M.env(space).name:'工作台'}</h1></div><div class="actions">${space&&page!=='history'&&!denied?button('new','＋ 新建分析'):''}<span class="sample">样例数据</span></div></header>${denied?`<section class="denied"><span>⊘</span><h2>无权访问此业务空间或分析</h2><p>请使用当前部门获准的入口。</p>${button('home','返回工作台','','primary')}</section>`:page==='history'?renderHistory():page==='data'?renderData():page==='assets'?renderAssets():page==='permissions'?renderPermissions():!space?renderSpaces():renderWorkspace(s)}</main></div>`;
  if(s&&page!=='history'&&!denied){const log=$('.messages');if(log)log.scrollTop=log.scrollHeight;const input=$('#question');if(input)input.value=draft;}
  if (restoreScroll !== null && $('.result-scroll')) $('.result-scroll').scrollTop = restoreScroll;
  rememberAnalysisView();
 }
 function renderNavigation() {
  const links = [
   ['home', '工作台', page === 'analysis' && !space],
   ['data-home', '数据', page === 'data'],
   ['assets-home', '项目与成果', page === 'assets'],
   ['permissions-home', '访问权限', page === 'permissions']
  ];
  return `<header class="sidebar">
   <a class="brand" href="index.html"><span>Noema</span></a>
   <nav aria-label="主要导航">${links.map(([action, label, current]) =>
    button(action, label, current ? 'aria-current="page"' : '', `nav-link ${current ? 'active' : ''}`)
   ).join('')}<a class="nav-link ${page === 'history' ? 'active' : ''}" href="${url('history.html')}">分析历史</a></nav>
   <div class="navigation-account"><span>${esc(user.name)}</span>${button('logout', '切换身份')}</div>
  </header>`;
 }
 function renderPermissions(){const targets=D.profiles.filter(p=>p.department===user.department&&p.role==='member'&&p.id!==user.id);return `<section class="data-workbench"><h2>访问权限</h2><p class="muted">合成账号 · 当前有效来源许可；个人明细默认拒绝，联合查询需独立许可。</p><h3>我的来源权限</h3><div class="table-wrap"><table><thead><tr><th>来源</th><th>查看与分析</th></tr></thead><tbody>${Object.keys(D.environments).map(s=>`<tr><td>${esc(M.env(s).name)}</td><td>${W.permitted(user,s)?'允许':'拒绝'}</td></tr>`).join('')}</tbody></table></div><p class="notice">共享分析只读；资产复制、编辑、导出和运行需单独授予。</p>${user.role==='admin'? `<section class="data-prep"><h3>本部门样例成员来源授权</h3><p class="muted">仅在已配置部门及来源边界内撤销或恢复，不能授权个人明细或跨部门来源。</p><div class="table-wrap"><table><thead><tr><th>成员</th><th>有效来源</th></tr></thead><tbody>${targets.map(p=>`<tr><td>${esc(p.name)}</td><td>${W.effectiveProfile(p.id,db.sourceGrants).spaces.map(s=>esc(M.env(s).name)).join('、')||'无'}</td></tr>`).join('')}</tbody></table></div><form id="source-config" class="prep-fields"><label>成员<select id="source-member">${targets.map(p=>`<option value="${esc(p.id)}" ${p.id===permissionMember?'selected':''}>${esc(p.name)}</option>`).join('')}</select></label><label>来源<select id="source-permission">${user.spaces.map(s=>`<option value="${esc(s)}" ${s===permissionSource?'selected':''}>${esc(M.env(s).name)}</option>`).join('')}</select></label><label>操作<select id="source-enable"><option value="revoke" ${permissionOperation==='revoke'?'selected':''}>撤销许可</option><option value="restore" ${permissionOperation==='restore'?'selected':''}>恢复许可</option></select></label><button type="submit" class="primary">应用权限变更</button></form></section>`:''}<p class="muted">仅为浏览器内权限交互演示，不是生产身份认证或服务端安全边界。</p></section>`;}
 function renderSpaces(){return `<section class="spaces-home workbench-home"><h2>今天，想弄清什么？</h2><p class="muted">直接提问，或从已有数据开始分析。</p><form id="home-query" class="home-query"><label for="home-question">业务问题</label><textarea id="home-question" rows="3" placeholder="例如：2026年3月门店1109净记录金额" required>${esc(homeQuestion)}</textarea><div class="home-query-actions"><label for="home-source">业务领域<select id="home-source"><option value="">根据问题识别</option>${user.spaces.map(w=>`<option value="${w}" ${homeSource===w?'selected':''}>${esc(M.env(w).name)}</option>`).join('')}</select></label><button class="primary" type="submit">开始分析</button></div>${homeError?`<p role="alert" class="notice">${esc(homeError)}</p>`:''}</form><h3 class="source-heading">可用数据</h3><div class="source-list">${user.spaces.map(w=>`<div class="source-row"><div><h3>${esc(M.env(w).name)}</h3><p class="muted">${esc(M.env(w).subtitle)} · ${esc(D.coverage[w].completeMonths.join(' / '))}</p></div>${button('browse-source','查看数据',`data-space="${w}"`)}</div>`).join('')}</div><h3 class="source-heading">最近分析</h3><div class="source-list">${analysisTopics(db.sessions.filter(allowed)).slice(0,5).map(group=>`<div class="source-row"><div><h3>${esc(group.title)}</h3><p class="muted">${esc(M.env(group.workspace).name)}${group.analyses.length>1?' · '+group.analyses.length+' 次分析':''}</p></div>${group.analyses.length>1?button('history-topic','查看 '+group.analyses.length+' 次分析',`data-id="${group.analyses[0].id}"`):button('open','打开',`data-id="${group.analyses[0].id}"`)}</div>`).join('')||'<p class="muted">暂无分析记录。</p>'}</div></section>`;}
 function renderPreparationAggregate(q){return `<details><summary>按范围聚合预览（保存明细，不覆盖来源）</summary><p>${esc(q.message)}</p>${q.status==='ok'?`<div class="table-wrap"><table><thead><tr><th>范围</th><th>记录数</th>${q.fields.map(([,label])=>`<th>${esc(label)}</th>`).join('')}<th>来源行号</th></tr></thead><tbody>${q.groups.map(g=>`<tr><td>${esc(g.name)}</td><td>${g.count}</td>${q.fields.map(([k])=>`<td>${esc(g.values[k])}</td>`).join('')}<td>${esc(g.sourceLines.join('、'))}</td></tr>`).join('')}</tbody></table></div>`:''}</details>`;}
 function renderPreparation(){const q=W.prepare(user,browseSource,prepScope,prepCompute,prepNormalize);const env=M.env(browseSource);return `<section class="data-prep"><h3>准备数据</h3><p class="muted">保留原始来源，规则只应用于新数据集。先核对字段画像和前后行数。</p><form id="prep-form"><div class="prep-fields"><label>范围筛选<select id="prep-scope">${env.scopes.map(([id,label])=>`<option value="${esc(id)}" ${id===prepScope.split('|')[0]?'selected':''}>${esc(label)}</option>`).join('')}</select></label><label>合并第二范围（可选）<select id="prep-merge"><option value="">不合并</option>${env.scopes.filter(([id])=>id!=='all').map(([id,label])=>`<option value="${esc(id)}" ${id===prepScope.split('|')[1]?'selected':''}>${esc(label)}</option>`).join('')}</select></label><label class="prep-check"><input id="prep-compute" type="checkbox" ${prepCompute?'checked':''}> 增加计算字段</label><label class="prep-check"><input id="prep-normalize" type="checkbox" ${prepNormalize?'checked':''}> 严格整数类型转换</label><label>数据集名称<input id="prep-name" maxlength="60" placeholder="例如：门店月度记录" value="${esc(prepName)}"></label><button type="submit">预览规则</button>${button('dataset-save','保存数据集 v1','type="button"','primary')}</div></form>${!q?'<p role="alert">准备规则未通过：检查类型、缺失值、范围及合并行号；合并须选择两个不同的明确范围。原始来源和已保存版本不变。</p>':`<p>${q.total} 条来源记录 → ${q.rows.length} 条准备后记录 · ${esc(q.formula)}</p>${renderPreparationAggregate(W.preparationAggregate(user,browseSource,prepScope,prepCompute,prepNormalize))}<details><summary>字段画像（缺失、不同取值、数值范围）</summary><div class="table-wrap"><table><thead><tr><th>字段</th><th>缺失</th><th>不同取值</th><th>最小</th><th>最大</th></tr></thead><tbody>${q.profile.map(x=>`<tr><td>${esc(x.label)}</td><td>${x.missing}</td><td>${x.distinct}</td><td>${esc(x.min??'—')}</td><td>${esc(x.max??'—')}</td></tr>`).join('')}</tbody></table></div></details><details open><summary>准备后样例（前 6 行）</summary><div class="table-wrap"><table><thead><tr>${q.columns.map(([,label])=>`<th>${esc(label)}</th>`).join('')}</tr></thead><tbody>${q.rows.slice(0,6).map(row=>`<tr>${q.columns.map(([key])=>`<td>${esc(row[key]??'—')}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`}</section>`;}
 function renderDatasetDiff(q){return `<div class="notice"><b>来源差异核查</b><p>${esc(q.message)}</p>${q.status==='ok'?`<p>固定版本 ${q.before} 条 → 当前 ${q.after} 条 · 新增 ${q.added.length} · 移除 ${q.removed.length} · 字段变化 ${q.changed.length}</p><p>新增行号：${esc(q.added.join('、')||'无')}；移除行号：${esc(q.removed.join('、')||'无')}</p>${q.changed.map(x=>`<p>行 ${x.line}：${esc(x.fields.join('、'))}</p>`).join('')}`:''}</div>`;}
 function renderDatasetExploration(d,v){const selected=exploreRequest?.id===d.id&&exploreRequest.version===v.version?exploreRequest.field:'';const result=selected?W.distribution(user,d,v.version,selected):null;return `<div class="data-prep"><h4>字段探索 · v${v.version}</h4><label>选择固定版本字段<select id="explore-field">${v.columns.filter(([k])=>k!=='line').map(([k,label])=>`<option value="${esc(k)}" ${k===selected?'selected':''}>${esc(label)}</option>`).join('')}</select></label>${button('dataset-field-preview','查看字段分布')}${result?.status==='ok'?`<p>${esc(result.insight)}</p><div class="table-wrap"><table><thead><tr><th>字段值</th><th>记录数</th><th>占比</th></tr></thead><tbody>${result.rows.slice(0,8).map(r=>`<tr><td>${esc(r.name)}</td><td>${r.count}</td><td>${esc(r.rate)}</td></tr>`).join('')}</tbody></table></div><small>预览前 ${Math.min(8,result.rows.length)} / ${result.rows.length} 组；完整结果在分析中展开。</small><div class="actions">${button('dataset-field-analyze','将此分布带入分析','','primary')}</div>`:result?`<p>${esc(result.message||'当前字段无可用结果')}</p>`:''}</div>`;}
 function renderRefreshPlan(d){const plan=d.refreshPlan,impact=W.datasetImpact(user,d,db.sessions,db.assets);return `<details><summary>刷新计划与引用影响</summary>${d.demo?'<p>独立预测演示样例不可定期刷新。</p>':`<label>刷新频率候选<select id="dataset-cadence">${[['manual','仅手动'],['daily','每日'],['weekly','每周']].map(([k,label])=>`<option value="${k}" ${(plan?.cadence||'manual')===k?'selected':''}>${label}</option>`).join('')}</select></label>${button('dataset-refresh-plan','保存候选计划')}<p>${plan?'下一候选时间：'+esc(new Date(plan.nextAt).toLocaleString('zh-CN')):'暂无定期候选计划。'} · 仅原型配置，不启动后台调度。</p>`}${impact?`<p>${esc(impact.message)}</p><p>现有引用 ${impact.links.length} 项，其中 ${impact.older} 项绑定非最新版本 v${impact.latest} 之前的快照。</p>${impact.links.map(x=>`<p>${esc(x.kind==='analysis'?'分析':'资产')} · ${esc(x.title)} · 固定 v${x.version}${x.older?'（旧版本保留）':''}</p>`).join('')}`:''}</details>`;}
 function renderDatasets(){const list=db.datasets.filter(d=>W.ownsDataset(user,d)&&(!browseSource||d.source===browseSource)),d=list.find(x=>x.id===dataId),v=d&&W.datasetVersion(user,d,dataVersion);return `<section class="data-prep"><h3>我的数据集</h3><p class="muted">当前身份私有 · 旧版本保持不变，分析须明确选择版本。</p>${list.map(x=>`<div class="source-row"><div><b>${esc(x.name)}</b><p class="muted">${esc(M.env(x.source).name)} · v${x.versions.at(-1).version} · ${esc(x.refresh)}</p></div>${button('dataset-open','查看版本',`data-id="${esc(x.id)}"`)}</div>`).join('')||'<p class="muted">暂无保存的数据集。</p>'}${v?`<div class="dataset-detail"><h3>${esc(d.name)}</h3><p>${esc(v.sourceVersion)} · ${v.rows.length} 条 · v${v.version} · ${esc(v.formula)}</p><label>明确选择数据集版本<select id="dataset-version">${d.versions.map(x=>`<option value="${x.version}" ${x.version===v.version?'selected':''}>v${x.version} · ${x.rows.length} 条</option>`).join('')}</select></label><div class="actions">${button('dataset-start','使用所选版本分析','','primary')}${button('dataset-refresh','模拟刷新')}${button('dataset-fail','模拟刷新失败')}${button('dataset-diff','核查与当前来源差异')}</div>${diffRequested===d.id+':'+v.version?renderDatasetDiff(W.compareDataset(user,d,v.version)):''}<p class="muted">${esc(d.refresh)} · 刷新使用同一合成源，产生独立快照。</p>${renderRefreshPlan(d)}${renderDatasetExploration(d,v)}</div>`:''}</section>`;}
 function readPrep(){prepScope=[$('#prep-scope').value,$('#prep-merge').value].filter(Boolean).join('|');prepCompute=$('#prep-compute').checked;prepNormalize=$('#prep-normalize').checked;prepName=$('#prep-name').value.trim();}
 const assetNames={component:'分析组件',plan:'可复用方案',project:'专题项目',dashboard:'仪表板'};
 function findAsset(id){return db.assets.find(a=>a.id===id);}
 function assetAllowed(a,action='view'){return W.assetAccess(user,a,action)&&(!a.dataset||!!W.datasetVersion(user,getDataset(a.dataset.id),a.dataset.version));}
 function assetSnapshot(a){const v=a.versions.at(-1);return {id:a.id,version:v.version,title:v.title,result:copy(v.result)};}
 function assetTable(r,term=''){const filtered=W.filterAsset(r,term);return `<p class="muted">匹配 ${filtered.count} / ${filtered.total} 条 · 展示前 12 条；筛选只作用于快照明细，不重算原指标。</p><div class="table-wrap"><table><thead><tr>${r.columns.map(([,label])=>`<th>${esc(label)}</th>`).join('')}</tr></thead><tbody>${filtered.rows.slice(0,12).map(row=>`<tr>${r.columns.map(([key])=>`<td>${esc(row[key]??'—')}</td>`).join('')}</tr>`).join('')||`<tr><td colspan="${r.columns.length}">没有匹配行</td></tr>`}</tbody></table></div>`;}
 function renderAssets(){const list=db.assets.filter(a=>assetAllowed(a)),a=list.find(x=>x.id===assetId),v=a&&a.versions.find(x=>x.version===assetVersion),visible=list.filter((x,i)=>!list.slice(0,i).some(y=>W.sameSavedAsset(x,y)&&JSON.stringify(x.grants)===JSON.stringify(y.grants))),components=visible.filter(x=>x.kind==='component'&&x.owner===user.id&&!x.dataset);return `<section class="data-workbench"><h2>成果资产</h2><p class="muted">获准组件、方案、专题项目与仪表板；版本、来源与协作许可分别保留。</p><div class="source-list">${visible.map(x=>`<div class="source-row"><div><b>${esc(x.versions.at(-1).title)}</b><p class="muted">${assetNames[x.kind]} · ${esc(M.env(x.source).name)} · v${x.versions.at(-1).version} · ${x.owner===user.id?'我的':'显式共享'}</p></div>${button('asset-open','查看',`data-id="${esc(x.id)}"`)}</div>`).join('')||`<p class="muted">当前身份暂无可见成果。</p>${button('asset-storage-check','检查本机保存记录')}`}</div>${v?renderAssetDetail(a,v):''}<section class="data-prep"><h3>组合已有组件</h3><form id="compose-asset"><label>名称<input id="compose-name" maxlength="100" required></label><label>类型<select id="compose-kind"><option value="project">专题项目</option><option value="dashboard">仪表板</option></select></label><p class="muted">选择同一来源的私有非数据集组件，不以组合展示冒充跨源联算。</p>${components.map(x=>`<label class="asset-choice"><input type="checkbox" name="component" value="${esc(x.id)}"> ${esc(x.versions.at(-1).title)} · ${esc(M.env(x.source).name)}</label>`).join('')||'<p>先保存组件。</p>'}<button type="submit" class="primary">创建</button></form></section><section class="data-prep"><h3>已保存报告快照</h3>${db.sessions.filter(allowed).flatMap(s=>s.reports.map(r=>`<div class="source-row"><div><b>${esc(r.title)}</b><p class="muted">${new Date(r.at).toLocaleString()} · ${esc(M.env(r.workspace).name)}</p></div>${button('asset-report','打开 PDF / Word 快照',`data-session="${esc(s.id)}" data-id="${esc(r.id)}"`)}</div>`)).join('')||'<p class="muted">暂无报告快照。</p>'}</section></section>`;}
 function assetStorageCheck(){
  let stored=null,parseError=false;
  try{stored=JSON.parse(localStorage.getItem(KEY));}catch{parseError=true;}
  const owned=(Array.isArray(stored?.assets)?stored.assets:[]).filter(a=>a?.owner===user.id);
  const sessions=(Array.isArray(stored?.sessions)?stored.sessions:[]).filter(s=>s?.owner===user.id);
  const reports=sessions.reduce((n,s)=>n+(s.reports?.length||0),0);
  const visible=db.assets.filter(a=>assetAllowed(a)).length;
  let previous=null;try{const v2=JSON.parse(localStorage.getItem('noema-prototype-v2'));previous=v2?{analyses:(Array.isArray(v2.sessions)?v2.sessions:[]).filter(s=>s?.owner===user.id).length,assets:(Array.isArray(v2.assets)?v2.assets:[]).filter(a=>a?.owner===user.id).length}:null;}catch{}
  const summary=`当前地址：${location.origin}\n体验身份：${user.name}\n当前保存版本：${stored?.version??'无'}\n本人已保存成果：${owned.length}\n当前可见成果：${visible}\n本人分析记录：${sessions.length}\n本人报告快照：${reports}\n旧版本人分析/成果：${previous?previous.analyses+' / '+previous.assets:'未发现'}\n保存内容解析异常：${parseError?'是':'否'}`;
  const message=parseError?'当前保存内容无法解析，请保留原状态，由助手继续排查。':owned.length&&visible===0?'本站点仍有本人保存的成果，但当前权限或输入来源不可用，需要核对显示条件。':owned.length===0?'当前浏览器地址下没有找到本人保存的成果；需要核对原来的预览地址或保存记录，尚不能认定数据已删除。':'本站点仍有本人保存的成果，请核对可见列表和当前身份。';
  const dialog=$('#evidence');dialog.innerHTML=`<div class="dialog-head"><h2>本机保存记录检查</h2>${button('close-evidence','关闭')}</div><p>${esc(message)}</p><label>检查摘要<textarea readonly rows="11">${esc(summary)}</textarea></label><small>只读取本原型的保存计数，不清空、不覆盖、不迁移记录。可将上面的摘要复制给助手；不含成果内容或凭证。</small>`;dialog.showModal();
 }
 function renderDatasetComponentEditor(a,v){const d=getDataset(a.dataset.id),dv=W.datasetVersion(user,d,a.dataset.version),c=v.result.conditions||{},kind=v.result.intent;if(!dv||!['datasetDistribution','datasetGrouped','datasetProfessional'].includes(kind))return '';const options=(items,selected)=>items.map(([k,label])=>`<option value="${esc(k)}" ${k===selected?'selected':''}>${esc(label)}</option>`).join(''),fields=dv.columns.filter(([k])=>k!=='line'),groups=W.groupFields(user,d,dv.version);return `<form id="dataset-component-recompute"><h4>固定数据集组件重算</h4><p class="muted">${esc(d.name)} · 数据集 v${dv.version}；不自动切换来源版本，失败保留原组件。</p>${kind==='datasetGrouped'?`<label>第一维度<select id="dc-group-a">${options(groups.dimensions,c.groupA)}</select></label><label>第二维度<select id="dc-group-b">${options([['','无'],...groups.dimensions],c.groupB||'')}</select></label><label>指标<select id="dc-measure">${options(groups.measures,c.measure)}</select></label><label>布局<select id="dc-layout">${options([['group','分组'],['pivot','透视']],c.layout)}</select></label><label>切片字段<select id="dc-filter">${options([['','无'],...groups.dimensions],c.filterField||'')}</select></label><label>切片值<input id="dc-filter-value" value="${esc(c.filterValue||'')}"></label>`:`<label>字段<select id="dc-field">${options(fields,c.field)}</select></label>${kind==='datasetProfessional'?`<label>方法<select id="dc-method">${options([['stats','描述统计'],['regression','一元线性回归'],['forecast','三期移动平均预测']],c.method)}</select></label><label>第二字段<select id="dc-second">${options([['','无'],...fields],c.second||'')}</select></label>`:''}`}<button type="submit">重算并保存新组件版本</button></form>`;}
 function renderCompositionEditor(a,v){const members=db.assets.filter(x=>assetAllowed(x)&&x.kind==='component'&&x.owner===user.id&&x.source===a.source&&!x.dataset);return `<form id="asset-recompose"><h4>编辑组件组合</h4><p class="muted">选择同源私有组件，创建新组合版本；原快照不变。</p>${members.map(x=>`<label class="asset-choice"><input type="checkbox" name="component" value="${esc(x.id)}" ${v.components.some(c=>c.id===x.id)?'checked':''}> ${esc(x.versions.at(-1).title)} · v${x.versions.at(-1).version}</label>`).join('')||'<p>无可用组件。</p>'}<button type="submit">保存新组合版本</button></form>`;}
 function renderDatasetReplay(asset) {
  if (!asset.dataset || asset.owner !== user.id || !['plan', 'component'].includes(asset.kind)) return '';
  const candidates = db.datasets.filter(dataset => dataset.source === asset.source && W.ownsDataset(user, dataset));
  return `<form id="dataset-replay" class="data-prep"><h4>${asset.kind === 'plan' ? '替换方案输入并运行' : '选择数据版本生成独立组件'}</h4>
   <p class="muted">保留所选数据集的准备规则，核对字段与方法后重新计算。原资产及历史快照保留。</p>
   <label>明确选择输入版本<select id="replay-input">${candidates.flatMap(dataset => dataset.versions.map(version =>
    `<option value="${esc(JSON.stringify({id:dataset.id, version:version.version}))}">${esc(dataset.name)} v${version.version} · ${esc(version.formula)}</option>`
   )).join('')}</select></label>
   <button type="submit">${asset.kind === 'plan' ? '按此输入运行方案' : '重算并保存独立组件'}</button>
  </form>`;
 }
 function renderProjectReferences(project, version) {
  if (project.kind !== 'project' || project.owner !== user.id) return '';
  const analyses = db.sessions.filter(session => allowed(session) && own(session) && session.workspace === project.source);
  const datasets = db.datasets.filter(dataset => W.ownsDataset(user, dataset) && dataset.source === project.source);
  const references = version.references || [];
  const selected = new Set(references.map(item => item.key));
  const choices = [
   ...analyses.map(session => ({key: 'analysis:' + session.id, title: session.title, kind: '分析'})),
   ...datasets.map(dataset => ({key: 'dataset:' + dataset.id + ':' + dataset.versions.at(-1).version,
    title: dataset.name + ' v' + dataset.versions.at(-1).version, kind: '数据集'}))
  ];
  return `<section class="data-prep"><h3>项目中的分析与数据</h3>
   <p class="muted">关联已有对象用于专题组织；保存引用不执行分析，数据集固定所选版本。</p>
   <div class="source-list">${references.map(reference => {
    const available = reference.kind === 'analysis' ? analyses.find(item => item.id === reference.id) :
     W.datasetVersion(user, getDataset(reference.id), reference.version);
    if (!available) return '<p>引用对象当前不可用。</p>';
    return `<div class="source-row"><span>${esc(reference.title)}${reference.version ? ' v' + reference.version : ''}</span>
     ${button(reference.kind === 'analysis' ? 'open' : 'project-dataset', '打开',
      `data-id="${esc(reference.id)}" data-version="${reference.version || ''}"`)}</div>`;
   }).join('') || '<p class="muted">暂无关联对象。</p>'}</div>
   ${version.version === project.versions.at(-1).version ? `<form id="project-references">
    ${choices.map(choice => `<label class="asset-choice"><input type="checkbox" name="project-reference"
     value="${esc(choice.key)}" ${selected.has(choice.key) ? 'checked' : ''}>${esc(choice.kind + ' · ' + choice.title)}</label>`).join('')}
    <button type="submit">保存项目引用新版本</button></form>` : ''}
  </section>`;
 }
 function renderAssetDetail(a,v){const latest=v.version===a.versions.at(-1).version,owned=a.owner===user.id;return `<section class="dataset-detail"><div class="data-heading"><div><h3>${esc(v.title)} · v${v.version}</h3><p class="muted">${assetNames[a.kind]} · ${esc(v.result?.source||M.env(a.source).name)}${a.derivedFrom?' · 独立复制自 v'+a.derivedFrom.version:''}</p></div><label>历史版本<select id="asset-version">${a.versions.map(x=>`<option value="${x.version}" ${x.version===v.version?'selected':''}>v${x.version}</option>`).join('')}</select></label></div>${a.kind==='component'?assetTable(v.result)+(latest&&!a.dataset&&v.result.intent==='overview'&&assetAllowed(a,'edit')?`<form id="component-recompute"><h4>调整参数并重算组件</h4><p class="muted">基于当前获准合成源执行单期汇总，保存新组件版本，旧结果不变；不自动刷新已有仪表板。</p><label>月份<select id="component-period">${M.acceptedMonths(a.source).map(m=>`<option value="${esc(m)}" ${m===v.result.conditions?.period?'selected':''}>${esc(m)}</option>`).join('')}</select></label><label>范围<select id="component-scope">${M.env(a.source).scopes.map(([id,label])=>`<option value="${esc(id)}" ${id===v.result.conditions?.scope?'selected':''}>${esc(label)}</option>`).join('')}</select></label><label>指标<select id="component-metric">${M.env(a.source).metrics.map(m=>`<option ${m===v.result.conditions?.metric?'selected':''}>${esc(m)}</option>`).join('')}</select></label><button type="submit">重算并保存新版本</button></form>`: '')+(latest&&a.dataset&&assetAllowed(a,'edit')?renderDatasetComponentEditor(a,v):''):a.kind==='plan'?`<p>保存条件：${esc(range(v.plan.conditions,a.source,v.plan.intent))}</p>${!a.dataset&&assetAllowed(a,'run')?`<form id="asset-rerun"><label>新月份<select id="rerun-period">${M.acceptedMonths(a.source).map(m=>`<option ${m===v.plan.conditions.period?'selected':''}>${esc(m)}</option>`).join('')}</select></label><label>新范围<select id="rerun-scope">${M.env(a.source).scopes.map(([id,label])=>`<option value="${esc(id)}" ${id===v.plan.conditions.scope?'selected':''}>${esc(label)}</option>`).join('')}</select></label><button type="submit">按新参数运行</button></form>`:''}`:`<form id="asset-filter"><label>联动筛选快照明细<input id="asset-term" value="${esc(assetTerm)}" placeholder="例如商品、部门、字段值"></label><button type="submit">应用</button></form>${v.components.map(c=>`<article class="asset-panel"><h4>${esc(c.title)} · 组件 v${c.version}</h4>${assetTable(c.result,assetTerm)}</article>`).join('')}${a.kind==='dashboard'&&owned&&latest?button('asset-refresh','从组件当前版本生成新仪表板版本'):''}${owned&&latest&&assetAllowed(a,'edit')?renderCompositionEditor(a,v):''}`}${latest?renderDatasetReplay(a):''}${renderProjectReferences(a,v)}<div class="actions">${assetAllowed(a,'copy')?button('asset-copy','复制为我的独立资产'):''}${a.kind==='component'&&assetAllowed(a,'export')?button('asset-export','导出完整组件 CSV'):''}${owned?button('asset-delete','删除资产'):''}</div>${latest&&assetAllowed(a,'edit')?`<form id="asset-rename"><label>版本标题<input id="asset-title" value="${esc(v.title)}" maxlength="100"></label><button type="submit">保存新版本</button></form>`:''}${owned&&!a.dataset&&['component','plan'].includes(a.kind)?`<form id="asset-grant"><label>协作对象<select id="asset-recipient">${D.profiles.filter(p=>p.id!==user.id&&p.department===user.department&&W.permitted(p,a.source)).map(p=>`<option value="${esc(p.id)}">${esc(p.name)}</option>`).join('')}</select></label><label>显式权限<select id="asset-permissions"><option value="view">仅查看</option><option value="view,copy">查看与复制</option><option value="view,edit">查看与编辑</option><option value="view,export">查看与导出</option>${a.kind==='plan'?'<option value="view,run">查看与重新执行</option>':''}<option value="">撤销</option></select></label><button type="submit">保存授权</button><p class="muted">${Object.entries(a.grants).filter(([,g])=>g.length).map(([id,g])=>esc(D.profiles.find(p=>p.id===id)?.name||id)+'：'+esc(g.join(' / '))).join('；')||'暂无共享授权'}</p></form>`:''}</section>`;}
 function putAsset(a){db.assets=db.assets.some(x=>x.id===a.id)?db.assets.map(x=>x.id===a.id?a:x):[a,...db.assets];assetId=a.id;assetVersion=a.versions.at(-1).version;save();render();}
 function renderRelations(){if(!W.permitted(user,'retail')||browseSource&&browseSource!=='retail')return '';return `<section class="data-prep"><h3>数据关系与独立方法样例</h3><p class="muted">分别可见不等于联合许可；仅按明确关系计算。</p><div class="actions">${button('relation-catalog','验证零售明细与商品维表')}${button('relation-cross','核查零售与电商能否联算')}${button('relation-joint-demo','查看获准联合方法样例')}${button('forecast-demo','建立独立预测演示数据集')}</div>${relationView?`<p class="notice">${esc(relationView.message||relationView.contract)}</p>${relationView.status==='ok'&&relationView.kind==='joint-demo'?`<p>${esc(relationView.source)} · ${esc(relationView.period)} · ${esc(relationView.unit)} · 两源共 ${relationView.total} 条独立记录</p><div class="table-wrap"><table><thead><tr><th>共同商品键</th><th>商品</th><th>零售合成净额（分）</th><th>电商合成支付（分）</th><th>独立来源行号</th></tr></thead><tbody>${relationView.groups.map(g=>`<tr><td>${esc(g.id)}</td><td>${esc(g.name)}</td><td>${esc(g.retail)}</td><td>${esc(g.ecommerce)}</td><td>零售 ${esc(g.retailLines.join('、'))} / 电商 ${esc(g.ecommerceLines.join('、'))} / 商品键 ${g.catalogLine}</td></tr>`).join('')}</tbody><tfoot><tr><th colspan="2">各来源合计</th><th>${esc(relationView.retailTotal)}</th><th>${esc(relationView.ecommerceTotal)}</th><th>不混加、不推断同笔交易</th></tr></tfoot></table></div>`:relationView.status==='ok'?`<p>${esc(relationView.source)} · ${relationView.total} 条原明细 · 合计 ${esc(M.money(relationView.amount))} 原币金额</p><div class="table-wrap"><table><thead><tr><th>商品键</th><th>商品</th><th>净记录金额</th><th>明细行数</th><th>双方来源行号</th></tr></thead><tbody>${relationView.groups.map(g=>`<tr><td>${esc(g.id)}</td><td>${esc(g.name)}</td><td>${esc(M.money(g.amount))}</td><td>${g.count}</td><td>明细 ${esc(g.recordLines.join('、'))} / 维表 ${g.catalogLine}</td></tr>`).join('')}</tbody></table></div>`:''}`:''}</section>`;}
 function renderSourceChecks(){
   if(!W.permitted(user,browseSource))return '';
   const q=qualityView,c=connectionView;
   return `<section class="data-prep"><h3>数据接入与质量核查</h3><p class="muted">仅使用当前合成来源；不上传真实文件、不连接外部系统、不增加访问许可。</p><div class="actions">${button('connection-file','演示文件接入')}${button('connection-service','演示连接器接入')}${button('connection-fail','演示接入失败')}${button('quality-check','核查当前来源','','primary')}${button('quality-demo','演示独立异常样例')}</div>${c?`<p role="status" class="notice">${esc(c.message)}${c.version?' · '+esc(c.version)+' · '+c.rows+' 条':''}</p>`:''}${q?`<h4>${q.demo?'独立异常样例（不修改来源）':'当前来源实际扫描'}</h4><p>${esc(q.version)} · ${q.rows} 条 · ${q.affected} 条受影响 · ${q.issues.length} 项发现</p><p class="muted">${esc(q.coverage)}</p>${q.summary?`<details><summary>问题定位与技术交接摘要</summary><pre style="white-space:pre-wrap;overflow-wrap:anywhere">${esc(q.summary)}</pre>${button('quality-export','下载交接摘要')}</details>`:''}${q.issues.length?`<div class="table-wrap"><table><thead><tr><th>检查发现</th><th>扫描位置</th><th>来源行号</th></tr></thead><tbody>${q.issues.map(x=>`<tr><td>${esc(x.label)}</td><td>${x.position}</td><td>${esc(x.line??'—')}</td></tr>`).join('')}</tbody></table></div>`:'<p>本次有限规则扫描未发现问题；不代表数据已经全面验收。</p>'}`:''}</section>`;
 }
 function renderData(){const p=W.preview(user,browseSource,browseTerm,browsePage);if(browseSource&&!p)return `<section class="data-workbench"><h2>无权查看此数据</h2><p>请从当前身份获准的数据中选择。</p>${button('data-home','返回数据列表')}</section>`;return `<section class="data-workbench">${p?`${button('data-home','← 全部数据','','text-btn')}<div class="data-heading"><div><h2>${esc(M.env(browseSource).name)}</h2><p class="muted">${esc(p.version)} · ${esc(p.grain)} · ${esc(p.months.join(' / '))}</p></div>${button('browse-start','使用此来源开始分析','','primary')}</div><p class="muted">${browseSource==='ecommerce'?'电商 e2 是独立支付、退款发生日期的合成样例；按各自发生日汇总，不据此推断到账。':browseSource==='hr'?'仅展示部门级汇总，不展示个人记录。':'金额保留源中的整数分；销售与退货行分别展示。'}</p><form id="data-search"><label for="browse-term">筛选当前来源预览</label><div class="actions"><input id="browse-term" value="${esc(browseTerm)}" placeholder="搜索日期、名称、数值"><button type="submit">查找</button>${button('browse-clear','清除','type="button"')}</div></form><div class="table-wrap"><table><thead><tr>${p.columns.map(([,label])=>`<th>${esc(label)}</th>`).join('')}</tr></thead><tbody>${p.rows.map(row=>`<tr>${row.map(value=>`<td>${esc(value)}</td>`).join('')}</tr>`).join('')||`<tr><td colspan="${p.columns.length}">没有匹配记录</td></tr>`}</tbody></table></div><div class="pagination"><small>${p.count} / ${p.total} 条 · 第 ${p.page}/${p.pages} 页</small>${button('browse-prev','上一页',p.page===1?'disabled':'')}${button('browse-next','下一页',p.page===p.pages?'disabled':'')}</div><p class="muted">预览筛选仅影响当前浏览，不改变原始数据或新分析范围。</p>${renderSourceChecks()}${renderPreparation()}`:`<h2>可用数据</h2><p class="muted">选择来源查看粒度、版本、覆盖期间和原始样例行。</p><div class="source-list">${user.spaces.map(w=>`<div class="source-row"><div><h3>${esc(M.env(w).name)}</h3><p>${esc(M.env(w).subtitle)}</p></div>${button('browse-source','查看',`data-space="${w}"`)}</div>`).join('')}</div>`}${renderRelations()}${renderDatasets()}</section>`;}
 function renderWorkflow(s){if(!s||!own(s)||s.dataset)return '';const mode=s.mode||'step',w=s.workflow,locked=w&&['running','paused'].includes(w.state);return `<section class="execution-control"><div class="execution-head"><label>执行方式<select id="execution-mode" ${locked?'disabled':''}>${[['step','逐步'],['plan','计划'],['dynamic','动态'],['goal','目标授权']].map(([id,label])=>`<option value="${id}" ${mode===id?'selected':''}>${label}</option>`).join('')}</select></label><small>${({step:'逐个明确目标；完整低风险单步直接查。',plan:'先核对明确的计划，再一次确认执行。',dynamic:'明确的低风险只读批次可连续执行。',goal:'先限定业务目标、期间与范围，再明确授权。'})[mode]}</small></div>${mode!=='step'&&!locked&&w?.state!=='prepared'?`<form id="batch-form" class="batch-form">${mode==='goal'?`<label>业务目标<input id="batch-goal" maxlength="100" placeholder="例如：复核门店当月销售与退货"></label><label>授权月份<select id="batch-period"><option value="">请选择</option>${M.acceptedMonths(space).map(m=>`<option>${esc(m)}</option>`).join('')}</select></label><label>授权范围<select id="batch-scope"><option value="">请选择</option>${M.env(space).scopes.map(([id,label])=>`<option value="${esc(id)}">${esc(label)}</option>`).join('')}</select></label>`:''}<label>${mode==='goal'?'补充明确指标（可留空，由支持的业务目标生成计划）':'明确的独立指标目标（每行或分号分隔）'}<textarea id="batch-questions" rows="3" placeholder="2026年3月门店1109销售金额；2026年3月门店1109退货冲减"></textarea></label><button type="submit" class="primary">${mode==='dynamic'?'执行明确目标':'生成待确认计划'}</button></form>`:''}${w?`<div class="batch-status"><b>${w.state==='prepared'?'待确认计划':w.state==='running'?'正在执行':w.state==='paused'?'已暂停':w.state==='stopped'?'已停止':'批次已结束'}</b>${w.goal?`<p>${esc(w.goal)} · ${esc(w.period)} · ${esc(M.scopeName(space,{scope:w.scope}))}</p>`:''}<ol>${w.tasks.map(t=>`<li>${esc(t.title)} · ${esc(t.conditions.period)} · ${esc(M.scopeName(space,t.conditions))} <small>${({pending:'待执行',running:'执行中',done:'已有结果',failed:'失败',blocked:'依赖未满足',stopped:'已停止'})[t.state]||t.state}</small>${t.dependsOn?.length?`<small>依赖 ${esc(t.dependsOn.map(k=>w.tasks.find(x=>x.key===k)?.title||'未找到').join('、'))}</small>`:''}${t.message?`<small>${esc(t.message)}</small>`:''}${['prepared','paused'].includes(w.state)&&['pending','blocked'].includes(t.state)?`<span class="actions">${button('batch-up','上移',`data-key="${esc(t.key)}" ${W.canReorderBatch(w,t.key,-1)?'':'disabled'}`)}${button('batch-down','下移',`data-key="${esc(t.key)}" ${W.canReorderBatch(w,t.key,1)?'':'disabled'}`)}${button('batch-cancel-task','取消此目标',`data-key="${esc(t.key)}"`)}</span>`:''}${t.state==='failed'&&!locked&&w.state!=='prepared'?button('batch-retry','重试',`data-key="${esc(t.key)}"`):''}</li>`).join('')}</ol><div class="actions">${w.state==='prepared'?button('batch-run',w.mode==='goal'?'授权并执行':'确认并执行','','primary')+button('batch-discard','取消计划'):w.state==='running'?button('batch-pause','暂停')+button('batch-stop','停止'):w.state==='paused'?button('batch-resume','恢复','','primary')+button('batch-stop','停止'):''}</div></div>`:''}</section>`;}
 function renderDatasetMethods(session, version) {
  const controls = session.datasetControls || {};
  const options = key => version.columns.filter(([field]) => field !== 'line').map(([field, label]) =>
   `<option value="${esc(field)}" ${controls[key] === field ? 'selected' : ''}>${esc(label)}</option>`).join('');
  const methods = [['stats', '描述统计'], ['correlation', 'Pearson 相关'], ['regression', '一元线性回归'],
   ['forecast', '三期移动平均预测'], ['funnel', '漏斗适用性'], ['retention', '留存适用性'], ['hypothesis', '假设检验适用性']];
  return `<label>查看字段频数分布<select id="dataset-field">${options('dataset-field')}</select></label>
   ${button('dataset-distribution', '运行分布分析', '', 'primary')}
   <details><summary>专业分析</summary>
    <label>数值方法<select id="professional-method">${methods.map(([key, label]) =>
     `<option value="${key}" ${controls['professional-method'] === key ? 'selected' : ''}>${label}</option>`).join('')}</select></label>
    <label>第二数值字段（相关配对或回归 X）<select id="professional-second"><option value="">请选择</option>${options('professional-second')}</select></label>
    ${button('dataset-professional', '运行所选数值方法')}
    <small>使用上方字段作为分析字段或回归 Y；预测须满足月度样本前提。</small>
   </details>`;
 }
 function renderGrouping(s,d,v){const fields=W.groupFields(user,d,v.version);if(!fields?.dimensions.length||!own(s))return '';const opts=fields.dimensions.map(([k,l])=>`<option value="${esc(k)}">${esc(l)}</option>`).join('');return `<details><summary>多维分组与透视</summary><label>主维度<select id="group-first">${opts}</select></label><label>第二维度（可空）<select id="group-second"><option value="">不使用</option>${opts}</select></label><label>指标<select id="group-measure">${fields.measures.map(([k,l])=>`<option value="${esc(k)}">${esc(l)}${k==='count'?'':'合计'}</option>`).join('')}</select></label><label>展示<select id="group-layout"><option value="group">分组明细</option><option value="pivot">交叉透视</option></select></label><label>切片维度（可空）<select id="group-filter"><option value="">不筛选</option>${opts}</select></label><label>准确筛选值<input id="group-value" placeholder="例如：1109 或 销售"></label>${button('dataset-grouped','按条件运行多维分析','','primary')}<small>固定数据集版本，改变维度/筛选产生独立结果；电商事件日期口径请使用原始查询入口。</small></details>`;}
 function renderWorkspace(s){
  const readOnly=s&&!own(s),d=s?.dataset&&getDataset(s.dataset.id),v=d&&W.datasetVersion(user,d,s.dataset.version);
  return `<div class="workspace"><section class="conversation"><div class="conversation-heading"><h2>与 Noema 对话</h2><span class="online">●</span></div>${s?`<section class="analysis-index"><div class="index-heading"><b>本轮分析 · ${s.layers.length}</b>${button('fold',fold?'展开':'收起','','text-btn')}</div>${!fold?`<p>${esc(s.title)}</p>${s.layers.length?s.layers.map((l,i)=>button('detail',`<span>${i+1}. ${esc(l.title)}</span><small class="${l.status==='stale'?'warning':''}">${status[l.status]||l.status}</small>`,`data-id="${l.id}"`,`index-item ${selected===l.id?'selected':''}`)).join(''):'<small>确认问题后，进度会保留在这里</small>'}${s.summary?button('summary-view','综合小结 →','','text-btn'):''}${s.reports.length?button('saved-report','已生成报告（'+s.reports.length+'） →','','text-btn'):''}`:''}</section>`:''}<div class="messages">${renderWorkflow(s)}${v?`<section class="notice"><b>${esc(d.name)} · v${v.version}</b><p>固定版本 · ${v.rows.length} 条 · ${esc(v.sourceVersion)}</p>${renderDatasetMethods(s,v)}${renderGrouping(s,d,v)}<small>固定版本；未支持的方法不自动切回原来源。</small></section>`:''}${s?.chat.length?s.chat.map((m,mi)=>`<article class="message ${m.role}"><b>${m.role==='user'?esc(m.author||D.profiles.find(x=>x.id===s.owner)?.name):'Noema'}</b><p>${esc(m.text)}</p>${m.suggestions?.length&&mi===s.chat.length-1&&!pending&&!choice?`<div class="suggestions">${m.suggestions.map((x,i)=>button('suggest',`${esc(x.title)} <span>↗</span><small>${esc(x.reason)}</small>`,`data-index="${i}"`)).join('')}</div>`:''}</article>`).join(''):`<article class="message"><b>Noema</b><p>告诉我你想了解的业务问题。我会和你确认范围，再逐步核对结果。</p><small>可以问：“${esc(M.env(space).questions[0])}”</small></article>`}${readOnly?`<div class="notice">${esc(D.profiles.find(p=>p.id===s.owner)?.name)}创建的共享分析，仅可查看。${button('reuse','复用为我的分析','','primary')}</div>`:choice?renderChoice(s):pending?renderForm(pending):''}${job?`<div class="notice">正在查询已确认范围… ${button('stop','停止查询')}</div>`:''}${failed&&!job&&!s?.workflow?`<div class="notice warning">${esc(failed.message)} ${button('retry','按原范围重试')}${button('dismiss-failure','关闭')}</div>`:''}</div><form id="chat-form" class="composer"><textarea id="question" aria-label="输入业务问题" rows="2" placeholder="${readOnly?'复用后可继续讨论':'提问、追问，或告诉我需要调整什么…'}" ${readOnly?'disabled':''}></textarea><div><small>${readOnly?'部门共享 · 只读':job?'查询期间仍可停止':'Enter 发送 · Shift + Enter 换行'}</small><button class="primary" aria-label="发送" ${readOnly||job?'disabled':''}>发送 ↑</button></div></form></section><section class="results"><div class="result-heading"><div><span class="eyebrow">分析结果</span><h2>${selected?'问题详情':report?'分析报告':s?.summary&&s.showSummary?'综合小结':'本轮概览'}</h2></div><div class="actions">${selected||report||s?.showSummary?button('overview','返回概览'):''}${own(s)&&s?.layers.some(l=>l.versions.length)?button('report','生成完整报告','','primary'):''}</div></div><div class="result-scroll">${report?renderReport(report):s?.showSummary?renderSummary(s):selected?renderDetail(s):renderOverview(s)}</div></section></div>`;
 }
 function renderChoice(s){return `<div class="notice"><h3>这次要新增问题，还是更新已有问题？</h3><p>请明确选择；尚未执行查询。</p>${button('choose-add','新增一个问题','','primary')}<label>更新哪个问题<select id="update-target"><option value="">请选择</option>${s.layers.map((l,i)=>`<option value="${l.id}">${i+1}. ${esc(l.title)}</option>`).join('')}</select></label>${button('choose-update','更新所选问题')}${button('cancel','取消')}</div>`;}
 function conditionOrigin(plan, key) {
  const value = plan.conditions[key];
  if (!value) return '待确认';
  const text = String(plan.text || '');
  if (key === 'period' || key === 'compare') {
   const months = [...text.matchAll(/(20\d{2})[-年](\d{1,2})/g)].map(match =>
    match[1] + '-' + match[2].padStart(2, '0'));
   if (months.includes(value)) return '问题中指定';
  } else if (key === 'scope') {
   const label = M.env(space).scopes.find(([id]) => id === value)?.[1] || '';
   if (value === 'all' ? /全部/.test(text) : text.includes(value) || label && text.includes(label)) return '问题中指定';
  } else if (text.includes(value)) return '问题中指定';
  return plan.mode === 'update' || plan.dependency ? '继承已有条件，可修改' : '建议值，需确认';
 }
 function renderForm(p){const c=p.conditions,e=M.env(space),inventory=p.intent==='inventory',months=M.acceptedMonths(space);
  return `<form id="confirm-form" class="confirm-card"><span class="eyebrow">${p.mode==='update'?'更新已有问题':'新增问题'} · 条件确认</span><h3>${esc(p.title)}</h3><p class="muted">${inventory?'库存日期独立确认，不沿用销售期间。':`数据中最近完整月份：${months.at(-1)}、${months.at(-2)}。可修改后查询。`}</p>${inventory?`<label>商品<select name="product">${D.products.map(x=>`<option ${x===c.product?'selected':''}>${esc(x)}</option>`).join('')}</select></label><label>区间起始不早于<input name="inventoryStart" type="date" value="${esc(c.inventoryStart)}"></label>`:`<div class="form-grid"><label>本期 <small>${conditionOrigin(p,'period')}</small><input name="period" type="month" value="${esc(c.period)}" required></label><label>对比期（可空） <small>${conditionOrigin(p,'compare')}</small><input name="compare" type="month" value="${esc(c.compare)}"></label></div>${p.intent==='performance'?`<p>指标为样例考核人数与等级分布。</p><input type="hidden" name="metric" value="考核人数">`:`<label>指标 <small>${conditionOrigin(p,'metric')}</small><select name="metric">${e.metrics.map(x=>`<option ${x===c.metric?'selected':''}>${x}</option>`).join('')}</select></label>`}`}<label>范围 <small>${conditionOrigin(p,'scope')}</small><select name="scope">${e.scopes.map(([v,x])=>`<option value="${v}" ${v===c.scope?'selected':''}>${x}</option>`).join('')}</select></label>${space==='retail'&&!inventory?`<details><summary>自定义日期与多门店</summary><div class="form-grid"><label>开始日期<input type="date" name="start" value="${c.start||''}"></label><label>结束日期<input type="date" name="end" value="${c.end||''}"></label></div><label>指定门店（可多选）<select name="stores" multiple><option value="1109" ${c.stores?.includes('1109')?'selected':''}>门店 1109</option><option value="1110" ${c.stores?.includes('1110')?'selected':''}>门店 1110</option></select></label></details>`:''}${p.intent==='criteria'?`<label>本轮判断标准<textarea name="criteriaText" required>${esc(p.criteria?.text||'人均成本变动超过 5% 时需要复核，并结合业务量判断。')}</textarea></label><label>人均成本变动参考阈值（%，可空）<input name="threshold" type="number" min="0" step="0.1" value="${p.criteria?.threshold??5}"></label><small>修改文字为其他标准时，请清空阈值；其他标准记录后讨论，不自动推算。</small>`:''}<div class="actions"><button class="primary">确认并查询</button>${button('cancel','取消','type="button"')}</div></form>`;
 }
 function renderOverview(s){const layers=s?.layers.filter(l=>l.versions.length)||[];if(!layers.length)return `<div class="empty-results"><div class="orb">N</div><h2>让问题逐步清晰</h2><p>从左侧开始讨论。每个确认并查到结果的问题，都会保留在这里。</p><div class="empty-guide"><span>01 说清目标</span><span>02 核对范围</span><span>03 看见依据</span></div></div>`;
  return `<p class="section-note">${layers.length} 个问题保留成功结果 · ${s.closed?'本轮已结束':'分析进行中'}</p>${layers.map((l,i)=>{const r=currentResult(l);return `<article class="result-card ${l.status==='stale'?'stale':''}"><div class="card-top"><span class="step">${String(i+1).padStart(2,'0')}</span><span class="badge">${l.goalClosed?'目标已结束 · ':''}${status[l.status]}</span></div><h3>${esc(l.title)}</h3><small>${esc(range(r.conditions,space,r.intent))}</small><p class="finding">${esc(r.insight)}</p><div class="mini-kpis">${r.kpis.slice(0,3).map(k=>`<div><small>${esc(k.label)}</small><strong>${esc(k.value)}</strong>${k.detail?`<small>${esc(k.detail)}</small>`:''}</div>`).join('')}</div>${button('detail','查看结果与明细 →',`data-id="${l.id}"`,'text-btn')}${l.status==='stale'&&own(s)?button('recheck','重新确认并查询',`data-id="${l.id}"`):''}</article>`;}).join('')}`;
 }
 function chart(r){
  if(!r.chart?.length)return '';
  const max=Math.max(1,...r.chart.flatMap(x=>[Math.abs(x.current||0),Math.abs(x.previous||0)]));
  const format=value=>r.chartUnit==='number'?Number(value.toFixed(4)).toLocaleString('zh-CN',{maximumFractionDigits:4}):/人数|记录数|订单数|performance|staffing|movements/.test(r.conditions.metric+' '+r.intent)?M.number(value):M.money(value);
  const series=(value,label,kind='')=>`<div class="chart-series-row"><div class="chart-track"><i class="${kind}" style="width:${Math.abs(value)/max*100}%"></i></div><small class="chart-series-value" aria-label="${esc(label)} ${esc(format(value))}">${esc(format(value))}</small></div>`;
  return `<div class="chart"><div class="chart-legend"><span>● ${r.chartUnit==='number'?'所选数值':'本期'}</span>${r.chart.some(x=>x.previous!==null&&x.previous!==undefined)?'<span>● 对比期</span>':''}</div>${r.chart.slice(0,8).map(x=>`<div class="chart-row"><span>${esc(x.label)}</span><div class="chart-series">${series(x.current,x.kind==='forecast'?'预测':x.kind==='observed'?'观察':r.chartUnit==='number'?'数值':'本期',x.kind==='forecast'?'forecast':'')}${x.previous!==null&&x.previous!==undefined?series(x.previous,'对比期','previous'):''}</div></div>`).join('')}<small>条长按绝对值；正负以表格数值为准${r.chart.some(x=>x.kind==='forecast')?' · 斜纹为下一期预测，实色为观察值':''}${r.chart.length>8?' · 图中展示前 8 项，完整数据见下方及下载':''}</small></div>`;
 }
 function renderCubeNavigation(session, layer, result) {
  if (!own(session) || !session.dataset || layer.status !== 'ready' ||
      layer.viewVersion !== undefined || result.intent !== 'datasetGrouped') return '';
  const dataset = getDataset(session.dataset.id);
  const fields = W.groupFields(user, dataset, session.dataset.version);
  if (!fields) return '';
  const conditions = result.conditions;
  const dimensions = fields.dimensions.filter(([key]) => key !== conditions.groupA);
  const values = [...new Set(result.rows.map(row => row.name))];
  return `<section class="data-prep"><h3>调整分析粒度</h3>
   <p class="muted">沿用当前固定版本与指标，新结果独立保存。</p>
   ${!conditions.groupB && dimensions.length ? `<div class="prep-fields">
    <label>主维度取值<select id="drill-value">${values.map(value =>
     `<option value="${esc(value)}">${esc(value)}</option>`).join('')}</select></label>
    <label>下钻维度<select id="drill-dimension">${dimensions.map(([key, label]) =>
     `<option value="${esc(key)}">${esc(label)}</option>`).join('')}</select></label>
    ${button('dataset-drill', '下钻所选范围')}
   </div>` : ''}
   ${conditions.groupB ? button('dataset-rollup', '上卷至主维度全部范围') : ''}
  </section>`;
 }
 function renderDetail(s){const l=s?.layers.find(x=>x.id===selected);if(!l)return '';let v=l.versions.at(-1);if(l.viewVersion!==undefined)v=l.versions[l.viewVersion]||v;const r=v?.result;if(!r)return `<div class="notice">${status[l.status]}，尚无成功结果。</div>`;const rows=r.rows.slice((detailPage-1)*8,detailPage*8),pages=Math.max(1,Math.ceil(r.rows.length/8));
  return `<article class="detail-result"><span class="badge ${l.status==='stale'?'warning':''}">${l.viewVersion!==undefined?'历史执行版本':status[l.status]}</span><h2 class="result-title">${esc(l.title)}</h2><p class="muted">${esc(range(r.conditions,space,r.intent))}</p>${l.status==='stale'?'<p class="notice warning">依赖的前层已更新，当前结果待重新核查；不能作为当前结论。</p>':''}<p class="finding">${esc(depth==='brief'?r.insight.split('。')[0]+'。':r.insight)}</p><div class="mini-kpis">${r.kpis.map(k=>`<div><small>${esc(k.label)}</small><strong>${esc(k.value)}</strong><small>${esc(k.detail||'')}</small></div>`).join('')}</div>${chart(r)}${renderCubeNavigation(s,l,r)}<h3>查询明细</h3><div class="table-wrap"><table><thead><tr>${r.columns.map(c=>`<th>${esc(c[1])}</th>`).join('')}<th>依据</th></tr></thead><tbody>${rows.map((x,i)=>`<tr>${r.columns.map(([k])=>`<td>${esc(x[k]??'—')}</td>`).join('')}<td>${button('row-evidence','查看',`data-row="${(detailPage-1)*8+i}"`,'text-btn')}</td></tr>`).join('')}</tbody></table></div><div class="pagination"><small>共 ${r.rows.length} 条 · 第 ${detailPage}/${pages} 页</small>${button('prev','上一页',detailPage===1?'disabled':'')}${button('next','下一页',detailPage===pages?'disabled':'')}</div><div class="result-tools">${own(s)&&l.viewVersion===undefined&&!job?button(l.goalClosed?'reopen-goal':'finish-goal',l.goalClosed?'恢复此目标':'结束此目标',`data-id="${l.id}"`):''}${button('evidence','计算与来源')}${own(s)?button('csv','下载查询数据'):''}${own(s)&&l.status==='ready'&&l.viewVersion===undefined?button('save-component','保存分析组件',`data-id="${l.id}"`)+((l.intent==='overview'&&!s.dataset||s.dataset&&['datasetDistribution','datasetGrouped','datasetProfessional'].includes(l.intent))?button('save-plan','保存可复用方案',`data-id="${l.id}"`):''):''}${own(s)&&!s.dataset&&l.intent!=='partial'&&l.viewVersion===undefined&&!job?button('edit-result','调整当前结果',`data-id="${l.id}"`):''}<label>执行历史<select id="version"><option value="latest" ${l.viewVersion===undefined?'selected':''}>最新成功结果</option>${l.versions.map((x,i)=>`<option value="${i}" ${l.viewVersion===i?'selected':''}>第 ${i+1} 次 · ${new Date(x.at).toLocaleString()}</option>`).join('')}</select></label></div>${depth==='detailed'?`<div class="notice">${r.notes.map(x=>`<p>${esc(x)}</p>`).join('')}</div>`:''}</article>`;
 }
 function summary(s){const good=s.layers.filter(l=>l.status==='ready'&&l.versions.length);return {at:Date.now(),text:good.length?`围绕“${s.title}”，当前有效证据表明：\n`+good.map((l,i)=>`${i+1}. ${currentResult(l).insight}`).join('\n'):'尚无可作为当前结论的有效结果。',limits:s.layers.filter(l=>l.status!=='ready').map(l=>`${l.title}：${status[l.status]}`),versions:good.map(l=>[l.id,l.versions.length])};}
 function renderSummary(s){const q=s.summary||summary(s);return `<article class="result-card"><span class="eyebrow">综合小结</span><h2>${esc(s.title)}</h2><p class="finding">${esc(q.text)}</p><h3>未解决与限制</h3><p>${esc(q.limits.join('\n')||'已确认范围有结果；数据差异不能单独证明业务原因。是否足够，由你判断。')}</p><small>基于当前有效版本综合；仍可通过对话继续。</small></article>`;}
 function renderReport(r){return `<article class="report-preview"><span class="eyebrow">报告快照 · ${new Date(r.at).toLocaleString()}</span><h2>${esc(r.title)}</h2><p>经营分析报告 / ${M.env(r.workspace).name}</p><div class="report-formats">${own(active())?button('pdf','下载 PDF','','primary')+button('docx','下载 Word（可编辑）'):'共享报告只读，不允许直接导出。'}</div><h3>一、分析目标与范围</h3><p>${esc(r.title)}</p><h3>二、主要发现</h3><p>${esc(r.summary.text)}</p>${r.results.map((x,i)=>`<h3>${i+3}、${esc(x.title)}</h3><small>${esc(range(x.result.conditions,r.workspace,x.result.intent))}</small><p>${esc(x.result.insight)}</p>${chart(x.result)}`).join('')}<h3>限制与未完成事项</h3><p>${esc(r.summary.limits.join('\n')||'结论限于已确认范围；变化不直接证明原因。')}</p><p class="muted">样例数据。报告仅包含生成时有效成功结果，后续更新不改写此快照。明细每问题节选前 12 条，并标明总数；完整查询数据在问题详情下载。</p></article>`;}
 function analysisTopics(list){
  const topics=new Map();
  for(const s of [...list].sort((a,b)=>b.updated-a.updated)){
   const key=JSON.stringify([s.workspace,s.title.trim(),s.dataset||null,s.layers.length?'':s.id]);
   if(!topics.has(key))topics.set(key,{key,title:s.title,workspace:s.workspace,analyses:[]});
   topics.get(key).analyses.push(s);
  }
  return [...topics.values()];
 }
 function renderHistoryAnalysis(s){
  const first=s.layers.find(l=>currentResult(l));
  return `<section class="history-analysis"><div><small>${esc(D.profiles.find(x=>x.id===s.owner)?.name)} · 更新于 ${new Date(s.updated).toLocaleString()} · ${s.layers.length} 个问题 · ${own(s)?'我的分析':'共享只读'}</small><p>包含问题：${esc(s.layers.map(l=>l.title).join('；')||'尚未添加问题')}</p>${first?`<p class="muted">${esc(range(currentResult(first).conditions,s.workspace,first.intent))}</p>`:''}</div><div class="actions">${button('open','打开分析',`data-id="${s.id}"`)}${button('history-reuse','复用',`data-id="${s.id}"`)}${own(s)||user.role==='admin'?button('delete','删除',`data-id="${s.id}"`,'danger'):''}</div></section>`;
 }
 function renderHistory(){
  const term=historyState.term.toLowerCase();
  const visible=db.sessions.filter(allowed);
  const list=visible.filter(s=>(s.title+' '+D.profiles.find(x=>x.id===s.owner)?.name+' '+M.env(s.workspace).name+' '+s.layers.map(l=>l.title).join(' ')).toLowerCase().includes(term));
  const groups=analysisTopics(list),pages=Math.max(1,Math.ceil(groups.length/6));
  historyState.page=Math.min(historyState.page,pages);
  // Execution versions remain linked to their original analysis, layer and permissions.
  const executions=new Map();
  for(const s of visible)for(const l of s.layers)for(const [i,v] of l.versions.entries()){
   const key=JSON.stringify([s.department,s.workspace,E.key(l.intent,v.result.conditions)]);
   if(!executions.has(key))executions.set(key,[]);
   executions.get(key).push({session:s.id,layer:l.id,index:i,at:v.at,owner:s.owner});
  }
  return `<section class="history-panel"><div class="history-heading"><div><h2>部门内共享，保留每次核查</h2><p class="muted">同题分析合并展示，展开后选择具体一次；本人可更新，他人只读。</p></div><input id="history-search" aria-label="搜索部门分析" placeholder="搜索标题、后续问题、创建者或业务空间" value="${esc(historyState.term)}"></div>${groups.slice((historyState.page-1)*6,historyState.page*6).map(group=>{
   const members=group.analyses,seen=new Set();
   const versions=members.flatMap(s=>s.layers.filter(l=>currentResult(l)).map(l=>{
    const key=JSON.stringify([s.department,s.workspace,E.key(l.intent,currentResult(l).conditions)]);
    if(seen.has(key))return '';seen.add(key);
    const runs=executions.get(key)||[];
    return runs.length>1?`<details class="merged-history"><summary>${esc(l.title)} · 同条件 ${runs.length} 次执行（合并查看）</summary>${runs.map(v=>button('execution',`${esc(D.profiles.find(p=>p.id===v.owner)?.name)} · ${new Date(v.at).toLocaleString()} · 第 ${v.index+1} 次`,`data-session="${v.session}" data-layer="${v.layer}" data-version="${v.index}"`)).join('')}</details>`:'';
   })).join('');
   return `<article class="history-card history-group"><span class="eyebrow">${esc(M.env(group.workspace).name)} · ${members.length} 次分析</span><h3>${esc(group.title)}</h3>${members.length===1?renderHistoryAnalysis(members[0]):`<details class="history-analyses" data-history-group="${esc(group.key)}" ${historyState.expanded.includes(group.key)?'open':''}><summary>展开 ${members.length} 次分析 · 最近更新 ${new Date(members[0].updated).toLocaleString()}</summary>${members.map(renderHistoryAnalysis).join('')}</details>`}${versions}</article>`;
  }).join('')||'<div class="notice">没有匹配分析。进入业务空间开始提问。</div>'}<div class="pagination"><small>共 ${groups.length} 个主题 · ${list.length} 次分析 · 第 ${historyState.page}/${pages} 页</small>${button('history-prev','上一页',historyState.page===1?'disabled':'')}${button('history-next','下一页',historyState.page===pages?'disabled':'')}</div></section>`;
 }

 function startPlan(plan,mode='add',target=null,dependency=null){pending={...plan,mode,target,dependency};choice=null;failed=null;render();}
 function handleText(text){if(job)return;let s=active();if(s&&!own(s))return toast('请先复用共享分析。');if(!s){newAnalysis();s=active();}draft='';if($('#question'))$('#question').value='';msg(text,'user');if(s.workflow&&['prepared','paused','running'].includes(s.workflow.state)){msg('当前已有待确认或未结束的批次；请先在执行方式区确认、恢复或停止，避免静默改变计划范围。');render();return;}
  if(/线上.*线下|零售.*电商|电商.*零售/.test(text)){msg('门店零售与电商分别分析。本轮只在当前业务空间查询，请分别进入对应空间。');render();return;}
  if(/简单|简洁|简化/.test(text)){depth='brief';msg('已简化解释，查询条件和数值不变。');render();return;}
  if(/展开.*依据|详细解释|详细一点/.test(text)){depth='detailed';msg('已展开计算依据，查询条件和数值不变。');render();return;}
  if(/总结|小结|先到这里|结束|已足够/.test(text)){s.summary=summary(s);s.showSummary=true;s.closed=/结束|足够|先到这里/.test(text);selected=null;pending=choice=null;msg('已根据当前有效结果整理小结；待重查与未完成部分单独保留。');save();render();return;}
  if(s.dataset){const d=getDataset(s.dataset.id),v=W.datasetVersion(user,d,s.dataset.version);const hits=v?.columns.filter(([key,label])=>key!=='line'&&(text.includes(label)||text.includes(key)))||[];if(/分布|频数/.test(text)&&hits.length===1){const [key,label]=hits[0];execute({mode:'add',intent:'datasetDistribution',title:label+'分布',text,conditions:{field:key,datasetVersion:s.dataset.version,scope:d.scope,period:'数据集 v'+s.dataset.version,metric:'记录数 · '+label,compare:''}});}else{msg('当前分析固定在所选数据集版本。可以直接选择字段频数、专业方法、多维分组或透视，也可输入明确的字段名称和“分布”；未支持的问题不会自动查询原始来源。');render();}return;}
  const permissionText=s.quickDraft?s.quickDraft+' '+(/^全部[。！!\s]*$/.test(text)?'全部部门':text):text;const grant=W.permission(user,space,permissionText);
  if(grant.status==='denied'){delete s.quickDraft;pending=choice=null;msg(grant.reason);save();render();return;}
  if(grant.status==='partial'){const q=W.quick(space,permissionText);if(q?.status==='clarify'){s.quickDraft=permissionText;msg(grant.reason+' '+q.question);render();return;}delete s.quickDraft;if(q?.status!=='ready'){msg(grant.reason+' 请明确一个月份、一个汇总指标与部门范围；不会代填或处理受限明细。');render();return;}s.title=permissionText.slice(0,48);execute({mode:'add',intent:'partial',title:q.conditions.metric+'（部分完成）',text:permissionText,conditions:{...M.defaults(space),...q.conditions}});return;}
  if(choice){if(/新增/.test(text)){startPlan(choice.plan,'add');return;}const m=text.match(/(?:第)?([一二三四五六七八九\d]+)(?:个|层|题|问题)?/);const idx=m?(/[一二三四五六七八九]/.test(m[1])?'一二三四五六七八九'.indexOf(m[1]):Number(m[1])-1):-1;if(/更新|修改|替换/.test(text)&&s.layers[idx]){startPlan({...choice.plan,conditions:E.parse(space,choice.plan.text,currentResult(s.layers[idx])?.conditions).conditions},'update',s.layers[idx].id);return;}msg('还需要明确：新增问题，或更新第几个问题。请回复“新增”或“更新第一个问题”等。');render();return;}
  if(pending){if(/确认|可以|开始查询/.test(text)){execute(pending);return;}const p=E.parse(space,text,pending.conditions);pending.conditions=p.conditions;msg('已更新待确认条件，请核对表单后查询。');render();return;}
  let plan=E.parse(space,text);
   if(!s.layers.length||s.quickDraft){const reply=s.quickDraft&&/^全部[。！!\s]*$/.test(text)?'全部'+({retail:'门店',ecommerce:'渠道',hr:'部门'})[space]:text;const combined=s.quickDraft?s.quickDraft+' '+reply:text;const q=W.quick(space,combined);if(q){if(q.status==='invalid'){delete s.quickDraft;msg(q.question);save();render();return;}if(q.status==='clarify'){s.quickDraft=combined;msg(q.question);save();render();return;}delete s.quickDraft;s.title=combined.slice(0,48);plan={intent:q.intent||'overview',title:q.intent?E.titles[q.intent]:q.conditions.metric,text:combined,conditions:{...M.defaults(space),...q.conditions}};execute({...plan,mode:'add'});return;}if(s.quickDraft){delete s.quickDraft;msg('这次补充与原问题无法形成明确的单步查询，请重新说出完整问题。');save();render();return;}}
  if(plan.intent==='purpose'&&!/更新|修改|改成|改为|替换|重查/.test(text)){msg('请补充希望弄清的业务问题，例如销售变化、人员成本或库存历史；我不会启动无目标扫描。');render();return;}
  if(plan.intent==='unsupported'){msg('当前样例没有支持该判断的计算依据，请改查已有销售、成本或历史事实。');render();return;}
  const explicitUpdate=/更新|修改|改成|改为|替换|重查/.test(text),match=text.match(/第([一二三四五六七八九\d]+)(?:个|层|题)/),index=match?(/[一二三四五六七八九]/.test(match[1])?'一二三四五六七八九'.indexOf(match[1]):Number(match[1])-1):-1;
  if(s.layers.length&&!/新增/.test(text)&&!(explicitUpdate&&s.layers[index])){choice={plan};msg('请明确本次是新增问题，还是更新已有问题；更新时也请指定目标。');render();return;}
  if(explicitUpdate&&s.layers[index]){const l=s.layers[index];plan={...plan,intent:/purpose|overview/.test(plan.intent)?l.intent:plan.intent,title:l.title,conditions:E.parse(space,text,currentResult(l)?.conditions||l.conditions).conditions};startPlan(plan,'update',l.id);return;}
  if(s.title==='新的分析')s.title=text.slice(0,48);
  if(space==='retail'&&/并|同时/.test(text)&&/销售/.test(text)&&/库存/.test(text)){s.queuedInventory=true;plan={...E.parse(space,'比较销售变化'),text,title:E.titles.overview};}

   startPlan(plan);
 }
 function invalidate(s,id){const affected=new Set([id]);for(const l of s.layers){if(l.dependencies.some(x=>affected.has(x))){l.status='stale';affected.add(l.id);}}s.summary=null;s.showSummary=false;}
 function execute(p,batchTask=null){if(job||!own(active()))return;pending=choice=null;const s=active();const grant=W.permission(user,s.workspace,p.text,p.intent);if(grant.status==='denied'||(grant.status==='partial'&&p.intent!=='partial')){msg(grant.reason||'该操作未获准。');render();return;}if(p.intent==='partial'&&grant.status!=='partial'){msg('部分结果需要明确获准的独立汇总与受限请求。');render();return;}let layer=s.layers.find(l=>l.id===p.target);
  if(!layer&&p.mode!=='update'){const key=E.key(p.intent,p.conditions);layer=s.layers.find(l=>E.key(l.intent,l.conditions)===key);}
  if (layer?.goalClosed) {
   msg('此目标已结束，请从目标详情恢复后再执行。');
   render();
   return;
  }
  if(!layer){layer={id:uid(),title:p.title,intent:p.intent,conditions:copy(p.conditions),status:'waiting',versions:[],dependencies:p.dependencies?.length?[...new Set(p.dependencies)]:p.dependency?[p.dependency]:[]};s.layers.push(layer);}
  const prevStatus=layer.status,token=uid();layer.runningPreviousStatus=prevStatus;layer.status='running';if(batchTask){batchTask.state='running';batchTask.layerId=layer.id;batchTask.previousStatus=prevStatus;}job={token,layer:layer.id,session:s.id,plan:copy(p),prevStatus,batchKey:batchTask?.key};msg(`已确认${p.mode==='update'?'更新':'查询'}“${layer.title}”，正在核对结果。`);save();render();
  setTimeout(()=>{if(!job||job.token!==token)return;let r;try{if(!allowed(s)||!own(s)){job=null;return;} r=s.dataset?(p.intent==='datasetGrouped'?W.grouped(user,getDataset(s.dataset.id),s.dataset.version,p.conditions):p.intent==='datasetProfessional'?W.professional(user,getDataset(s.dataset.id),s.dataset.version,p.conditions.method,p.conditions.field,p.conditions.second):W.distribution(user,getDataset(s.dataset.id),s.dataset.version,p.conditions.field)):E.run(s.workspace,p.intent==='partial'?{...p,intent:'overview'}:p);if(p.intent==='partial'&&r.status==='ok'){r.intent='partial';r.title+='（部分完成）';r.insight=grant.reason+' '+r.insight;r.notes.unshift(grant.reason);}if(batchTask)r=W.verifyBatchResult(s.workflow,batchTask,r,id=>{const l=s.layers.find(x=>x.id===id);return l?.status==='ready'?l.versions.at(-1)?.result:null;});}catch{r={status:'error',message:'本次计算未完成，请核对条件后重试。'};}job=null;delete layer.runningPreviousStatus;
   if(r.status==='ok'){layer.versions.push({at:Date.now(),result:r});layer.conditions=copy(p.conditions);layer.intent=p.intent;if(p.dependencies?.length)layer.dependencies=[...new Set(p.dependencies)];layer.status='ready';delete layer.viewVersion;invalidate(s,layer.id);selected=null;detailPage=1;failed=null;const suggestions=s.dataset||p.intent==='partial'?[]:E.suggestions(s.workspace,layer).map(x=>({...x,source:layer.id}));if(s.queuedInventory){suggestions.unshift({intent:'inventory',title:'继续已提出的库存核查',reason:'该问题已提出，需要独立确认库存日期与商品。',source:layer.id});s.queuedInventory=false;}msg(r.insight,'assistant',suggestions);}
   else{layer.status=layer.versions.length?prevStatus:r.status==='empty'?'empty':'error';failed={plan:copy({...p,mode:'update',target:layer.id}),message:r.message||r.insight||'该查询没有产生可用结果。'};msg(`${failed.message}${layer.versions.length?' 原成功结果仍保留。':''}`);}
   if(batchTask){batchTask.state=r.status==='ok'?'done':'failed';if(r.status!=='ok')batchTask.message=r.message||r.insight||'未产生结果';}save();render();if(batchTask&&s.workflow?.state==='running')runBatch(s);},650);
 }
 function runBatch(s){if(job||!own(s)||!allowed(s)||s.workflow?.state!=='running')return;const w=s.workflow,t=W.nextBatch(w);if(!t){w.state='finished';msg('本批次已结束；失败及依赖未满足的目标单列，成功结果保留。');save();render();return;}execute({mode:'add',intent:'overview',title:t.title,text:t.text,conditions:{...M.defaults(s.workspace),...t.conditions},dependencies:(t.dependsOn||[]).map(k=>w.tasks.find(x=>x.key===k)?.layerId).filter(Boolean)},t);if(!job){t.state='failed';t.message='实际授权或条件未通过';save();runBatch(s);}}
 function suspendBatch(s,stop){const w=s.workflow;if(!w||!['running','paused'].includes(w.state))return;if(job?.batchKey){const l=s.layers.find(x=>x.id===job.layer);if(l){l.status=l.versions.length?job.prevStatus:'stopped';delete l.runningPreviousStatus;}const t=w.tasks.find(t=>t.key===job.batchKey);if(t)t.state=stop?'stopped':'pending';job=null;}if(stop)for(const t of w.tasks)if(['pending','blocked'].includes(t.state))t.state='stopped';w.state=stop?'stopped':'paused';msg(stop?'已停止剩余批次，保留成功结果。':'已暂停批次，原成功结果保留；恢复后从未完成目标继续。');save();render();}
 function reuse(s){if(!allowed(s))return;const n=copy(s);n.id=uid();n.owner=user.id;n.created=n.updated=Date.now();n.title=s.title+'（复用）';n.reports=[];n.closed=false;delete n.workflow;n.mode='step';n.chat.push({role:'assistant',text:'已生成你的独立分析。接下来的修改不会回写原分析。'});db.sessions.unshift(n);space=n.workspace;activeId=n.id;selected=report=pending=choice=null;page='analysis';save();location.href=url('index.html');}
 function evidence(rowIndex){const s=active(),l=s?.layers.find(x=>x.id===selected);if(!l)return;const r=(l.viewVersion!==undefined?l.versions[l.viewVersion]:l.versions.at(-1)).result;const row=rowIndex===undefined?null:r.rows[rowIndex];const dialog=$('#evidence');dialog.innerHTML=`<div class="dialog-head"><h2>计算与来源</h2>${button('close-evidence','关闭')}</div><h3>${esc(l.title)}</h3><p>${esc(range(r.conditions,space,r.intent))}</p>${r.notes.map(x=>`<p>${esc(x)}</p>`).join('')}<h3>样例来源定位</h3><p>${esc(row?.file||r.rows[0]?.file||r.source)}</p><p>行号：${esc((row?.sourceLines||r.rows.flatMap(x=>x.sourceLines||[x.line])).filter(Boolean).join('、'))}</p><small>上述位置为集中合成样例，不代表已读取客户原始业务记录。</small>`;dialog.showModal();}
 function downloadCSV(){const s=active(),l=s?.layers.find(x=>x.id===selected);if(!own(s)||!l)return;const r=(l.viewVersion!==undefined?l.versions[l.viewVersion]:l.versions.at(-1)).result;const cell=v=>'"'+String(v??'').replaceAll('"','""')+'"';const text='\ufeff'+[r.columns.map(x=>cell(x[1])).join(','),...(r.fullRows||r.rows).map(row=>r.columns.map(([k])=>cell(row[k])).join(','))].join('\r\n');NoemaReport.download(new Blob([text],{type:'text/csv;charset=utf-8'}),l.title+'.csv');}
 document.addEventListener('submit',event=>{event.preventDefault();
  if (event.target.id === 'dataset-replay') {
   const asset = findAsset(assetId);
   if (page !== 'assets' || job || !assetAllowed(asset) || assetVersion !== asset.versions.at(-1).version) return;
   const input = JSON.parse($('#replay-input').value);
   const dataset = getDataset(input.id);
   const replay = W.replayDatasetAsset(user, asset, dataset, input.version);
   if (!replay) return toast('新输入的字段、方法条件或许可不适用；原结果保留。');
   if (asset.kind === 'component') {
    const next = W.makeAsset(user, uid(), 'component', asset.versions.at(-1).title + '（新输入）',
     dataset.source, {result: replay.result, origin: {asset: asset.id, version: assetVersion}},
     Date.now(), {id: dataset.id, version: input.version});
    if (next) putAsset(next);
    return;
   }
   space = dataset.source;
   page = 'analysis';
   activeId = '';
   newAnalysis({id: dataset.id, version: input.version});
   const session = active();
   session.planOrigin = {id: asset.id, version: assetVersion};
   msg('按所选输入重新运行方案：' + replay.result.title, 'user');
   execute({mode: 'add', intent: replay.intent, title: replay.result.title,
    text: replay.result.title, conditions: replay.conditions});
   return;
  }

  if (event.target.id === 'project-references') {
   if (page !== 'assets' || job) return;
   const project = db.assets.find(item => item.id === assetId);
   if (!project || assetVersion !== project.versions.at(-1).version) return;
   const selected = [...document.querySelectorAll('input[name="project-reference"]:checked')].map(input => input.value);
   const next = W.projectReferences(user, project, db.sessions, db.datasets, selected, Date.now());
   if (!next) return toast('当前对象或引用许可未通过。');
   db.assets = db.assets.map(item => item.id === next.id ? next : item);
   assetVersion = next.versions.at(-1).version;
   save();
   render();
   return;
  }
if(event.target.id==='source-config'){if(page!=='permissions'||!user)return;const next=W.configureSourceGrant(user,$('#source-member').value,$('#source-permission').value,$('#source-enable').value==='restore',db.sourceGrants);if(!next)return toast('不允许此授权变更。');
 permissionMember = $('#source-member').value;
 permissionSource = $('#source-permission').value;
 permissionOperation = $('#source-enable').value;
 db.sourceGrants=next;save();render();toast('来源许可已更新。');return;}if(event.target.id==='home-query'){if(!user||job)return;homeQuestion=$('#home-question').value.trim();homeSource=$('#home-source').value;if(!homeQuestion)return;const entry=W.resolve(user,homeQuestion,homeSource);if(entry.status!=='ready'){homeError=({denied:'当前身份没有所请求的数据许可。',conflict:'问题与已选来源不一致，请核对。',ambiguous:'当前入口不自动联合多个来源，请明确单个问题。',choose:'请选择本次分析的业务领域。'})[entry.status]||'请明确要分析的业务领域。';render();return;}const question=homeQuestion;homeQuestion=homeSource=homeError='';$('#home-question').value='';space=entry.source;activeId='';page='analysis';newAnalysis();handleText(question);return;}if(event.target.id==='compose-asset'){if(page!=='assets'||!user)return;const ids=new FormData(event.target).getAll('component'),items=ids.map(findAsset);if(!items.length||items.some(x=>!x||x.kind!=='component'||x.owner!==user.id||x.dataset||!assetAllowed(x))||new Set(items.map(x=>x.source)).size!==1)return toast('请选择同一获准来源的私有非数据集组件。');const a=W.makeAsset(user,uid(),$('#compose-kind').value,$('#compose-name').value,items[0].source,{components:items.map(assetSnapshot)},Date.now());if(!a)return toast('无法创建，请核对名称与范围。');putAsset(a);return;}if(event.target.id==='asset-filter'){if(!assetAllowed(findAsset(assetId)))return;assetTerm=$('#asset-term').value;render();return;}if(event.target.id==='dataset-component-recompute'){const a=findAsset(assetId);if(page!=='assets'||job||!assetAllowed(a,'edit')||!a.dataset||assetVersion!==a.versions.at(-1).version)return;const d=getDataset(a.dataset.id),config={field:$('#dc-field')?.value,method:$('#dc-method')?.value,second:$('#dc-second')?.value,groupA:$('#dc-group-a')?.value,groupB:$('#dc-group-b')?.value,measure:$('#dc-measure')?.value,layout:$('#dc-layout')?.value,filterField:$('#dc-filter')?.value,filterValue:$('#dc-filter-value')?.value.trim()},next=W.datasetComponentRecompute(user,a,d,config,Date.now());if(!next)return toast('参数、权限或方法条件未通过；旧组件保留。');putAsset(next);return;}if(event.target.id==='asset-recompose'){const a=findAsset(assetId);if(page!=='assets'||job||!assetAllowed(a,'edit')||assetVersion!==a.versions.at(-1).version)return;const ids=new FormData(event.target).getAll('component'),next=W.recomposeAsset(user,a,ids.map(findAsset),Date.now());if(!next)return toast('请选择非空、同源、获准的自有组件。旧版本保留。');putAsset(next);return;}if(event.target.id==='component-recompute'){const a=findAsset(assetId);if(page!=='assets'||!assetAllowed(a,'edit')||assetVersion!==a.versions.at(-1).version||job)return;const next=W.componentRecompute(user,a,$('#component-period').value,$('#component-scope').value,$('#component-metric').value,E.run,Date.now());if(!next)return toast('当前参数或许可不支持重算，旧版本保留。');putAsset(next);toast('已按新参数重算并保存组件版本。');return;}if(event.target.id==='asset-rename'){const a=findAsset(assetId);if(!assetAllowed(a,'edit')||assetVersion!==a.versions.at(-1).version)return;const next=W.reviseAsset(user,a,'edit',{title:$('#asset-title').value},Date.now());if(next)putAsset(next);return;}if(event.target.id==='asset-grant'){const a=findAsset(assetId);if(!assetAllowed(a,'share'))return;const target=W.effectiveProfile($('#asset-recipient').value,db.sourceGrants),actions=$('#asset-permissions').value.split(',').filter(Boolean),next=W.grantAsset(user,a,target,actions);if(!next)return toast('该授权不符合来源或资产范围。');putAsset(next);return;}if(event.target.id==='asset-rerun'){const a=findAsset(assetId),v=a?.versions.find(x=>x.version===assetVersion);if(!v||a.kind!=='plan'||!assetAllowed(a,'run')||job)return;const period=$('#rerun-period').value,scope=$('#rerun-scope').value;if(!M.acceptedMonths(a.source).includes(period)||!M.env(a.source).scopes.some(([id])=>id===scope))return toast('参数超出可用范围。');space=a.source;page='analysis';activeId='';newAnalysis();const s=active();s.title=v.title+' · 方案重跑';s.planSource={id:a.id,version:v.version};const conditions={...copy(v.plan.conditions),period,scope,compare:''};delete conditions.start;delete conditions.end;delete conditions.stores;execute({mode:'add',intent:'overview',title:v.title,text:v.title,conditions});return;}if(event.target.id==='batch-form'){const s=active();if(!own(s)||job||s.dataset)return;const mode=s.mode||'step',result=W.batch(user,s.workspace,mode,$('#batch-questions').value,$('#batch-goal')?.value||'',$('#batch-period')?.value||'',$('#batch-scope')?.value||'');if(result.status!=='ready')return toast(result.message);s.workflow=result.workflow;if(mode==='dynamic'){s.workflow.state='running';save();runBatch(s);}else{save();render();}return;}if(event.target.id==='prep-form'){if(!W.permitted(user,browseSource))return;readPrep();render();return;}if(event.target.id==='data-search'){browseTerm=$('#browse-term').value;browsePage=1;render();return;}if(event.target.id==='chat-form'){const t=$('#question').value.trim();if(t)handleText(t);}if(event.target.id==='confirm-form'&&pending){const f=new FormData(event.target),p=copy(pending);for(const k of ['period','compare','scope','metric','product','inventoryStart','start','end'])if(f.has(k))p.conditions[k]=f.get(k);if(f.has('start')&&Boolean(p.conditions.start)!==Boolean(p.conditions.end)){toast('请同时填写开始和结束日期。');return;}if(p.conditions.start&&p.conditions.end){p.conditions.period=p.conditions.start.slice(0,7);p.conditions.compare='';}if(space==='retail'&&p.intent!=='inventory')p.conditions.stores=f.getAll('stores');if(p.intent==='criteria')p.criteria={text:f.get('criteriaText'),threshold:f.get('threshold')===''?null:Number(f.get('threshold'))};execute(p);}});
 document.addEventListener('keydown',event=>{if(event.target.id==='question'&&event.key==='Enter'&&!event.shiftKey&&!event.isComposing){event.preventDefault();const t=event.target.value.trim();if(t)handleText(t);}});
 document.addEventListener('toggle',e=>{
  if(!e.target.matches?.('details.history-analyses'))return;
  const key=e.target.dataset.historyGroup;
  historyState.expanded=historyState.expanded.filter(x=>x!==key);
  if(e.target.open)historyState.expanded.push(key);
  sessionStorage.setItem('noema-history',JSON.stringify(historyState));
 },true);
 document.addEventListener('input',e=>{if(e.target.id==='history-search'){const pos=e.target.selectionStart;historyState.term=e.target.value;historyState.page=1;sessionStorage.setItem('noema-history',JSON.stringify(historyState));render();$('#history-search').focus();$('#history-search').setSelectionRange(pos,pos);}if(e.target.id==='question')draft=e.target.value;});
 document.addEventListener('change',e=>{
  if (['dataset-field', 'professional-method', 'professional-second'].includes(e.target.id)) {
   const session = active();
   if (!job && own(session) && session.dataset && allowed(session)) {
    session.datasetControls ||= {};
    session.datasetControls[e.target.id] = e.target.value;
    save();
   }
   return;
  }

  if (e.target.id === 'source-member') { permissionMember = e.target.value; return; }
  if (e.target.id === 'source-permission') { permissionSource = e.target.value; return; }
  if (e.target.id === 'source-enable') { permissionOperation = e.target.value; return; }
if(e.target.id==='asset-version'){const a=findAsset(assetId);if(assetAllowed(a)&&a.versions.some(v=>v.version===Number(e.target.value))){assetVersion=Number(e.target.value);assetTerm='';render();}return;}if(e.target.id==='execution-mode'){const s=active();if(!own(s)||s.dataset||job||s.workflow&&['running','paused','prepared'].includes(s.workflow.state)||!W.modes.includes(e.target.value)){render();return;}s.mode=e.target.value;delete s.workflow;save();render();return;}if(e.target.id==='dataset-version'){const d=getDataset(dataId);const v=W.datasetVersion(user,d,Number(e.target.value));if(v){dataVersion=v.version;render();}return;}if(e.target.id==='version'){const l=active()?.layers.find(x=>x.id===selected);if(e.target.value==='latest')delete l.viewVersion;else l.viewVersion=Number(e.target.value);detailPage=1;render();}});
 document.addEventListener('click',async event=>{rememberAnalysisView();const b=event.target.closest('[data-action]');if(!b)return;event.preventDefault();const a=b.dataset.action,s=active();
  if(a==='login'){user=W.effectiveProfile(b.dataset.id,db.sourceGrants);if(!user)return;sessionStorage.setItem('noema-user',user.id);render();return;}
  if(a==='logout'){if(job)return toast('请先停止查询再切换身份。');sessionStorage.removeItem('noema-user');user=null;pending=choice=report=null;draft=homeQuestion=homeSource=homeError=browseTerm='';browsePage=1;browseSource='';prepScope='all';prepCompute=prepNormalize=false;diffRequested='';exploreRequest=null;prepName=dataId='';dataVersion=0;relationView=qualityView=connectionView=null;space=activeId='';page='analysis';selected=null;updateUrl();render();return;}
  if(a==='nav'){nav=!nav;sessionStorage.setItem('noema-nav',nav?'1':'0');render();return;}
  if(a==='home'){if(job)return toast('请先停止当前查询。');space='';activeId='';page='analysis';pending=choice=report=null;selected=null;draft='';updateUrl();render();return;}
   if(a==='permissions-home'){if(!user||job)return;page='permissions';space=activeId='';pending=choice=report=selected=null;updateUrl();render();return;}
   if(a==='assets-home'){if(!user||job)return;page='assets';space=activeId='';assetId='';assetVersion=0;assetTerm='';pending=choice=report=selected=null;updateUrl();render();return;}
   if(a==='asset-storage-check'){if(user)assetStorageCheck();return;}
   if(a==='close-evidence'){$('#evidence').close();return;}
    if(a==='asset-open'){const item=findAsset(b.dataset.id);if(!assetAllowed(item))return;assetId=item.id;assetVersion=item.versions.at(-1).version;assetTerm='';render();return;}
   if(a==='asset-copy'){const item=findAsset(assetId);if(!assetAllowed(item,'copy'))return;const next=W.copyAsset(user,item,uid(),Date.now());if(next)putAsset(next);return;}
   if(a==='asset-delete'){const item=findAsset(assetId);if(!assetAllowed(item,'delete')||item.owner!==user.id)return;if(confirm('删除此资产？历史报告快照不会更改。')){db.assets=db.assets.filter(x=>x.id!==item.id);assetId='';assetVersion=0;save();render();}return;}
   if(a==='asset-refresh'){const item=findAsset(assetId),old=item?.versions.at(-1);if(!assetAllowed(item,'refresh')||item.kind!=='dashboard'||!old)return;const components=old.components.map(c=>findAsset(c.id));if(components.some(x=>!assetAllowed(x)||x.owner!==user.id||x.kind!=='component'||x.dataset))return toast('组件缺失或许可变化；保留原仪表板版本。');const next=W.reviseAsset(user,item,'refresh',{components:components.map(assetSnapshot)},Date.now());if(next)putAsset(next);return;}
   if(a==='asset-export'){const item=findAsset(assetId),v=item?.versions.find(x=>x.version===assetVersion);if(!assetAllowed(item,'export')||item.kind!=='component'||!v)return;const cell=v=>'"'+String(v??'').replaceAll('"','""')+'"',r=v.result,csv='\ufeff'+[r.columns.map(x=>cell(x[1])).join(','),...(r.fullRows||r.rows).map(row=>r.columns.map(([k])=>cell(row[k])).join(','))].join('\r\n');NoemaReport.download(new Blob([csv],{type:'text/csv;charset=utf-8'}),v.title+'.csv');return;}
   if(a==='asset-report'){const target=db.sessions.find(x=>x.id===b.dataset.session&&allowed(x)),r=target?.reports.find(x=>x.id===b.dataset.id);if(!r||job)return;space=target.workspace;activeId=target.id;page='analysis';selected=pending=choice=null;target.showSummary=false;report=copy(r);updateUrl();render();return;}
   if(a==='data-home'||a==='browse-source'){if(!user||job)return;page='data';space=activeId='';browseSource=a==='browse-source'?b.dataset.space:'';browsePage=1;browseTerm='';prepScope='all';prepCompute=prepNormalize=false;diffRequested='';exploreRequest=null;prepName=dataId='';dataVersion=0;relationView=qualityView=connectionView=null;pending=choice=report=selected=null;updateUrl();render();return;}
   if(a==='browse-prev'||a==='browse-next'||a==='browse-clear'){if(!W.permitted(user,browseSource))return;if(a==='browse-clear'){browseTerm='';browsePage=1;}else browsePage+=a==='browse-next'?1:-1;render();return;}
   if(['quality-check','quality-demo','connection-file','connection-service','connection-fail'].includes(a)){if(page!=='data'||job||!W.permitted(user,browseSource))return;if(a.startsWith('quality-'))qualityView=W.qualityHandoff(user,browseSource,a==='quality-demo');else connectionView=W.connectionCheck(user,browseSource,a==='connection-file'?'file':'connector',a==='connection-fail');render();return;}
   if(a==='quality-export'){if(page!=='data'||job||!W.permitted(user,browseSource)||!qualityView)return;const q=W.qualityHandoff(user,browseSource,qualityView.demo);if(q.summary)NoemaReport.download(new Blob([q.summary],{type:'text/plain;charset=utf-8'}),'数据质量交接.txt');return;}
   if(a==='dataset-diff'){const d=getDataset(dataId);if(page!=='data'||job||!W.datasetVersion(user,d,dataVersion))return;diffRequested=d.id+':'+dataVersion;render();return;}
   if(a==='relation-catalog'||a==='relation-cross'||a==='relation-joint-demo'){if(page!=='data'||job)return;relationView=W.relation(user,a==='relation-catalog'?'catalog':a==='relation-cross'?'cross':'joint-demo');render();return;}
   if(a==='forecast-demo'){if(page!=='data'||job)return;const d=W.forecastDemo(user,uid(),Date.now());if(!d)return;db.datasets.unshift(d);browseSource='retail';dataId=d.id;dataVersion=1;save();updateUrl();render();return;}
   if(a==='dataset-save'){if(!W.permitted(user,browseSource)||job)return;readPrep();const d=W.createDataset(user,uid(),prepName,browseSource,prepScope,prepCompute,Date.now(),prepNormalize);if(!d)return toast('请填写有效的数据集名称与准备规则。');db.datasets.unshift(d);dataId=d.id;dataVersion=1;save();render();return;}
   if(a==='dataset-open'){const d=getDataset(b.dataset.id);if(!W.ownsDataset(user,d))return;dataId=d.id;dataVersion=d.versions.at(-1).version;render();return;}
   if(a==='dataset-refresh'||a==='dataset-fail'){const d=getDataset(dataId);const next=W.refreshDataset(user,d,a==='dataset-fail',Date.now());if(!next)return;db.datasets=db.datasets.map(x=>x.id===next.id?next:x);save();render();return;}
   if(a==='dataset-refresh-plan'){if(page!=='data'||job)return;const d=getDataset(dataId),next=W.configureDatasetRefresh(user,d,$('#dataset-cadence')?.value,Date.now());if(!next)return toast('当前数据集不支持该计划。');db.datasets=db.datasets.map(x=>x.id===next.id?next:x);save();render();return;}
   if(a==='dataset-field-preview'){const d=getDataset(dataId),v=W.datasetVersion(user,d,dataVersion),field=$('#explore-field')?.value;if(page!=='data'||job||!v?.columns.some(([k])=>k===field&&k!=='line'))return;exploreRequest={id:d.id,version:v.version,field};render();return;}
   if(a==='dataset-field-analyze'){const d=getDataset(dataId),v=W.datasetVersion(user,d,dataVersion),r=exploreRequest;if(page!=='data'||job||!v||r?.id!==d.id||r.version!==v.version)return;const result=W.distribution(user,d,v.version,r.field);if(result.status!=='ok')return toast('当前版本没有有效的字段结果。');space=d.source;page='analysis';activeId='';selected=pending=choice=report=null;draft='';newAnalysis({id:d.id,version:v.version});msg(result.title,'user');execute({mode:'add',intent:'datasetDistribution',title:result.title,text:result.title,conditions:result.conditions});return;}
   if(a==='dataset-start'){const d=getDataset(dataId);if(job||!W.datasetVersion(user,d,dataVersion))return;space=d.source;page='analysis';activeId='';selected=pending=choice=report=null;draft='';newAnalysis({id:d.id,version:dataVersion});return;}
   if(a==='browse-start'){if(job||!W.permitted(user,browseSource))return;space=browseSource;page='analysis';activeId='';selected=pending=choice=report=null;newAnalysis();return;}
  if(a==='space'){if(job)return toast('请先停止当前查询。');space=b.dataset.space;activeId='';page='analysis';pending=choice=report=null;draft='';updateUrl();render();return;}
  if(a==='new'){if(job)return toast('请先停止当前查询。');newAnalysis();return;}
  if(a==='fold'){fold=!fold;render();return;}
  if(a==='execution'){const target=db.sessions.find(x=>x.id===b.dataset.session&&allowed(x));if(target){const l=target.layers.find(x=>x.id===b.dataset.layer);if(l){l.viewVersion=Number(b.dataset.version);save();activeId=target.id;space=target.workspace;location.href=url('index.html')+'&problem='+encodeURIComponent(l.id);}}return;}
  if(a==='open'){const target=db.sessions.find(x=>x.id===b.dataset.id&&allowed(x));if(target){activeId=target.id;space=target.workspace;location.href=url('index.html');}return;}
  if(a==='history-topic'){
   const target=db.sessions.find(x=>x.id===b.dataset.id&&allowed(x));
   if(!target)return;
   const group=analysisTopics(db.sessions.filter(allowed)).find(x=>x.analyses.some(s=>s.id===target.id));
   historyState.term=target.title;historyState.page=1;
   if(!historyState.expanded.includes(group.key))historyState.expanded.push(group.key);
   sessionStorage.setItem('noema-history',JSON.stringify(historyState));
   location.href=url('history.html');return;
  }
  if(a==='history-reuse'){const target=db.sessions.find(x=>x.id===b.dataset.id&&allowed(x));if(target)reuse(target);return;}
  if(a==='delete'){const target=db.sessions.find(x=>x.id===b.dataset.id&&allowed(x));if(target&&(own(target)||user.role==='admin')&&confirm('删除此部门共享分析及其报告快照？')){db.sessions=db.sessions.filter(x=>x.id!==target.id);save();render();}return;}
  if(a==='history-prev'||a==='history-next'){historyState.page+=a==='history-next'?1:-1;sessionStorage.setItem('noema-history',JSON.stringify(historyState));render();return;}
   if (a === 'project-dataset') {
    const dataset = getDataset(b.dataset.id);
    const version = Number(b.dataset.version);
    if (job || !W.datasetVersion(user, dataset, version)) return;
    page = 'data';
    space = '';
    activeId = '';
    browseSource = dataset.source;
    dataId = dataset.id;
    dataVersion = version;
    updateUrl();
    render();
    return;
   }
  if(!s||!allowed(s))return;
  if(a==='detail'){overviewScroll=$('.result-scroll').scrollTop;selected=b.dataset.id;detailPage=1;s.showSummary=false;report=null;render();return;}
  if(a==='overview'){selected=report=null;s.showSummary=false;render();$('.result-scroll').scrollTop=overviewScroll;return;}
  if(a==='prev'||a==='next'){detailPage+=a==='next'?1:-1;render();return;}
  if(a==='evidence'||a==='row-evidence'){evidence(a==='row-evidence'?Number(b.dataset.row):undefined);return;}
  if(a==='csv'){downloadCSV();return;}
  if(a==='reuse'){reuse(s);return;}
  if(a==='summary-view'){s.showSummary=true;selected=report=null;render();return;}
  if(a==='saved-report'){report=copy(s.reports.at(-1));selected=null;s.showSummary=false;render();return;}
  if(a==='report'){if(!own(s))return toast('共享分析只读；请复用后生成自己的报告。');report={id:uid(),at:Date.now(),title:s.title,department:s.department,workspace:s.workspace,summary:summary(s),results:s.layers.filter(l=>l.status==='ready'&&l.versions.length).map(l=>({title:l.title,result:copy(currentResult(l))}))};s.reports.push(copy(report));selected=null;s.showSummary=false;save();render();return;}
  if(a==='pdf'||a==='docx'){if(own(active())&&report&&report.department===user.department&&W.permitted(user,report.workspace)){b.disabled=true;try{await NoemaReport.export(report,a);}catch{toast('报告生成未完成，请重试。');}b.disabled=false;}return;}
  if(!own(s))return toast('共享分析只读，请先复用。');
   if (a === 'finish-goal' || a === 'reopen-goal') {
    const layer = s.layers.find(item => item.id === b.dataset.id);
    if (job || !layer || layer.viewVersion !== undefined || layer.status !== 'ready') return;
    layer.goalClosed = a === 'finish-goal';
    msg((layer.goalClosed ? '已结束目标：' : '已恢复目标：') + layer.title + '。成功结果与其他目标保留。');
    save();
    render();
    return;
   }
   if(a==='save-component'||a==='save-plan'){const l=s.layers.find(x=>x.id===b.dataset.id);if(!l||l.status!=='ready'||l.viewVersion!==undefined||!l.versions.length)return;const r=currentResult(l),kind=a==='save-component'?'component':'plan';if(kind==='plan'&&!(l.intent==='overview'&&!s.dataset||s.dataset&&['datasetDistribution','datasetGrouped','datasetProfessional'].includes(l.intent)))return;const content=kind==='component'?{result:copy(r),origin:{session:s.id,layer:l.id,version:l.versions.length}}:{plan:{intent:l.intent,conditions:copy(r.conditions)},origin:{session:s.id,layer:l.id,version:l.versions.length}};const item=W.makeAsset(user,uid(),kind,l.title,s.workspace,content,Date.now(),s.dataset);if(!item)return toast('当前结果不支持保存。');const existing=db.assets.find(a=>W.sameSavedAsset(a,item));if(existing)return toast('该结果已保存为'+assetNames[kind]+'，可从项目与成果查看。');db.assets.unshift(item);save();toast('已保存'+assetNames[kind]+' v1，可从成果资产查看。');return;}
   if(['batch-up','batch-down','batch-cancel-task'].includes(a)){if(job||!own(s)||!allowed(s))return;const w=s.workflow,changed=a==='batch-cancel-task'?W.cancelBatchTask(w,b.dataset.key):W.reorderBatch(w,b.dataset.key,a==='batch-up'?-1:1);if(!changed)return toast('当前状态或依赖关系不允许此调整。');save();render();return;}
   if(a==='batch-run'||a==='batch-resume'){const w=s.workflow;if(!w||job||(a==='batch-run'?w.state!=='prepared':w.state!=='paused'))return;w.state='running';save();runBatch(s);return;}
   if(a==='batch-pause'||a==='batch-stop'){suspendBatch(s,a==='batch-stop');return;}
   if(a==='batch-discard'){if(s.workflow?.state==='prepared'){delete s.workflow;save();render();}return;}
   if(a==='batch-retry'){const w=s.workflow,t=w?.tasks.find(x=>x.key===b.dataset.key);if(!job&&w&&['finished','stopped'].includes(w.state)&&t?.state==='failed'&&W.retryBatch(w,t.key)){w.state='running';save();runBatch(s);}return;}
   if (a === 'dataset-drill' || a === 'dataset-rollup') {
    if (job || !s.dataset) return;
    const layer = s.layers.find(item => item.id === selected);
    const result = currentResult(layer);
    const dataset = getDataset(s.dataset.id);
    if (!layer || layer.status !== 'ready' || layer.viewVersion !== undefined ||
        result?.intent !== 'datasetGrouped' ||
        !W.datasetVersion(user, dataset, s.dataset.version)) return;
    const conditions = copy(result.conditions);
    if (a === 'dataset-drill') {
     const value = $('#drill-value')?.value;
     const dimension = $('#drill-dimension')?.value;
     if (conditions.groupB || !result.rows.some(row => row.name === value)) return;
     conditions.groupB = dimension;
     conditions.filterField = conditions.groupA;
     conditions.filterValue = value;
    } else {
     if (!conditions.groupB) return;
     conditions.groupB = '';
     conditions.filterField = '';
     conditions.filterValue = '';
    }
    conditions.layout = 'group';
    const next = W.grouped(user, dataset, s.dataset.version, conditions);
    if (next.status !== 'ok') return toast(next.message);
    const title = (a === 'dataset-drill' ? '下钻 · ' : '上卷 · ') + next.title;
    msg(title, 'user');
    execute({mode: 'add', intent: 'datasetGrouped', title, text: title, conditions});
    return;
   }
   if(a==='dataset-grouped'){if(job||!s.dataset)return;const d=getDataset(s.dataset.id),v=W.datasetVersion(user,d,s.dataset.version),fields=W.groupFields(user,d,s.dataset.version);if(!v||!fields)return;const measure=$('#group-measure').value,groupA=$('#group-first').value,groupB=$('#group-second').value,layout=$('#group-layout').value,filterField=$('#group-filter').value,filterValue=$('#group-value').value.trim(),label=fields.measures.find(x=>x[0]===measure)?.[1];if(!label)return;const title='多维'+(layout==='pivot'?'透视':'分组')+' · '+(fields.dimensions.find(x=>x[0]===groupA)?.[1]||'')+(groupB?' / '+(fields.dimensions.find(x=>x[0]===groupB)?.[1]||''):'');msg(title,'user');execute({mode:'add',intent:'datasetGrouped',title,text:title,conditions:{groupA,groupB,measure,layout,filterField,filterValue,period:'数据集 v'+s.dataset.version,scope:d.scope,metric:label+(measure==='count'?'':'合计'),compare:'',datasetVersion:s.dataset.version}});return;}
   if(a==='dataset-professional'){if(job||!s.dataset)return;const d=getDataset(s.dataset.id),v=W.datasetVersion(user,d,s.dataset.version),key=$('#dataset-field').value,label=v?.columns.find(x=>x[0]===key)?.[1],method=$('#professional-method').value,second=$('#professional-second').value;if(!label||key==='line')return;msg('运行 '+({stats:'描述统计',regression:'一元线性回归',correlation:'Pearson 相关',funnel:'漏斗适用性',retention:'留存适用性',hypothesis:'假设检验适用性',forecast:'三期移动平均预测'})[method]+' · '+label,'user');execute({mode:'add',intent:'datasetProfessional',title:({stats:'描述统计',regression:'一元线性回归',correlation:'Pearson 相关',funnel:'漏斗适用性',retention:'留存适用性',hypothesis:'假设检验适用性',forecast:'三期移动平均预测'})[method]+' · '+label,text:label,conditions:{field:key,method,second,datasetVersion:s.dataset.version,scope:d.scope,period:'数据集 v'+s.dataset.version,metric:label,compare:''}});return;}
   if(a==='dataset-distribution'){if(job||!s.dataset)return;const d=getDataset(s.dataset.id),v=W.datasetVersion(user,d,s.dataset.version),key=$('#dataset-field').value,label=v?.columns.find(x=>x[0]===key)?.[1];if(!label||key==='line')return;msg('查看 '+label+' 分布','user');execute({mode:'add',intent:'datasetDistribution',title:label+'分布',text:label+'分布',conditions:{field:key,datasetVersion:s.dataset.version,scope:d.scope,period:'数据集 v'+s.dataset.version,metric:'记录数 · '+label,compare:''}});return;}
   if(a==='edit-result'){if(job||s.dataset)return;const l=s.layers.find(x=>x.id===b.dataset.id);if(!l||l.intent==='partial'||l.viewVersion!==undefined||!l.versions.length)return;msg('调整当前结果：'+l.title,'user');startPlan({intent:l.intent,title:l.title,text:l.title,conditions:copy(currentResult(l).conditions)},'update',l.id);return;}
  if(a==='choose-add'){startPlan(choice.plan,'add');return;}
  if(a==='choose-update'){const id=$('#update-target').value,l=s.layers.find(x=>x.id===id);if(!l)return toast('请选择要更新的问题。');const p=choice.plan,parsed=E.parse(space,p.text,currentResult(l)?.conditions||l.conditions);startPlan({...p,intent:p.intent==='purpose'||p.intent==='overview'?l.intent:p.intent,title:l.title,conditions:parsed.conditions},'update',id);return;}
  if(a==='cancel'){pending=choice=null;render();return;}
  if(a==='suggest'){const x=s.chat.at(-1).suggestions[Number(b.dataset.index)],source=s.layers.find(l=>l.id===x.source);if(!source||source.status!=='ready')return toast('来源结果已变化，请先重新核查。');const conditions=copy(currentResult(source).conditions);if(x.intent==='inventory'){conditions.inventoryStart='';delete conditions.start;delete conditions.end;delete conditions.stores;conditions.product=x.product||conditions.product;}if(x.intent==='returns')conditions.metric='退货冲减';if(x.intent==='refunds')conditions.metric='退款金额';msg('新增问题：'+x.title,'user');startPlan({intent:x.intent,title:E.titles[x.intent],text:x.title,conditions},'add',null,source.id);return;}
  if(a==='recheck'){const l=s.layers.find(x=>x.id===b.dataset.id);if(l){const conditions=copy(l.conditions),parent=s.layers.find(x=>l.dependencies.includes(x.id)&&x.status==='ready');if(parent){const c=currentResult(parent).conditions;conditions.scope=c.scope;if(l.intent!=='inventory'){conditions.period=c.period;conditions.compare=c.compare;conditions.stores=copy(c.stores||[]);conditions.start=c.start||'';conditions.end=c.end||'';}}startPlan({intent:l.intent,title:l.title,text:l.title,conditions},'update',l.id);} return;}
  if(a==='stop'&&job){if(job.batchKey){suspendBatch(s,true);return;}const l=s.layers.find(x=>x.id===job.layer);l.status=l.versions.length?job.prevStatus:'stopped';delete l.runningPreviousStatus;job=null;msg('本次查询已停止，原成功结果保留。');save();render();return;}
  if(a==='retry'&&failed){if(s.workflow&&['running','paused','prepared'].includes(s.workflow.state))return toast('请在批次控制中处理未完成目标。');const p=copy(failed.plan);if(p.intent==='error')p.intent='overview';failed=null;execute(p);return;}
  if(a==='dismiss-failure'){failed=null;render();}
 });
 document.addEventListener('input', event => {
  if (event.target.id === 'question') rememberAnalysisView();
 });
 window.addEventListener('pagehide', rememberAnalysisView);
 window.addEventListener('storage', event => {
  if (event.key !== KEY) return;
  try {
   const next = JSON.parse(event.newValue);
   db = next?.version === 3 ? next : {version: 3, sessions: [], datasets: []};
   db.datasets ||= [];
   db.assets ||= [];
   db.sourceGrants ||= {};
   let interrupted = false;
   if (job) {
    const session = db.sessions.find(item => item.id === job.session && item.owner === user?.id);
    const layer = session?.layers.find(item => item.id === job.layer);
    if (layer?.status === 'running') {
     layer.status = layer.versions.length ? job.prevStatus : 'stopped';
     delete layer.runningPreviousStatus;
     if (session.workflow?.state === 'running') {
      const task = session.workflow.tasks.find(item => item.key === job.batchKey);
      if (task?.state === 'running') task.state = 'pending';
      session.workflow.state = 'paused';
     }
     save();
    }
    job = null;
    interrupted = true;
   }
   user = W.effectiveProfile(sessionStorage.getItem('noema-user'), db.sourceGrants);
   if (!active()) pending = choice = report = selected = null;
   relationView = qualityView = connectionView = null;
   if (!W.permitted(user, browseSource)) dataId = '';
   render();
   if (interrupted) toast('其他标签页更新了共享状态，本次执行已停止；成功结果保留，请核对后重试。');
  } catch {
   toast('其他标签页的体验记录无法读取，请重新载入后核对。');
  }
 });

 render();
})();
