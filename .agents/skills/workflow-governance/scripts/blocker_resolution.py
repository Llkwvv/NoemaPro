"""Read-only blocker guidance; no authorization, approval or merge."""
import argparse
import json
import re
import subprocess
import sys

from execution_continuity import require
from governance_observation import candidate


def approval_binding(row):
    return "candidate=" + ":".join(candidate(row))


def interventions(result, human):
    """Do not hide a blocked formal goal when parallel work is ready."""
    rows = {}
    def add(key, owner, kind, evidence, instruction, resume, entry=None):
        rows.setdefault(key, dict(id=key, owner=owner, kind=kind, evidence=evidence,
                                  instruction=instruction, resume=resume, entry=entry))
    for row in result["admission_wait"]:
        add(row["id"], "agent", "approval", row["source_ref"],
            "Locate the exact live independent review; present the decision scope and real approval entry now.",
            "Re-read the decision and required check; reroute the original formal task.")
    for row in result["next_remediation"]:
        add(row["id"], "agent", "remediation", row["errors"],
            "Repair the actual failed condition under existing authority; otherwise identify the minimum user operation.",
            "Rerun the failed check on the exact current candidate.", row["source_ref"])
    for row in result["authority_check"]:
        add(row["id"], "agent", "authority", row["authority"],
            "Inspect actual scope and policy; identify the missing authorization or required policy repair.",
            "Recheck protected route and dependencies.")
    for row in result["unavailable"]:
        add(row["id"], "agent", "blocked", row.get("host", {}).get("reason", row.get("capabilities")),
            "Diagnose and attempt authorized repair or exact approval lookup now; if human action is necessary, present its real entry and steps. Do not substitute exploration for the formal objective.",
            "Recheck the failed prerequisite and reroute the original task.")
    for row in result["probe"]:
        add(row["id"], "agent", "probe", row.get("host", row.get("capabilities")),
            "Probe the missing capability and legitimate alternate routes.",
            "Reassess with actual observations.")
    for key in human:
        add(key, "user", "decision", "ready human-owned contract node",
            "Present the actual artifact, precise decision and recommendation.",
            "Record the exact decision and reroute the same objective.")
    for row in result["blocked"]:
        add(row["id"], "agent", row["kind"], row["evidence"],
            "Resolve the recorded blocker or provide the precise minimum user operation, not a generic WAIT.",
            row["resume"])
    return list(rows.values())


