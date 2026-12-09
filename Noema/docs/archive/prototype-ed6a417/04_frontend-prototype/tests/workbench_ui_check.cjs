'use strict';
// Simulated DOM event harness; not a real browser, layout or download test.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
async function main(){
 const window={};for(const p of ['mock-data.js','model.js','engine.js','workbench.js'])new Function('window',fs.readFileSync(path.join(__dirname,'../assets',p),'utf8'))(window);
 const D=window.NoemaData,W=window.NoemaWorkbench,E=window.NoemaEngine,u=D.profiles[0];
 const result=E.run('retail',{intent:'overview',conditions:{period:'2026-03',scope:'1109',metric:'净记录金额',compare:''}});
 const a=W.makeAsset(u,'a','component','组件一','retail',{result},1),b=W.makeAsset(u,'b','component','组件二','retail',{result},1),dash=W.makeAsset(u,'dash','dashboard','组合','retail',{components:[{id:a.id,title:a.versions[0].title,version:1,result}]},1);
 const state={version:3,sessions:[],datasets:[],assets:[a,b,dash],sourceGrants:{}};
 const storage=(init={})=>{const data=new Map(Object.entries(init));return {getItem:k=>data.get(k)??null,setItem:(k,v)=>data.set(k,String(v)),removeItem:k=>data.delete(k)};};
 const localStorage=storage({'noema-prototype-v3':JSON.stringify(state)}),sessionStorage=storage({'noema-user':u.id});
 const db=()=>JSON.parse(localStorage.getItem('noema-prototype-v3'));
 let html='',seq=0;const nodes=new Map(),handlers={},timers=[],downloads=[];
 const node=()=>({value:'',checked:false,textContent:'',classList:{add(){},remove(){}},focus(){},setSelectionRange(){},scrollTop:0,scrollHeight:0});
 const app={get innerHTML(){return html},set innerHTML(v){html=v;nodes.clear()}},toast=node();
 const document={body:{dataset:{page:'analysis'}},querySelector(s){if(s==='#app')return app;if(s==='#toast')return toast;if(s.startsWith('.'))return html.includes('class="'+s.slice(1))?node():null;if(!s.startsWith('#')||!html.includes('id="'+s.slice(1)+'"'))return null;if(!nodes.has(s))nodes.set(s,node());return nodes.get(s)},addEventListener(k,fn){handlers[k]=fn;}};
 const location={search:'?view=data&source=retail',href:'index.html'},history={replaceState(_,__,url){location.href=url}};
 class Params{constructor(v){this.data=typeof v==='string'?Object.fromEntries(v.replace(/^\?/,'').split('&').filter(Boolean).map(p=>p.split('=').map(decodeURIComponent))):v||{}}get(k){return this.data[k]??null}toString(){return Object.entries(this.data).map(([k,v])=>encodeURIComponent(k)+'='+encodeURIComponent(v)).join('&')}}
 class Data{constructor(target){this.fields=target.fields||{}}getAll(k){return this.fields[k]||[]}get(k){return this.getAll(k)[0]??null}has(k){return Object.hasOwn(this.fields,k)}}
 class BlobStub{constructor(parts,opts){this.parts=parts;this.type=opts.type;}}
 window.addEventListener=(k,fn)=>{handlers[k]=fn};
 const report={download:(blob,name)=>downloads.push({blob,name})};
 new Function('window','document','localStorage','sessionStorage','location','history','URLSearchParams','FormData','crypto','setTimeout','Blob','NoemaReport','confirm',fs.readFileSync(path.join(__dirname,'../assets/app.js'),'utf8'))(window,document,localStorage,sessionStorage,location,history,Params,Data,{randomUUID:()=>String(++seq)},(fn,ms)=>{timers.push({fn,ms});return timers.length},BlobStub,report,()=>true);
 const set=(id,value,checked=false)=>{const n=document.querySelector('#'+id);assert(n,'missing visible input '+id);n.value=value;n.checked=checked;};
 const click=async(action,data={})=>{assert(html.includes('data-action="'+action+'"'),'missing action '+action);await handlers.click({target:{closest:()=>({dataset:{action,...data}})},preventDefault(){}});};
 const submit=id=>{assert(html.includes('id="'+id+'"'),'missing form '+id);handlers.submit({target:{id,fields:submit.fields||{}},preventDefault(){}});submit.fields={};};
 const flush=()=>{let n=0;while(timers.length){const t=timers.shift();if(t.ms===650)t.fn();if(++n>100)throw Error('unbounded simulated timers');}};
 let count=0;const check=(name,fn)=>{fn();count++;console.log('PASS '+name);};
 set('prep-scope','1109');set('prep-merge','1110');set('prep-compute','',true);set('prep-normalize','',true);set('prep-name','双门店准备');await click('dataset-save');
 const id=db().datasets[0].id;
 check('W3 saves merged normalized dataset',()=>{const x=db().datasets[0];assert.equal(x.scope,'1109|1110');assert.equal(x.versions[0].rows.length,48);assert.equal(x.normalize,true);assert(html.includes('按范围聚合预览'));});
 await click('quality-demo');
 check('W3 renders quality handoff',()=>{assert(html.includes('问题定位与技术交接摘要'));assert(html.includes('来源行号重复'));assert(html.includes('独立异常演示'));});
 await click('quality-export');check('W3 hands summary to download boundary',()=>{assert.equal(downloads.length,1);assert.equal(downloads[0].name,'数据质量交接.txt');assert(downloads[0].blob.parts[0].includes('未解决'));});
 set('dataset-cadence','weekly');await click('dataset-refresh-plan');
 check('W3 candidate plan persists without background execution',()=>{assert.equal(db().datasets[0].refreshPlan.cadence,'weekly');assert.equal(db().datasets[0].versions.length,1);assert(html.includes('不启动后台调度'));});
 set('explore-field','type');await click('dataset-field-preview');check('W3 field preview exposes actual groups',()=>{assert(html.includes('共 48 条记录，2 个取值组'));assert(html.includes('将此分布带入分析'));});
 await click('dataset-field-analyze');flush();
 check('W3 to W2 handoff creates fixed-version analysis',()=>{const s=db().sessions[0];assert.equal(s.dataset.id,id);assert.equal(s.dataset.version,1);assert.equal(s.layers[0].status,'ready');assert.equal(s.layers[0].versions[0].result.conditions.field,'type');assert.equal(s.layers[0].versions[0].result.rows.length,2);});
 const layer=db().sessions[0].layers[0];await click('detail',{id:layer.id});await click('save-component',{id:layer.id});const saved=db().assets.find(x=>x.dataset?.id===id);
 check('W2 saves fixed-version component',()=>{assert(saved);assert.equal(saved.dataset.version,1);});
 await click('assets-home');await click('asset-open',{id:saved.id});set('dc-field','product');submit('dataset-component-recompute');
 check('W4 component recalculation preserves history',()=>{const x=db().assets.find(x=>x.id===saved.id);assert.equal(x.versions.length,2);assert.equal(x.versions[0].result.conditions.field,'type');assert.equal(x.versions[1].result.conditions.field,'product');assert.equal(x.dataset.version,1);});
 await click('asset-open',{id:'dash'});submit.fields={component:['a','b']};submit('asset-recompose');
 check('W4 composition preserves old snapshot',()=>{const x=db().assets.find(x=>x.id==='dash');assert.equal(x.versions[0].components.length,1);assert.equal(x.versions[1].components.length,2);});
 await click('data-home');await click('browse-source',{space:'retail'});await click('dataset-open',{id});await click('dataset-refresh');
 check('W3 refresh reports old references',()=>{assert.equal(db().datasets[0].versions.length,2);assert(html.includes('2 项绑定非最新版本'));assert(html.includes('固定 v1（旧版本保留）'));});
 await click('dataset-diff');check('W3 difference shows unchanged snapshot',()=>{assert(html.includes('新增 0 · 移除 0 · 字段变化 0'));});
 await click('home');await click('browse-source',{space:'retail'});await click('browse-start');await click('new');handlers.change({target:{id:'execution-mode',value:'goal'}});
 set('batch-goal','复核门店当月销售与退货');set('batch-period','2026-03');set('batch-scope','1109');set('batch-questions','');submit('batch-form');
 let tasks=db().sessions[0].workflow.tasks;await click('batch-up',{key:tasks[1].key});
 check('W2 independent target reorder leaves dependency intact',()=>{const t=db().sessions[0].workflow.tasks;assert.equal(t[0].title,'退货冲减');assert.equal(t[2].dependsOn.length,2);});
 tasks=db().sessions[0].workflow.tasks;await click('batch-cancel-task',{key:tasks[1].key});await click('batch-run');flush();
 check('W2 canceled prerequisite blocks only dependent target',()=>{const s=db().sessions[0],t=s.workflow.tasks;assert.equal(t[0].state,'done');assert.equal(t[1].state,'stopped');assert.equal(t[2].state,'blocked');assert.equal(s.layers.length,1);assert.equal(s.layers[0].status,'ready');});
 console.log(count+' simulated DOM event checks passed');return count;
}
module.exports=main;
if(require.main===module)main().catch(e=>{console.error(e);process.exitCode=1;});
