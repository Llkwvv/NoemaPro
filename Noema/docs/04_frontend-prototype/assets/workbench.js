/* Shared source entry and read-only preview; synthetic data only. */
function makeWorkbench(D){
 const catalog={
 retail:{grain:"销售或退货明细",columns:[["date","发生日期"],["store","门店"],["product","商品"],["type","业务类型"],["amount","金额（分）"],["quantity","数量"],["line","样例行号"]]},
 ecommerce:{grain:"期间、渠道、商品的合成记录",columns:[["date","样例日期"],["channel","渠道"],["product","商品"],["payment","支付金额（分）"],["refund","退款金额（分）"],["orders","订单数"],["line","样例行号"]]},
 hr:{grain:"月份、历史部门汇总",columns:[["month","月份"],["department","部门"],["headcount","月末人数"],["base","固定薪资（分）"],["bonus","绩效奖金（分）"],["employer","企业承担费用（分）"],["line","样例行号"]]}};
 function permitted(user,source){return !!user&&Object.hasOwn(catalog,source)&&Array.isArray(user.spaces)&&user.spaces.includes(source);}
 function resolve(user,question,chosen=""){
 const hints=Object.keys(catalog).filter(k=>({retail:/零售|门店|1109|1110|库存|净记录金额|退货/,ecommerce:/电商|渠道|支付|退款|天猫|京东|抖音/,hr:/人资|人力|薪资|人员|员工|绩效|成本|部门/})[k].test(question));
 if(chosen&&!permitted(user,chosen)||hints.some(k=>!permitted(user,k)))return {status:"denied"};
 if(hints.length>1)return {status:"ambiguous"};
 if(chosen&&hints.length&&hints[0]!==chosen)return {status:"conflict"};
 const source=chosen||hints[0]||(user?.spaces?.length===1?user.spaces[0]:"");
 return permitted(user,source)?{status:"ready",source}:{status:"choose"};
 }
 function quick(source,text){
 if(!Object.hasOwn(catalog,source)||/比较|对比|环比|同比|变化|为什么|下降|上升|趋势|排名|明细|库存|配置|预测|分布|按商品|按门店|按渠道|按部门|同时|并且|至|到|起止|连接失败|查询失败|矛盾/.test(text))return null;
 const env=D.environments[source],metrics=env.metrics.filter(m=>text.includes(m));
 if(metrics.length!==1)return null;
 const months=[...new Set([...text.matchAll(/(20\d{2})[-年](0?[1-9]|1[0-2])(?=月|[^0-9]|$)/g)].map(m=>m[1]+"-"+m[2].padStart(2,"0")))];
 if(months.length>1||/\d{4}-\d{2}-\d{2}/.test(text))return null;
 const scopes=env.scopes.filter(([id,label])=>id!=="all"&&(text.includes(label)||text.includes(id))).map(([id])=>id);
 if(/全部(?:样例)?(?:门店|渠道|部门)/.test(text))scopes.push("all");
 if(/门店\s*(?!1109|1110)\d{4}/.test(text))return {status:"invalid",question:"当前样例没有该门店记录，请核对门店编号；不会自动替换为其他门店。"};
 if(scopes.length>1)return null;
 if(!months.length)return {status:"clarify",question:"你要查询哪个月份？例如 "+D.coverage[source].completeMonths.at(-1)+"。"};
 if(!scopes.length)return {status:"clarify",question:"要查询哪个"+({retail:"门店",ecommerce:"渠道",hr:"部门"})[source]+"？也可以明确查询全部。"};
 return {status:"ready",conditions:{period:months[0],scope:scopes[0],metric:metrics[0],compare:""}};
 }
 function preview(user,source,term="",page=1){
 if(!permitted(user,source))return null;
 const {columns,grain}=catalog[source],records=D[source]||[],needle=String(term).trim().toLocaleLowerCase();
 const rows=records.filter(row=>columns.some(([key])=>String(row[key]??"").toLocaleLowerCase().includes(needle)));
 const pages=Math.max(1,Math.ceil(rows.length/12));page=Math.max(1,Math.min(pages,Number.isInteger(page)?page:1));
 return {columns,grain,version:D.environments[source].version,months:D.coverage[source].completeMonths,total:records.length,count:rows.length,page,pages,rows:rows.slice((page-1)*12,page*12).map(row=>columns.map(([key])=>row[key]??"—"))};
 }
 const computed={
 retail:["amountYuan","原币金额（元）",r=>r.amount/100],
 ecommerce:["periodNet","样例期间净额（分）",r=>r.payment-r.refund],
 hr:["totalCost","综合成本（分）",r=>r.base+r.bonus+r.employer]};
 const scopeKey={retail:"store",ecommerce:"channel",hr:"department"};
 function prepare(user,source,scope="all",compute=false){
   if(!permitted(user,source))return null;
   const env=D.environments[source],spec=catalog[source],field=computed[source];
   if(!env.scopes.some(([id])=>id===scope)||typeof compute!=="boolean")return null;
   const columns=spec.columns.map(x=>[...x]);if(compute)columns.push(field.slice(0,2));
   const original=D[source]||[],rows=original.filter(r=>scope==="all"||r[scopeKey[source]]===scope).map(r=>{
      const out=Object.fromEntries(spec.columns.map(([key])=>[key,r[key]??null]));
      if(compute)out[field[0]]=field[2](r);return out;
   });
   return {source,sourceVersion:env.version,grain:spec.grain,scope,compute,columns,total:original.length,rows,
       profile:columns.map(([key,label])=>{const values=rows.map(r=>r[key]);const present=values.filter(v=>v!==null&&v!=="");const nums=present.filter(Number.isFinite);return {key,label,missing:values.length-present.length,distinct:new Set(present).size,min:nums.length&&nums.length===present.length?Math.min(...nums):null,max:nums.length&&nums.length===present.length?Math.max(...nums):null};}),
       formula:compute?({retail:"金额（分）÷100",ecommerce:"样例支付金额 − 样例退款金额（不是独立事件日期净额）",hr:"固定薪资 + 绩效奖金 + 企业承担费用"})[source]:"无计算字段"};
 }
 function ownsDataset(user,d){return !!d&&permitted(user,d.source)&&d.owner===user.id&&d.department===user.department;}
 function datasetVersion(user,d,version){
   if(!ownsDataset(user,d)||!Number.isInteger(version))return null;
   return d.versions.find(v=>v.version===version)||null;
 }
 function createDataset(user,id,name,source,scope,compute,at){
   const prepared=prepare(user,source,scope,compute);name=String(name||"").trim();
   if(!prepared||!id||!name||name.length>60)return null;
   return {id,name,source,owner:user.id,department:user.department,scope,compute,versions:[{...prepared,version:1,at}],refresh:"已保存 v1"};
 }
 function refreshDataset(user,d,simulateFailure,at){
   if(!ownsDataset(user,d))return null;
   if(simulateFailure)return {...d,refresh:"刷新模拟失败，原有效版本保留"};
   const prepared=prepare(user,d.source,d.scope,d.compute);
   if(!prepared)return null;
   const version=d.versions.at(-1).version+1;
   return {...d,versions:[...d.versions,{...prepared,version,at}],refresh:"刷新成功，已生成 v"+version+"；旧分析仍固定原版本"};
 }
 function distribution(user,d,version,key){
   const v=datasetVersion(user,d,version);if(!v)return {status:"restricted",message:"当前身份没有该数据集版本的访问许可。"};
   const column=v.columns.find(x=>x[0]===key&&key!=="line");if(!column)return {status:"unsupported",message:"请选择当前数据集实际包含的字段。"};
   if(!v.rows.length)return {status:"empty",message:"数据集版本无匹配记录，不表示业务金额为零。"};
   const groups=new Map();for(const row of v.rows){const value=row[key]??null;const token=JSON.stringify(value);if(!groups.has(token))groups.set(token,{name:value===null?"缺失":String(value),count:0,sourceLines:[]});const g=groups.get(token);g.count++;g.sourceLines.push(row.line);}
   const rows=[...groups.values()].sort((a,b)=>b.count-a.count).map(g=>({...g,rate:(g.count/v.rows.length*100).toFixed(2)+"%",sortValue:g.count,line:g.sourceLines[0],file:v.sourceVersion}));
   const title=column[1]+"分布",metric="记录数 · "+column[1];
   return {status:"ok",intent:"datasetDistribution",title,source:d.name+" v"+version+" / "+v.sourceVersion,conditions:{period:"数据集 v"+version,scope:d.scope,metric,compare:"",field:key,datasetVersion:version},columns:[["name","字段值"],["count","记录数"],["rate","占比"]],rows,chart:rows.map(g=>({label:g.name,current:g.count,previous:null})),kpis:[{label:"样例记录数",value:String(v.rows.length)},{label:"不同取值（含缺失组）",value:String(rows.length)},{label:"版本",value:"v"+version}],insight:title+"：共 "+v.rows.length+" 条记录，"+rows.length+" 个取值组。频数按所选版本全部匹配行计算。",notes:["固定数据集版本 v"+version+"；来源 "+v.sourceVersion+"；范围 "+d.scope+"。","准备规则："+v.formula+"。原始来源未修改；行号来自该合成源。","频数仅表示记录粒度，不代表独立订单、独立员工或因果关系。"]};
 }
 const personal=/姓名|员工明细|员工信息|员工编号|员工ID|个人薪资|个人工资|薪资明细|工资明细|个人绩效|逐人|每人薪资|按人排名|按个人/;
 function permission(user,source,text="",intent=""){
   if(!permitted(user,source))return {status:"denied",reason:"当前身份未配置该来源的查看许可。"};
   const question=String(text);
   if(intent==="employeeDetails"||personal.test(question)){
     if(source==="hr"&&/成本汇总|综合人力成本|月末人数|部门成本/.test(question)&&/同时|以及|并且|另查|分别|和/.test(question)&&!/按(?:个人|姓名|员工)|基于|关联|匹配|筛选|排名|除以/.test(question))return {status:"partial",reason:"仅可独立返回获准的部门级汇总；个人身份或明细字段未配置许可。"};
     return {status:"denied",reason:"个人身份及明细字段未配置许可；不能用受限字段进行筛选、关联、排名或推断。"};
   }
   return {status:"allowed"};
 }
 function safeSession(s){return !!s&&Array.isArray(s.layers)&&Array.isArray(s.reports)&&!s.layers.some(l=>l.intent==="employeeDetails"||l.versions?.some(v=>v.result?.intent==="employeeDetails"))&&!s.reports.some(r=>r.results?.some(x=>x.result?.intent==="employeeDetails"));}
 const modes=["step","plan","dynamic","goal"];
 function batch(user,source,mode,text,goal="",period="",scope=""){
   if(!permitted(user,source)||!modes.includes(mode)||mode==="step")return {status:"denied",message:"请选择获准的数据来源和批量执行模式。"};
   if(mode==="goal"&&(!String(goal).trim()||!D.coverage[source].completeMonths.includes(period)||!D.environments[source].scopes.some(([id])=>id===scope)))return {status:"clarify",message:"目标授权需要明确业务目标、获准月份和范围。"};
   const raw=String(text||"").split(/[；;\n]+/).map(t=>t.trim()).filter(Boolean);
   if(raw.length<2||raw.length>6)return {status:"clarify",message:"请列出 2–6 个明确的独立指标目标，每个使用分号或换行分隔。"};
   const tasks=[];
   for(const question of raw){
     const entry=resolve(user,question,source),grant=permission(user,source,question);
     const q=quick(source,question);
     if(entry.status!=="ready"||grant.status!=="allowed"||q?.status!=="ready")return {status:"clarify",message:"目标“"+question+"”仍有缺项、风险或不支持的计算；请单独澄清，不会自动扩展执行范围。"};
     if(mode==="goal"&&(q.conditions.period!==period||q.conditions.scope!==scope))return {status:"denied",message:"目标超出明确授权月份或范围；不会自动执行。"};
     const key=JSON.stringify(q.conditions);
     if(tasks.some(t=>t.key===key))return {status:"clarify",message:"计划包含重复的相同范围与指标，请合并后再执行。"};
     tasks.push({key,title:q.conditions.metric,text:question,conditions:q.conditions,state:"pending"});
   }
   return {status:"ready",workflow:{mode,source,goal:mode==="goal"?String(goal).trim():"",period:mode==="goal"?period:"",scope:mode==="goal"?scope:"",state:"prepared",tasks}};
 }
 return {resolve,quick,preview,permitted,prepare,ownsDataset,datasetVersion,createDataset,refreshDataset,distribution,permission,safeSession,batch,modes};
}
if(typeof module==='object'&&module.exports)module.exports=makeWorkbench;
else window.NoemaWorkbench=makeWorkbench(window.NoemaData);