def provider_review(repo, number, app_id, workflow_id, fetch, threads_fetch=None):
    """Inspect actual provider data; IDs must be obtained from trusted configuration."""
    require(all(type(x) is int and x > 0 for x in (number, app_id, workflow_id)), "positive IDs required")
    require(re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo), "invalid repository")
    prefix = "repos/" + repo
    pr = fetch(f"{prefix}/pulls/{number}")
    base, head = pr["base"]["sha"], pr["head"]["sha"]
    identity = dict(zip(("project_id","base","head"), candidate(dict(project_id=repo,base=base,head=head))))
    main = fetch(f"{prefix}/branches/main")
    require(pr["number"] == number and pr["base"]["ref"] == "main"
            and pr["base"]["repo"]["full_name"] == repo and pr["head"]["repo"]["full_name"] == repo,
            "unexpected PR repository or ref")
    result = dict(candidate=identity, pr=number, pr_url=f"https://github.com/{repo}/pull/{number}",
                  advisory_only=True, grants_authority=False)
    def agent(status, instruction, resume):
        return dict(result, status=status, owner="agent", instruction=instruction, resume=resume)
    if pr["state"] != "open" or pr.get("draft") or main["commit"]["sha"] != base or main.get("protected") is not True:
        return agent("RECHECK", "Reconcile current PR and protected main; do not ask for stale approval.",
                     "Rebuild or revalidate the exact candidate.")
    checks = fetch(f"{prefix}/commits/{head}/check-runs?filter=latest&per_page=100")
    require(checks["total_count"] == len(checks["check_runs"]) and checks["total_count"] < 100,
            "incomplete check inventory")
    matches = [c for c in checks["check_runs"] if c.get("name") == "fde-governance/admission"
               and c.get("app",{}).get("id") == app_id and c.get("head_sha") == head]
    require(len(matches)==1, "exact trusted admission check missing or ambiguous")
    check = matches[0]
    summary = check.get("output",{}).get("summary") or ""
    lines = summary.splitlines()
    require(f"Trusted base: {base}" in lines and f"Candidate: {head}" in lines, "check candidate mismatch")
    if check.get("status") == "completed" and check.get("conclusion") == "success":
        return agent("RECHECK", "Admission succeeded; recheck remaining requirements and actual merge authority.",
                     "Re-read protected policy and resume the original task.")
    if not (check.get("status") == "completed" and check.get("conclusion") == "failure"
            and "Result: BLOCKED / REVIEW_REQUIRED" in lines):
        return agent("REMEDIATE", "Inspect the actual check failure; do not request approval of an unready candidate.",
                     "Rerun trusted preflight after repair.")
    # Native control/formal finalization also requires exact candidate code review.
    # A waiting environment alone is not a ready approval.
    if any(line in ("Kind: control","Kind: formal") for line in lines):
        preflight = [c for c in checks["check_runs"] if c.get("name")=="candidate-control-preflight"
                     and c.get("head_sha")==head and c.get("app",{}).get("id")==15368]
        if not preflight or any(c.get("status")!="completed" or c.get("conclusion")!="success" for c in preflight):
            return agent("RECHECK", "Exact candidate preflight has not passed; inspect or repair before requesting approval.",
                         "Recheck candidate-control-preflight.")
        receipts=[]
        for page in range(1,11):
            comments=fetch(f"{prefix}/issues/{number}/comments?per_page=100&page={page}")
            require(isinstance(comments,list),"invalid code review comments")
            for comment in comments:
                if comment.get("user",{}).get("login")!="chatgpt-codex-connector[bot]" or comment.get("user",{}).get("type")!="Bot":
                    continue
                marker=re.search(r"<!-- codex-review-state:v1 (.*?) -->",comment.get("body") or "")
                if marker:
                    receipt=json.loads(marker.group(1)).get("code_review",{})
                    if receipt.get("commit_sha")==head:
                        receipts.append(receipt)
            if len(comments)<100:
                break
        else:
            return agent("RECHECK","Code review inventory incomplete; do not request approval.","Obtain complete review observations.")
        if not receipts or any(x.get("status")!="completed" or x.get("has_unresolved_findings") is not False for x in receipts):
            return agent("RECHECK","Exact independent code review is pending or unresolved; repair findings before asking the user.",
                         "Recheck independent code review for current head.")
        if threads_fetch is None:
            return agent("RECHECK","Review thread resolution not observed; do not request premature approval.",
                         "Read exact pull request review threads via authenticated provider.")
        threads=threads_fetch(repo,number)
        if (threads.get("pageInfo",{}).get("hasNextPage") is not False
                or not isinstance(threads.get("nodes"),list)
                or any(t.get("isResolved") is not True for t in threads["nodes"])):
            return agent("RECHECK","Unresolved or incomplete review threads; resolve before requesting approval.",
                         "Recheck exact candidate review threads.")
    # A pull_request_target run may use the protected base, not the PR head.
    # Discover native runs independently, then verify their PR and job identity.
    inventory = fetch(f"{prefix}/actions/workflows/{workflow_id}/runs?event=pull_request_target&status=waiting&per_page=100")
    require(inventory["total_count"] == len(inventory["workflow_runs"]) and inventory["total_count"] < 100,
            "incomplete waiting workflow inventory")
    waiting = []
    for run in inventory["workflow_runs"]:
        run_id = run.get("id")
        if not (type(run_id) is int and run_id > 0 and run.get("workflow_id")==workflow_id
                and run.get("event")=="pull_request_target" and run.get("run_attempt")==1
                and run.get("repository",{}).get("full_name")==repo
                and run.get("status")=="waiting" and run.get("head_sha") in (base,head)):
            continue
        prs = run.get("pull_requests",[])
        exact_pr = any(p.get("number")==number and p.get("base",{}).get("sha")==base
                       and p.get("head",{}).get("sha")==head for p in prs)
        # A legacy candidate-SHA response may omit PR metadata.
        legacy_exact = (not prs and run.get("head_sha")==head
                        and run.get("head_repository",{}).get("full_name")==repo
                        and bool(pr["head"].get("ref")) and run.get("head_branch")==pr["head"]["ref"]
                        and check.get("external_id")==f"{base}:{head}:{number}")
        # A base-SHA run with no PR metadata needs an explicit trusted App
        # link; never infer a candidate from a shared default-branch SHA.
        linked_exact = (not prs and check.get("external_id")==f"{base}:{head}:{number}"
                        and check.get("details_url")==f"https://github.com/{repo}/actions/runs/{run_id}")
        if not (exact_pr or legacy_exact or linked_exact):
            continue
        jobs = fetch(f"{prefix}/actions/runs/{run_id}/jobs?per_page=100")
        require(jobs["total_count"]==len(jobs["jobs"]) and jobs["total_count"]<100,
                "incomplete native job inventory")
        own_jobs=[j for j in jobs["jobs"] if j.get("run_id")==run_id
                  and j.get("head_sha")==run["head_sha"]]
        preflight=[j for j in own_jobs if j.get("name")=="Trusted preflight and ordinary admission"]
        if len(preflight)!=1 or preflight[0].get("status")!="completed" or preflight[0].get("conclusion")!="success":
            continue
        for job in own_jobs:
            job_id=job.get("id")
            if (type(job_id) is int and job_id>0 and job.get("status")=="waiting"
                    and job.get("name")=="Independent stage or control review (approve or reject)"
                    and job.get("html_url")==f"https://github.com/{repo}/actions/runs/{run_id}/job/{job_id}"):
                waiting.append((run_id,job_id))
    if not waiting:
        return agent("RECHECK", "No exact active native review verified; inspect trusted workflow, do not invent approval entry.",
                     "Locate a live request or diagnose provider state.")
    run_id, job_id = max(waiting)
    # Do not present an approval entry after the PR/main moved during observation.
    current = fetch(f"{prefix}/pulls/{number}")
    current_main = fetch(f"{prefix}/branches/main")
    if (current["state"] != "open" or current.get("draft") or current["head"]["sha"] != head
            or current["base"]["sha"] != base or current_main["commit"]["sha"] != base
            or current_main.get("protected") is not True):
        return agent("RECHECK", "Candidate changed during review lookup.", "Read the new exact candidate.")
    return dict(result, status="USER_ACTION", owner="user", kind="independent_approval",
                entry=f"https://github.com/{repo}/actions/runs/{run_id}",
                job=f"https://github.com/{repo}/actions/runs/{run_id}/job/{job_id}",
                other_waiting_runs=sorted({r for r,j in waiting if r!=run_id}), evidence=summary,
                instruction="Review the exact PR and evidence. Choose Review deployments, select required environment, then Approve and deploy only if acceptable (otherwise reject).",
                resume="Re-read native decision, exact required check and current base/head; continue authorized merge or repair and reroute original formal task. Approval alone is not PASS.")


