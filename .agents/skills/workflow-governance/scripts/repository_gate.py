#!/usr/bin/env python3
"""Trusted, fail-closed Git admission boundary. Never run candidate code."""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile
import unicodedata

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("fde_trusted_guard", HERE / "guard.py")
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)
SHA = re.compile(r"[a-f0-9]{40}\Z")
REF = re.compile(r"refs/heads/[A-Za-z0-9][A-Za-z0-9._/-]*\Z")
IDENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}\Z")
REGULAR = {"000000", "100644", "100755"}
PLAN_NAME = "__fde_trusted_stage_plan.json"
LIMIT = 16 * 1024 * 1024

def git(repo, *args):
    # Preserve Git quarantine/object environment for receive hooks; trust caller/repo configuration.
    return subprocess.check_output(["git", "-C", str(repo), *args], timeout=60,
                                   stderr=subprocess.PIPE, env={**os.environ, "GIT_OPTIONAL_LOCKS":"0", "GIT_NO_REPLACE_OBJECTS":"1"})

def digest_sha(value):
    if not isinstance(value, str) or not SHA.fullmatch(value) or value == "0"*40:
        raise ValueError("full nonzero commit SHA required")
    return value

def canonical(name):
    if (not isinstance(name, str) or not name or "\\" in name or ":" in name
            or any(ord(c) < 32 or ord(c) == 127 for c in name)
            or unicodedata.normalize("NFC", name) != name):
        raise ValueError("noncanonical repository path: " + repr(name))
    p = PurePosixPath(name)
    if p.is_absolute() or p.as_posix() != name or any(x in {".",".."} or x.casefold() == ".git" for x in p.parts):
        raise ValueError("unsafe repository path: " + repr(name))
    if any(x.endswith((" ", ".")) for x in p.parts):
        raise ValueError("ambiguous repository path: " + repr(name))
    return name

def within(name, prefix):
    return name == prefix or name.startswith(prefix + "/")

def protected(name):
    parts = name.casefold().split("/")
    return any(p in {".github", ".agents", ".codex", ".gitmodules", ".gitattributes",
                     "agents.md", "agents.override.md", "claude.md", "codeowners",
                     "repository_gate.py", "guard.py", PLAN_NAME.casefold()} for p in parts)

def outside(path, forbidden):
    raw = Path(path)
    if not raw.is_absolute():
        raise ValueError("trusted paths must be absolute")
    p = raw.resolve(strict=True)
    if any(p == f or p.is_relative_to(f) for f in forbidden):
        raise ValueError("trusted configuration must be outside checked repository: " + str(p))
    return p

def read_policy(repo, policy_path, project_id):
    # This config is supplied by a protected runner/server, NEVER by the candidate.
    repo = Path(repo).resolve()
    gitdir = Path(git(repo, "rev-parse", "--absolute-git-dir").decode().strip()).resolve()
    forbidden = {repo, gitdir}
    if git(repo, "rev-parse", "--is-bare-repository").strip() != b"true":
        forbidden.add(Path(git(repo, "rev-parse", "--show-toplevel").decode().strip()).resolve())
    p = outside(policy_path, forbidden)
    data = G.read_json(p)
    if (not isinstance(data, dict) or data.get("schema") != 1
            or data.get("project_id") != project_id or not project_id
            or set(data) != {"schema","project_id","protected_ref","routes","protected_paths"}):
        raise ValueError("invalid trusted policy or project identity")
    ref = data["protected_ref"]
    if not isinstance(ref, str) or not REF.fullmatch(ref):
        raise ValueError("invalid protected ref")
    git(repo, "check-ref-format", ref)
    if not isinstance(data["protected_paths"], list) or not isinstance(data["routes"], list) or not data["routes"]:
        raise ValueError("explicit protected paths and routes required")
    data["protected_paths"] = [canonical(p) for p in data["protected_paths"]]
    roots = []
    ids = set()
    for route in data["routes"]:
        if not isinstance(route, dict) or set(route) != {"id","roots","kind","basis","objectives"}:
            raise ValueError("invalid trusted route")
        identity = route["id"]
        if not isinstance(identity,str) or not IDENT.fullmatch(identity) or identity in ids:
            raise ValueError("invalid or duplicate route")
        ids.add(identity)
        if not isinstance(route["basis"],str) or not route["basis"].strip():
            raise ValueError("route must have actual authority basis")
        if route["kind"] not in {"authorized-current","stage-required","deny"}:
            raise ValueError("unknown route kind")
        objs = route["objectives"]
        if not isinstance(objs,list) or any(not isinstance(x,str) or not IDENT.fullmatch(x) for x in objs) or len(set(objs)) != len(objs):
            raise ValueError("invalid objective IDs")
        if (route["kind"] == "stage-required") != bool(objs):
            raise ValueError("stage-required routes need explicit objectives; other routes cannot imply completion")
        if not isinstance(route["roots"],list) or not route["roots"]:
            raise ValueError("empty route roots")
        for root in route["roots"]:
            root = canonical(root)
            if protected(root):
                raise ValueError("protected control path cannot be opened by route")
            key = root.casefold()
            if any(within(key, x) or within(x, key) for x in roots):
                raise ValueError("ambiguous overlapping route roots: " + root)
            roots.append(key)
    return data, forbidden

