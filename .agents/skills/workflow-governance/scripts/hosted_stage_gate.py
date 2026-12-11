#!/usr/bin/env python3
"""Versioned hosted stage policy and independently approved transitions.

Run only from a protected baseline. Approval is a digest installed by an
independent deployment authority outside the repository; not a PR comment,
candidate status label or agent-generated receipt. No candidate code executes.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import hmac
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

S = importlib.util.spec_from_file_location("fde_repository_gate", Path(__file__).with_name("repository_gate.py"))
R = importlib.util.module_from_spec(S)
S.loader.exec_module(R)
G = R.G
STATE = ".github/fde-stage-state.json"
MAX_STATE = 2 * 1024 * 1024

def require(condition, message):
    if not condition:
        raise ValueError(message)

def canonical_json(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")

def approval_digest(project, base, head):
    return hashlib.sha256(canonical_json({"protocol":"fde-stage-transition-v1","project_id":project,
        "base":base,"head":head,"ruleset":G.ruleset_fingerprint()})).hexdigest()

def read_state(repo, commit):
    entries = R.tree_entries(repo, commit)
    mode, kind, oid = entries.get(STATE, ("","",""))
    require(mode == "100644" and kind == "blob", "protected stage state missing or not a regular data file")
    require(int(R.git(repo,"cat-file","-s",oid)) <= MAX_STATE, "stage state too large")
    with tempfile.TemporaryDirectory(prefix="fde-state-") as tmp:
        p=Path(tmp)/"state.json"
        p.write_bytes(R.git(repo,"cat-file","blob",oid))
        return G.read_json(p)

def route_map(policy):
    return {root:(route["kind"],tuple(route["objectives"]))
            for route in policy["routes"] for root in route["roots"]}

def validate_state(repo, project, state, tmp):
    require(isinstance(state,dict) and set(state)=={"schema","project_id","policy","topology","plan","completed","ruleset"},
            "invalid immutable stage state")
    require(type(state["schema"]) is int and state["schema"]==1 and state["project_id"]==project,
            "stage state identity mismatch")
    policy=tmp/"policy.json"
    policy.write_bytes(canonical_json(state["policy"]))
    cfg,_=R.read_policy(repo,policy,project)
    require(cfg["protected_ref"]=="refs/heads/main","unexpected protected ref")
    routes=route_map(cfg)
    topo=state["topology"]
    require(isinstance(topo,dict) and set(topo)<=set(routes),"topology must map existing exact roots")
    defs={}
    for root,obj in topo.items():
        require(isinstance(obj,dict) and set(obj)=={"id","stage","depends_on"},"invalid objective mapping")
        ident=obj["id"]
        require(isinstance(ident,str) and R.IDENT.fullmatch(ident) and obj["stage"] in G.STAGE_CRITERIA,
                "invalid mapped objective")
        deps=obj["depends_on"]
        require(isinstance(deps,list) and all(isinstance(x,str) and R.IDENT.fullmatch(x) for x in deps)
                and len(set(deps))==len(deps),"invalid mapped dependencies")
        require(ident not in defs or defs[ident]==obj,"inconsistent mapped objective")
        defs[ident]=obj
    for ident,obj in defs.items():
        require(set(obj["depends_on"])<=defs.keys() and ident not in obj["depends_on"],"unknown mapped dependency")
    graph={k:set(v["depends_on"]) for k,v in defs.items()}
    for ident in graph:
        require(not any(ident in G.closure(graph,{d}) for d in graph[ident]),"cyclic mapped dependencies")
    completed=state["completed"]
    require(isinstance(completed,list) and all(isinstance(x,str) and x in defs for x in completed)
            and len(set(completed))==len(completed),"invalid completed inventory")
    complete=set(completed)
    entries=set()
    for root,(kind,objectives) in routes.items():
        if kind=="stage-required":
            require(root in topo and objectives==(topo[root]["id"],),"stage route does not match trusted topology")
            ident=objectives[0]
            require(ident not in complete and G.closure(graph,{ident})-{ident}<=complete,
                    "stage route lacks independently completed prerequisites")
            entries.add(ident)
        if root in topo and topo[root]["id"] in complete:
            require(kind=="deny","completed objective paths must be frozen")
        if kind=="authorized-current" and root in topo:
            require(not graph[topo[root]["id"]],"dependent objective cannot use unconditional current route")
    plan=state["plan"]
    if not complete and not entries:
        require(plan is None and state["ruleset"] is None,"initial state must not claim review")
        return policy,None,complete,entries,set()
    require(state["ruleset"]==G.ruleset_fingerprint(),"reviewed ruleset changed")
    require(isinstance(plan,dict),"reviewed plan missing")
    pp=tmp/"stage-plan.json"
    pp.write_bytes(canonical_json(plan))
    data,nodes,actual=G.stage_graph(tmp,"stage-plan.json")
    require(set(nodes)==set(defs),"stage plan inventory differs from approved topology")
    for ident,node in nodes.items():
        require(node["stage"]==defs[ident]["stage"] and node["depends_on"]==defs[ident]["depends_on"],
                "stage plan changed objective or dependencies")
    evidence={data["scope"]["path"]}
    for ident in complete:
        obj=nodes[ident]
        evidence.update(x["path"] for x in obj["sources"])
        evidence.update(x["evidence"]["path"] for x in obj["criteria"].values())
    return policy,pp,complete,entries,evidence

def check_transition(old,new):
    require(old["topology"]==new["topology"],"topology changes require separate control-plane review")
    require(old["policy"]["protected_paths"]==new["policy"]["protected_paths"],"cannot change protected paths")
    a,b=route_map(old["policy"]),route_map(new["policy"])
    require(a.keys()==b.keys(),"cannot change root inventory")
    before,after=set(old["completed"]),set(new["completed"])
    require(before<after,"transition must add completed evidence")
    active={obj["id"] for root,obj in old["topology"].items() if a[root][0] in {"authorized-current","stage-required"}}
    require(after-before<=active,"cannot complete inactive objective")
    opened=[]
    for root,(kind,objs) in a.items():
        nxt,targets=b[root]
        if (kind,objs)==(nxt,targets):
            continue
        if kind in {"authorized-current","stage-required"} and nxt=="deny":
            require(root in old["topology"] and old["topology"][root]["id"] in after-before,
                    "only newly completed objective may be frozen")
        elif kind=="deny" and nxt=="stage-required":
            require(root in old["topology"] and targets==(old["topology"][root]["id"],)
                    and old["topology"][root]["depends_on"],
                    "opening outside approved route mapping")
            opened.append(root)
        else:
            raise ValueError("unapproved route change: "+root)
    require(opened or all(route_map(new["policy"])[root][0]=="deny" for root in new["topology"]),
            "transition must open an eligible next objective or close the final mapped objectives")

def prepare_transition(repo, project, base, complete_ids, plan):
    """Build a state-only candidate from actual protected topology and evidence.

    Predeclare stage routes during independent policy setup; completing a stage
    then opens its newly eligible successors in the SAME candidate. This is
    never an approval or trusted execution gate. Existing evaluate() independently
    verifies the final committed candidate and native authorization.
    """
    repo=Path(repo).resolve()
    R.digest_sha(base)
    require(R.git(repo,"rev-parse","refs/heads/main").decode().strip()==base,
            "stale protected base")
    old=read_state(repo,base)
    require(isinstance(complete_ids,list) and complete_ids
            and all(isinstance(x,str) for x in complete_ids)
            and len(set(complete_ids))==len(complete_ids),"exact newly completed objectives required")
    with tempfile.TemporaryDirectory(prefix="fde-prepare-transition-") as directory:
        tmp=Path(directory)
        old_dir=tmp/"old";old_dir.mkdir()
        _,op,before,oe,_=validate_state(repo,project,old,old_dir)
        structural_reports(repo,base,project,op,before,oe)
        new=copy.deepcopy(old)
        topo=old["topology"]
        graph={obj["id"]:set(obj["depends_on"]) for obj in topo.values()}
        kinds=route_map(old["policy"])
        active={obj["id"] for root,obj in topo.items()
                if kinds[root][0] in {"authorized-current","stage-required"}}
        added=set(complete_ids)
        require(added<=active and not added&before,"cannot complete inactive or completed objective")
        after=before|added
        new["completed"]=old["completed"]+complete_ids
        new["plan"]=copy.deepcopy(plan)
        new["ruleset"]=G.ruleset_fingerprint()
        if before:
            require(old["plan"]["scope"]==plan["scope"],"reviewed scope changed")
            prior={x["id"]:x for x in old["plan"]["objectives"]}
            later={x["id"]:x for x in plan["objectives"]}
            require(all(prior[i]==later[i] for i in before),"previous completed evidence changed")
        opened=[]
        for route in new["policy"]["routes"]:
            decisions=[]
            for root in route["roots"]:
                obj=topo.get(root)
                kind,targets=kinds[root]
                if obj is not None:
                    ident=obj["id"]
                    deps=G.closure(graph,{ident})-{ident}
                    if ident in added:
                        kind,targets="deny",()
                    elif (kind=="deny" and ident not in after and deps and deps<=after
                          and not deps<=before):
                        kind,targets="stage-required",(ident,)
                        opened.append(root)
                decisions.append((kind,targets))
            require(len(set(decisions))==1,
                    "mixed route roots require independent policy adjustment; cannot widen scope")
            route["kind"],targets=decisions[0]
            route["objectives"]=list(targets)
        new_dir=tmp/"new";new_dir.mkdir()
        _,np,nc,ne,_=validate_state(repo,project,new,new_dir)
        check_transition(old,new)
        reports=structural_reports(repo,base,project,np,nc,ne)
        require(R.git(repo,"rev-parse","refs/heads/main").decode().strip()==base,
                "protected base changed during preparation")
        return {"status":"CANDIDATE","project_id":project,"base":base,"state":new,
                "newly_completed":complete_ids,"newly_opened_roots":sorted(opened),
                "stage_checks":{operation+":"+ident:report["status"] for (operation,ident),report in reports.items()},
                "requires_independent_approval":True,"grants_authority":False}


def structural_reports(repo,base,project,plan,completed,entries):
    reports={}
    if plan is None:
        return reports
    for op,ids in (("complete",completed),("enter",entries)):
        for ident in sorted(ids):
            r=R.stage_on_base(repo,base,[],ident,plan,None,None,project,operation=op)
            require(r["status"]=="REVIEW_REQUIRED" and not r["errors"],
                    "stage evidence blocked: "+ident+":"+op+": "+"; ".join(r["errors"]))
            reports[(op,ident)]=r
    return reports

def attest(repo,base,project,plan,reports,tmp):
    """Ephemeral transport of a previously independent, immutable state approval.
    Not a new review. No private key, token or receipt is taken from candidate.
    """
    receipts=tmp/"receipts"
    receipts.mkdir()
    key=tmp/"key"
    signers=tmp/"signers"
    subprocess.run(["ssh-keygen","-q","-t","ed25519","-N","","-f",str(key)],
                   check=True,capture_output=True,timeout=15)
    signers.write_text(G.PRINCIPAL+" "+Path(str(key)+".pub").read_text(encoding="utf-8"),encoding="utf-8")
    scope=G.read_json(plan)["scope"]
    for (op,ident),r in reports.items():
        proof=receipts/("stage-"+op+"-"+ident+".json")
        doc={k:r[k] for k in ("ruleset","action","features","inputs","map_scope")}
        doc.update(schema=1,project_id=project,artifact_kind="formal",
                   evidence={k:{"actor":"Independent deployment authority; immutable approved baseline state",
                                "result":"pass",**scope} for k in r["review_required"]})
        proof.write_bytes(canonical_json(doc))
        subprocess.run(["ssh-keygen","-Y","sign","-f",str(key),"-n",G.NAMESPACE,str(proof)],
                       check=True,capture_output=True,timeout=15)
        result=R.stage_on_base(repo,base,[],ident,plan,receipts,signers,project,operation=op)
        require(result["status"]=="PASS","approved stage attestation failed verification")
    return receipts,signers

def verify_transition_receipts(repo, base, project, plan, reports, receipt_dir, signers, forbidden):
    """Reuse independently issued exact evidence receipts, never candidate assertions."""
    if receipt_dir is None and signers is None:
        return False
    require(receipt_dir is not None and signers is not None, "incomplete external review configuration")
    directory=R.outside(receipt_dir,forbidden)
    trust=R.outside(signers,forbidden)
    require(directory.is_dir() and trust.is_file(),"invalid external review configuration")
    for op,ident in reports:
        proof=directory/("stage-"+op+"-"+ident+".json")
        sig=Path(str(proof)+".sig")
        if not proof.is_file() or not sig.is_file():
            return False
        R.outside(proof,forbidden); R.outside(sig,forbidden)
        # A receipt may not depend on additional evidence which the approved
        # plan will not preserve and revalidate after this transition.
        doc=G.read_json(proof)
        if not isinstance(doc.get("evidence"),dict) or any(
                not isinstance(record,dict) or record.get("path") not in reports[(op,ident)]["inputs"]
                or record.get("path")==R.PLAN_NAME for record in doc["evidence"].values()):
            return False
        result=R.stage_on_base(repo,base,[],ident,plan,directory,trust,project,operation=op)
        if result["status"]!="PASS":
            return False
    return bool(reports)

def unchanged_route_authority(old,new):
    def metadata(state):
        return {r["id"]:(r["roots"],r["basis"]) for r in state["policy"]["routes"]}
    return metadata(old)==metadata(new)

def trusted_skill_sync(repo,base,head,changes,evidence,policy,approved_tree):
    """An opt-in, deployment-pinned entire tree, not a candidate-selected version."""
    if not approved_tree:
        return False
    R.digest_sha(approved_tree)
    if not changes or any(not R.within(c["path"],".agents/skills") for c in changes):
        return False
    if any(c["old_mode"] not in R.REGULAR or c["new_mode"] not in R.REGULAR
           or c["path"] in evidence
           or any(R.within(c["path"].casefold(),p.casefold()) for p in policy["protected_paths"])
           for c in changes):
        return False
    if any(c["commit"]!=head for c in changes) or R.git(repo,"rev-parse",head+"^").decode().strip()!=base:
        return False
    tree=R.git(repo,"rev-parse",head+":.agents/skills").decode().strip()
    if tree!=approved_tree or R.git(repo,"cat-file","-t",tree).strip()!=b"tree":
        return False
    entries=R.tree_entries(repo,head)
    return all(mode in {"100644","100755"} and kind=="blob"
               for name,(mode,kind,oid) in entries.items() if R.within(name,".agents/skills"))

def _evaluate(repo,project,base,head,approval="",*,trusted_skill_tree=None,
             transition_receipt_dir=None,transition_allowed_signers=None):
    report={"status":"BLOCKED","project_id":project,"base":base,"head":head,"errors":[],
            "kind":"ordinary","changes":[],"stage_checks":{}}
    try:
        repo=Path(repo).resolve()
        R.digest_sha(base);R.digest_sha(head)
        require(R.git(repo,"rev-parse","refs/heads/main").decode().strip()==base,"stale protected base")
        R.git(repo,"merge-base","--is-ancestor",base,head)
        changes=R.history_changes(repo,base,head)
        report["changes"]=changes
        old=read_state(repo,base)
        with tempfile.TemporaryDirectory(prefix="fde-hosted-") as directory:
            tmp=Path(directory)
            old_dir=tmp/"old";old_dir.mkdir()
            policy,plan,completed,entries,evidence=validate_state(repo,project,old,old_dir)
            old_reports=structural_reports(repo,base,project,plan,completed,entries)
            if any(c["path"]==STATE for c in changes):
                report["kind"]="transition"
                require(len(changes)==1 and changes[0]["path"]==STATE and changes[0]["status"]=="M"
                        and changes[0]["old_mode"]==changes[0]["new_mode"]=="100644"
                        and changes[0]["commit"]==head,"transition must be one state-file-only commit")
                # Empty extra commits cannot share a one-time control approval.
                require(R.git(repo,"rev-parse",head+"^").decode().strip()==base,"transition must directly follow base")
                new=read_state(repo,head)
                new_dir=tmp/"new";new_dir.mkdir()
                _,np,nc,ne,_=validate_state(repo,project,new,new_dir)
                check_transition(old,new)
                nr=structural_reports(repo,base,project,np,nc,ne)
                # Existing completion evidence cannot be silently rewritten in a later plan.
                if completed:
                    op=old["plan"]
                    require(op["scope"]==new["plan"]["scope"],"reviewed scope changed; separate control review required")
                    prior={x["id"]:x for x in op["objectives"]}
                    later={x["id"]:x for x in new["plan"]["objectives"]}
                    require(all(prior[i]==later[i] for i in completed),"previous completed evidence changed")
                report["stage_checks"]={op+":"+i:r["status"] for (op,i),r in nr.items()}
                expected=approval_digest(project,base,head)
                report["approval_digest"]=expected
                forbidden={repo,Path(R.git(repo,"rev-parse","--absolute-git-dir").decode().strip()).resolve()}
                report["route_authority_unchanged"]=unchanged_route_authority(old,new)
                report["review_requests"]=[{k:r[k] for k in ("action","ruleset","features","inputs","map_scope","review_required")}
                                           for r in nr.values()]
                # Evidence receipts bind reviewed inputs, not this Git candidate.
                # Keep exact deployment authorization mandatory before reusing them.
                if not isinstance(approval,str) or not hmac.compare_digest(expected,approval):
                    report["status"]="REVIEW_REQUIRED"
                    report["errors"].append("independent deployment approval of exact transition required")
                    return report
                if report["route_authority_unchanged"] and verify_transition_receipts(
                        repo,base,project,np,nr,transition_receipt_dir,transition_allowed_signers,forbidden):
                    report["stage_checks"]={op+":"+i:"PASS" for op,i in nr}
                    report["approval_source"]="independent_signed_evidence"
                    report["status"]="PASS"
                    return report
                attest(repo,base,project,np,nr,new_dir)
                report["stage_checks"]={op+":"+i:"PASS" for op,i in nr}
                report["approval_source"]="exact_independent_approval"
                report["status"]="PASS"
                return report
            require(not (set(c["path"] for c in changes)&evidence),"candidate changes frozen completion evidence")
            reviewed_paths=evidence | {p for r in old_reports.values() for p in r["inputs"] if p!=R.PLAN_NAME}
            if trusted_skill_sync(repo,base,head,changes,reviewed_paths,old["policy"],trusted_skill_tree):
                if plan is not None:
                    attest(repo,base,project,plan,old_reports,old_dir)
                report.update(status="PASS",kind="trusted-skill-sync",
                              approved_stage_checks={op+":"+i:"PASS" for op,i in old_reports},
                              approval_source="deployment_pinned_tree")
                return report
            receipts=signers=None
            if plan is not None:
                receipts,signers=attest(repo,base,project,plan,old_reports,old_dir)
            # Existing central gate still makes the actual route decision.
            result=R.check(repo,policy,project,base,head,plan,receipts,signers)
            result["kind"]="ordinary"
            result["approved_stage_checks"]={op+":"+i:"PASS" for op,i in old_reports}
            return result
    except (OSError,ValueError,KeyError,TypeError,AttributeError,UnicodeError,subprocess.SubprocessError) as exc:
        report["errors"].append(str(exc))
        return report

def evaluate(repo,project,base,head,approval="",*,trusted_skill_tree=None,
             transition_receipt_dir=None,transition_allowed_signers=None):
    """Report actual admission risk and required action, not candidate claims."""
    result=_evaluate(repo,project,base,head,approval,trusted_skill_tree=trusted_skill_tree,
                     transition_receipt_dir=transition_receipt_dir,
                     transition_allowed_signers=transition_allowed_signers)
    status=result["status"]
    source=result.get("approval_source")
    kind=result.get("kind")
    if status=="PASS" and kind=="ordinary":
        risk="L1" if result.get("stage_checks") else "L0"
        action="none"
    elif status=="PASS" and source in {"independent_signed_evidence","deployment_pinned_tree"}:
        risk="L1"
        action="none"
    elif status=="PASS" and source=="exact_independent_approval":
        risk="L1" if result.get("route_authority_unchanged") else "L3"
        action="none"
    elif status=="REVIEW_REQUIRED":
        risk=("L1" if result.get("route_authority_unchanged") else "L3") if kind=="transition" else "UNCLASSIFIED"
        action="independent_review"
    else:
        risk="L3" if kind=="transition" or any(R.protected(c["path"]) for c in result.get("changes",[])) else "UNCLASSIFIED"
        action="resolve_blocker"
    result["admission"]={"risk":risk,"next_action":action,
                         "independent_review_reused":source=="independent_signed_evidence",
                         "manual_approval_required":action=="independent_review"}
    return result

def main():
    import os
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--project-id",required=True)
    p.add_argument("--base",required=True)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--head")
    mode.add_argument("--prepare-plan",type=Path,help="read-only candidate builder from actual stage-plan JSON")
    p.add_argument("--complete",action="append",default=[],help="newly completed objective ID for --prepare-plan")
    p.add_argument("--trusted-skill-tree")
    p.add_argument("--transition-receipt-dir",type=Path)
    p.add_argument("--transition-allowed-signers",type=Path)
    a=p.parse_args()
    if a.prepare_plan is not None:
        try:
            r=prepare_transition(a.repo,a.project_id,a.base,a.complete,G.read_json(a.prepare_plan))
            print(json.dumps(r,ensure_ascii=False,indent=2))
            return 0
        except (OSError,ValueError,KeyError,TypeError,AttributeError,UnicodeError,subprocess.SubprocessError) as exc:
            print(json.dumps({"status":"BLOCKED","errors":[str(exc)],"grants_authority":False},ensure_ascii=False,indent=2))
            return 1
    if a.complete:
        p.error("--complete requires --prepare-plan")
    r=evaluate(a.repo,a.project_id,a.base,a.head,os.environ.get("FDE_TRANSITION_APPROVAL",""),
               trusted_skill_tree=a.trusted_skill_tree,transition_receipt_dir=a.transition_receipt_dir,
               transition_allowed_signers=a.transition_allowed_signers)
    print(json.dumps(r,ensure_ascii=False,indent=2))
    return G.EXIT[r["status"]]

if __name__=="__main__":
    sys.exit(main())
