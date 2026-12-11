#!/usr/bin/env python3
"""Trusted-main adapter for a dedicated, checks-write-only GitHub App.
Never run this script or its dependencies from a PR checkout with App credentials.
"""
from __future__ import annotations
import argparse
import base64
import hashlib
import json
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import urllib.request
import urllib.error

REPO = "Llkwvv/NoemaPro"
BRANCH = "main"
CHECK = "fde-governance/admission"
SHA = re.compile(r"[a-f0-9]{40}\Z")
ROOT = Path(__file__).resolve().parents[2]
GATE = ROOT / ".agents/skills/workflow-governance/scripts/hosted_stage_gate.py"
REVIEW_ENV = "fde-stage-review"
OWNER_ID = 59168726
WORKFLOW_ID = 439228001
NATIVE_SPEC = importlib.util.spec_from_file_location("native_stage_review", GATE.with_name("native_stage_review.py"))
NATIVE = importlib.util.module_from_spec(NATIVE_SPEC)
NATIVE_SPEC.loader.exec_module(NATIVE)

def git(*args):
    return subprocess.check_output(["git","-C",str(ROOT),*args],text=True,
        timeout=90,env={**os.environ,"GIT_NO_REPLACE_OBJECTS":"1","GIT_OPTIONAL_LOCKS":"0"}).strip()

def event_scope():
    if os.environ.get("GITHUB_EVENT_NAME") != "pull_request_target" or os.environ.get("GITHUB_REPOSITORY") != REPO:
        raise ValueError("unexpected event or repository")
    event=json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    pr=event["pull_request"]
    base,head=pr["base"]["sha"],pr["head"]["sha"]
    number=event["number"]
    if (pr["base"]["repo"]["full_name"] != REPO or pr["base"]["ref"] != BRANCH
            or type(number) is not int or number < 1 or not SHA.fullmatch(base) or not SHA.fullmatch(head)):
        raise ValueError("unexpected PR scope")
    return base,head,number

CONTROL_PATHS={
    ".github/scripts/trusted-fde-admission.py",
    ".github/scripts/owner-approve-control.py",
    ".github/scripts/test_native_admission.py",
    ".github/scripts/test_native_control_owner.py",
    ".github/workflows/trusted-fde-admission.yml",
    ".github/workflows/governance-candidate-preflight.yml",
    ".github/FDE-GOVERNANCE-SETUP.md",
}

def control_candidate(base,head,number,report):
    # This is a narrow independent control review, never ordinary stage admission.
    paths=sorted(set(git("diff","--name-only",base,head).splitlines())
                 | {c["path"] for c in report.get("changes",[])})
    if not paths or not all(p in CONTROL_PATHS or p.startswith(".agents/skills/") for p in paths) or report.get("kind")!="ordinary":
        return None
    if report.get("status") not in {"BLOCKED","REVIEW_REQUIRED"}:
        return None
    stages=report.get("approved_stage_checks",{})
    if not stages or set(stages.values())!={"PASS"}:
        return None
    payload={"purpose":"noema-native-control-v1","project":REPO,"base":base,
             "head":head,"number":number,"paths":sorted(paths)}
    digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    return {**report,"kind":"control","status":"REVIEW_REQUIRED","approval_digest":digest}

def verify_control_checks(head,number):
    token=os.environ["FDE_NATIVE_REVIEW_TOKEN"]
    checks=api("GET",f"/repos/{REPO}/commits/{head}/check-runs?per_page=100",token)
    if checks.get("total_count",0)>100:
        raise ValueError("incomplete candidate check coverage")
    preflight=[c for c in checks["check_runs"] if c["name"]=="candidate-control-preflight"
               and c.get("app",{}).get("id")==15368 and c.get("head_sha")==head]
    if not preflight or any(c["status"]!="completed" or c["conclusion"]!="success" for c in preflight):
        raise ValueError("exact candidate preflight has not succeeded")
    spec=importlib.util.spec_from_file_location("trusted_owner_review",ROOT/".github/scripts/owner-approve-control.py")
    owner=importlib.util.module_from_spec(spec);spec.loader.exec_module(owner)
    # gh reads the injected read-only workflow token; never inspect a credential store.
    with tempfile.TemporaryDirectory(prefix="fde-review-gh-") as directory:
        previous={key:os.environ.get(key) for key in ("GH_TOKEN","GH_CONFIG_DIR")}
        try:
            os.environ.update(GH_TOKEN=token,GH_CONFIG_DIR=directory)
            owner.review_ready(number,head)
        finally:
            for key,value in previous.items():
                if value is None:os.environ.pop(key,None)
                else:os.environ[key]=value

