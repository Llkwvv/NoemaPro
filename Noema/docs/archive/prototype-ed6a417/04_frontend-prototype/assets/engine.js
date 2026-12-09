(() => {
 const D=window.NoemaData,M=window.NoemaModel;
 const titles={overview:'比较期间变化',products:'核查商品差异',contribution:'拆解期间变化贡献',stores:'核对门店差异',trend:'查看每日趋势',records:'核对销售记录',inventory:'核查库存历史',returns:'核对退货影响',channels:'核对渠道差异',refunds:'核对退款变化',costParts:'核对成本分项',departments:'比较部门成本',movements:'核对人员流动',staffing:'查看人员配置事实',performance:'查看绩效分布',employeeDetails:'查看员工明细',criteria:'确认标准与评估',conflict:'核对结果差异'};
 const clone=x=>JSON.parse(JSON.stringify(x));
 function parse(w,text,base){
  const conditions=M.fromText(w,text,base||M.defaults(w));let intent='overview';
  if(/2030|2027|2028|未覆盖/.test(text))intent='gap';
  else if(/无记录|没有记录|不存在|9999/.test(text))intent='empty';
  else if(/查询失败|连接失败|服务失败/.test(text))intent='error';
  else if(/矛盾|冲突/.test(text))intent='conflict';
  else if(/随便|没有目标|扫全部/.test(text))intent='purpose';
  else if(w==='hr'&&/贡献/.test(text)&&!/姓名|个人|员工明细|员工信息|薪资明细|工资明细/.test(text))intent='contribution';
  else if(w==='hr'){
   if(/姓名|员工明细|个人薪资|薪资明细|工资明细|员工信息/.test(text))intent='employeeDetails';
   else if(/绩效分布/.test(text))intent='performance';
   else if(/配置|合理/.test(text))intent='staffing';
   else if(/流动|调动|组织调整/.test(text))intent='movements';
   else if(/分项|成本构成|奖金/.test(text))intent='costParts';
   else if(/哪个部门|按部门|部门成本/.test(text))intent='departments';
   else if(!/成本|人数|薪资|费用|比较|变化/.test(text))intent='purpose';
  } else if(/库存/.test(text))intent=w==='retail'?'inventory':'unsupported';
  else if(/贡献|构成.*变化|变化.*构成/.test(text))intent='contribution';
  else if(/退货/.test(text))intent='returns';
  else if(/退款/.test(text))intent='refunds';
  else if(/按商品|哪些商品|哪个商品|商品差异|商品变化|商品排名/.test(text))intent='products';
  else if(/按门店|哪些门店|门店差异/.test(text))intent='stores';
  else if(/按渠道|哪些渠道|渠道差异/.test(text))intent='channels';
  else if(/日趋势|每天|每日/.test(text))intent='trend';
  else if(/销售记录|交易记录|销售明细/.test(text))intent='records';
  else if(/利润|毛利|到账|预测|可售/.test(text))intent='unsupported';
  else if(!/销售|支付|变化|下降|比较|净额|金额/.test(text))intent='purpose';
  if(intent==='returns')conditions.metric='退货冲减';
  if(intent==='refunds')conditions.metric='退款金额';
  if(w==='hr'&&/成本/.test(text))conditions.metric='综合人力成本';
  if(intent==='inventory')conditions.inventoryStart='';
  if(intent==='performance'){conditions.metric='考核人数';if(!/比较|对比|变化|环比|同比/.test(text)&&[...text.matchAll(/20\d{2}[-年]\d{1,2}/g)].length===1)conditions.compare='';}
  if(intent==='overview'&&/20\d{2}[-年]\d{1,2}/.test(text)&&!/比较|对比|变化|下降|为什么/.test(text)&&[...text.matchAll(/20\d{2}[-年]\d{1,2}/g)].length===1)conditions.compare='';
  const stores=[...text.matchAll(/11(?:09|10)/g)].map(x=>x[0]);
  if(stores.length>1)conditions.stores=[...new Set(stores)];
  const days=[...text.matchAll(/(20\d{2}-\d{2}-\d{2})/g)].map(x=>x[1]);
  if(days.length>1){conditions.start=days[0];conditions.end=days[1];conditions.period=days[0].slice(0,7);conditions.compare='';}
  if(/从高到低|下降最多|降幅最大/.test(text))conditions.sort=/下降|降幅/.test(text)?'delta':'descending';
  const n=text.match(/前\s*(\d+)\s*[个项名]?/);if(n)conditions.topN=Number(n[1]);
  return {intent,conditions,title:titles[intent]||text.slice(0,24),text};
 }
 function contribution(w,c){
  const fail=(status,message)=>({...M.query(w,c,status),intent:'contribution',message});
  if(!['retail','ecommerce','hr'].includes(w)||!M.env(w).metrics.includes(c.metric))return fail('unsupported','当前指标没有可加总的变化贡献口径。');
  if(!c.compare||c.period===c.compare||c.start||c.end)return fail('unsupported','贡献分析需要两个不同的完整可比月份，不自动选取基期或混用日期区间。');
  if(![c.period,c.compare].every(m=>M.acceptedMonths(w).includes(m)))return fail('gap','所选月份未覆盖，不能以零补齐。');
  if(!M.env(w).scopes.some(([id])=>id===c.scope)||c.stores?.length&&(w!=='retail'||c.stores.some(x=>!['1109','1110'].includes(x))))return fail('unsupported','请选择当前来源实际定义的范围。');
  const dimension=w==='retail'?'product':w==='ecommerce'?'channel':'department';
  const select=month=>D[w].filter(x=>(w==='retail'?x.date.startsWith(month):w==='hr'?x.month===month:x.paymentDate.startsWith(month)||x.refundDate.startsWith(month))&&(c.stores?.length?c.stores.includes(x.store):c.scope==='all'||(x.store||x.channel||x.department)===c.scope));
  const value=(x,month)=>w==='retail'?c.metric==='记录数'?1:c.metric==='销售金额'?x.type==='销售'?x.amount:0:c.metric==='退货冲减'?x.type==='退货'?-x.amount:0:x.amount:w==='hr'?c.metric==='月末人数'?x.headcount:c.metric==='固定薪资'?x.base:c.metric==='绩效奖金'?x.bonus:c.metric==='企业承担费用'?x.employer:x.base+x.bonus+x.employer:c.metric==='支付订单数'?(x.paymentDate.startsWith(month)?x.orders:0):c.metric==='退款金额'?(x.refundDate.startsWith(month)?x.refund:0):c.metric==='净额'?(x.paymentDate.startsWith(month)?x.payment:0)-(x.refundDate.startsWith(month)?x.refund:0):(x.paymentDate.startsWith(month)?x.payment:0);
  const now=select(c.period),before=select(c.compare);
  if(!now.length||!before.length)return fail('empty','至少一个确认期间无匹配记录，不能计算可比贡献。');
  if([...now.map(x=>value(x,c.period)),...before.map(x=>value(x,c.compare))].some(n=>!Number.isSafeInteger(n)))return fail('unsupported','存在不可用数值，需先核查数据质量。');
  const sum=(rows,month)=>rows.reduce((n,x)=>n+value(x,month),0);
  const current=sum(now,c.period),previous=sum(before,c.compare),net=current-previous,fmt=/人数|记录数|订单数/.test(c.metric)?M.number:M.money;
  const groups=[...new Set([...now,...before].map(x=>x[dimension]))];
  let rows=groups.map(name=>{const a=now.filter(x=>x[dimension]===name),b=before.filter(x=>x[dimension]===name),av=sum(a,c.period),bv=sum(b,c.compare),delta=av-bv;return {name,current:fmt(av),previous:fmt(bv),delta:fmt(delta),share:net===0?'不适用':(delta/net*100).toFixed(2)+'%',sortValue:av,deltaValue:delta,currentLines:a.map(x=>x.line),previousLines:b.map(x=>x.line),sourceLines:[...new Set([...a,...b].map(x=>x.line))],line:a[0]?.line||b[0]?.line,file:M.env(w).version};});
  rows.sort((a,b)=>Math.abs(b.deltaValue)-Math.abs(a.deltaValue));if(rows.reduce((n,x)=>n+x.deltaValue,0)!==net)return fail('error','分组差额未与整体差额对账。');
  const label=({retail:'商品',ecommerce:'渠道',hr:'历史部门'})[w],title=c.metric+' · '+label+'变化贡献';
  const fullRows=rows;if(Number.isInteger(c.topN)&&c.topN>0)rows=rows.slice(0,c.topN);
  return {status:'ok',intent:'contribution',title,conditions:c,source:M.env(w).version,unit:M.env(w).unit,columns:[['name',label],['current',c.period],['previous',c.compare],['delta','差额'],['share','净变化贡献率']],rows,...(rows.length!==fullRows.length?{fullRows}:{}),chartUnit:/人数|记录数|订单数/.test(c.metric)?'number':undefined,chart:rows.map(x=>({label:x.name,current:x.sortValue,previous:x.sortValue-x.deltaValue})),kpis:[{label:'本期',value:fmt(current)},{label:'基期',value:fmt(previous)},{label:'净变化',value:fmt(net),detail:net===0?'贡献率不适用':'分组差额已对账'}],insight:title+'：整体变化 '+fmt(net)+'，'+groups.length+' 个分组的差额之和等于整体变化。'+(net===0?'净变化为零，不计算贡献率。':'贡献率为分组差额÷整体净变化；反向变化可为负。'),notes:['按明确的完整月份及同一范围计算，按绝对差额排列；缺失分组在已覆盖样例期间内按无匹配记录计算，不代表未覆盖期间为零。','净变化贡献率并非占比；相互抵消时可小于 0% 或大于 100%，整体净变化为零时不适用。','差额只解释数值构成，不证明因果。'+(w==='ecommerce'?'支付、退款分别按自身发生日期计算。':'')+(w==='hr'?'人数仅为两个独立月末快照之差，不能跨月加总。':''),...(rows.length!==fullRows.length?['仅展示前 '+rows.length+' 项；完整分组及整体对账不变，CSV 保留全部。']:[])]};
 }
 function run(w,plan){
  const c=clone(plan.conditions);let kind=plan.intent;
  if(kind==='employeeDetails')return M.query(w,c,'restricted');
  if(kind==='contribution')return contribution(w,c);
  const map={products:['overview','products'],stores:['overview','stores'],channels:['overview','default'],trend:['overview','trend'],records:['overview','records'],returns:['overview','products'],refunds:['overview','default'],costParts:['overview','default'],departments:['overview','records'],movements:['movements','departments'],staffing:['staffing','departments'],performance:['performance','default']};
  if(c.start&&c.end&&c.start>c.end)return {...M.query(w,c,'unsupported'),message:'开始日期晚于结束日期，请调整后查询。'};
  if(c.start&&c.end&&(!M.acceptedMonths(w).includes(c.start.slice(0,7))||!M.acceptedMonths(w).includes(c.end.slice(0,7))))return M.query(w,c,'gap');
  // 日期与多门店筛选在同一集中样例上计算，完成后还原，避免其他查询继承临时过滤。
  let backup;
  if(w==='retail'&&(c.stores?.length||c.start)){
   backup=D.retail;D.retail=backup.filter(x=>(!c.stores?.length||c.stores.includes(x.store))&&(!c.start||x.date>=c.start)&&(!c.end||x.date<=c.end));if(c.stores?.length)c.scope='all';
  }
  let r;
  try {r=M.query(w,c,...(map[kind]||[kind==='employeeDetails'?'overview':kind,'default']));}
  finally {if(backup)D.retail=backup;}
  r.intent=kind;r.conditions=c;r.source=M.env(w).version;
  if(r.status==='empty'){r.insight=r.message;r.title='当前范围没有匹配记录';r.status='empty';return r;}
  if(r.status!=='ok')return r;
  r.kpis=r.kpis.slice(0,kind==='inventory'||kind==='performance'?4:!c.compare?1:3);
  if(c.stores?.length)r.scopeLabel=c.stores.map(x=>'门店 '+x).join('、');
  if(kind==='overview'){
   const a=r.kpis[0],b=r.kpis[1],delta=r.kpis[2];
   r.columns=[['name','指标'],['current',c.period],...(c.compare?[['previous',c.compare],['delta','差额'],['rate','变化率']]:[])];
   const numeric=v=>Math.round(Number(String(v).replace(/[, 人]/g,''))*(/人数|记录数|订单数/.test(c.metric)?1:100));
   const current=numeric(a.value),previous=c.compare?numeric(b.value):null;
   r.rows=[{name:c.metric,current:a.value,previous:c.compare?b.value:'—',delta:c.compare?delta.value:'—',rate:c.compare?delta.detail:'—',sortValue:current,deltaValue:previous===null?0:current-previous,file:w==='retail'?'零售样例销售记录.csv':w==='hr'?'人资样例部门期间聚合.csv':'电商样例期间汇总.csv',sourceLines:sourceLines(w,c),line:2}];
   r.chart=[{label:c.metric,current,previous}];
   if(w==='hr'&&/人数/.test(plan.text||'')){const people=D.hr.filter(x=>x.month===c.period&&(c.scope==='all'||x.department===c.scope));r.kpis.push({label:'本期月末人数',value:M.sum(people,'headcount')+' 人'});}
  }
  if(kind==='employeeDetails'){
   const employees=D.employees.filter(x=>x.month===c.period&&(c.scope==='all'||x.department===c.scope));
   r.title='员工明细';r.columns=[['name','姓名'],['department','部门'],['position','岗位'],['base','固定薪资'],['bonus','绩效奖金'],['employer','企业承担费用'],['grade','绩效等级']];
   r.rows=employees.map(x=>({...x,base:M.money(x.base),bonus:M.money(x.bonus),employer:M.money(x.employer),sortValue:x.base+x.bonus+x.employer,file:'人资样例员工月度明细.csv'}));
   r.chart=[];r.kpis=[{label:'匹配员工',value:employees.length+' 人'},{label:'统计月份',value:c.period}];r.insight=`当前范围共有 ${employees.length} 名样例员工。姓名、岗位、薪资分项和绩效均可在授权空间内查看。`;
  }
  if(kind==='performance'){
   if(c.compare)return {...r,status:'unsupported',message:'当前代表性绩效分布仅接受单月；请清空比较期后查看独立分布。'};
   c.metric='考核人数';r.conditions=c;r.columns=[['name','模拟考核等级'],['count','人数'],['rate','占比']];
   const employees=D.employees.filter(x=>x.month===c.period&&(c.scope==='all'||x.department===c.scope));
   r.rows=['超出预期','达到预期','部分达到','待改善'].map((name,i)=>{const count=employees.filter(x=>x.grade===name).length;return {name,count,rate:(count/Math.max(1,employees.length)*100).toFixed(1)+'%',sortValue:count,line:i+2,file:'人资样例员工月度明细.csv',sourceLines:employees.filter(x=>x.grade===name).map(x=>x.line)};});
   r.chart=r.rows.map(x=>({label:x.name,current:x.count,previous:null}));
   r.insight=c.period+'的样例考核人数为 '+employees.length+' 人，按当前获准部门展示等级分布；缺少真实考核制度，不能据此评价优劣。';
  }
  if (kind === 'criteria') {
   const facts = run(w, {...plan, intent: 'overview'});
   if (facts.status !== 'ok') return facts;
   const threshold = plan.criteria?.threshold === null ? NaN : Number(plan.criteria?.threshold);
   const select = month => D.hr.filter(row => row.month === month && (c.scope === 'all' || row.department === c.scope));
   const now = select(c.period);
   const before = select(c.compare);
   const perPerson = rows => {
    const people = M.sum(rows, 'headcount');
    return people > 0 ? M.sum(rows, row => row.base + row.bonus + row.employer) / people : null;
   };
   const current = perPerson(now);
   const previous = perPerson(before);
   const rate = current !== null && previous > 0 ? (current - previous) / previous * 100 : null;
   r = {...facts, intent: kind, title: '人员配置评估 · 本轮确认标准', criteria: plan.criteria};
   r.kpis.push({label: '本期人均综合成本', value: current === null ? '不可计算' : M.money(current)});
   r.kpis.push({label: '对比期人均综合成本', value: previous === null ? '不可计算' : M.money(previous)});
   r.insight = Number.isFinite(threshold) && rate !== null
    ? `按本轮确认的“人均成本变动超过 ${threshold}% 需复核”标准，人均综合成本变动 ${rate.toFixed(2)}%，${Math.abs(rate) > threshold ? '需要进一步复核' : '未超过该参考范围'}。这不能单独证明人员配置不合理。`
    : '已记录本轮确认标准；当前数据或规则不足以计算达标与否，需结合业务量、岗位目标和已查事实继续核对。';
   r.notes.unshift('本轮确认标准：' + (plan.criteria?.text || '未提供') + '。仅用于本轮讨论。');
   r.notes.push('人均综合成本 = 当期费用分项合计 ÷ 同期月末人数；各期分别计算，人数缺失或基期人均成本为零时不计算变化率。');
  }
  if(c.sort==='delta')r.rows.sort((a,b)=>(a.deltaValue||0)-(b.deltaValue||0));
  if(c.sort==='descending')r.rows.sort((a,b)=>(b.sortValue||0)-(a.sortValue||0));
  if(c.topN){r.fullRows=[...r.rows];r.rows=r.rows.slice(0,c.topN);r.notes.push(`本次展示前 ${c.topN} 项；整体金额仍按完整确认范围计算，下载保留完整查询数据。`);}
  if((c.sort||c.topN)&&r.chart.length){const chartByName=new Map(r.chart.map(x=>[x.label,x]));r.chart=r.rows.map(x=>chartByName.get(x.name)).filter(Boolean);}
  if(!r.rows.length){r.status='empty';r.kpis=[];r.chart=[];r.insight='当前确认范围没有匹配记录；不能将其解释为金额为零或业务没有发生。';}
  r.notes=r.notes.filter(x=>!x.includes('没有获批')&&!x.includes('全部候选'));
  return r;
 }
 function sourceLines(w,c){const source=w==='retail'?D.retail:w==='hr'?D.hr:D.ecommerce;return source.filter(x=>{const date=x.date||x.month;const periods=[c.period,c.compare].filter(Boolean);const period=w==='ecommerce'?periods.some(m=>x.paymentDate.startsWith(m)||x.refundDate.startsWith(m)):c.start&&c.end?date>=c.start&&date<=c.end:periods.some(m=>date.startsWith(m));const scope=c.stores?.length?c.stores.includes(x.store):c.scope==='all'||(x.store||x.department||x.channel)===c.scope;return period&&scope;}).map(x=>x.line);}
 function suggestions(w,layer){
  const r=layer.versions.at(-1)?.result;if(!r||layer.status==='stale')return [];
  const kind=layer.intent;
  if(kind==='contribution')return [];
  if(r.conditions.compare&&kind==='overview')return [{intent:'contribution',title:'拆解各组对整体变化的贡献',reason:'同一确认期间和范围；分组差额与整体变化对账，不推断因果。'},...((w==='hr')?[{intent:'costParts',title:'核对成本分项',reason:'区分费用组成。'},{intent:'movements',title:'核对人员流动',reason:'月末人数不等于期间人员流动。'}]:[{intent:'products',title:'查看商品差异',reason:'定位变化范围。'},{intent:w==='retail'?'returns':'refunds',title:w==='retail'?'核对退货变化':'核对退款变化',reason:'分别核查冲减金额。'}])];
  if(w==='hr'){
   if(kind==='staffing')return [{intent:'criteria',title:'讨论本轮判断标准',reason:'人员与流动事实已展示，下一步需要由你选择或修改判断依据。'}];
   if(kind==='costParts'){
    const largest=[...r.rows].sort((a,b)=>Math.abs(b.deltaValue||0)-Math.abs(a.deltaValue||0))[0];
    return [{intent:'departments',title:'看成本变化集中在哪些部门',reason:`${largest?.name||'成本分项'}是当前可核对的变化线索，可继续查看其组织分布。`},{intent:'movements',title:'核对期间人员流动',reason:'月末人数一致不能排除期间入职、离职或调动。'}];
   }
   return [{intent:'costParts',title:'核对成本分项',reason:'先区分固定薪资、奖金与企业承担费用，避免将总额变化直接归因于人数。'},{intent:'movements',title:'核对人员与组织变化',reason:'结合有效月份和历史组织归属，核对人数持平期间是否有流动。'}].filter(x=>x.intent!==kind);
  }
  if(kind==='inventory')return [{intent:'records',title:'返回核对相关销售记录',reason:'库存历史不能说明当前可售余额，可以继续对照已确认范围内的销售证据。'}];
  if(kind==='products'){
   const biggest=[...r.rows].sort((a,b)=>(a.deltaValue||0)-(b.deltaValue||0))[0];
   return [{intent:w==='retail'?'inventory':'refunds',title:w==='retail'?'核查重点商品的库存历史':'核对重点商品的退款变化',reason:`${biggest?.name||'当前商品'}的差额值得进一步核对；记录关联不等于因果。`,product:biggest?.product||biggest?.name},{intent:w==='retail'?'returns':'channels',title:w==='retail'?'核对退货变化的影响':'查看渠道分布',reason:'另一个可行方向是检查变化构成，是否继续由你决定。'}];
  }
  return [{intent:'products',title:'看下降集中在哪些商品',reason:'总额只能说明变化幅度，商品对比可以帮助定位值得继续核查的范围。'},{intent:w==='retail'?'returns':'refunds',title:w==='retail'?'核对销售与退货构成':'核对支付与退款构成',reason:'先拆清金额口径，有助于区分销售减少与冲减变化。'}].filter(x=>x.intent!==kind);
 }
 const key=(intent,c)=>JSON.stringify([intent,Object.fromEntries(Object.entries(c).filter(([k,v])=>!['sort','topN'].includes(k)&&v!==undefined&&v!==''&&(!Array.isArray(v)||v.length)).map(([k,v])=>[k,Array.isArray(v)?[...v].sort():v]).sort(([a],[b])=>a.localeCompare(b)))]);
 window.NoemaEngine={parse,run,suggestions,key,titles,sourceLines,clone};
})();
