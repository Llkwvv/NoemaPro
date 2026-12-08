(() => {
 const D=window.NoemaData;
 const sum=(items,key)=>items.reduce((a,x)=>a+(typeof key==='function'?key(x):x[key]),0);
 const money=n=>(n/100).toLocaleString('zh-CN',{minimumFractionDigits:2,maximumFractionDigits:2});
 const number=n=>n.toLocaleString('zh-CN');
 const change=(a,b)=>b>0?`${((a-b)/b*100).toFixed(2)}%`:'不适用';
 const env=w=>D.environments[w]||D.environments.retail;
 const defaults=w=>({period:acceptedMonths(w).at(-1),compare:acceptedMonths(w).at(-2)||'',scope:env(w).scope,metric:env(w).metric,product:D.products[0],inventoryStart:''});
 const scopeName=(w,c)=>{const e=env(w);if(Number.isInteger(c.datasetVersion)&&typeof c.scope==='string'&&c.scope.includes('|')){const keys=c.scope.split('|');if(keys.length===2&&new Set(keys).size===2&&keys.every(k=>k!=='all'&&e.scopes.some(([id])=>id===k)))return keys.map(k=>e.scopes.find(([id])=>id===k)[1]).join(' + ');}return e.scopes.find(x=>x[0]===c.scope)?.[1]||'范围待确认';};
 const acceptedMonths=w=>[...D.coverage[w].completeMonths].sort();
 function classify(w,text) {
   if(/随便|没有目标|扫描全部|全域/.test(text)) return 'purpose';
   if(/2030|2027|2028|未覆盖/.test(text)) return 'gap';
   if(/没有记录|无记录|不存在|9999/.test(text)) return 'empty';
   if(/连接失败|查询失败|服务失败/.test(text)) return 'error';
   if(/矛盾|冲突/.test(text)) return 'conflict';
   if(w==='hr') {
     if(/姓名|个人薪资|薪资明细|工资明细|员工明细/.test(text))return 'employeeDetails';
     if(/绩效分布/.test(text))return 'performance';
     if(/流动|调整|调动/.test(text))return 'movements';
     if(/配置|合理/.test(text))return 'staffing';
     if(/结构|人数|成本|薪资|奖金|费用/.test(text))return 'overview';
   }
   if(w==='retail'&&/库存/.test(text)&&!/并|同时/.test(text))return 'inventory';
   if(/利润|毛利|预警|可售|到账|预测/.test(text))return 'unsupported';
   if(/变化|下降|比较|环比|对比|核对|销售金额|净记录金额|支付金额|退货|退款|销售汇总/.test(text))return 'overview';
   return 'purpose';
 }
 function fromText(w,text,current) {
   const c={...current};
   const months=[...text.matchAll(/(20\d{2})[-年](0?[1-9]|1[0-2])月?/g)].map(x=>`${x[1]}-${x[2].padStart(2,'0')}`);
   if(!months.length){const year=text.match(/(20\d{2})年/);if(year&&year[1]!=='2026')c.period=year[1];}
   for(const product of D.products)if(text.replaceAll(' ','').includes(product.replaceAll(' ','')))c.product=product;
   if(months.length)c.period=months[0];
   if(months.length>1)c.compare=months[1];
   if(text.includes('1109'))c.scope='1109';
   if(text.includes('1110'))c.scope='1110';
   if(/全部.*门店|全部.*渠道|全部.*部门/.test(text))c.scope='all';
   for(const [id,label] of env(w).scopes)if(id!=='all'&&text.includes(label))c.scope=id;
   for(const metric of env(w).metrics)if(text.includes(metric))c.metric=metric;
   return c;
 }
 function query(w,c,kind='overview',group='default') {
   c={...c};const e=env(w);let result={kind,status:'ok',conditions:c,group,title:'查询结果',unit:e.unit,columns:[],rows:[],kpis:[],chart:[],notes:[],source:e.version};
   const failed={gap:['范围未覆盖','当前样例未覆盖所请求期间。请修改为可用期间后重新查询；未覆盖不表示金额为零。'],empty:['没有匹配记录','当前条件没有匹配记录。可以缩小条件核对或改查其他范围，不能据此判断业务没有发生。'],error:['查询暂时失败','连接未完成，本步没有产生可用结果。已完成步骤保持不变，可以重试。'],restricted:['字段访问受限','员工姓名、个人薪资等字段未配置许可。不能凭自述角色、查看来源或导出绕过限制。'],unsupported:['当前资料没有计算依据','当前数据无法支持该指标或判断。请改查有依据的金额、记录或历史区间；不会以猜测补齐。']};
   if(failed[kind])return {...result,status:kind,title:failed[kind][0],message:failed[kind][1]};
   if(kind==='conflict')return {...result,status:'conflict',title:'两份结果的范围不一致',message:'期间、范围和版本不同，不能直接合并或任选一个作为结论。请先确认希望核对的范围。',columns:[['item','核对项'],['a','结果一'],['b','结果二']],rows:[{item:'期间',a:c.period,b:c.compare},{item:'范围',a:scopeName(w,c),b:'全部样例范围'},{item:'数据版本',a:e.version,b:'历史样例 · 旧版本'}],notes:['需要按同一确认范围重新查询，当前差异尚未解释。']};
   if(kind!=='inventory'&&(!acceptedMonths(w).includes(c.period)||(c.compare&&!acceptedMonths(w).includes(c.compare))))return query(w,c,'gap',group);
   if(kind==='inventory') {
     const base=[{start:'2026-02-01',end:'2026-02-16',quantity:42,price:'原价格状态'},{start:'2026-02-17',end:'2026-03-05',quantity:-3,price:'原价格状态'},{start:'2026-03-06',end:'9999-12-31',quantity:28,price:'原价格状态'}];
     result.title=`${c.product} · 库存历史`;
     result.columns=[['product','商品'],['store','门店'],['start','区间起始'],['end','区间结束'],['quantity','原记录数量']];
     result.rows=base.filter(x=>!c.inventoryStart||x.start>=c.inventoryStart).flatMap((x,i)=>(c.scope==='all'?['1109','1110']:[c.scope]).map(store=>({...x,product:c.product,store:`门店 ${store}`,line:12+i,file:'零售样例库存区间.csv'})));
     result.kpis=[{label:'匹配历史区间',value:number(result.rows.length)},{label:'关联商品',value:c.product},{label:'数量含义',value:'原记录数量'}];
     result.notes=['开放结束标记 9999-12-31 不代表实时余额。区间端点定义待核实；负值原样保留。','按商品和门店关联；销售期间不自动应用于库存起始日期，不能加总区间推算可售库存。'];
     result.insight=`找到 ${result.rows.length} 条库存历史区间，可逐条核查；现有记录不足以判断当前可售库存或是否应补货。`;
     if(!result.rows.length)return query(w,c,'empty');
     return result;
   }
   if(w==='retail') {
     const select=month=>D.retail.filter(x=>(month===c.period&&c.start&&c.end?x.date>=c.start&&x.date<=c.end:month&&x.date.startsWith(month))&&(c.scope==='all'||x.store===c.scope));
     const now=select(c.period),before=select(c.compare);
     if(!now.length||c.compare&&!before.length)return query(w,c,'empty',group);
     const metric=items=>c.metric==='销售金额'?sum(items.filter(x=>x.amount>=0),'amount'):c.metric==='退货冲减'?-sum(items.filter(x=>x.amount<0),'amount'):c.metric==='记录数'?items.length:sum(items,'amount');
     const a=metric(now),b=metric(before),fmt=c.metric==='记录数'?number:money;
     result.title=`${scopeName(w,c)} · ${c.metric}比较`;
     result.kpis=[{label:c.period+' '+c.metric,value:fmt(a)},{label:c.compare+' 对比期',value:fmt(b)},{label:'差额 / 变化率',value:fmt(a-b),detail:change(a,b)},{label:'本期销售 / 退货冲减',value:money(sum(now.filter(x=>x.amount>=0),'amount')),detail:`退货冲减 ${money(-sum(now.filter(x=>x.amount<0),'amount'))} · ${now.length} 条记录`}];
     if(group==='records') {
       result.columns=[['date','交易日期'],['store','门店'],['product','商品'],['type','记录类型'],['amount','原金额']];
       result.rows=now.map(x=>({...x,store:`门店 ${x.store}`,amount:money(x.amount),sortValue:x.amount,file:'零售样例销售记录.csv'}));
     } else {
       const key=group==='stores'?'store':group==='trend'?'date':'product';
       const keys=[...new Set([...now,...before].map(x=>key==='date'?x.date.slice(-2):x[key]))];
       result.columns=[['name',key==='store'?'门店':key==='date'?'日（对比相同日序）':'商品'],['current',c.period],['previous',c.compare],['delta','差额'],['rate','变化率']];
       result.rows=keys.map((name,i)=>{const filter=items=>items.filter(x=>(key==='date'?x.date.slice(-2):x[key])===name);const av=metric(filter(now)),bv=metric(filter(before));return {name:key==='store'?`门店 ${name}`:name,current:fmt(av),previous:fmt(bv),delta:fmt(av-bv),rate:change(av,bv),sortValue:av,deltaValue:av-bv,product:key==='product'?name:null,sourceLines:[...filter(now),...filter(before)].map(x=>x.line),line:filter(now)[0]?.line||i+2,file:'零售样例销售记录.csv'};});
       result.chart=result.rows.map(x=>({label:x.name,current:x.sortValue,previous:x.sortValue-x.deltaValue}));
     }
     result.insight=`${c.period}的${c.metric}为 ${fmt(a)}，对比 ${c.compare}${a>=b?'增加':'减少'} ${fmt(Math.abs(a-b))}（${change(a,b)}）。先核对差异集中范围，再选择是否继续调查。`;
     result.notes=['金额单位：原币种数值；退货按发生日以负数计入，净记录金额为带符号原金额之和。记录数不是订单数。','不同单位和历史区间不混加。商品比较是原零售基础能力，自动商品贡献拆解未在本轮扩展。'];
   } else if(w==='ecommerce') {
     const select=month=>D.ecommerce.filter(x=>month&&(x.paymentDate.startsWith(month)||x.refundDate.startsWith(month))&&(c.scope==='all'||x.channel===c.scope)).map(x=>({...x,payment:x.paymentDate.startsWith(month)?x.payment:0,orders:x.paymentDate.startsWith(month)?x.orders:0,refund:x.refundDate.startsWith(month)?x.refund:0,paymentMatched:x.paymentDate.startsWith(month),refundMatched:x.refundDate.startsWith(month)}));
     const now=select(c.period),before=select(c.compare);
     if(!now.length||c.compare&&!before.length)return query(w,c,'empty',group);
     const metric=items=>sum(items,c.metric==='退款金额'?'refund':c.metric==='支付订单数'?'orders':c.metric==='净额'?x=>x.payment-x.refund:'payment');
     const a=metric(now),b=metric(before),fmt=c.metric==='支付订单数'?number:money;
     const key=group==='products'?'product':'channel';
     result.title=`${scopeName(w,c)} · ${c.metric}比较`;
     result.kpis=[{label:c.period+' '+c.metric,value:fmt(a)},{label:c.compare+' 对比期',value:fmt(b)},{label:'差额 / 变化率',value:fmt(a-b),detail:change(a,b)},{label:'支付金额 / 退款金额',value:money(sum(now,'payment')),detail:`退款 ${money(sum(now,'refund'))}`}];
     if(group==='records') {result.columns=[['paymentDate','支付发生日'],['refundDate','退款发生日'],['channel','渠道'],['product','商品'],['payment','本期支付金额'],['refund','本期退款金额']];result.rows=now.map(x=>({...x,payment:x.paymentMatched?money(x.payment):'—（非本期）',refund:x.refundMatched?money(x.refund):'—（非本期）',sortValue:x.payment,file:'电商独立发生日期合成样例.csv'}));}
     else {result.columns=[['name',key==='channel'?'渠道':'商品'],['current',c.period],['previous',c.compare],['delta','差额'],['rate','变化率']];result.rows=[...new Set([...now,...before].map(x=>x[key]))].map(name=>{const filter=items=>items.filter(x=>x[key]===name);const av=metric(filter(now)),bv=metric(filter(before));return {name,current:fmt(av),previous:fmt(bv),delta:fmt(av-bv),rate:change(av,bv),sortValue:av,deltaValue:av-bv,sourceLines:[...filter(now),...filter(before)].map(x=>x.line),line:filter(now)[0]?.line,file:'电商样例期间汇总.csv'};});result.chart=result.rows.map(x=>({label:x.name,current:x.sortValue,previous:x.sortValue-x.deltaValue}));}
     result.insight=`${c.period}的${c.metric}为 ${fmt(a)}，比 ${c.compare}${a>=b?'增加':'减少'} ${fmt(Math.abs(a-b))}（${change(a,b)}）。可按渠道或商品进一步核查。`;
     result.notes=['支付按支付发生日、退款按退款发生日独立汇总；五月支付的部分退款发生于六月。净额＝本期支付金额－本期退款金额，不代表逐单退货率或到账。','模拟结果仅支持变化及分布说明，不能据此证明渠道经营变化的原因。'];
   } else {
     const select=month=>D.hr.filter(x=>x.month===month&&(c.scope==='all'||x.department===c.scope));
     const now=select(c.period),before=select(c.compare);
     if(!now.length||c.compare&&!before.length)return query(w,c,'empty',group);
     const metric=items=>sum(items,c.metric==='月末人数'?'headcount':c.metric==='固定薪资'?'base':c.metric==='绩效奖金'?'bonus':c.metric==='企业承担费用'?'employer':x=>x.base+x.bonus+x.employer);
     const a=metric(now),b=metric(before),fmt=c.metric==='月末人数'?number:money;
     result.title=`${scopeName(w,c)} · ${c.metric}复盘`;
     result.kpis=[{label:c.period+' '+c.metric,value:fmt(a)},{label:c.compare+' 对比期',value:fmt(b)},{label:'差额 / 变化率',value:fmt(a-b),detail:change(a,b)},{label:'月末人数 / 期间流动',value:number(sum(now,'headcount'))+' 人',detail:`入职 ${sum(now,'joiners')} · 离职 ${sum(now,'leavers')}`}];
     if(kind==='movements'||kind==='staffing'||group==='departments'||c.metric==='月末人数'){
       result.columns=[['name','历史归属部门'],['headcount','月末人数'],['joiners','期间入职'],['leavers','期间离职'],['moves','调动事件'],['current','综合成本']];
       result.rows=now.map(x=>({name:x.department,headcount:x.headcount,joiners:x.joiners,leavers:x.leavers,moves:x.moves,current:money(x.base+x.bonus+x.employer),sortValue:x.headcount,line:x.line,file:'人资样例部门期间聚合.csv'}));
     } else if(kind==='performance') {
       const n=sum(now,'headcount');const counts=[Math.floor(n*0.2),Math.floor(n*0.5),Math.floor(n*0.25)];counts.push(n-sum(counts,x=>x));
       c.metric='考核人数';result.kpis=[{label:'参与考核人数',value:number(n)+' 人'},{label:'考核月份',value:c.period},{label:'考核等级分组',value:'4 组'},{label:'可见范围',value:'聚合统计'}];result.title='绩效分布 · 已选部门';result.columns=[['name','模拟考核等级'],['count','人数'],['rate','占比']];result.rows=['超出预期','达到预期','部分达到','待改善'].map((name,i)=>({name,count:counts[i],rate:(counts[i]/n*100).toFixed(1)+'%',sortValue:counts[i],line:i+2,file:'人资样例绩效分布.csv'}));
     } else if(group==='records') {
       result.columns=[['name','历史归属部门'],['current',c.period],['previous',c.compare],['delta','综合成本差额']];result.rows=now.map(x=>{const y=before.find(b=>b.department===x.department)||{base:0,bonus:0,employer:0};const av=x.base+x.bonus+x.employer,bv=y.base+y.bonus+y.employer;return {name:x.department,current:money(av),previous:money(bv),delta:money(av-bv),sortValue:av,deltaValue:av-bv,line:x.line,file:'人资样例部门期间聚合.csv'};});
     } else {
       result.columns=[['name','成本分项'],['current',c.period],['previous',c.compare],['delta','差额']];
       result.rows=[['固定薪资','base'],['绩效奖金','bonus'],['企业承担费用','employer']].map(([name,key],i)=>({name,current:money(sum(now,key)),previous:money(sum(before,key)),delta:money(sum(now,key)-sum(before,key)),sortValue:sum(now,key),deltaValue:sum(now,key)-sum(before,key),sourceLines:[...now,...before].map(x=>x.line),line:i+2,file:'人资样例部门期间聚合.csv'}));
     }
     result.chart=result.rows.map(x=>({label:x.name,current:x.sortValue,previous:x.deltaValue===undefined?null:x.sortValue-x.deltaValue}));
     result.insight=kind==='performance'?'按当前范围显示模拟考核等级分布；等级仅用于体验，不代表真实企业制度。':`${c.period}${c.metric}为 ${fmt(a)}，与 ${c.compare} 相比变化 ${fmt(a-b)}。月末人数为 ${sum(now,'headcount')} 人，人数持平并不代表期间没有人员流动。`;
     result.notes=['按费用归属月份和历史组织归属核对；固定薪资、绩效奖金、企业承担费用为不重叠分项。','仅返回当前获准的部门汇总；个人身份及薪资明细未配置许可。人员和组织名称均为虚构样例。'];
     if(kind==='performance')result.notes[0]='按当前样例月份和部门显示考核等级人数；等级名称与比例仅是模拟内容，不代表真实考核制度。';
     if(kind==='staffing')result.notes.unshift('配置是否合理尚不能判断：需要用户的业务标准、工作量与适用假设；人数或成本差异本身不是不合理的证明。');
     if(kind==='partial'){result.title+='（部分完成）';result.insight='部分完成：仅返回成本汇总；员工姓名和个人薪资因未配置许可已拒绝。'+result.insight;}
     if(kind==='partial')result.notes.unshift('部分完成：成本汇总可独立回答；员工姓名与个人薪资未配置许可，已拒绝，不作为缺失值补零。');
   }
   if(!c.compare){
     result.title=result.title.replace('比较','汇总');
     result.kpis=result.kpis.filter((_,i)=>i===0||i===3);
     result.columns=result.columns.filter(([key])=>!['previous','delta','rate'].includes(key));
     result.chart=result.chart.map(x=>({...x,previous:null}));
     result.insight=`${c.period}的${c.metric}为 ${result.kpis[0].value}。本次只查看本期，不自动补选比较期间。`;
   }
   return result;
 }
 window.NoemaModel={sum,money,number,change,env,defaults,scopeName,classify,fromText,query,acceptedMonths};
})();
