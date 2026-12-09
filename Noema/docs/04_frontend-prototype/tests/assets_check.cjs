'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const window={};new Function('window',fs.readFileSync(path.join(__dirname,'../assets/mock-data.js'),'utf8'))(window);
const D=window.NoemaData,W=require('../assets/workbench.js')(D),u=D.profiles[0],other=D.profiles[1],hr=D.profiles[3];
const result={status:'ok',intent:'overview',columns:[['name','商品'],['value','数值']],rows:[{name:'A',value:12}],fullRows:[{name:'A',value:12},{name:'B',value:5}]};
let n=0;const test=(name,fn)=>{fn();n++;console.log('PASS '+name);};
const a=W.makeAsset(u,'a','component','销售','retail',{result},1);
test('owner and default denial',()=>{assert(W.assetAccess(u,a,'view'));assert(!W.assetAccess(other,a,'view'));assert(!W.assetAccess(hr,a,'view'));});
const g=W.grantAsset(u,a,other,['view','copy']);
test('explicit operation grant',()=>{assert(W.assetAccess(other,g,'view'));assert(W.assetAccess(other,g,'copy'));assert(!W.assetAccess(other,g,'edit'));assert(!W.assetAccess(other,g,'export'));});
test('copy is separate and no inherited permission',()=>{const cp=W.copyAsset(other,g,'b',2);assert.equal(cp.owner,other.id);assert.equal(cp.versions[0].version,1);assert.deepEqual(cp.grants,{});assert.equal(cp.derivedFrom.id,'a');});
test('edit creates new version only after explicit grant',()=>{assert.equal(W.reviseAsset(other,g,'edit',{title:'新标题'},3),null);const v=W.grantAsset(u,a,other,['view','edit']);const next=W.reviseAsset(other,v,'edit',{title:'新标题'},3);assert.equal(next.versions.length,2);assert.equal(next.versions[0].title,'销售');assert.equal(next.versions[1].title,'新标题');});
test('private dataset cannot grant',()=>{const d=W.makeAsset(u,'d','component','数据集','retail',{result},1,{id:'d1',version:1});assert.equal(W.grantAsset(u,d,other,['view']),null);});
test('foreign source and personal results denied',()=>{assert.equal(W.makeAsset(hr,'x','component','零售','retail',{result},1),null);assert.equal(W.makeAsset(u,'x','component','员工','retail',{result:{...result,intent:'employeeDetails'}},1),null);});
test('filter uses full actual rows and no mutation',()=>{const f=W.filterAsset(result,'B');assert.equal(f.count,1);assert.equal(f.total,2);assert.equal(result.fullRows.length,2);});
const dashboard=W.makeAsset(u,'dash','dashboard','报表','retail',{components:[{id:a.id,version:1,result,title:'销售'}]},1);
test('dashboard refresh preserves snapshot',()=>{const changed=W.reviseAsset(u,dashboard,'refresh',{components:[{id:a.id,version:2,result:{...result,rows:[]},title:'新销售'}]},2);assert.equal(changed.versions.length,2);assert.equal(changed.versions[0].components[0].version,1);assert.equal(changed.versions[1].components[0].version,2);});
test('only supported reusable plan',()=>{assert(W.makeAsset(u,'p','plan','方案','retail',{plan:{intent:'overview',conditions:{period:'2026-03'}}},1));assert.equal(W.makeAsset(u,'p','plan','方案','retail',{plan:{intent:'inventory'}},1),null);});
new Function('window',fs.readFileSync(path.join(__dirname,'../assets/model.js'),'utf8'))(window);
new Function('window',fs.readFileSync(path.join(__dirname,'../assets/engine.js'),'utf8'))(window);
const E=window.NoemaEngine;
const original=E.run('retail',{intent:'overview',conditions:{period:'2026-03',scope:'1109',metric:'净记录金额',compare:''}});
const actual=W.makeAsset(u,'actual','component','实际汇总','retail',{result:original},1);
test('component parameter recompute uses actual engine and preserves history',()=>{const next=W.componentRecompute(u,actual,'2026-02','1109','净记录金额',E.run,2);assert.equal(next.versions.length,2);assert.equal(next.versions[0].result.kpis[0].value,'38,150.20');assert.equal(next.versions[1].result.kpis[0].value,'41,235.00');assert.equal(next.versions[1].recomputedFrom.version,1);assert.equal(actual.versions.length,1);});
test('recompute checks permission and conditions, fails without mutation',()=>{assert.equal(W.componentRecompute(other,actual,'2026-02','1109','净记录金额',E.run,2),null);assert.equal(W.componentRecompute(u,actual,'2030-01','1109','净记录金额',E.run,2),null);assert.equal(W.componentRecompute(u,actual,'2026-02','unknown','净记录金额',E.run,2),null);assert.equal(W.componentRecompute(u,actual,'2026-02','1109','unknown',E.run,2),null);assert.equal(W.componentRecompute(u,actual,'2026-02','1109','净记录金额',()=>({status:'error'}),2),null);assert.equal(actual.versions.length,1);});
test('explicit editor can recompute but revoked source cannot',()=>{const shared=W.grantAsset(u,actual,other,['view','edit']);assert(W.componentRecompute(other,shared,'2026-02','1109','净记录金额',E.run,2));assert.equal(W.componentRecompute({...other,spaces:[]},shared,'2026-02','1109','净记录金额',E.run,2),null);});
test('dashboard adopts newly computed component only on explicit refresh',()=>{const next=W.componentRecompute(u,actual,'2026-02','1109','净记录金额',E.run,2),snap=v=>({id:actual.id,version:v.version,title:v.title,result:v.result}),dash=W.makeAsset(u,'dash2','dashboard','报表','retail',{components:[snap(actual.versions[0])]},1),newDash=W.reviseAsset(u,dash,'refresh',{components:[snap(next.versions[1])]},3);assert.equal(newDash.versions[0].components[0].result.kpis[0].value,'38,150.20');assert.equal(newDash.versions[1].components[0].result.kpis[0].value,'41,235.00');assert.equal(dash.versions.length,1);});
console.log(n+' asset tests passed');

