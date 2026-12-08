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
 return {resolve,quick,preview,permitted};
}
if(typeof module==='object'&&module.exports)module.exports=makeWorkbench;
else window.NoemaWorkbench=makeWorkbench(window.NoemaData);