def gh_json(path):
    return json.loads(subprocess.check_output(["gh","api","--hostname","github.com",path],encoding="utf-8",timeout=60))


def gh_threads(repo,number):
    owner,name=repo.split("/")
    query=("query($owner:String!,$name:String!,$number:Int!){repository(owner:$owner,name:$name)"
           "{pullRequest(number:$number){reviewThreads(first:100){nodes{isResolved} pageInfo{hasNextPage}}}}}")
    raw=subprocess.check_output(["gh","api","graphql","--hostname","github.com","-f","query="+query,
                                "-f","owner="+owner,"-f","name="+name,"-F","number="+str(number)],
                                encoding="utf-8",timeout=60)
    return json.loads(raw)["data"]["repository"]["pullRequest"]["reviewThreads"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",required=True)
    p.add_argument("--pr",type=int,required=True)
    p.add_argument("--app-id",type=int,required=True)
    p.add_argument("--workflow-id",type=int,required=True)
    a = p.parse_args()
    try:
        print(json.dumps(provider_review(a.repo,a.pr,a.app_id,a.workflow_id,gh_json,gh_threads),ensure_ascii=False,indent=2))
        return 0
    except (ValueError,KeyError,TypeError,AttributeError,OSError,subprocess.SubprocessError) as exc:
        print(json.dumps(dict(status="RECHECK",owner="agent",reason=str(exc),grants_authority=False,
                              instruction="Repair authenticated provider observation; no approval entry verified.")),file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