test('fixed dataset distribution component recomputes field without changing version or old result',()=>{const d=W.createDataset(u,'dc','数据','retail','1109',true,1),latest=W.refreshDataset(u,d,false,2),asset=W.makeAsset(u,'dca','分布','分布','retail',{result:W.distribution(u,d,1,'type')},1,{id:d.id,version:1});assert.equal(asset,null);const a=W.makeAsset(u,'dcb','component','分布','retail',{result:W.distribution(u,d,1,'type')},1,{id:d.id,version:1}),next=W.datasetComponentRecompute(u,a,latest,{field:'product'},3);assert.equal(next.versions.length,2);assert.equal(next.dataset.version,1);assert.equal(next.versions[0].result.conditions.field,'type');assert.equal(next.versions[1].result.conditions.field,'product');assert.equal(next.versions[1].result.conditions.datasetVersion,1);assert.equal(next.versions[1].recomputedFrom.dataset.version,1);});
test('dataset grouped and professional components use real existing methods',()=>{const d=W.createDataset(u,'dx','数据','retail','1109',true,1),c={groupA:'product',groupB:'',measure:'amount',layout:'group',filterField:'',filterValue:''},g=W.makeAsset(u,'g','component','分组','retail',{result:W.grouped(u,d,1,c)},1,{id:d.id,version:1}),p=W.makeAsset(u,'p','component','统计','retail',{result:W.professional(u,d,1,'stats','amount')},1,{id:d.id,version:1});const next=W.datasetComponentRecompute(u,g,d,{...c,groupA:'type'},2);assert.equal(next.versions[1].result.rows.length,2);const stat=W.datasetComponentRecompute(u,p,d,{method:'regression',field:'amountYuan',second:'amount'},2);assert.equal(stat.versions[1].result.rows.find(x=>x.name==='样本内 R²').value,'1');assert.equal(W.datasetComponentRecompute(u,p,d,{method:'forecast',field:'amount'},2),null);});
test('dataset component recompute refuses unauthorized missing mismatched or invalid versions',()=>{const d=W.createDataset(u,'d3','数据','retail','1109',false,1),a=W.makeAsset(u,'dca','component','分布','retail',{result:W.distribution(u,d,1,'type')},1,{id:d.id,version:1});assert.equal(W.datasetComponentRecompute(other,a,d,{field:'product'},2),null);assert.equal(W.datasetComponentRecompute(u,a,{...d,id:'wrong'},{field:'product'},2),null);assert.equal(W.datasetComponentRecompute(u,a,d,{field:'name'},2),null);assert.equal(W.datasetComponentRecompute({...u,spaces:[]},a,d,{field:'type'},2),null);assert.equal(a.versions.length,1);});
test('composition membership edits create new version without altering old snapshots',()=>{const b=W.makeAsset(u,'b','component','第二组件','retail',{result:original},1),next=W.recomposeAsset(u,dashboard,[b,a],2);assert.equal(next.versions.length,2);assert.deepEqual(next.versions[0].components.map(x=>x.id),['a']);assert.deepEqual(next.versions[1].components.map(x=>x.id),['b','a']);assert.equal(dashboard.versions.length,1);});
test('composition rejects empty duplicate foreign and dataset components',()=>{const b=W.makeAsset(u,'b','component','第二组件','retail',{result:original},1),x=W.makeAsset(u,'x','component','电商','ecommerce',{result},1),d=W.makeAsset(u,'dd','component','数据集','retail',{result},1,{id:'d',version:1});for(const items of [[],[a,a],[x],[d],[{...b,owner:other.id}]])assert.equal(W.recomposeAsset(u,dashboard,items,2),null);assert.equal(W.recomposeAsset(other,dashboard,[a],2),null);assert.equal(W.recomposeAsset({...u,spaces:[]},dashboard,[a],2),null);});

