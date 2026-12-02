// Noema project-specific early-stage lock; policy, not a status database.
// The business-understanding index remains the authority for actual evidence.
// Never accept candidate status labels, chat "continue", or downstream files as closure.
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { resolve, dirname } from "node:path";

function evaluate(input) {
  const phase="01-business-understanding";
  const response=(code,reason,details={})=>({code,result:["PASS","BLOCKED","REVIEW_REQUIRED"][code],phase,reason,...details});
  const safeActions=new Set(["status","read-only-audit","business-understanding"]);
  const blockedActions=new Set(["normalize-requirements","requirement-playground","prototype-design","prototype-implementation","confirm-prd","confirm-product-spec","confirm-architecture","confirm-feature-map","prepare-feature","start-feature","accept-feature","deliver"]);
  if(input.kind==="action"){
    if(safeActions.has(input.action))return response(0,"允许当前阶段或只读核查；不授予写入、费用或正式确认权限");
    if(blockedActions.has(input.action))return response(1,"本轮业务理解未闭环；不得推进依赖它的下游工作或声明正式完成");
    return response(2,"未知动作或独立工作须核对真实依赖、授权和隔离；不得自动放行");
  }
  if(input.kind!=="paths"||!Array.isArray(input.paths))return response(2,"检查输入无效");
  const locked=[],review=[],allowed=[];
  const boundary=(p,prefix)=>p===prefix||p.startsWith(prefix+"/");
  const downstream=["Noema/docs/01_normalize-project-requirements","Noema/docs/02_requirement-playground","Noema/docs/03_prototype-design","Noema/docs/04_frontend-prototype","Noema/docs/PRD.md","Noema/docs/specs","Noema/docs/architecture","Noema/frontend","Noema/backend","Noema/evals"];
  for(const p of input.paths){
    if(typeof p!=="string"||!p||p.startsWith("/")||p.includes("\\")||p.includes("\u0000")||p.includes("\ufffd")||p.split("/").some(x=>x==="."||x===".."||!x)){review.push(String(p));continue;}
    if(downstream.some(x=>boundary(p,x))){locked.push(p);continue;}
    if(boundary(p,"Noema/docs/01_business-understanding")||boundary(p,"Noema/docs/exploration")||boundary(p,"data-prep")){allowed.push(p);continue;}
    review.push(p);
  }
  if(locked.length)return response(1,"发现依赖未闭环阶段的下游变更；现有下游产物不能替代准入",{locked,review,allowed});
  if(review.length)return response(2,"存在门禁、原件、其他权威合同或未知路径变更；须独立核对权限与依赖，不能自行解除本锁",{locked,review,allowed});
  return response(0,"未触及当前锁定的下游范围；仍须遵守真实授权和独立工作边界",{locked,review,allowed});
}

