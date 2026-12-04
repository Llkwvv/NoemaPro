#!/usr/bin/env python3
"""Trusted-main adapter for a dedicated, checks-write-only GitHub App.
Never run this script or its dependencies from a PR checkout with App credentials.
"""
from __future__ import annotations
import argparse
import base64
import json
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

def check(base,head,number):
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
    env={k:v for k,v in os.environ.items() if not k.startswith("FDE_APP_")}
    run=subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=300)
    report=json.loads(run.stdout)
    if report.get("base")!=base or report.get("head")!=head or report.get("project_id")!=REPO:
        raise ValueError("checker report not bound to exact candidate")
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
            "approval_digest":digest}

def api(method,path,token,data=None):
    req=urllib.request.Request("https://api.github.com"+path,method=method,
        data=None if data is None else json.dumps(data).encode(),
        headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json",
                 "X-GitHub-Api-Version":"2022-11-28","Content-Type":"application/json",
                 "User-Agent":"Noema-FDE-Governance"})
    # Never print API responses or credentials on failure.
    with urllib.request.urlopen(req,timeout=30) as res:
        return json.loads(res.read())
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
             "Repository admission only; semantic review is independently authorized."}})
    if check.get("head_sha")!=head or check.get("app",{}).get("id")!=app_id:
        raise ValueError("check result identity mismatch")
    print(f"Dedicated app check published for {head}: {'PASS' if passed else 'FAIL'}")
    return passed
def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=["evaluate","publish"])
    p.add_argument("--result",required=True,type=Path)
    a=p.parse_args()
    try:
        if a.mode=="evaluate":
            b,h,n=event_scope()
            # Missing config, checker failure or unexpected input must never produce success.
            result={"base":b,"head":h,"number":n,"passed":False,"status":"BLOCKED"}
            try:
                result=check(b,h,n)
            except Exception as exc:
                print("Admission failed closed: "+type(exc).__name__)
            a.result.write_text(json.dumps(result),encoding="utf-8")
            print("Admission result: "+result["status"])
            return 0 # publish failure as a real check, rather than omit it
        return 0 if publish(json.loads(a.result.read_text(encoding="utf-8"))) else 1
    except Exception as exc:
        print("Trusted gate error: "+type(exc).__name__)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
