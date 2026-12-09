'use strict';
const makeWorkbench=require('../assets/workbench.js');
function unitTests(make){
 const D={environments:{retail:{version:"r1",metrics:["净记录金额","销售金额","记录数"],scopes:[["all","全部样例门店"],["1109","门店 1109"],["1110","门店 1110"]]},ecommerce:{metrics:["支付金额"],scopes:[["all","全部样例渠道"],["京东","京东"]]},hr:{metrics:["综合人力成本"],scopes:[["all","全部样例部门"]]}},coverage:{retail:{completeMonths:["2026-02","2026-03"]},ecommerce:{completeMonths:["2026-06"]},hr:{completeMonths:["2026-06"]}},retail:Array.from({length:25},(_,i)=>({date:"2026-03-01",store:i<13?"1109":"1110",product:"样例",type:"销售",amount:i,quantity:1,line:i+2})),hr:[{month:"2026-06",department:"样例",name:"不应显示",base:100}]};
 const W=make(D),s={spaces:["retail","ecommerce"]},h={spaces:["hr"]};
 const tests=[
 ["识别明确来源",W.resolve(s,"2026年3月门店1109净记录金额").source==="retail"],
 ["含糊来源不猜测",W.resolve(s,"分析变化").status==="choose"],
 ["未获准来源拒绝",W.resolve(s,"员工绩效").status==="denied"],
 ["来源冲突提示",W.resolve(s,"支付金额","retail").status==="conflict"],
 ["多来源不擅自合并",W.resolve(s,"门店和电商支付").status==="ambiguous"],
 ["完整单步条件",W.quick("retail","2026年3月门店1109净记录金额")?.conditions.scope==="1109"],
 ["缺月份询问",W.quick("retail","门店1109净记录金额")?.status==="clarify"],
 ["缺范围询问",W.quick("retail","2026年3月净记录金额")?.status==="clarify"],
 ["比较不误判单期",W.quick("retail","比较2026年3月净记录金额")===null],
 ["未知门店不默认",W.quick("retail","2026年3月门店9999净记录金额")?.status==="invalid"],
 ["明确全部门店",W.quick("retail","2026年3月净记录金额 全部门店")?.conditions.scope==="all"],
 ["拒绝越权预览",W.preview(s,"hr")===null],
 ["实际筛选分页",W.preview(s,"retail","1109",2).rows.length===1&&W.preview(s,"retail","1109",2).count===13],
 ["人资预览不展示姓名",!W.preview(h,"hr").rows.flat().includes("不应显示")],
 ["完整销售记录单步", W.quick("retail", "2026年3月门店1109销售记录")?.intent === "records"],
 ["销售记录不补比较期", W.quick("retail", "2026年3月门店1109销售记录")?.conditions.compare === ""],
 ["销售明细单期不补比较", W.quick("retail", "2026年3月门店1109销售明细")?.intent === "records" && W.quick("retail", "2026年3月门店1109销售明细")?.conditions.compare === ""],
 ["销售记录缺月份仅澄清", W.quick("retail", "门店1109销售记录")?.status === "clarify"],
 ["完整绩效分布直接运行", W.quick("hr", "2026年6月全部部门绩效分布")?.intent === "performance"],
 ["绩效分布明确人数与单期", W.quick("hr", "2026年6月全部部门绩效分布")?.conditions.metric === "考核人数" && W.quick("hr", "2026年6月全部部门绩效分布")?.conditions.compare === ""],
 ["绩效分布缺月份仅澄清", W.quick("hr", "全部部门绩效分布")?.status === "clarify"]
 ];
 if(tests.some(x=>!x[1]))throw Error(JSON.stringify(tests));return tests;
}
console.log(unitTests(makeWorkbench));