def check(base,head,number,approved=False):
    if git("rev-parse","HEAD")!=base:
        raise ValueError("checkout is not the exact trusted base")
    # Fetch candidate objects without checkout; current base is checked independently.
    git("fetch","--no-tags","origin",f"refs/pull/{number}/head")
    if git("rev-parse","FETCH_HEAD")!=head:
        raise ValueError("PR head changed; wait for the new event")
    if git("ls-remote","origin","refs/heads/main").split()[0]!=base:
        raise ValueError("base changed; rebase and recheck")
    git("update-ref","refs/heads/main",base)
    if git("status","--porcelain","--untracked-files=no"):
        raise ValueError("trusted base worktree is modified")
    # Execute central Guard against immutable baseline state. No candidate code.
    cmd=["python3",str(GATE),"--repo",str(ROOT),"--project-id",REPO,"--base",base,"--head",head]
    env={k:v for k,v in os.environ.items() if not k.startswith(("FDE_APP_","FDE_NATIVE_"))
         and k!="FDE_TRANSITION_APPROVAL"}
    # Legacy variables cannot grant approval in this adapter.
    def evaluate(digest=""):
        run=subprocess.run(cmd,env={**env,"FDE_TRANSITION_APPROVAL":digest},
                           capture_output=True,text=True,timeout=300)
        report=json.loads(run.stdout)
        if report.get("base")!=base or report.get("head")!=head or report.get("project_id")!=REPO:
            raise ValueError("checker report not bound to exact candidate")
        return run,report
    run,report=evaluate()
    report=control_candidate(base,head,number,report) or report
    native_receipt={}
    if approved and report.get("kind")=="control":
        if report["approval_digest"]!=os.environ.get("FDE_NATIVE_EXPECTED_DIGEST",""):
            raise ValueError("control candidate digest changed")
        native_receipt=verify_native_review()
        verify_control_checks(head,number)
        report={**report,"status":"PASS"}
        run=argparse.Namespace(returncode=0)
    elif approved:
        digest=report.get("approval_digest","")
        expected=os.environ.get("FDE_NATIVE_EXPECTED_DIGEST","")
        if (report.get("kind")!="transition" or report.get("status")!="REVIEW_REQUIRED"
                or not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{64}",digest)
                or digest!=expected):
            raise ValueError("approved run no longer matches structurally valid exact candidate")
        native_receipt=verify_native_review()
        run,report=evaluate(digest)
        if report.get("approval_digest")!=digest or report.get("kind")!="transition":
            raise ValueError("approved transition changed during verification")
        if report.get("status")=="PASS" and (not report.get("stage_checks")
                or set(report["stage_checks"].values())!={"PASS"}):
            raise ValueError("signed transition sub-checks not successful")
        print("Verified native owner review: "+json.dumps(native_receipt,sort_keys=True))
    status=report.get("status","BLOCKED")
    passed=run.returncode==0 and status=="PASS"
    stages=report.get("approved_stage_checks",{})
    if report.get("kind")=="transition":
        stages=report.get("stage_checks",{})
    stage_summary=json.dumps(stages,ensure_ascii=False,sort_keys=True)
    digest=report.get("approval_digest","")
    if not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{64}",digest):
        digest=""
    print("Trusted stage checks: "+stage_summary)
    if digest:
        print("Independent transition approval digest: "+digest)
    print("Gate status: "+status)
    print(json.dumps({"errors":report.get("errors",[]),"kind":report.get("kind","ordinary")},ensure_ascii=False)[:10000])
    return {"base":base,"head":head,"number":number,"passed":passed,
            "status":status,"changes":len(report.get("changes",[])),
            "kind":report.get("kind","ordinary"),"stage_summary":stage_summary[:4000],
            "approval_digest":digest,"native_receipt":native_receipt}