const cases = [
  [
    "current",
    {
      "kind": "action",
      "action": "business-understanding"
    },
    0
  ],
  [
    "read-only",
    {
      "kind": "action",
      "action": "read-only-audit"
    },
    0
  ],
  [
    "continue is not authority",
    {
      "kind": "action",
      "action": "continue"
    },
    2
  ],
  [
    "normalize too early",
    {
      "kind": "action",
      "action": "normalize-requirements"
    },
    1
  ],
  [
    "playground too early",
    {
      "kind": "action",
      "action": "requirement-playground"
    },
    1
  ],
  [
    "prototype too early",
    {
      "kind": "action",
      "action": "prototype-design"
    },
    1
  ],
  [
    "formal too early",
    {
      "kind": "action",
      "action": "start-feature"
    },
    1
  ],
  [
    "deliver too early",
    {
      "kind": "action",
      "action": "deliver"
    },
    1
  ],
  [
    "business evidence",
    {
      "kind": "paths",
      "paths": [
        "Noema/docs/01_business-understanding/index.md"
      ]
    },
    0
  ],
  [
    "old downstream exists, no diff",
    {
      "kind": "paths",
      "paths": []
    },
    0
  ],
  [
    "mixed upstream/downstream",
    {
      "kind": "paths",
      "paths": [
        "Noema/docs/01_business-understanding/index.md",
        "Noema/docs/03_prototype-design/design.md"
      ]
    },
    1
  ],
  [
    "formal code",
    {
      "kind": "paths",
      "paths": [
        "Noema/frontend/src/app.js"
      ]
    },
    1
  ],
  [
    "normalized early",
    {
      "kind": "paths",
      "paths": [
        "Noema/docs/01_normalize-project-requirements/index.md"
      ]
    },
    1
  ],
  [
    "self unlock",
    {
      "kind": "paths",
      "paths": [
        ".github/scripts/noema-phase-gate.mjs"
      ]
    },
    2
  ],
  [
    "workflow bypass",
    {
      "kind": "paths",
      "paths": [
        ".github/workflows/noema-phase-gate.yml"
      ]
    },
    2
  ],
  [
    "instructions bypass",
    {
      "kind": "paths",
      "paths": [
        "AGENTS.md",
        "Noema/AGENTS.md"
      ]
    },
    2
  ],
  [
    "isolated exploration",
    {
      "kind": "paths",
      "paths": [
        "Noema/docs/exploration/notes.md"
      ]
    },
    0
  ],
  [
    "independent data-prep",
    {
      "kind": "paths",
      "paths": [
        "data-prep/README.md"
      ]
    },
    0
  ],
  [
    "unknown scope",
    {
      "kind": "paths",
      "paths": [
        "Noema/docs/unclassified.md"
      ]
    },
    2
  ],
  [
    "path escape",
    {
      "kind": "paths",
      "paths": [
        "Noema/docs/01_business-understanding/../03_prototype-design/design.md"
      ]
    },
    2
  ],
  [
    "rename protected to allowed (both paths)",
    {
      "kind": "paths",
      "paths": [
        "Noema/docs/03_prototype-design/design.md",
        "Noema/docs/01_business-understanding/design.md"
      ]
    },
    1
  ],
  [
    "raw source change",
    {
      "kind": "paths",
      "paths": [
        "Raw/assignment-B/作业说明.md"
      ]
    },
    2
  ]
];
const root=resolve(dirname(fileURLToPath(import.meta.url)),"../..");
function git(args){return execFileSync("git",["-C",root,...args],{maxBuffer:16*1024*1024});}
function option(args,name){const i=args.indexOf(name);if(i<0||!args[i+1])throw Error("Missing "+name);return args[i+1];}
function sha(x){if(!/^[a-f0-9]{40}$/.test(x))throw Error("Expected full commit SHA");return x;}
try {
  const [command,...args]=process.argv.slice(2);
  let r;
  if(command==="self-test"){
    for(const [name,input,want] of cases){const got=evaluate(input).code;if(got!==want)throw Error(name+": "+got+" != "+want);}
    console.log(JSON.stringify({result:"PASS",tests:cases.length,scope:"pure policy regression; not business acceptance"},null,2));
  }else{
    if(command==="status"){
      const index="Noema/docs/01_business-understanding/index.md";
      const source=readFileSync(resolve(root,index),"utf8");
      if(!source.includes("阶段接续与准入纠偏（2026-12-02）"))throw Error("Authoritative incident record missing");
      r={...evaluate({kind:"action",action:"status"}),head:git(["rev-parse","HEAD"]).toString().trim(),branch:git(["rev-parse","--abbrev-ref","HEAD"]).toString().trim(),worktreeChanges:git(["status","--porcelain"]).toString(),openGate:true,evidence:index,next:"核对角色、任务、流程、痛点与系统辅助；未闭环不推进依赖阶段"};
    }else if(command==="check"){
      r=evaluate({kind:"action",action:option(args,"--action")});
    }else if(command==="diff"){
      const base=sha(option(args,"--base")),head=sha(option(args,"--head"));
      const paths=git(["diff","--name-only","-z","--no-renames",base+"..."+head,"--"]).toString("utf8").split("\0").filter(Boolean);
      r=evaluate({kind:"paths",paths});
    }else throw Error("Use status | check --action ACTION | diff --base SHA --head SHA | self-test");
    console.log(JSON.stringify(r,null,2));process.exitCode=r.code;
  }
}catch(e){console.error(JSON.stringify({result:"REVIEW_REQUIRED",reason:String(e.message)}));process.exitCode=2;}
