'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const window={};
for(const file of ['mock-data.js','model.js','engine.js','workbench.js'])new Function('window',fs.readFileSync(path.join(__dirname,'../assets',file),'utf8'))(window);
const {NoemaData:D,NoemaModel:M,NoemaEngine:E,NoemaWorkbench:W}=window,u=D.profiles[3],sales=D.profiles[0];
let count=0;const test=(name,fn)=>{fn();count++;console.log('PASS '+name);};
test('explicit source permissions',()=>{assert.equal(W.permission(sales,'hr','成本汇总').status,'denied');assert.equal(W.permission(u,'hr','综合人力成本').status,'allowed');});
test('personal fields denied and nonseparable',()=>{assert.equal(W.permission(u,'hr','查看员工姓名薪资明细').status,'denied');assert.equal(W.permission(u,'hr','根据员工姓名筛选部门成本').status,'denied');});
test('partial independent request',()=>assert.equal(W.permission(u,'hr','2026年6月全部部门综合人力成本以及员工姓名').status,'partial'));
test('employee engine denies direct intent',()=>assert.equal(E.run('hr',{intent:'employeeDetails',conditions:M.defaults('hr')}).status,'restricted'));
test('session history denial',()=>{assert.equal(W.safeSession({layers:[{intent:'employeeDetails'}],reports:[]}),false);assert.equal(W.safeSession({layers:[],reports:[{results:[{result:{intent:'employeeDetails'}}]}]}),false);assert.equal(W.safeSession({layers:[],reports:[]}),true);});
const c={...M.defaults('retail'),period:'2026-03',compare:'',scope:'9999',metric:'净记录金额'};
test('no rows distinct from zero',()=>assert.equal(E.run('retail',{intent:'overview',conditions:c}).status,'empty'));
const dates={...c,scope:'all',stores:['1109'],start:'2026-03-04',end:'2026-03-10'};
const x=E.run('retail',{intent:'overview',conditions:dates});
test('actual scoped date lineage',()=>{const expected=D.retail.filter(r=>r.store==='1109'&&r.date>=dates.start&&r.date<=dates.end).map(r=>r.line);assert.deepEqual(x.rows[0].sourceLines,expected);});
test('previous-only groups remain visible',()=>{const raw=D.retail;try{D.retail=raw.filter(r=>!(r.date.startsWith('2026-03')&&r.product===D.products[0]));const result=E.run('retail',{intent:'products',conditions:{...M.defaults('retail'),scope:'all'}});assert(result.rows.some(r=>r.name===D.products[0]&&r.sortValue===0));}finally{D.retail=raw;}});
test('top N chart and full rows',()=>{const result=E.run('retail',{intent:'products',conditions:{...M.defaults('retail'),scope:'all',sort:'descending',topN:2}});assert.equal(result.rows.length,2);assert.equal(result.fullRows.length,6);assert.deepEqual(result.chart.map(r=>r.label),result.rows.map(r=>r.name));assert(result.rows[0].sortValue>=result.rows[1].sortValue);});
console.log(count+' permission/comparison tests passed');

test('retail contribution reconciles signed cents before top N',()=>{const c={...M.defaults('retail'),period:'2026-03',compare:'2026-02',scope:'1109',metric:'净记录金额',topN:2};const r=E.run('retail',{intent:'contribution',conditions:c});assert.equal(r.status,'ok');assert.equal(r.rows.length,2);assert.equal(r.fullRows.length,6);assert.equal(r.fullRows.reduce((n,x)=>n+x.deltaValue,0),-308480);assert.equal(r.kpis[0].value,'38,150.20');assert.equal(r.kpis[1].value,'41,235.00');assert(r.fullRows.every(x=>x.sourceLines.length>0));assert(r.fullRows.some(x=>x.deltaValue>0));});
test('contribution rejects unavailable or identical periods',()=>{const c=M.defaults('retail');for(const compare of ['',c.period,'2030-01'])assert.notEqual(E.run('retail',{intent:'contribution',conditions:{...c,compare}}).status,'ok');});
test('zero net change yields undefined contribution rate not zero percent',()=>{const c={...M.defaults('hr'),scope:'all',metric:'月末人数'};const r=E.run('hr',{intent:'contribution',conditions:c});assert.equal(r.status,'ok');assert(r.rows.every(x=>x.share==='不适用'));assert.equal(r.chartUnit,'number');});
test('ecommerce contribution respects independent event dates',()=>{const c={...M.defaults('ecommerce'),scope:'all',metric:'净额'};const r=E.run('ecommerce',{intent:'contribution',conditions:c});const sum=m=>D.ecommerce.reduce((s,x)=>s+(x.paymentDate.startsWith(m)?x.payment:0)-(x.refundDate.startsWith(m)?x.refund:0),0);assert.equal(r.status,'ok');assert.equal(r.rows.reduce((s,x)=>s+x.deltaValue,0),sum(c.period)-sum(c.compare));});
test('explicit contribution routes independently and keeps personal restriction',()=>{assert.equal(E.parse('retail','比较2026年3月和2026年2月门店1109净记录金额贡献').intent,'contribution');assert.equal(W.quick('retail','2026年3月门店1109净记录金额贡献'),null);assert.equal(W.permission(u,'hr','员工姓名和个人薪资贡献').status,'denied');});

test('staffing criterion computes each period per person when headcounts differ', () => {
 const original = D.hr;
 try {
  D.hr = [
   {month: '2026-06', department: original[0].department, base: 20000, bonus: 0, employer: 0, headcount: 20, line: 2},
   {month: '2026-05', department: original[0].department, base: 10000, bonus: 0, employer: 0, headcount: 10, line: 3}
  ];
  const evaluated = E.run('hr', {
   intent: 'criteria',
   conditions: {period: '2026-06', compare: '2026-05', scope: 'all', metric: '综合人力成本'},
   criteria: {text: '人均成本变化超过5%需复核', threshold: 5}
  });
  assert.equal(evaluated.status, 'ok');
  assert(evaluated.insight.includes('0.00%'));
  assert(evaluated.insight.includes('未超过'));
  assert.equal(evaluated.kpis.find(item => item.label === '本期人均综合成本').value, '10.00');
 } finally {
  D.hr = original;
 }
});


test('single-period performance has count semantics and retains distribution percentages', () => {
 const plan = E.parse('hr', '2026年6月全部部门绩效分布');
 assert.equal(plan.conditions.metric, '考核人数');
 assert.equal(plan.conditions.compare, '');
 const result = E.run('hr', plan);
 assert.equal(result.status, 'ok');
 assert.equal(result.conditions.metric, '考核人数');
 assert(result.columns.some(([key]) => key === 'rate'));
 assert(result.insight.includes('样例考核人数'));
 assert.equal(E.run('hr', {...plan, conditions: {...plan.conditions, compare: '2026-05'}}).status, 'unsupported');
 assert.equal(E.parse('hr', '2026年6月2026年5月全部部门绩效分布').conditions.compare, '2026-05');
});