def api(method,path,token,data=None):
    req=urllib.request.Request("https://api.github.com"+path,method=method,
        data=None if data is None else json.dumps(data).encode(),
        headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json",
                 "X-GitHub-Api-Version":"2022-11-28","Content-Type":"application/json",
                 "User-Agent":"Noema-FDE-Governance"})
    # Never print API responses or credentials on failure.
    with urllib.request.urlopen(req,timeout=30) as res:
        return json.loads(res.read())
def verify_native_review():
    token=os.environ["FDE_NATIVE_REVIEW_TOKEN"]
    run_id=int(os.environ["GITHUB_RUN_ID"])
    attempt=int(os.environ["GITHUB_RUN_ATTEMPT"])
    if os.environ.get("GITHUB_REF")!="refs/heads/main":
        raise ValueError("review must run on trusted main ref")
    prefix="/repos/"+REPO
    run=api("GET",f"{prefix}/actions/runs/{run_id}",token)
    environment=api("GET",f"{prefix}/environments/{REVIEW_ENV}",token)
    history=api("GET",f"{prefix}/actions/runs/{run_id}/approvals",token)
    policy=environment.get("deployment_branch_policy") or {}
    if policy.get("custom_branch_policies") is not True or policy.get("protected_branches") is not False:
        raise ValueError("review environment must restrict deployments to exact main branch")
    branches=api("GET",f"{prefix}/environments/{REVIEW_ENV}/deployment-branch-policies?per_page=100",token)
    if branches.get("total_count")!=1 or len(branches.get("branch_policies",[]))!=1:
        raise ValueError("review branch policy must have one rule")
    branch=branches["branch_policies"][0]
    if branch.get("name")!="main" or branch.get("type")!="branch":
        raise ValueError("review environment branch restriction mismatch")
    return NATIVE.validate_review(run=run,history=history,environment=environment,
                run_id=run_id,run_attempt=attempt,repository=REPO,workflow_id=WORKFLOW_ID,
                environment_name=REVIEW_ENV,reviewer_id=OWNER_ID)

def b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()
def installation_token():
    app_id=os.environ["FDE_APP_ID"]
    if not re.fullmatch(r"[0-9]+",app_id):
        raise ValueError("invalid configured App ID")
    now=int(time.time())
    unsigned=b64(b'{"alg":"RS256","typ":"JWT"}')+"."+b64(json.dumps(
        {"iat":now-60,"exp":now+480,"iss":app_id},separators=(",",":")).encode())
    with tempfile.TemporaryDirectory(prefix="fde-app-key-") as tmp:
        p=Path(tmp)/"key.pem"
        p.write_text(os.environ["FDE_APP_PRIVATE_KEY"],encoding="utf-8")
        p.chmod(0o600)
        sig=subprocess.run(["openssl","dgst","-sha256","-sign",str(p)],
            input=unsigned.encode(),capture_output=True,check=True).stdout
    jwt=unsigned+"."+b64(sig)
    inst=api("GET",f"/repos/{REPO}/installation",jwt)
    if inst.get("app_id")!=int(app_id):
        raise ValueError("unexpected installation app")
    token=api("POST",f"/app/installations/{inst['id']}/access_tokens",jwt,
              {"repositories":["NoemaPro"],"permissions":{"checks":"write","contents":"read","pull_requests":"read"}})["token"]
    return token,int(app_id)