def changed_paths(repo, base, head):
    raw = git(repo, "diff", "--raw", "-z", "--no-renames", "--no-ext-diff", "--no-textconv",
              "--ignore-submodules=none", "--abbrev=40", base, head, "--")
    if len(raw) > LIMIT:
        raise ValueError("diff exceeds review limit")
    items = raw.split(b"\0")
    if items.pop() != b"" or len(items) % 2:
        raise ValueError("unexpected Git diff encoding")
    changes = []
    for i in range(0,len(items),2):
        meta = items[i].decode("ascii").split()
        path = canonical(items[i+1].decode("utf-8",errors="strict"))
        if len(meta) != 5 or not meta[0].startswith(":") or meta[-1] not in {"A","M","D","T"}:
            raise ValueError("unexpected Git diff status")
        oldmode,newmode = meta[0][1:],meta[1]
        changes.append({"path":path,"old_mode":oldmode,"new_mode":newmode,"status":meta[-1]})
    return changes

def history_changes(repo, base, head):
    # Protect every newly reachable commit, not just the final net tree.
    # Require linear candidates from current base; draft branches may freely merge/rebase.
    raw=git(repo,"rev-list","--reverse","--parents",base+".."+head)
    if len(raw)>LIMIT:
        raise ValueError("commit history exceeds review limit")
    previous=base
    changes=[]
    for line in raw.decode("ascii").splitlines():
        parts=line.split()
        if len(parts)!=2 or parts[1]!=previous:
            raise ValueError("protected update must be linear from current base; rebase or squash draft first")
        commit=digest_sha(parts[0])
        changes.extend({**c,"commit":commit} for c in changed_paths(repo,previous,commit))
        if len(changes)>100000:
            raise ValueError("change count exceeds review limit")
        previous=commit
    if previous!=head:
        raise ValueError("history does not terminate at candidate head")
    return changes

def tree_entries(repo, base):
    raw = git(repo, "ls-tree", "-r", "-z", "--full-tree", base)
    if len(raw)>LIMIT:
        raise ValueError("tree exceeds review limit")
    entries = {}
    for item in raw.split(b"\0"):
        if not item:
            continue
        meta,path=item.split(b"\t",1)
        mode,kind,oid=meta.decode("ascii").split()
        entries[path.decode("utf-8",errors="strict")] = (mode,kind,oid)
    return entries

def restore_file(repo, entries, target, name):
    canonical(name)
    if name == PLAN_NAME:
        raise ValueError("reserved stage plan path")
    mode,kind,oid = entries.get(name,("","",""))
    if mode not in {"100644","100755"} or kind != "blob" or not SHA.fullmatch(oid):
        raise ValueError("evidence must be regular file in trusted base: " + name)
    size = int(git(repo,"cat-file","-s",oid))
    if size > LIMIT:
        raise ValueError("evidence file exceeds review limit: " + name)
    p=target.joinpath(*PurePosixPath(name).parts)
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(git(repo,"cat-file","blob",oid))

def stage_on_base(repo, base, changed, objective, plan_file, receipt_dir, signers, project_id, operation="enter"):
    """Evaluate only baseline evidence with externally fixed scope, not candidate labels."""
    with tempfile.TemporaryDirectory(prefix="fde-base-evidence-") as tmp:
        root=Path(tmp).resolve()
        raw=plan_file.read_bytes()
        if len(raw)>LIMIT:
            raise ValueError("trusted stage plan exceeds review limit")
        (root/PLAN_NAME).write_bytes(raw)
        data,nodes,graph=G.stage_graph(root,PLAN_NAME)
        if objective not in nodes:
            raise ValueError("objective missing from trusted stage plan: " + objective)
        selected=G.closure(graph,{objective})
        names={data["scope"]["path"]}
        for identity in selected:
            obj=nodes[identity]
            names.update(x["path"] for x in obj["sources"])
            if obj.get("disposition") is not None:
                names.add(obj["disposition"]["basis"]["path"])
            if identity!=objective or operation=="complete":
                names.update(x["evidence"]["path"] for x in obj["criteria"].values())
        proof=receipt_dir/("stage-"+operation+"-"+objective+".json") if receipt_dir else None
        sig=Path(str(proof)+".sig") if proof else None
        if proof and proof.is_file():
            receipt=G.read_json(proof)
            names.update(x["path"] for x in receipt.get("evidence",{}).values())
        entries=tree_entries(repo,base)
        for name in sorted(names):
            restore_file(repo,entries,root,name)
        # Old upstream evidence cannot admit a simultaneous change to that same evidence.
        conflicts=sorted(set(changed)&names)
        if conflicts:
            return {"status":"BLOCKED","errors":["candidate changes prerequisite or authority evidence: "+", ".join(conflicts)]}
        return G.stage_check(root,PLAN_NAME,objective,operation,
                             proof if proof and proof.is_file() else None,
                             sig if sig and sig.is_file() else None,signers,project_id)

