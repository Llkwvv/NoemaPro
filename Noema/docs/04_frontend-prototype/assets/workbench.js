/* Shared source entry and read-only preview; synthetic data only. */
function makeWorkbench(D){
 const catalog={
 retail:{grain:"销售或退货明细",columns:[["date","发生日期"],["store","门店"],["product","商品"],["type","业务类型"],["amount","金额（分）"],["quantity","数量"],["line","样例行号"]]},
 ecommerce:{grain:"渠道、商品的支付及退款独立发生日合成记录",columns:[["paymentDate","支付发生日"],["refundDate","退款发生日"],["channel","渠道"],["product","商品"],["payment","支付金额（分）"],["refund","退款金额（分）"],["orders","订单数"],["line","样例行号"]]},
 hr:{grain:"月份、历史部门汇总",columns:[["month","月份"],["department","部门"],["headcount","月末人数"],["base","固定薪资（分）"],["bonus","绩效奖金（分）"],["employer","企业承担费用（分）"],["line","样例行号"]]}};
 function permitted(user,source){return !!user&&Object.hasOwn(catalog,source)&&Array.isArray(user.spaces)&&user.spaces.includes(source);}
 function effectiveProfile(id,grants={}){const p=D.profiles.find(x=>x.id===id);if(!p)return null;const c=Object.hasOwn(grants,id)?grants[id]:p.spaces;return {...p,spaces:Array.isArray(c)?p.spaces.filter(s=>c.includes(s)&&Object.hasOwn(catalog,s)):[]};}
 function configureSourceGrant(actor,targetId,source,enable,grants={}){const t=D.profiles.find(x=>x.id===targetId);if(actor?.role!=="admin"||!t||t.id===actor.id||t.department!==actor.department||t.role!=="member"||!permitted(actor,source)||!t.spaces.includes(source)||typeof enable!=="boolean")return null;const c=effectiveProfile(targetId,grants).spaces;return {...grants,[targetId]:enable?[...new Set([...c,source])]:c.filter(s=>s!==source)};}
 function resolve(user,question,chosen=""){
 const hints=Object.keys(catalog).filter(k=>({retail:/零售|门店|1109|1110|库存|净记录金额|退货/,ecommerce:/电商|渠道|支付|退款|天猫|京东|抖音/,hr:/人资|人力|薪资|人员|员工|绩效|成本|部门/})[k].test(question));
 if(chosen&&!permitted(user,chosen)||hints.some(k=>!permitted(user,k)))return {status:"denied"};
 if(hints.length>1)return {status:"ambiguous"};
 if(chosen&&hints.length&&hints[0]!==chosen)return {status:"conflict"};
 const source=chosen||hints[0]||(user?.spaces?.length===1?user.spaces[0]:"");
 return permitted(user,source)?{status:"ready",source}:{status:"choose"};
 }
 function quick(source,text){
 const performanceQuery = source === 'hr' && /绩效分布/.test(text);
 const recordQuery = source === 'retail' && /销售记录|交易记录|销售明细/.test(text);
 const readinessText = performanceQuery ? text.replace(/绩效分布/g, '') :
  recordQuery ? text.replace(/销售记录|交易记录|销售明细/g, '') : text;
 if(!Object.hasOwn(catalog,source)||/贡献|构成|比较|对比|环比|同比|变化|为什么|下降|上升|趋势|排名|明细|库存|配置|预测|分布|按商品|按门店|按渠道|按部门|同时|并且|至|到|起止|连接失败|查询失败|矛盾/.test(readinessText))return null;
 const env=D.environments[source];
 const selectedMetrics = env.metrics.filter(metric => text.includes(metric));
 const metrics = performanceQuery ? ['考核人数'] :
  recordQuery && selectedMetrics.length === 0 ? [env.metric || env.metrics[0]] : selectedMetrics;
 if(metrics.length!==1)return null;
 const months=[...new Set([...text.matchAll(/(20\d{2})[-年](0?[1-9]|1[0-2])(?=月|[^0-9]|$)/g)].map(m=>m[1]+"-"+m[2].padStart(2,"0")))];
 if(months.length>1||/\d{4}-\d{2}-\d{2}/.test(text))return null;
 const scopes=env.scopes.filter(([id,label])=>id!=="all"&&(text.includes(label)||text.includes(id))).map(([id])=>id);
 if(/全部(?:样例)?(?:门店|渠道|部门)/.test(text))scopes.push("all");
 if(/门店\s*(?!1109|1110)\d{4}/.test(text))return {status:"invalid",question:"当前样例没有该门店记录，请核对门店编号；不会自动替换为其他门店。"};
 if(scopes.length>1)return null;
 if(!months.length)return {status:"clarify",question:"你要查询哪个月份？例如 "+D.coverage[source].completeMonths.at(-1)+"。"};
 if(!scopes.length)return {status:"clarify",question:"要查询哪个"+({retail:"门店",ecommerce:"渠道",hr:"部门"})[source]+"？也可以明确查询全部。"};
 return {status:"ready",...(performanceQuery?{intent:"performance"}:recordQuery?{intent:"records"}:{}),conditions:{period:months[0],scope:scopes[0],metric:metrics[0],compare:""}};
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
 ecommerce:["periodNet","逐样例行差额（分）",r=>r.payment-r.refund],
 hr:["totalCost","综合成本（分）",r=>r.base+r.bonus+r.employer]};
 const scopeKey={retail:"store",ecommerce:"channel",hr:"department"};
 const integerFields={retail:["amount","quantity"],ecommerce:["payment","refund","orders"],hr:["headcount","base","bonus","employer"]};
 function strictInteger(value){
   if(Number.isSafeInteger(value))return value;
   if(typeof value==="string"&&/^-?\d+$/.test(value.trim())&&Number.isSafeInteger(Number(value)))return Number(value);
   return null;
 }
 function prepare(user,source,scope="all",compute=false,normalize=false){
   if(!permitted(user,source))return null;
   const env=D.environments[source],spec=catalog[source],field=computed[source];
   if(typeof scope!=="string"||typeof compute!=="boolean"||typeof normalize!=="boolean")return null;
   const partitions=scope.split("|"),valid=partitions.every(k=>env.scopes.some(([id])=>id===k));
   if(!valid||partitions.length>2||new Set(partitions).size!==partitions.length||(partitions.length>1&&partitions.includes("all")))return null;
   const columns=spec.columns.map(x=>[...x]);if(compute)columns.push(field.slice(0,2));
   const original=D[source]||[],rows=original.filter(r=>scope==="all"||partitions.includes(r[scopeKey[source]])).map(r=>{
      const out=Object.fromEntries(spec.columns.map(([key])=>[key,r[key]??null]));
      if(normalize)for(const key of integerFields[source])out[key]=strictInteger(out[key]);
       if(compute)out[field[0]]=field[2](normalize?out:r);return out;
   });
   if(partitions.length>1&&(partitions.some(k=>!rows.some(r=>r[scopeKey[source]]===k))||rows.some(r=>!Number.isSafeInteger(r.line)||r.line<2)||new Set(rows.map(r=>r.line)).size!==rows.length))return null;
   if(normalize&&rows.some(r=>integerFields[source].some(k=>r[k]===null)||(compute&&!Number.isFinite(r[field[0]]))))return null;
    return {source,sourceVersion:env.version,grain:spec.grain,scope,compute,normalize,columns,total:original.length,rows,
       profile:columns.map(([key,label])=>{const values=rows.map(r=>r[key]);const present=values.filter(v=>v!==null&&v!=="");const nums=present.filter(Number.isFinite);return {key,label,missing:values.length-present.length,distinct:new Set(present).size,min:nums.length&&nums.length===present.length?Math.min(...nums):null,max:nums.length&&nums.length===present.length?Math.max(...nums):null};}),
       formula:(partitions.length>1?"同源两个互斥范围纵向合并（不重复行号）；":"")+(normalize?"严格整数转换（空值或非法值拒绝保存）；":"")+(compute?({retail:"金额（分）÷100",ecommerce:"样例行支付金额 − 退款金额（不是独立事件日期期间净额；不能据此汇总期间）",hr:"固定薪资 + 绩效奖金 + 企业承担费用"})[source]:"无计算字段")};
 }
 function preparationAggregate(user,source,scope="all",compute=false,normalize=false){
   const q=prepare(user,source,scope,compute,normalize);
   if(!q)return {status:"blocked",message:"准备规则或来源许可未通过。"};
   if(!q.rows.length)return {status:"empty",message:"当前范围无匹配记录，不表示业务金额为零。"};
   if(q.rows.some(r=>!Number.isSafeInteger(r.line)||r.line<2)||new Set(q.rows.map(r=>r.line)).size!==q.rows.length)return {status:"blocked",message:"缺少有效唯一来源行号，不能生成聚合证据。"};
   const fields=source==="retail"?["amount","quantity"]:source==="hr"?["base","bonus","employer"]:[];
   if(q.rows.some(r=>fields.some(k=>!Number.isSafeInteger(r[k]))))return {status:"blocked",message:"聚合字段不是安全整数，请先核查或转换。"};
   const groups=new Map();
   for(const r of q.rows){const name=r[scopeKey[source]];if(typeof name!=="string"||!D.environments[source].scopes.some(([id])=>id!=="all"&&id===name))return {status:"blocked",message:"存在未知范围键。"};if(!groups.has(name))groups.set(name,{name,count:0,sourceLines:[],values:Object.fromEntries(fields.map(k=>[k,0]))});const g=groups.get(name);g.count++;g.sourceLines.push(r.line);for(const k of fields){g.values[k]+=r[k];if(!Number.isSafeInteger(g.values[k]))return {status:"blocked",message:"聚合数值超过安全整数范围。"};}}
   return {status:"ok",groups:[...groups.values()],fields:q.columns.filter(([k])=>fields.includes(k)),sourceVersion:q.sourceVersion,rows:q.rows.length,message:source==="ecommerce"?"仅聚合记录数：支付退款按独立事件日期分析，不在准备中加总。":source==="hr"?"仅聚合期间成本字段与记录数，不跨月加总月末人数。":"按门店加总源金额（整数分）、数量与记录数；保留来源行号。"};
 }
 function sourceQuality(user,source,demo=false){
   const q=prepare(user,source);if(!q||typeof demo!=="boolean")return {status:"restricted",message:"当前身份无权核查此来源。"};
   const records=q.rows.map(row=>({...row})),fields=q.columns.map(([key,label])=>({key,label}));
   if(demo&&records.length){const row={...records[0]},key=scopeKey[source];row[key]=null;records.push(row);}
   const issues=[],seen=new Map(),nums=({retail:["amount","quantity"],ecommerce:["payment","refund","orders"],hr:["headcount","base","bonus","employer"]})[source];
   const issue=(code,label,index,row)=>issues.push({code,label,position:index+1,line:Number.isSafeInteger(row.line)?row.line:null});
   const dateOK=value=>typeof value==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(value)&&!Number.isNaN(Date.parse(value+"T00:00:00Z"))&&new Date(value+"T00:00:00Z").toISOString().slice(0,10)===value;
   records.forEach((row,index)=>{
     for(const {key,label} of fields)if(row[key]===null||row[key]===""||row[key]===undefined)issue("missing",label+"缺失",index,row);
     if(!Number.isSafeInteger(row.line)||row.line<2)issue("line","无有效来源行号",index,row);
     else if(seen.has(row.line))issue("duplicate","来源行号重复（首个位置 "+seen.get(row.line)+"）",index,row);
     else seen.set(row.line,index+1);
     for(const key of nums)if(row[key]!=null&&row[key]!==""&&!Number.isSafeInteger(row[key]))issue("number",fields.find(x=>x.key===key).label+"不是安全整数",index,row);
     const k=scopeKey[source];if(row[k]!=null&&row[k]!==""&&!D.environments[source].scopes.some(([id])=>id!=="all"&&id===row[k]))issue("scope","来源范围值不在已定义列表",index,row);
     if(source==="retail"){
       if(!dateOK(row.date))issue("date","发生日期无效",index,row);
       if(!["销售","退货"].includes(row.type))issue("type","业务类型未知",index,row);
       else if(Number.isFinite(row.amount)&&Number.isFinite(row.quantity)&&(row.type==="销售"&&(row.amount<0||row.quantity<0)||row.type==="退货"&&(row.amount>0||row.quantity>0)))issue("sign","金额或数量符号与业务类型不符",index,row);
     }else if(source==="ecommerce"){
       if(!dateOK(row.paymentDate)||!dateOK(row.refundDate))issue("date","独立事件日期无效",index,row);
       if(nums.some(k=>Number.isFinite(row[k])&&row[k]<0))issue("sign","支付、退款或订单数为负",index,row);
     }else{
       if(typeof row.month!=="string"||!/^\d{4}-(0[1-9]|1[0-2])$/.test(row.month))issue("date","月份无效",index,row);
       if(nums.some(k=>Number.isFinite(row[k])&&row[k]<0))issue("sign","部门汇总数值为负",index,row);
     }
   });
   return {status:records.length?"ok":"empty",source,version:q.sourceVersion,demo,rows:records.length,issues,affected:new Set(issues.map(x=>x.position)).size,coverage:"仅核查当前获准样例的字段缺失、来源行号、数值、范围、日期与业务符号；不证明完整性、真实业务准确性或跨源一致性。"};
 }
 function qualityHandoff(user,source,demo=false){
   const q=sourceQuality(user,source,demo);
   if(!["ok","empty"].includes(q.status))return {status:q.status,message:q.message};
   const counts={};for(const x of q.issues)counts[x.code]=(counts[x.code]||0)+1;
   const summary=[q.demo?"独立异常演示，不是实际来源缺陷":"合成来源实际扫描",q.version,"扫描 "+q.rows+" 条；受影响 "+q.affected+" 条；发现 "+q.issues.length+" 项",
    ...q.issues.map(x=>x.label+"；扫描位置 "+x.position+"；来源行号 "+(x.line??"缺失")),
    q.issues.length?"未解决：复核对应源记录和字段口径；确认后由有权人员修正并重新扫描。未修改来源。":"有限规则无发现；完整性、准确性与跨源一致性仍未验证。",q.coverage].join("\n");
   return {...q,counts,summary};
 }
 function compareDataset(user,d,version){
   const v=datasetVersion(user,d,version);
   if(!v)return {status:"restricted",message:"无权读取所选数据集版本。"};
   if(d.demo)return {status:"unsupported",message:"独立预测演示样例没有对应的可刷新业务来源。"};
   const q=prepare(user,d.source,d.scope,d.compute,d.normalize??false);
   if(!q||q.sourceVersion!==v.sourceVersion||JSON.stringify(q.columns)!==JSON.stringify(v.columns))return {status:"blocked",message:"来源版本、字段或准备规则无法对应；不能猜测跨版本行身份。"};
   const index=rows=>{const m=new Map();for(const r of rows){if(!Number.isSafeInteger(r.line)||r.line<2||m.has(r.line))return null;m.set(r.line,r);}return m;};
   const before=index(v.rows),after=index(q.rows);
   if(!before||!after)return {status:"blocked",message:"存在无效或重复来源行号，先核查质量；不猜测行身份。"};
   const added=[],removed=[],changed=[];
   for(const [line,r] of after){if(!before.has(line)){added.push(line);continue;}const fields=q.columns.filter(([k])=>!Object.is(before.get(line)[k],r[k])).map(([,label])=>label);if(fields.length)changed.push({line,fields});}
   for(const line of before.keys())if(!after.has(line))removed.push(line);
   return {status:"ok",sourceVersion:q.sourceVersion,version,before:v.rows.length,after:q.rows.length,added,removed,changed,message:"仅对同一合成来源标识、同一规则及有效唯一行号做快照差异比较；不证明真实业务完整性，不修改数据。"};
 }
 function connectionCheck(user,source,method,simulateFailure=false){
   if(!permitted(user,source))return {status:"restricted",message:"当前身份无权接入此来源。"};
   if(!["file","connector"].includes(method)||typeof simulateFailure!=="boolean")return {status:"unsupported",message:"请选择支持的合成演示方式。"};
   if(simulateFailure)return {status:"error",message:"模拟接入失败；既有来源与数据集不变。",changed:false};
   const q=sourceQuality(user,source);
   return {status:q.status==="ok"&&!q.issues.length?"reuse":"review",source,version:q.version,rows:q.rows,issues:q.issues.length,method,changed:false,message:q.status==="ok"&&!q.issues.length?"已核验内置样例的可检查字段；同一来源版本已存在，直接复用，不新增重复来源。":"样例为空或存在质量问题，不能标记为接入就绪。"};
 }
 function ownsDataset(user,d){return !!d&&permitted(user,d.source)&&d.owner===user.id&&d.department===user.department;}
 function datasetVersion(user,d,version){
   if(!ownsDataset(user,d)||!Number.isInteger(version))return null;
   return d.versions.find(v=>v.version===version)||null;
 }
 function createDataset(user,id,name,source,scope,compute,at,normalize=false){
   const prepared=prepare(user,source,scope,compute,normalize);name=String(name||"").trim();
   if(!prepared||!id||!name||name.length>60)return null;
   return {id,name,source,owner:user.id,department:user.department,scope,compute,normalize,versions:[{...prepared,version:1,at}],refresh:"已保存 v1"};
 }
 function refreshDataset(user,d,simulateFailure,at){
   if(!ownsDataset(user,d))return null;
   if(simulateFailure)return {...d,refresh:"刷新模拟失败，原有效版本保留"};
   if(d.demo)return {...d,refresh:"固定独立预测演示样例，无业务来源刷新；原有效版本保留"};
   const prepared=prepare(user,d.source,d.scope,d.compute,d.normalize??false);
   if(!prepared)return {...d,refresh:"准备规则未通过，原有效版本保留"};
   const version=d.versions.at(-1).version+1;
   return {...d,versions:[...d.versions,{...prepared,version,at}],refresh:"刷新成功，已生成 v"+version+"；旧分析仍固定原版本"};
 }
 function configureDatasetRefresh(user,d,cadence,at){
   if(!ownsDataset(user,d)||d.demo||!["manual","daily","weekly"].includes(cadence)||!Number.isSafeInteger(at)||at<0)return null;
   const interval=({daily:86400000,weekly:604800000})[cadence];
   if(cadence==="manual")return {...d,refreshPlan:null};
   if(!Number.isSafeInteger(at+interval)||at+interval>8640000000000000)return null;
   return {...d,refreshPlan:{cadence,createdAt:at,nextAt:at+interval,mode:"candidate-only"}};
 }
 function datasetImpact(user,d,sessions=[],assets=[]){
   if(!ownsDataset(user,d)||!Array.isArray(sessions)||!Array.isArray(assets))return null;
   const latest=d.versions.at(-1)?.version,links=[];
   const valid=x=>x?.id===d.id&&!!datasetVersion(user,d,x.version);
   for(const s of sessions){if(s?.owner!==user.id||s.department!==user.department||s.workspace!==d.source||!safeSession(s)||!valid(s.dataset))continue;links.push({id:s.id,kind:"analysis",title:String(s.title||"未命名分析"),version:s.dataset.version,older:s.dataset.version!==latest});}
   for(const a of assets){if(a?.owner!==user.id||a.source!==d.source||!valid(a.dataset)||!assetAccess(user,a,"view"))continue;links.push({id:a.id,kind:a.kind,title:String(a.versions.at(-1).title||"未命名资产"),version:a.dataset.version,older:a.dataset.version!==latest});}
   return {latest,links,older:links.filter(x=>x.older).length,message:"所有引用固定原版本；刷新新增快照，不自动重算或覆盖历史分析、报告和资产。"};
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
 function groupFields(user,d,version){
   const v=datasetVersion(user,d,version);if(!v)return null;
   const dimensions=v.columns.filter(([k])=>k!=="line"&&v.rows.some(x=>typeof x[k]==="string")&&v.rows.every(x=>x[k]==null||typeof x[k]==="string"));
   const additive=({retail:["amount","quantity","amountYuan"],hr:["base","bonus","employer","totalCost","headcount"],ecommerce:[]})[d.source]||[];
   const measures=v.columns.filter(([k])=>additive.includes(k)&&v.rows.length&&v.rows.every(x=>Number.isFinite(x[k])));
   return {dimensions,measures:[["count","记录数"],...measures]};
 }
 function grouped(user,d,version,c){
   const v=datasetVersion(user,d,version),fields=groupFields(user,d,version);
   if(!v||!fields)return {status:"restricted",message:"当前身份无权读取该数据集版本。"};
   const err=message=>({status:"unsupported",message}),dim=key=>fields.dimensions.find(x=>x[0]===key),measure=fields.measures.find(x=>x[0]===c.measure);
   const first=dim(c.groupA),second=c.groupB?dim(c.groupB):null,filter=c.filterField?dim(c.filterField):null;
   if(!first||c.groupB&&(!second||c.groupA===c.groupB)||!measure||!["group","pivot"].includes(c.layout)||c.layout==="pivot"&&!second)return err("请选择不同且实际获准的维度、指标及展示方式。");
   if(Boolean(c.filterField)!==Boolean(String(c.filterValue||"").trim())||c.filterField&&!filter)return err("切片须提供有效维度和准确取值。");
   const selected=v.rows.filter(x=>!filter||String(x[c.filterField]??"")===String(c.filterValue));
   if(!selected.length)return {status:"empty",message:"当前切片没有匹配记录，不表示业务指标为零。"};
   if(c.measure==="headcount"&&new Set(selected.map(x=>x.month)).size!==1)return err("月末人数不可跨月份直接加总；请切片到单一月份。");
   const label=x=>x==null||x===""?"（缺失）":String(x),key=x=>JSON.stringify(x??null);
   const round=n=>c.measure==="amountYuan"?Math.round(n*100)/100:n;
   const amount=rows=>round(c.measure==="count"?rows.length:rows.reduce((sum,x)=>sum+x[c.measure],0));
   const groups=new Map(),rowKeys=new Map(),colKeys=new Map();
   for(const row of selected){const a=key(row[c.groupA]),b=second?key(row[c.groupB]):"",k=JSON.stringify([a,b]);rowKeys.set(a,label(row[c.groupA]));if(second)colKeys.set(b,label(row[c.groupB]));if(!groups.has(k))groups.set(k,{a,b,records:[]});groups.get(k).records.push(row);}
   if(groups.size>120||c.layout==="pivot"&&colKeys.size>12)return err("当前代表性视图最多 120 个分组、12 个透视列，请缩小范围。");
   const metric=measure[1]+(c.measure==="count"?"":"合计"),title=(c.layout==="pivot"?"透视":"分组")+" · "+first[1]+(second?" / "+second[1]:"")+" · "+metric;
   let columns,rows,chart=[];
   if(c.layout==="pivot"){
     const keys=[...colKeys];columns=[["name",first[1]],...keys.map(([k,l],i)=>["p"+i,l]),["total","行合计"]];
     rows=[...rowKeys].map(([a,name])=>{const all=selected.filter(x=>key(x[c.groupA])===a),out={name,total:amount(all),sourceLines:all.map(x=>x.line),file:v.sourceVersion,line:all[0].line,cellEvidence:{}};keys.forEach(([b],i)=>{const g=groups.get(JSON.stringify([a,b]));out["p"+i]=g?amount(g.records):"—（无记录）";out.cellEvidence["p"+i]=g?g.records.map(x=>x.line):[];});return out;});
   }else{
     columns=[["name",first[1]],...(second?[["second",second[1]]]:[]),["value",metric],["count","匹配行数"]];
     rows=[...groups.values()].map(g=>({name:rowKeys.get(g.a),second:second?colKeys.get(g.b):"",value:amount(g.records),count:g.records.length,sourceLines:g.records.map(x=>x.line),file:v.sourceVersion,line:g.records[0].line}));
     chart=rows.map(row=>({label:row.name+(second?" / "+row.second:""),current:row.value,previous:null}));
   }
   return {status:"ok",intent:"datasetGrouped",title,source:d.name+" v"+version+" / "+v.sourceVersion,conditions:{...c,period:"数据集 v"+version,scope:d.scope,metric,compare:"",datasetVersion:version},columns,rows,chart,chartUnit:"number",kpis:[{label:"匹配记录",value:String(selected.length)},{label:"实际分组",value:String(groups.size)},{label:metric,value:String(amount(selected))}],insight:"按 "+first[1]+(second?"、"+second[1]:"")+" 聚合 "+selected.length+" 条固定版本记录；"+metric+" "+amount(selected)+"。",notes:["来源："+v.sourceVersion+"；数据集 v"+version+"；筛选 "+(filter?filter[1]+" = "+c.filterValue:"无额外切片")+"；保留原字段单位。","先筛选，再按选定维度聚合。透视空单元格表示无匹配记录，不补零；各行来源为对应合成记录行号。","电商多日期事件金额使用独立发生日查询路径；此数据集不擅自跨期间汇总支付退款。"]};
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
 function forecastDemo(user,id,at){
   if(!permitted(user,"retail"))return null;
   const rows=[120,125,118,133,138,144].map((value,i)=>({month:"2026-"+String(i+1).padStart(2,"0"),value,line:i+2}));
   const v={version:1,at,source:"retail",sourceVersion:"独立合成预测样例 · f1",grain:"等间隔月份示例",scope:"all",compute:false,formula:"独立合成演示序列；非门店销售事实",columns:[["month","月份"],["value","样例数值"],["line","样例行号"]],rows,total:rows.length};
   return {id,name:"预测方法演示数据",source:"retail",owner:user.id,department:user.department,scope:"all",compute:false,demo:true,versions:[v],refresh:"固定独立演示样例，不刷新业务来源"};
 }
 function professional(user,d,version,method,field,second=""){
   const v=datasetVersion(user,d,version);if(!v)return {status:"restricted",message:"当前身份没有该数据集版本的许可。"};
   const col=v.columns.find(x=>x[0]===field&&x[0]!=="line"),other=v.columns.find(x=>x[0]===second&&x[0]!=="line");
   const error=message=>({status:"unsupported",message});
   const prerequisites = {
    funnel: '漏斗需要同一主体的有序阶段事件、事件时间和明确转化窗口。当前输入没有这些可核验事实。',
    retention: '留存需要稳定主体键、首期群组、后续行为和完整观察窗口。当前输入无法核验这些条件。',
    hypothesis: '假设检验需要明确研究假设、独立样本或配对设计、抽样依据与适用分布条件。当前准备规则尚未提供这些依据。'
   };
   if (prerequisites[method]) return error(prerequisites[method] + ' 原有效结果保留，可改查描述统计、分组或趋势。');
   if(!col||!["stats","regression","correlation","forecast"].includes(method))return error("请选择实际存在的数值字段和支持的方法。");
   const rows=v.rows.filter(row=>Number.isFinite(row[field])&&(!["regression","correlation"].includes(method)||Number.isFinite(row[second])));
   if(!rows.length)return error("所选字段没有足够有效的数值记录。");
   const avg=nums=>nums.reduce((a,b)=>a+b,0)/nums.length,fmt=x=>Number.isFinite(x)?Number(x.toFixed(4)).toString():"—";
   const title=({stats:"描述统计",regression:"一元线性回归",correlation:"Pearson 相关",forecast:"三期移动平均预测"})[method]+" · "+col[1],source=d.name+" v"+version+" / "+v.sourceVersion;
   const result={status:"ok",intent:"datasetProfessional",title,source,conditions:{period:"数据集 v"+version,scope:d.scope,metric:col[1],compare:"",field,second,method,datasetVersion:version},columns:[],rows:[],chart:[],chartUnit:"number",kpis:[],notes:["输入固定为 "+source+"；样本粒度："+v.grain+"。","数值使用所选字段原单位；合成样例不作为真实业务推断。"],insight:""};
   const line=rows.map(r=>r.line),row=(name,value,sourceLines=line)=>({name,value:fmt(value),sourceLines,file:v.sourceVersion,line:sourceLines[0]});
   if(method==="stats"){
     if(rows.length<2)return error("描述统计至少需要两条有效数值记录。");
     const nums=rows.map(x=>x[field]).sort((a,b)=>a-b),mean=avg(nums),median=nums.length%2?nums[(nums.length-1)/2]:(nums[nums.length/2-1]+nums[nums.length/2])/2,sd=Math.sqrt(nums.reduce((s,x)=>s+(x-mean)**2,0)/(nums.length-1));
     result.columns=[["name","统计量"],["value","数值"]];result.rows=[row("样本数",nums.length),row("平均值",mean),row("中位数",median),row("最小值",nums[0]),row("最大值",nums.at(-1)),row("样本标准差",sd)];
     result.kpis=[{label:"有效样本",value:String(nums.length)},{label:"平均值",value:fmt(mean)},{label:"中位数",value:fmt(median)}];result.insight="有效数值 "+nums.length+" 条，平均值 "+fmt(mean)+"，中位数 "+fmt(median)+"；排除 "+(v.rows.length-nums.length)+" 条非数值或缺失记录。";result.notes.push("样本标准差分母为 n−1；未进行总体推断、显著性或因果检验。");
   }else if(method==="regression" || method==="correlation"){
     if(!other||second===field||rows.length<3)return error("回归需要两个不同数值字段、至少三条完整样本。");
     const xs=rows.map(x=>x[second]),ys=rows.map(x=>x[field]),xm=avg(xs),ym=avg(ys),ssx=xs.reduce((s,x)=>s+(x-xm)**2,0),sst=ys.reduce((s,y)=>s+(y-ym)**2,0);
     if(ssx===0||sst===0)return error("解释字段或目标字段没有变化，当前样例无法评估拟合。");
     if (method === 'correlation') {
      const coefficient = xs.reduce((sum, x, i) => sum + (x - xm) * (ys[i] - ym), 0) / Math.sqrt(ssx * sst);
      result.columns = [['name', '统计量'], ['value', '数值']];
      result.rows = [row('有效配对样本', rows.length), row('Pearson r', coefficient)];
      result.kpis = [{label: '有效配对样本', value: String(rows.length)}, {label: 'Pearson r', value: fmt(coefficient)}];
      result.insight = col[1] + ' 与 ' + other[1] + ' 的样本 Pearson 相关系数为 ' + fmt(coefficient) + '。';
      result.notes.push('仅描述完整配对样本的线性关联；未检验总体显著性，不代表因果关系。');
      return result;
     }
     const slope=xs.reduce((s,x,i)=>s+(x-xm)*(ys[i]-ym),0)/ssx,intercept=ym-slope*xm,fit=xs.map(x=>intercept+slope*x),r2=1-ys.reduce((s,y,i)=>s+(y-fit[i])**2,0)/sst;
     result.columns=[["name","拟合参数"],["value","数值"]];result.rows=[row("样本数",rows.length),row("斜率",slope),row("截距",intercept),row("样本内 R²",r2)];
     result.kpis=[{label:"有效样本",value:String(rows.length)},{label:"斜率",value:fmt(slope)},{label:"样本内 R²",value:fmt(r2)}];result.insight=col[1]+" 对 "+other[1]+" 的最小二乘拟合：斜率 "+fmt(slope)+"，样本内 R² "+fmt(r2)+"。";result.notes.push("以 "+other[1]+" 为 X，"+col[1]+" 为 Y；只评估训练样本内拟合，没有独立测试集，不代表预测能力或因果关系。");
   }else{
     const dateKey=v.columns.some(x=>x[0]==="month")?"month":v.columns.some(x=>x[0]==="date")?"date":null;
     if(!dateKey||rows.length!==v.rows.length)return error("时序预测需要完整期间与数值，不自动填补缺失。");
     const groups=new Map();for(const x of rows){const m=String(x[dateKey]).slice(0,7);if(!/^20\d{2}-(0[1-9]|1[0-2])$/.test(m))return error("期间格式不支持。");if(!groups.has(m))groups.set(m,[]);groups.get(m).push(x);}
     const months=[...groups.keys()].sort(),index=m=>Number(m.slice(0,4))*12+Number(m.slice(5))-1;
     if(months.length<5||months.some((m,i)=>i&&index(m)!==index(months[i-1])+1))return error("至少需要五个连续、完整的等间隔月份；当前数据不足，不补零或伪造预测。可在数据页建立独立预测方法演示样例。");
     if([...groups.values()].some(g=>g.length!==1))return error("此代表性预测只接受每月一条明确数值；当前数据粒度需先准备为月度序列，不擅自聚合。");
     const nums=months.map(m=>groups.get(m)[0][field]),pred=avg(nums.slice(-3)),errs=nums.slice(3).map((x,i)=>Math.abs(x-avg(nums.slice(i,i+3)))),mae=avg(errs),next=index(months.at(-1))+1,nextMonth=Math.floor(next/12)+"-"+String(next%12+1).padStart(2,"0");
     result.columns=[["name","期间"],["value","数值"],["kind","类型"]];result.rows=months.map((m,i)=>({...row(m,nums[i],groups.get(m).map(x=>x.line)),kind:"观察"}));result.rows.push({...row(nextMonth,pred,months.slice(-3).flatMap(m=>groups.get(m).map(x=>x.line))),kind:"预测"});
     result.chart = result.rows.map(item => ({
      label: item.name + ' · ' + item.kind,
      current: Number(item.value),
      previous: null,
      kind: item.kind === '预测' ? 'forecast' : 'observed'
     }));
     result.kpis=[{label:"下一期 "+nextMonth,value:fmt(pred)},{label:"滚动回测 MAE",value:fmt(mae)},{label:"回测期数",value:String(errs.length)}];result.insight="下一期三期移动平均估计 "+fmt(pred)+"；"+errs.length+" 期滚动回测平均绝对误差 "+fmt(mae)+"。";result.notes.push("等间隔月度序列；每次只用此前三期预测下一期。MAE 为样例回测误差，无置信区间；不是经营承诺。");
   }
   return result;
 }
 function relation(user,kind){
   if(!permitted(user,"retail"))return {status:"denied",message:"没有零售来源及关联查看许可。"};
   if(kind==="joint-demo"){
     if(!permitted(user,"ecommerce"))return {status:"denied",message:"两类来源均需有效查看许可。"};
     const j=D.jointDemo;
     if(!j||!Array.isArray(j.disclosure)||!j.disclosure.includes(user.id))return {status:"denied",message:"分别可见不代表联合披露获准；当前身份没有独立合成联合样例许可。"};
     const fail=message=>({status:"blocked",message});
     if(!/^20\d{2}-(0[1-9]|1[0-2])$/.test(j.period)||!Array.isArray(j.keys)||!j.keys.length||!Array.isArray(j.retail)||!Array.isArray(j.ecommerce))return fail("联合合同不完整。");
     const keys=new Map(j.keys.map(x=>[x.id,x]));
     if(keys.size!==j.keys.length||j.keys.some(x=>!x.id||!x.name||!Number.isInteger(x.line)))return fail("共同商品键不唯一或无依据。");
     const valid=rows=>rows.length>0&&new Set(rows.map(x=>x.line)).size===rows.length&&rows.every(x=>keys.has(x.id)&&x.month===j.period&&Number.isSafeInteger(x.amount)&&Number.isInteger(x.line));
     if(!valid(j.retail)||!valid(j.ecommerce))return fail("来源期间、键、金额或行号不满足关系合同；不联算。");
     const groups=j.keys.map(k=>{const left=j.retail.filter(x=>x.id===k.id),right=j.ecommerce.filter(x=>x.id===k.id);return {id:k.id,name:k.name,retail:left.reduce((s,x)=>s+x.amount,0),ecommerce:right.reduce((s,x)=>s+x.amount,0),retailLines:left.map(x=>x.line),ecommerceLines:right.map(x=>x.line),catalogLine:k.line};});
     if(groups.some(g=>!g.retailLines.length||!g.ecommerceLines.length))return fail("存在未匹配商品；不将缺失记录冒充零。");
     return {status:"ok",kind:"joint-demo",source:j.version,period:j.period,unit:j.unit,contract:"明确联合及披露许可；两源分别按商品键和月份聚合，再按唯一共同商品键一对一连接。独立合成样例，不是现有零售/电商业务记录，不表示同笔交易。",groups,retailTotal:groups.reduce((s,g)=>s+g.retail,0),ecommerceTotal:groups.reduce((s,g)=>s+g.ecommerce,0),total:j.retail.length+j.ecommerce.length};
   }
   if(kind==="cross"){
     if(!permitted(user,"ecommerce"))return {status:"denied",message:"电商来源未获准，不能联算。"};
     return {status:"blocked",message:"零售 2026-02/03 与电商 2026-05/06 的可用期间不重合，且没有独立交易键或联合披露许可；两个来源保持分开。"};
   }
   if(kind!=="catalog")return {status:"blocked",message:"无已声明可信关系；不自动匹配。"};
   const products=D.products.map((name,i)=>({id:"P"+(i+1),name,line:i+2})),keys=new Map(products.map(x=>[x.id,x]));
   if(keys.size!==products.length||D.retail.some(x=>!keys.has(x.productId)||keys.get(x.productId).name!==x.product))return {status:"blocked",message:"商品键不唯一、缺失或名称冲突；不执行联合汇总。"};
   const groups=products.map(p=>{const source=D.retail.filter(x=>x.productId===p.id);return {id:p.id,name:p.name,amount:source.reduce((s,x)=>s+x.amount,0),count:source.length,recordLines:source.map(x=>x.line),catalogLine:p.line};});
   return {status:"ok",source:"零售样例 r1 + 独立商品维表 c1",contract:"销售明细 productId → 商品维表唯一 id，多对一；同一零售许可域内显式联算",groups,total:D.retail.length,amount:groups.reduce((s,x)=>s+x.amount,0)};
 }
 const clone=x=>JSON.parse(JSON.stringify(x));
 const assetKinds=["component","plan","project","dashboard"];
 function assetAccess(user,a,action="view"){
   if(!user||!a||!assetKinds.includes(a.kind)||!permitted(user,a.source)||a.department!==user.department||!Array.isArray(a.versions)||!a.versions.length)return false;
   if(a.versions.some(v=>v.result?.intent==="employeeDetails"))return false;
   if(a.owner===user.id)return ["view","copy","edit","share","delete","export","refresh","run"].includes(action);
   if(a.dataset||["project","dashboard"].includes(a.kind))return false;
   const grant=a.grants?.[user.id];
   return Array.isArray(grant)&&grant.includes("view")&&["view","copy","edit","export","run"].includes(action)&&grant.includes(action);
 }
 // Repeated saves of unchanged original results reuse one asset; independent copies and edited versions remain distinct.
 function sameSavedAsset(a,b){
   if(!a||!b||!['component','plan'].includes(a.kind)||a.kind!==b.kind||a.owner!==b.owner||a.department!==b.department||a.source!==b.source||a.derivedFrom||b.derivedFrom||a.versions?.length!==1||b.versions?.length!==1||JSON.stringify(a.dataset||null)!==JSON.stringify(b.dataset||null))return false;
   const av=a.versions[0],bv=b.versions[0];
   return !!av.origin?.session&&!!bv.origin?.session&&JSON.stringify({title:av.title,result:av.result,plan:av.plan})===JSON.stringify({title:bv.title,result:bv.result,plan:bv.plan});
 }
 function makeAsset(user,id,kind,title,source,content,at,dataset=null){
   title=String(title||"").trim();
   if(!permitted(user,source)||!assetKinds.includes(kind)||!title||title.length>100||!id||!content)return null;
   if(kind==="component"&&(content.result?.status!=="ok"||content.result.intent==="employeeDetails"))return null;
   if (kind === 'plan') {
    const supported = dataset ? ['datasetDistribution', 'datasetGrouped', 'datasetProfessional'] : ['overview'];
    if (!content.plan || !supported.includes(content.plan.intent) ||
        dataset && content.plan.conditions?.datasetVersion !== dataset.version) return null;
   }
   if(["project","dashboard"].includes(kind)&&(!Array.isArray(content.components)||!content.components.length||content.components.some(x=>!x.result||x.result.intent==="employeeDetails")))return null;
   return {id,kind,source,owner:user.id,department:user.department,dataset:dataset?clone(dataset):null,grants:{},versions:[{...clone(content),title,version:1,at}]};
 }
 function reviseAsset(user,a,action,content,at){
   if(!assetAccess(user,a,action)||!["edit","refresh"].includes(action))return null;
   const old=a.versions.at(-1),title=String(content.title??old.title).trim();if(!title||title.length>100)return null;
   let next={...clone(old),title,version:old.version+1,at};
   if(action==="refresh"){
     if(a.kind!=="dashboard"||!Array.isArray(content.components)||!content.components.length||content.components.some(x=>!x.result||x.result.intent==="employeeDetails"))return null;
     next.components=clone(content.components);
   }
   return {...a,versions:[...a.versions,next]};
 }
 // Recompute only explicitly supported non-dataset single-period overview components.
 function componentRecompute(user,a,period,scope,metric,run,at){
   if(!assetAccess(user,a,"edit")||a.kind!=="component"||a.dataset||typeof run!=="function")return null;
   const old=a.versions.at(-1),src=a.source;
   if(old.result?.intent!=="overview"||!D.coverage[src].completeMonths.includes(period)||!D.environments[src].scopes.some(([id])=>id===scope)||!D.environments[src].metrics.includes(metric))return null;
   const conditions={period,scope,metric,compare:""};
   if(permission(user,src,metric,"overview").status!=="allowed")return null;
   const result=run(src,{intent:"overview",conditions,text:metric,title:metric});
   if(result?.status!=="ok"||result.intent!=="overview"||result.conditions?.period!==period||result.conditions?.scope!==scope||result.conditions?.metric!==metric||result.conditions?.compare!==""||result.source!==D.environments[src].version)return null;
   const next={...clone(old),result:clone(result),title:old.title,version:old.version+1,at,recomputedFrom:{version:old.version,conditions:clone(conditions),source:result.source}};
   return {...a,versions:[...a.versions,next]};
 }
 function datasetComponentRecompute(user,a,d,config,at){
   if(!assetAccess(user,a,"edit")||a.kind!=="component"||!a.dataset||a.owner!==user.id||!d||a.source!==d.source||a.dataset.id!==d.id||!config)return null;
   const v=datasetVersion(user,d,a.dataset.version),old=a.versions.at(-1);
   if(!v||old.result?.conditions?.datasetVersion!==v.version)return null;
   let result;
   if(old.result.intent==="datasetDistribution")result=distribution(user,d,v.version,config.field);
   else if(old.result.intent==="datasetGrouped")result=grouped(user,d,v.version,config);
   else if(old.result.intent==="datasetProfessional")result=professional(user,d,v.version,config.method,config.field,config.second||"");
   else return null;
   if(result?.status!=="ok"||result.intent!==old.result.intent||result.conditions?.datasetVersion!==v.version)return null;
   const next={...clone(old),result:clone(result),version:old.version+1,at,recomputedFrom:{version:old.version,dataset:clone(a.dataset),conditions:clone(result.conditions),source:result.source}};
   return {...a,versions:[...a.versions,next]};
 }
 function recomposeAsset(user,a,items,at){
   if(!assetAccess(user,a,"edit")||a.owner!==user.id||!["project","dashboard"].includes(a.kind)||!Array.isArray(items)||!items.length||items.some(x=>!x||x.kind!=="component"||x.owner!==user.id||x.source!==a.source||x.dataset||!assetAccess(user,x,"view")||x.versions.at(-1).result?.status!=="ok")||new Set(items.map(x=>x.id)).size!==items.length)return null;
   const old=a.versions.at(-1),components=items.map(x=>{const v=x.versions.at(-1);return {id:x.id,version:v.version,title:v.title,result:clone(v.result)};});
   return {...a,versions:[...a.versions,{...clone(old),version:old.version+1,at,components}]};
 }
 function replayDatasetAsset(user, asset, dataset, version) {
   const action = asset?.kind === 'plan' ? 'run' : 'copy';
   if (!assetAccess(user, asset, action) || !asset.dataset || asset.owner !== user.id ||
       asset.source !== dataset?.source || !datasetVersion(user, dataset, version)) return null;
   const old = asset.versions.at(-1);
   const input = asset.kind === 'plan' ? old.plan : old.result;
   if (!input?.conditions) return null;
   const conditions = {...clone(input.conditions), datasetVersion: version,
    scope: dataset.scope, period: '数据集 v' + version};
   let result;
   if (input.intent === 'datasetDistribution') result = distribution(user, dataset, version, conditions.field);
   else if (input.intent === 'datasetGrouped') result = grouped(user, dataset, version, conditions);
   else if (input.intent === 'datasetProfessional') result = professional(user, dataset, version,
    conditions.method, conditions.field, conditions.second);
   if (result?.status !== 'ok') return null;
   return {intent: input.intent, conditions: result.conditions, result};
 }
 function projectReferences(user, project, sessions, datasets, selected, at) {
   if (!assetAccess(user, project, 'edit') || project.kind !== 'project' ||
       project.owner !== user.id || !Array.isArray(selected) ||
       new Set(selected).size !== selected.length) return null;
   const available = [];
   for (const session of sessions) {
     if (session.owner === user.id && session.department === user.department &&
         session.workspace === project.source && safeSession(session) &&
         (!session.dataset || datasetVersion(user, datasets.find(d => d.id === session.dataset.id), session.dataset.version))) {
       available.push({key: 'analysis:' + session.id, kind: 'analysis', id: session.id, title: session.title});
     }
   }
   for (const dataset of datasets) {
     if (dataset.source === project.source && ownsDataset(user, dataset)) {
       const version = dataset.versions.at(-1).version;
       available.push({key: 'dataset:' + dataset.id + ':' + version, kind: 'dataset', id: dataset.id, version, title: dataset.name});
     }
   }
   const references = selected.map(key => available.find(item => item.key === key));
   if (references.some(item => !item)) return null;
   const old = project.versions.at(-1);
   return {...project, versions: [...project.versions, {...clone(old),
     version: old.version + 1, at, references: clone(references)}]};
 }
 function grantAsset(user,a,target,actions){
   if(!assetAccess(user,a,"share")||a.dataset||!["component","plan"].includes(a.kind)||!target||target.id===user.id||target.department!==user.department||!permitted(target,a.source)||!Array.isArray(actions)||actions.some(x=>!["view","copy","edit","export","run"].includes(x))||actions.length&&!actions.includes("view"))return null;
   return {...a,grants:{...a.grants,[target.id]:[...new Set(actions)]}};
 }
 function copyAsset(user,a,id,at){
   if(!assetAccess(user,a,"copy"))return null;const old=clone(a.versions.at(-1));
   return {...clone(a),id,owner:user.id,grants:{},versions:[{...old,version:1,at,title:old.title+"（复用）"}],derivedFrom:{id:a.id,version:old.version}};
 }
 function filterAsset(result,term){
   const needle=String(term||"").trim().toLowerCase(),rows=(result.fullRows||result.rows||[]).filter(r=>result.columns.some(([key])=>String(r[key]??"").toLowerCase().includes(needle)));
   return {rows,count:rows.length,total:(result.fullRows||result.rows||[]).length};
 }
 const modes=["step","plan","dynamic","goal"];
 function batch(user,source,mode,text,goal="",period="",scope=""){
   if(!permitted(user,source)||!modes.includes(mode)||mode==="step")return {status:"denied",message:"请选择获准的数据来源和批量执行模式。"};
   if(mode==="goal"&&(!String(goal).trim()||!D.coverage[source].completeMonths.includes(period)||!D.environments[source].scopes.some(([id])=>id===scope)))return {status:"clarify",message:"目标授权需要明确业务目标、获准月份和范围。"};
   let raw=String(text||"").split(/[；;\n]+/).map(t=>t.trim()).filter(Boolean),reconcile=false;
   if(mode==="goal"&&!raw.length){
     if(source!=="retail"||!/销售/.test(goal)||!/退货/.test(goal)||/预测|个人|员工|排名|跨域|电商|库存|毛利|同比|环比|比较|去年|下月|改价|删除|发送/.test(goal))return {status:"clarify",message:"当前可自动生成的代表性目标是同一月份与范围内的销售、退货冲减和净记录金额核对；其他目标请明确指标，不自动推断或扩权。"};
     const label=D.environments[source].scopes.find(([id])=>id===scope)[1];
     raw=["销售金额","退货冲减","净记录金额"].map(metric=>period+" "+label+" "+metric);
     reconcile=true;
   }
   if(raw.length<2||raw.length>6)return {status:"clarify",message:"请列出 2–6 个明确的独立指标目标，每个使用分号或换行分隔。"};
   const tasks=[];
   for(const question of raw){
     const entry=resolve(user,question,source),grant=permission(user,source,question);
     const q=quick(source,question);
     if(entry.status!=="ready"||grant.status!=="allowed"||q?.status!=="ready"||q.intent)return {status:"clarify",message:"目标“"+question+"”仍有缺项、风险或不支持的计算；请单独澄清，不会自动扩展执行范围。"};
     if(mode==="goal"&&(q.conditions.period!==period||q.conditions.scope!==scope))return {status:"denied",message:"目标超出明确授权月份或范围；不会自动执行。"};
     const key=JSON.stringify(q.conditions);
     if(tasks.some(t=>t.key===key))return {status:"clarify",message:"计划包含重复的相同范围与指标，请合并后再执行。"};
     tasks.push({key,title:q.conditions.metric,text:question,conditions:q.conditions,state:"pending"});
   }
   if(reconcile){tasks[2].dependsOn=[tasks[0].key,tasks[1].key];tasks[2].reconcile="retail-net";}
   return {status:"ready",workflow:{mode,source,goal:mode==="goal"?String(goal).trim():"",period:mode==="goal"?period:"",scope:mode==="goal"?scope:"",state:"prepared",tasks}};
 }
 function nextBatch(w){
   const tasks=w?.tasks||[],byKey=new Map(tasks.map(t=>[t.key,t]));
   let changed;
   do{changed=false;for(const t of tasks)if(t.state==="pending"&&(t.dependsOn||[]).some(k=>!byKey.has(k)||["failed","blocked","stopped"].includes(byKey.get(k).state))){t.state="blocked";t.message="必要前项没有有效结果；不执行本目标。";changed=true;}}while(changed);
   return tasks.find(t=>t.state==="pending"&&(t.dependsOn||[]).every(k=>byKey.get(k)?.state==="done"))||null;
 }
 function canReorderBatch(w,key,direction){
   if(!w||!["prepared","paused"].includes(w.state)||![-1,1].includes(direction))return false;
   const i=w.tasks.findIndex(t=>t.key===key),j=i+direction;
   if(i<0||j<0||j>=w.tasks.length||w.tasks[i].state!=="pending"||w.tasks[j].state!=="pending")return false;
   const order=w.tasks.slice();[order[i],order[j]]=[order[j],order[i]];
   const positions=new Map(order.map((t,k)=>[t.key,k]));
   return order.every((t,k)=>(t.dependsOn||[]).every(dep=>positions.has(dep)&&positions.get(dep)<k));
 }
 function reorderBatch(w,key,direction){
   if(!canReorderBatch(w,key,direction))return false;
   const i=w.tasks.findIndex(t=>t.key===key),j=i+direction;
   [w.tasks[i],w.tasks[j]]=[w.tasks[j],w.tasks[i]];
   return true;
 }
 function cancelBatchTask(w,key){
   if(!w||!["prepared","paused"].includes(w.state))return false;
   const t=w.tasks.find(x=>x.key===key);
   if(!t||!["pending","blocked"].includes(t.state))return false;
   t.state="stopped";t.message="用户取消此未执行目标；已成功结果保留。";
   nextBatch(w);
   return true;
 }
 function retryBatch(w,key){
   const t=w?.tasks?.find(x=>x.key===key);if(!t||t.state!=="failed")return false;
   t.state="pending";delete t.message;delete t.layerId;
   const affected=new Set([key]);let changed;
   do{changed=false;for(const x of w.tasks)if(x.state==="blocked"&&!affected.has(x.key)&&(x.dependsOn||[]).some(k=>affected.has(k))){x.state="pending";delete x.message;affected.add(x.key);changed=true;}}while(changed);
   return true;
 }
 function verifyBatchResult(w,task,result,lookup){
   if(!task?.reconcile||result?.status!=="ok")return result;
   const reject=()=>({status:"error",message:"净记录金额与必要前项的实际结果不一致或证据失效；不发布本次结果。"});
   if(task.reconcile!=="retail-net"||task.dependsOn?.length!==2||typeof lookup!=="function")return reject();
   const inputs=task.dependsOn.map(k=>{const t=w.tasks.find(x=>x.key===k);return t?.state==="done"&&t.layerId?lookup(t.layerId):null;});
   const c=task.conditions,expected=["销售金额","退货冲减"];
   if(inputs.some((r,i)=>r?.status!=="ok"||r.conditions?.period!==c.period||r.conditions?.scope!==c.scope||r.conditions?.metric!==expected[i]||r.source!==result.source||!Number.isSafeInteger(r.chart?.[0]?.current)))return reject();
   const value=result.chart?.[0]?.current;
   if(!Number.isSafeInteger(value)||inputs[0].chart[0].current-inputs[1].chart[0].current!==value)return reject();
   return {...result,notes:[...(result.notes||[]),"本批次实际对账：销售金额 "+inputs[0].chart[0].current+" 分 − 退货冲减 "+inputs[1].chart[0].current+" 分 = 净记录金额 "+value+" 分；两项前序有效结果同期间、同范围、同源。"],workflowEvidence:task.dependsOn.map((key,i)=>({key,layerId:w.tasks.find(t=>t.key===key).layerId,metric:expected[i],sourceLines:inputs[i].rows.flatMap(row=>row.sourceLines||[row.line]).filter(Boolean)}))};
 }
 return {replayDatasetAsset,projectReferences,effectiveProfile,configureSourceGrant,resolve,quick,preview,permitted,prepare,preparationAggregate,sourceQuality,qualityHandoff,compareDataset,connectionCheck,ownsDataset,datasetVersion,createDataset,refreshDataset,configureDatasetRefresh,datasetImpact,distribution,groupFields,grouped,permission,safeSession,batch,nextBatch,canReorderBatch,reorderBatch,cancelBatchTask,retryBatch,verifyBatchResult,modes,professional,forecastDemo,relation,assetAccess,sameSavedAsset,makeAsset,reviseAsset,componentRecompute,datasetComponentRecompute,recomposeAsset,grantAsset,copyAsset,filterAsset};
}
if(typeof module==='object'&&module.exports)module.exports=makeWorkbench;
else window.NoemaWorkbench=makeWorkbench(window.NoemaData);