def publish(result):
    base,head,number=event_scope()
    if any(result.get(k)!=v for k,v in {"base":base,"head":head,"number":number}.items()):
        raise ValueError("result not bound to event")
    if result.get("kind")=="control" and result.get("passed") is True:
        verify_native_review()
        verify_control_checks(head,number)
    token,app_id=installation_token()
    # Recheck actual PR identity and current base immediately before posting.
    pr=api("GET",f"/repos/{REPO}/pulls/{number}",token)
    if pr["head"]["sha"]!=head or pr["base"]["sha"]!=base or pr["base"]["ref"]!=BRANCH or pr["state"]!="open":
        raise ValueError("PR changed; no success may be posted")
    passed=result.get("passed") is True and result.get("status")=="PASS"
    check=api("POST",f"/repos/{REPO}/check-runs",token,
        {"name":CHECK,"head_sha":head,"status":"completed","conclusion":"success" if passed else "failure",
         "external_id":f"{base}:{head}:{number}",
         "output":{"title":"FDE repository admission","summary":
             f"Trusted base: {base}\nCandidate: {head}\nResult: {'PASS' if passed else 'BLOCKED / REVIEW_REQUIRED'}\n"
             f"Kind: {result.get('kind','ordinary')}\nStage checks: {result.get('stage_summary','{}')}\n"
             f"Approval digest: {result.get('approval_digest','') or 'not applicable'}\n"
             f"Native review: {json.dumps(result.get('native_receipt',{}),sort_keys=True)}\n"
             "Repository admission only; semantic review is independently authorized."}})
    if check.get("head_sha")!=head or check.get("app",{}).get("id")!=app_id:
        raise ValueError("check result identity mismatch")
    print(f"Dedicated app check published for {head}: {'PASS' if passed else 'FAIL'}")
    return passed
def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["evaluate","evaluate-approved","publish","publish-preflight"])
    p.add_argument("--result",required=True,type=Path)
    a=p.parse_args()
    try:
        if a.mode in {"evaluate","evaluate-approved"}:
            b,h,n=event_scope()
            # Missing config, checker failure or unexpected input must never produce success.
            result={"base":b,"head":h,"number":n,"passed":False,"status":"BLOCKED"}
            try:
                result=check(b,h,n,approved=a.mode=="evaluate-approved")
            except Exception as exc:
                print("Admission failed closed: "+type(exc).__name__)
            a.result.write_text(json.dumps(result),encoding="utf-8")
            print("Admission result: "+result["status"])
            if a.mode=="evaluate":
                digest=result.get("approval_digest","")
                pending=(result.get("kind") in {"transition","control"} and result.get("status")=="REVIEW_REQUIRED"
                         and isinstance(digest,str) and bool(re.fullmatch(r"[a-f0-9]{64}",digest)))
                out=os.environ.get("GITHUB_OUTPUT")
                if out:
                    with Path(out).open("a",encoding="utf-8") as f:
                        f.write("review_required="+("true" if pending else "false")+"\n")
                        f.write("digest="+(digest if pending else "")+"\n")
                if pending and os.environ.get("GITHUB_STEP_SUMMARY"):
                    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a",encoding="utf-8") as f:
                        f.write(f"### Independent exact candidate review required\n\n[Review exact PR #{n}](https://github.com/{REPO}/pull/{n}/files)\n\n")
                        f.write("Inspect this exact diff, candidate preflight and completed code review before approving. A control review authorizes only these control files, never a stage completion.\n\n")
                        f.write(f"Base: `{b}`\n\nHead: `{h}`\n\nStage checks: `{result['stage_summary']}`\n")
            return 0 # publish a real failure when blocked
        result=json.loads(a.result.read_text(encoding="utf-8"))
        passed=publish(result)
        pending=(a.mode=="publish-preflight" and result.get("kind") in {"transition","control"}
                 and result.get("status")=="REVIEW_REQUIRED")
        return 0 if passed or pending else 1
    except Exception as exc:
        print("Trusted gate error: "+type(exc).__name__)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