def check(repo, policy, project_id, base, head, plan=None, receipt_dir=None, allowed_signers=None):
    """Policy is deployment-owned; path routing is based on real Git changes."""
    repo=Path(repo).resolve()
    report={"status":"BLOCKED","project_id":project_id,"base":base,"head":head,
            "errors":[],"routes":{},"stage_checks":{},"changes":[],
            "guarantee":"repository admission only; does not grant authorization or certify business truth"}
    try:
        base,head=digest_sha(base),digest_sha(head)
        cfg,forbidden=read_policy(repo,policy,project_id)
        if git(repo,"rev-parse","--verify",cfg["protected_ref"]+"^{commit}").decode().strip()!=base:
            raise ValueError("base is not current protected ref; re-evaluate against current base")
        # No stale-base PRs, force updates, or unverified merge-base shortcuts.
        git(repo,"merge-base","--is-ancestor",base,head)
        if git(repo,"cat-file","-t",head).strip()!=b"commit":
            raise ValueError("head is not a commit")
        report["base_tree"]=git(repo,"rev-parse",base+"^{tree}").decode().strip()
        report["head_tree"]=git(repo,"rev-parse",head+"^{tree}").decode().strip()
        plan=outside(plan,forbidden) if plan else None
        receipt_dir=outside(receipt_dir,forbidden) if receipt_dir else None
        allowed_signers=outside(allowed_signers,forbidden) if allowed_signers else None
        changes=history_changes(repo,base,head)
        report["changes"]=changes
        objectives=set()
        for change in changes:
            path=change["path"]
            if (protected(path) or any(within(path.casefold(),p.casefold()) for p in cfg["protected_paths"])
                    or change["old_mode"] not in REGULAR or change["new_mode"] not in REGULAR):
                report["errors"].append("protected control, link or submodule change: "+path)
                continue
            routes=[r for r in cfg["routes"] if any(within(path,p) for p in r["roots"])]
            if len(routes)!=1 or routes[0]["kind"]=="deny":
                report["errors"].append("unmapped or denied change: "+path)
                continue
            route=routes[0]
            report["routes"].setdefault(route["id"],[]).append(path)
            objectives.update(route["objectives"])
        if report["errors"]:
            return report
        pending=False
        for objective in sorted(objectives):
            if not plan:
                report["stage_checks"][objective]={"status":"REVIEW_REQUIRED","errors":["trusted stage plan missing"]}
            else:
                report["stage_checks"][objective]=stage_on_base(repo,base,[c["path"] for c in changes],
                                                               objective,plan,receipt_dir,allowed_signers,project_id)
            state=report["stage_checks"][objective]["status"]
            if state=="BLOCKED":
                report["errors"].append("stage dependency blocked: "+objective)
            elif state!="PASS":
                pending=True
        if not report["errors"]:
            report["status"]="REVIEW_REQUIRED" if pending else "PASS"
        return report
    except (OSError,ValueError,KeyError,TypeError,AttributeError,UnicodeError,subprocess.SubprocessError) as exc:
        report["errors"].append(str(exc))
        return report

def receive(repo, policy, project_id, plan, receipt_dir, allowed_signers, lines):
    """Run in server-owned pre-receive; client --no-verify cannot skip this."""
    cfg,_=read_policy(repo,policy,project_id)
    reports=[]
    for line in lines:
        old,new,ref=line.strip().split()
        if ref==cfg["protected_ref"]:
            reports.append(check(repo,policy,project_id,old,new,plan,receipt_dir,allowed_signers))
        elif not ref.startswith("refs/heads/"):
            reports.append({"status":"BLOCKED","errors":["non-branch ref update requires separate authority: "+ref]})
    # Non-protected refs remain draft/experiment refs, not authoritative delivery.
    return {"status":"PASS" if all(r["status"]=="PASS" for r in reports) else "BLOCKED",
            "protected_updates":reports,"protected_ref":cfg["protected_ref"]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("check","pre-receive"))
    parser.add_argument("--repo",required=True,type=Path)
    parser.add_argument("--policy",required=True,type=Path)
    parser.add_argument("--project-id",required=True)
    parser.add_argument("--base")
    parser.add_argument("--head")
    parser.add_argument("--stage-plan",type=Path)
    parser.add_argument("--receipt-dir",type=Path)
    parser.add_argument("--allowed-signers",type=Path)
    a=parser.parse_args()
    try:
        r=(check(a.repo,a.policy,a.project_id,a.base,a.head,a.stage_plan,a.receipt_dir,a.allowed_signers)
           if a.command=="check" else
           receive(a.repo,a.policy,a.project_id,a.stage_plan,a.receipt_dir,a.allowed_signers,sys.stdin))
    except (OSError,ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError) as exc:
        r={"status":"BLOCKED","errors":[str(exc)]}
    print(json.dumps(r,ensure_ascii=False,indent=2))
    return G.EXIT[r["status"]]

if __name__=="__main__":
    sys.exit(main())
