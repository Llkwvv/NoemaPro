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

# Project-specific, one-time compatibility migration. These paths and the
# transformation are trusted-main code, never a candidate-selected manifest.
ARCHIVE_SCOPE = "Noema/docs/archive/governance-ab228e2/scope.md"
D04_PATHS = ("Noema/docs/PRD.md", "Noema/docs/design/ui-ux.md", "Noema/docs/specs/product-spec.md")
MIGRATION_PATHS = {"AGENTS.md", "Noema/AGENTS.md", ".github/fde-stage-state.json", ARCHIVE_SCOPE}


def hosted_module():
    spec = importlib.util.spec_from_file_location("noema_hosted_gate", GATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def migration_state(old):
    # Only path relocation of byte-identical historical authority is permitted.
    # Hashes, anchors, criteria, existing objective identities and completion stay.
    new = json.loads(json.dumps(old))
    def relocate(value):
        if isinstance(value, dict):
            if value.get("path") == "AGENTS.md":
                value["path"] = ARCHIVE_SCOPE
            for item in value.values():
                relocate(item)
        elif isinstance(value, list):
            for item in value:
                relocate(item)
    relocate(new["plan"])
    if set(old["completed"]) != {"BU", "NORM", "BOARD", "DESIGN", "PROTOTYPE", "REVIEW"}:
        raise ValueError("migration requires the exact six completed prerequisites")
    formal = next(r for r in new["policy"]["routes"] if r["id"] == "locked-formal")
    if formal["kind"] != "deny" or formal["roots"] != ["Noema/docs/PRD.md", "Noema/docs/specs", "Noema/docs/architecture", "Noema/frontend", "Noema/backend", "Noema/evals"]:
        raise ValueError("formal route no longer matches reviewed bootstrap")
    formal["roots"] = [p for p in formal["roots"] if p not in {"Noema/docs/PRD.md", "Noema/docs/specs"}]
    basis = "Independent exact control migration; D04 contracts only, no Feature Map, architecture or engineering authorization"
    new["policy"]["routes"].extend([
        {"id": "historical-governance", "roots": [ARCHIVE_SCOPE.rsplit("/", 1)[0]], "kind": "deny", "basis": "Byte-identical pre-migration authority and frozen hashes", "objectives": []},
        {"id": "d04-contracts", "roots": list(D04_PATHS), "kind": "stage-required", "basis": basis, "objectives": ["D04"]}])
    new["policy"]["protected_paths"].append(ARCHIVE_SCOPE.rsplit("/", 1)[0])
    node = {"id": "D04", "stage": "product-prd", "depends_on": ["REVIEW"]}
    for path in D04_PATHS:
        new["topology"][path] = node.copy()
    # product-prd here checks entry handoff only. Actual PRD/PSC confirmation
    # uses their original formal Guard below; UI/UX uses independent review.
    new["plan"]["objectives"].append({**node, "sources": [new["plan"]["scope"].copy()], "criteria": {}})
    return new


def candidate_paths(hosted, base, head):
    return hosted.R.history_changes(ROOT, base, head)


def migration_candidate(base, head, number, approved=False):
    if set(git("diff", "--name-only", base, head).splitlines()) != MIGRATION_PATHS:
        return None
    H = hosted_module()
    changes = candidate_paths(H, base, head)
    if {c["path"] for c in changes} != MIGRATION_PATHS:
        return None
    if git("rev-parse", head + "^") != base or any(c["commit"] != head or c["new_mode"] != "100644" for c in changes):
        raise ValueError("migration must be one direct regular-file commit")
    old = H.read_state(ROOT, base)
    expected = migration_state(old)
    if H.read_state(ROOT, head) != expected:
        raise ValueError("unapproved migration policy, evidence or topology change")
    def blob(commit, path):
        return H.R.git(ROOT, "show", commit + ":" + path)
    if ARCHIVE_SCOPE in H.R.tree_entries(ROOT, base) or blob(head, ARCHIVE_SCOPE) != blob(base, "AGENTS.md"):
        raise ValueError("historical authority must be new and byte-identical")
    # Run only the protected baseline's known migration function and template.
    import sys
    sys.path.insert(0, str(GATE.parent))
    import guided_workflow
    for name in ("AGENTS.md", "Noema/AGENTS.md"):
        _, original, migrated = guided_workflow.plan_agents(ROOT, name)
        if original != blob(base, name) or blob(head, name) != migrated:
            raise ValueError("AGENTS migration differs from the approved incremental transformation")
    with tempfile.TemporaryDirectory(prefix="noema-migration-") as tmp:
        directory = Path(tmp)
        before = directory / "before"; before.mkdir()
        after = directory / "after"; after.mkdir()
        _, bp, bc, be, _ = H.validate_state(ROOT, REPO, old, before)
        baseline = H.structural_reports(ROOT, base, REPO, bp, bc, be)
        _, np, nc, ne, _ = H.validate_state(ROOT, REPO, expected, after)
        reports = H.structural_reports(ROOT, head, REPO, np, nc, ne)
        if approved:
            # Transport only the exact independent native control approval.
            # No semantic authority is created by these ephemeral signing keys.
            H.attest(ROOT, head, REPO, np, reports, after)
    digest = hashlib.sha256(H.canonical_json({"purpose": "noema-d04-migration-v1", "project": REPO,
        "base": base, "head": head, "number": number, "ruleset": H.G.ruleset_fingerprint()})).hexdigest()
    return {"project_id": REPO, "base": base, "head": head, "kind": "control", "migration": True,
        "status": "PASS" if approved else "REVIEW_REQUIRED", "errors": [], "changes": changes,
        "approval_digest": digest, "approved_stage_checks": {op+":"+i:"PASS" for op,i in (reports if approved else baseline)},
        "review_requests": [r for r in reports.values()]}


def formal_candidate(base, head, number, report, approved=False):
    H = hosted_module()
    paths = {c["path"] for c in report.get("changes", [])}
    if not paths.intersection(D04_PATHS):
        return report
    if report.get("status") != "PASS":
        return report
    if not paths <= set(D04_PATHS):
        raise ValueError("formal contracts require an unmixed candidate")
    entries = H.R.tree_entries(ROOT, head)
    baseline = H.R.tree_entries(ROOT, base)
    def metadata(commit, name):
        raw = H.R.git(ROOT, "show", commit+":"+name).decode("utf-8")
        # Reuse the trusted product validator's frontmatter syntax.
        return H.G.load("product-prd", "validate_prd.py").parse_frontmatter(raw)
    if D04_PATHS[2] in paths:
        for prerequisite in D04_PATHS[:2]:
            if prerequisite not in baseline or metadata(base, prerequisite).get("status") != "confirmed":
                raise ValueError("PSC requires actually merged confirmed PRD and UI/UX")
    requests = []
    with tempfile.TemporaryDirectory(prefix="noema-formal-") as tmp:
        root = Path(tmp)
        for name in D04_PATHS:
            if name in entries:
                H.R.restore_file(ROOT, entries, root, name)
        for name in sorted(paths):
            meta = metadata(head, name)
            if meta.get("status") not in {"draft", "confirmed"}:
                raise ValueError("contract status must be explicit draft or confirmed")
            if meta["status"] != "confirmed":
                # Draft edits remain ordinary already-authorized work.
                continue
            if name == D04_PATHS[1]:
                if meta.get("document") != "product-ui-ux" or len((root/name).read_text(encoding="utf-8").splitlines()) < 10:
                    raise ValueError("UI/UX document identity or body missing")
                requests.append({"action": "confirm-ui-ux", "inputs": {name: hashlib.sha256((root/name).read_bytes()).hexdigest()},
                    "review_required": ["authority", "effective-scope", "source-coverage", "semantic-consistency", "design-quality-and-actual-prototype"]})
            else:
                action = "confirm-prd" if name == D04_PATHS[0] else "confirm-product-spec"
                result = H.G.check(root/"Noema", action, project_id=REPO)
                if result["status"] != "REVIEW_REQUIRED" or result["errors"]:
                    raise ValueError("formal Guard rejected " + action + ": " + "; ".join(result["errors"]))
                requests.append(result)
        if approved and requests:
            key = root/"transport-key"
            trust = root/"transport-signers"
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key)],
                           check=True, capture_output=True, timeout=15)
            trust.write_text(H.G.PRINCIPAL+" "+Path(str(key)+".pub").read_text(), encoding="utf-8")
            for index, request in enumerate(requests):
                if request["action"] == "confirm-ui-ux":
                    continue  # This skill has independent design review, not a Guard action.
                name = "docs/PRD.md" if request["action"] == "confirm-prd" else "docs/specs/product-spec.md"
                data = (root/"Noema"/name).read_bytes()
                anchor = next(line for line in data.decode("utf-8").splitlines() if line.startswith("# "))
                ref = {"path":name, "anchor":anchor, "sha256":hashlib.sha256(data).hexdigest()}
                proof = {k:request[k] for k in ("action", "ruleset", "features", "inputs", "map_scope")}
                proof.update(schema=1, project_id=REPO, artifact_kind="formal", evidence={subject:{
                    "actor":"Independent native Owner review verified by trusted-main runner", "result":"pass", **ref}
                    for subject in request["review_required"]})
                receipt = root/("formal-review-"+str(index)+".json")
                receipt.write_bytes(H.canonical_json(proof))
                subprocess.run(["ssh-keygen", "-Y", "sign", "-f", str(key), "-n", H.G.NAMESPACE, str(receipt)],
                               check=True, capture_output=True, timeout=15)
                verified = H.G.check(root/"Noema", request["action"], receipt=receipt,
                    signature=Path(str(receipt)+".sig"), allowed_signers=trust, project_id=REPO)
                if verified["status"] != "PASS":
                    raise ValueError("native-approved formal Guard signature verification failed")
                print("Native-approved formal Guard signature verification PASS: "+request["action"])
    if not requests:
        return report
    digest = hashlib.sha256(H.canonical_json({"purpose": "noema-formal-contract-v1", "project": REPO,
        "base": base, "head": head, "number": number, "reviews": requests})).hexdigest()
    return {**report, "kind": "formal", "status": "PASS" if approved else "REVIEW_REQUIRED", "approval_digest": digest,
        "review_requests": requests}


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
    report=migration_candidate(base,head,number) or control_candidate(base,head,number,report) or formal_candidate(base,head,number,report)
    native_receipt={}
    if approved and report.get("kind") in {"control", "formal"}:
        if report["approval_digest"]!=os.environ.get("FDE_NATIVE_EXPECTED_DIGEST",""):
            raise ValueError("control candidate digest changed")
        native_receipt=verify_native_review()
        verify_control_checks(head,number)
        if report.get("migration"):
            report=migration_candidate(base,head,number,approved=True)
        elif report.get("kind")=="formal":
            approved_report=formal_candidate(base,head,number,{**report,"status":"PASS"},approved=True)
            if approved_report.get("approval_digest")!=report["approval_digest"]:
                raise ValueError("formal contract review changed")
            report=approved_report
        else:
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
    kind=report.get("kind","ordinary")
    admission={"risk":"L3" if kind=="control" else ("L1" if kind=="formal" else report.get("admission",{}).get("risk","UNCLASSIFIED")),
               "next_action":"none" if passed else ("independent_review" if status=="REVIEW_REQUIRED" else "resolve_blocker"),
               "manual_approval_required":status=="REVIEW_REQUIRED",
               "independent_review_reused":report.get("admission",{}).get("independent_review_reused",False)}
    return {"base":base,"head":head,"number":number,"passed":passed,"admission":admission,
            "status":status,"changes":len(report.get("changes",[])),
            "kind":report.get("kind","ordinary"),"stage_summary":stage_summary[:4000],
            "approval_digest":digest,"native_receipt":native_receipt,
            "review_requests":report.get("review_requests",[])}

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
    if result.get("kind") in {"control", "formal"} and result.get("passed") is True:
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
             f"Kind: {result.get('kind','ordinary')}\nRisk/action: {json.dumps(result.get('admission',{}),sort_keys=True)}\nStage checks: {result.get('stage_summary','{}')}\n"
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
                pending=(result.get("kind") in {"transition","control","formal"} and result.get("status")=="REVIEW_REQUIRED"
                         and isinstance(digest,str) and bool(re.fullmatch(r"[a-f0-9]{64}",digest)))
                out=os.environ.get("GITHUB_OUTPUT")
                if out:
                    with Path(out).open("a",encoding="utf-8") as f:
                        f.write("review_required="+("true" if pending else "false")+"\n")
                        f.write("digest="+(digest if pending else "")+"\n")
                if pending and os.environ.get("GITHUB_STEP_SUMMARY"):
                    with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a",encoding="utf-8") as f:
                        f.write(f"### Independent exact candidate review required\n\n[Review exact PR #{n}](https://github.com/{REPO}/pull/{n}/files)\n\n")
                        f.write("Inspect this exact diff, candidate preflight and completed code review before approving. Review the exact control migration or formal contract scope and evidence; approval never grants engineering scope or blanket stage completion.\n\n")
                        f.write(f"Base: `{b}`\n\nHead: `{h}`\n\nStage checks: `{result['stage_summary']}`\n")
            return 0 # publish a real failure when blocked
        result=json.loads(a.result.read_text(encoding="utf-8"))
        passed=publish(result)
        pending=(a.mode=="publish-preflight" and result.get("kind") in {"transition","control","formal"}
                 and result.get("status")=="REVIEW_REQUIRED")
        return 0 if passed or pending else 1
    except Exception as exc:
        print("Trusted gate error: "+type(exc).__name__)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