test('dataset replay selects an explicit version without mutating the original asset', () => {
 const dataset = W.createDataset(u, 'replay', '门店', 'retail', '1109', true, 1);
 const refreshed = W.refreshDataset(u, dataset, false, 2);
 const distribution = W.distribution(u, dataset, 1, 'product');
 const component = W.makeAsset(u, 'dataset-component', 'component', '商品分布', 'retail', {result: distribution}, 3, {id: dataset.id, version: 1});
 const original = JSON.stringify(component);
 const replay = W.replayDatasetAsset(u, component, refreshed, 2);
 assert.equal(replay.result.conditions.datasetVersion, 2);
 assert.equal(JSON.stringify(component), original);
 assert.equal(W.replayDatasetAsset(other, component, refreshed, 2), null);
 assert.equal(W.replayDatasetAsset(u, component, refreshed, 999), null);
 const plan = W.makeAsset(u, 'dataset-plan', 'plan', '商品方案', 'retail', {plan: {intent: 'datasetDistribution', conditions: distribution.conditions}}, 4, {id: dataset.id, version: 1});
 assert.equal(W.replayDatasetAsset(u, plan, refreshed, 2).result.status, 'ok');
 const incompatible = JSON.parse(JSON.stringify(refreshed));
 incompatible.versions[1].columns = incompatible.versions[1].columns.filter(([key]) => key !== 'product');
 assert.equal(W.replayDatasetAsset(u, plan, incompatible, 2), null);
});

test('project references reject foreign and forged objects and retain old versions', () => {
 const project = W.makeAsset(u, 'project', 'project', '专题', 'retail', {components: [{result}]}, 1);
 const dataset = W.createDataset(u, 'input', '门店', 'retail', '1109', false, 1);
 const session = {id: 'session', owner: u.id, department: u.department, workspace: 'retail', title: '分析', layers: [], reports: []};
 const next = W.projectReferences(u, project, [session], [dataset], ['analysis:session', 'dataset:input:1'], 2);
 assert.equal(next.versions[1].references.length, 2);
 assert.equal(project.versions.length, 1);
 assert.equal(W.projectReferences(other, project, [session], [dataset], ['analysis:session'], 2), null);
 assert.equal(W.projectReferences(u, project, [session], [dataset], ['analysis:missing'], 2), null);
});

const saved=W.makeAsset(u,'saved','component','销售','retail',{result:original,origin:{session:'s1',layer:'l1',version:1}},1);
const repeated=W.makeAsset(u,'repeated','component','销售','retail',{result:original,origin:{session:'s2',layer:'l2',version:1}},2);
test('identical original saves across sessions reuse the same result',()=>assert(W.sameSavedAsset(saved,repeated)));
test('different result, kind or fixed dataset version stays distinct',()=>{
 assert(!W.sameSavedAsset(saved,{...repeated,kind:'plan'}));
 assert(!W.sameSavedAsset(saved,{...repeated,versions:[{...repeated.versions[0],result:{...original,conditions:{...original.conditions,scope:'1110'}}}]}));
 assert(!W.sameSavedAsset({...saved,dataset:{id:'d',version:1}},{...repeated,dataset:{id:'d',version:2}}));
});
test('explicit copies, other owners and edited histories are not duplicate saves',()=>{
 const copy=W.copyAsset(u,saved,'copy',3);
 assert(!W.sameSavedAsset(saved,copy));
 assert(!W.sameSavedAsset(saved,{...repeated,owner:other.id}));
 const edited=W.reviseAsset(u,saved,'edit',{title:'已复核'},3);
 assert(!W.sameSavedAsset(edited,repeated));
});
