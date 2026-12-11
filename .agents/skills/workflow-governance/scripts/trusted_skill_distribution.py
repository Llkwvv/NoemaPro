"""Deployment-only resolution of preauthorized routine central Skill updates.

The caller must use an authenticated, independently maintained central clone
and provider run response. Never run from a candidate checkout or allow a
candidate to supply policy, provider response or refs. This produces a pin,
not a merge permission or semantic review.
"""
from __future__ import annotations
import argparse
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

S=importlib.util.spec_from_file_location("fde_repository_gate",Path(__file__).with_name("repository_gate.py"))
R=importlib.util.module_from_spec(S)
S.loader.exec_module(R)

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def repository_boundary(repo):
    repo=Path(repo).resolve(strict=True)
    return {repo,Path(R.git(repo,"rev-parse","--absolute-git-dir").decode().strip()).resolve()}

def resolve(central,project,policy_path,run_path,project_id,project_base,installed_commit,target):
    result={"status":"BLOCKED","project_id":project_id,"base":project_base,
            "central_commit":target,"trusted_skill_tree":None,"errors":[]}
    try:
        project=Path(project).resolve(strict=True)
        central=R.outside(central,repository_boundary(project))
        require(not any(p.is_relative_to(central) for p in repository_boundary(project)),
                "central clone and project must be independent")
        forbidden=repository_boundary(project)|repository_boundary(central)
        policy=R.G.read_json(R.outside(policy_path,forbidden))
        run=R.G.read_json(R.outside(run_path,forbidden))
        require(isinstance(policy,dict) and set(policy)=={"schema","project_id","central_repository",
                "workflow_id","anchor_commit","allowed_files"} and type(policy["schema"]) is int
                and policy["schema"]==1 and policy["project_id"]==project_id,
                "invalid external distribution policy")
        require(isinstance(policy["central_repository"],str) and policy["central_repository"].count("/")==1
                and type(policy["workflow_id"]) is int and policy["workflow_id"]>0,
                "invalid trusted central identity")
        anchor=R.digest_sha(policy["anchor_commit"])
        for sha in (project_base,installed_commit,target):
            R.digest_sha(sha)
        require(R.git(project,"rev-parse","refs/heads/main").decode().strip()==project_base,
                "stale project main")
        require(R.git(central,"rev-parse","refs/heads/main").decode().strip()==target,
                "central main not the authenticated current snapshot")
        require(run.get("repository",{}).get("full_name")==policy["central_repository"]
                and run.get("workflow_id")==policy["workflow_id"]
                and run.get("path")==".github/workflows/validate.yml"
                and run.get("event")=="push" and run.get("head_branch")=="main"
                and run.get("head_sha")==target and run.get("status")=="completed"
                and run.get("conclusion")=="success" and type(run.get("id")) is int and run["id"]>0,
                "central exact push CI not verified")
        R.git(central,"merge-base","--is-ancestor",anchor,installed_commit)
        R.git(central,"merge-base","--is-ancestor",installed_commit,target)
        def tree(repo,commit,path):
            oid=R.git(repo,"rev-parse",commit+":"+path).decode().strip()
            require(R.git(repo,"cat-file","-t",oid).strip()==b"tree","expected complete Skill tree")
            return oid
        require(tree(project,project_base,".agents/skills")==tree(central,installed_commit,"skills"),
                "installed Skill tree does not match trusted central history")
        allowed=policy["allowed_files"]
        require(isinstance(allowed,list) and len(set(allowed))==len(allowed),
                "explicit unique ordinary file allowlist required")
        for path in allowed:
            R.canonical(path)
            parts=path.split("/")
            require(len(parts)>=3 and parts[0]=="skills" and path.endswith(".md")
                    and parts[1] not in {"workflow-governance","build-fde-project"}
                    and not R.protected(path) and "scripts" not in parts,
                    "control or executable path cannot be automatically preauthorized: "+path)
        # Compare against the independently approved anchor, not a mutable
        # candidate version. Only already-existing ordinary files may change.
        changes=R.changed_paths(central,anchor,target)
        control=[c["path"] for c in changes if not (
            c["path"] in allowed and c["status"]=="M"
            and c["old_mode"]==c["new_mode"]=="100644") and c["path"] not in {"VERSION","CHANGELOG.md"}]
        # VERSION/CHANGELOG are non-distributed metadata; mode changes remain denied.
        control.extend(c["path"] for c in changes if c["path"] in {"VERSION","CHANGELOG.md"}
                       and (c["status"]!="M" or c["old_mode"]!="100644" or c["new_mode"]!="100644"))
        if control:
            result.update(status="REVIEW_REQUIRED",errors=["independent distribution authorization required"],
                          review_paths=sorted(set(control)))
            return result
        target_tree=tree(central,target,"skills")
        entries=R.tree_entries(central,target)
        require(all(mode in {"100644","100755"} and kind=="blob"
                    for path,(mode,kind,oid) in entries.items() if R.within(path,"skills")),
                "nonregular central Skill tree")
        result.update(status="ELIGIBLE",trusted_skill_tree=target_tree,
                      central_run_id=run["id"],anchor_commit=anchor,
                      guarantee="pin eligibility only; candidate gate and merge authority still required")
        return result
    except (OSError,ValueError,KeyError,TypeError,AttributeError,UnicodeError,subprocess.SubprocessError) as exc:
        result["errors"].append(str(exc))
        return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("central","project","policy","run"):
        p.add_argument("--"+name,required=True,type=Path)
    for name in ("project-id","project-base","installed-commit","target"):
        p.add_argument("--"+name,required=True)
    a=p.parse_args()
    result=resolve(a.central,a.project,a.policy,a.run,a.project_id,a.project_base,a.installed_commit,a.target)
    print(json.dumps(result,ensure_ascii=True,indent=2))
    return {"ELIGIBLE":0,"BLOCKED":1,"REVIEW_REQUIRED":2}[result["status"]]

if __name__=="__main__":
    sys.exit(main())
