"""Read-only governance observation: never grants authority or signs evidence.

Input is obtained by the caller from a trusted host; this module cannot
authenticate arbitrary JSON. Only actual provider decisions count as approvals.
"""
import argparse
from datetime import datetime
import json
import re
import sys

SHA=re.compile(r"[0-9a-f]{40}\Z")
SHA256=re.compile(r"[0-9a-f]{64}\Z")
PROJECT=re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+\Z")

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def candidate(row):
    p,b,h=(row.get(k) for k in ("project_id","base","head"))
    require(isinstance(p,str) and PROJECT.fullmatch(p) and all(
        isinstance(x,str) and SHA.fullmatch(x) and x!="0"*40 for x in (b,h)),
        "exact candidate identity required")
    return p,b,h

def action(report,expected):
    require(isinstance(report,dict) and candidate(report)==candidate(expected),
            "admission observation candidate mismatch")
    status=report.get("status")
    require(status in {"PASS","BLOCKED","REVIEW_REQUIRED"},"unknown gate status")
    errors=report.get("errors")
    require(isinstance(errors,list) and all(isinstance(x,str) for x in errors),"invalid gate errors")
    require(status!="PASS" or not errors,"PASS contains errors")
    return {"status":status,"action":{"PASS":"continue_if_authorized",
            "BLOCKED":"resolve_blocker","REVIEW_REQUIRED":"independent_review"}[status],
            "candidate":dict(zip(("project_id","base","head"),candidate(report))),
            "errors":errors,"advisory_only":True,"grants_authority":False}

def review_packet(report, expected, action_name, evidence):
    """Construct unsigned receipt bytes from a trusted review request.
    Only an independent reviewer may supply evidence and sign these bytes.
    No keys, signing, or authorization are handled here.
    """
    action(report,expected)
    require(report["status"]=="REVIEW_REQUIRED" and report.get("kind")=="transition"
            and report.get("route_authority_unchanged") is True,
            "ordinary transition review request required")
    requests=[r for r in report.get("review_requests",[]) if r.get("action")==action_name]
    require(len(requests)==1,"exact review request missing")
    request=requests[0]
    require(isinstance(evidence,dict) and set(evidence)==set(request["review_required"]),
            "independent review evidence must cover each required subject")
    for record in evidence.values():
        require(isinstance(record,dict) and record.get("result")=="pass"
                and all(isinstance(record.get(k),str) and record[k].strip() for k in ("actor","anchor","path","sha256"))
                and record["path"] in request["inputs"] and record["path"]!="__fde_trusted_stage_plan.json"
                and SHA256.fullmatch(record["sha256"]),
                "invalid independent evidence reference")
    return {**{k:request[k] for k in ("action","ruleset","features","inputs","map_scope")},
            "schema":1,"project_id":report["project_id"],"artifact_kind":"formal","evidence":evidence}

def timestamp(value):
    require(isinstance(value,str),"provider timestamp required")
    parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
    require(parsed.tzinfo is not None and parsed.utcoffset() is not None,
            "timestamp must include offset")
    return parsed

def native_record(report,expected,run,history,configuration):
    """Normalize actual GitHub review API records; never approve a candidate."""
    action(report,expected)
    p,b,h=candidate(report)
    run_id=configuration.get("run_id")
    workflow_id=configuration.get("workflow_id")
    env=configuration.get("environment_id")
    name=configuration.get("environment_name")
    reviewer=configuration.get("reviewer_id")
    require(all(type(x) is int and x>0 for x in (run_id,workflow_id,env,reviewer))
            and isinstance(name,str) and name.strip(),"trusted provider configuration required")
    require(run.get("id")==run_id and run.get("workflow_id")==workflow_id
            and run.get("run_attempt")==1 and run.get("event")=="pull_request_target"
            and run.get("repository",{}).get("full_name")==p and run.get("head_sha")==h,
            "native run candidate identity mismatch")
    prs=run.get("pull_requests")
    require(isinstance(prs,list),"incomplete provider PR inventory")
    if prs:
        require(any(pr.get("base",{}).get("sha")==b and pr.get("head",{}).get("sha")==h
                    for pr in prs),"native run PR base mismatch")
    require(isinstance(history,list),"native approval history required")
    records=[item for item in history if any(e.get("id")==env and e.get("name")==name
             for e in item.get("environments",[]))]
    require(len(records)<=1,"ambiguous native review history")
    result={**dict(zip(("project_id","base","head"),(p,b,h))),
            "run_id":run_id,"status":report["status"]}
    if records:
        item=records[0]
        require(item.get("user",{}).get("id")==reviewer
                and item.get("state") in {"approved","rejected"},"unexpected native reviewer or decision")
        # GitHub approval history may omit decision timestamps. Never substitute
        # environment creation time or workflow completion for review wait.
        result["review"]={"environment_id":env,"reviewer_id":reviewer,"state":item["state"],
                          "requested_at":None,"decided_at":None}
    return result

def metrics(records):
    require(isinstance(records,list),"records must be a list")
    observations={}
    decisions={}
    for row in records:
        key=candidate(row)
        run=row.get("run_id")
        require(type(run) is int and run>0,"provider run id required")
        status=row.get("status")
        require(status in {"PASS","BLOCKED","REVIEW_REQUIRED"},"invalid gate status")
        # A run may report preflight then final. Count each exact candidate
        # once; count review events by provider run and environment.
        observations.setdefault(key,set()).add(status)
        review=row.get("review")
        if review is None:
            continue
        env=review.get("environment_id")
        actor=review.get("reviewer_id")
        state=review.get("state")
        require(type(env) is int and env>0 and type(actor) is int and actor>0
                and state in {"approved","rejected"},"invalid provider review event")
        requested,decided=review.get("requested_at"),review.get("decided_at")
        if requested is not None: timestamp(requested)
        if decided is not None: timestamp(decided)
        elapsed=None if requested is None or decided is None else (timestamp(decided)-timestamp(requested)).total_seconds()
        require(elapsed is None or elapsed>=0,"negative review wait")
        event=(key[0],run,env)
        value=(key,actor,state,elapsed)
        if event in decisions:
            prior=decisions[event]
            require(prior[:3]==value[:3] and (prior[3] is None or elapsed is None or prior[3]==elapsed),
                    "conflicting review event")
            if elapsed is None:
                value=prior
        decisions[event]=value
    reviewed={v[0] for v in decisions.values()}
    passed={k for k,s in observations.items() if "PASS" in s}
    return {"observed_candidates":len(observations),
            "passed_candidates":len(passed),
            "candidates_with_review_required_observed":sum("REVIEW_REQUIRED" in s for s in observations.values()),
            "candidates_with_blocked_observed":sum("BLOCKED" in s for s in observations.values()),
            "candidates_with_recorded_human_review":len(reviewed),
            "passed_without_recorded_human_review":len(passed-reviewed),
            "approved_events":sum(v[2]=="approved" for v in decisions.values()),
            "rejected_events":sum(v[2]=="rejected" for v in decisions.values()),
            "review_wait_seconds":sum(v[3] for v in decisions.values() if v[3] is not None) if any(v[3] is not None for v in decisions.values()) else None,
            "review_wait_events_measured":sum(v[3] is not None for v in decisions.values()),
            "review_wait_events_unknown":sum(v[3] is None for v in decisions.values()),
            "complete_provider_history_verified":False,
            "advisory_only":True,"grants_authority":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=("action","metrics","review-packet","native-record"))
    a=parser.parse_args()
    try:
        payload=json.load(sys.stdin)
        result=(action(payload["report"],payload["expected"]) if a.command=="action" else
                review_packet(payload["report"],payload["expected"],payload["action"],payload["evidence"])
                if a.command=="review-packet" else
                native_record(payload["report"],payload["expected"],payload["run"],payload["history"],payload["configuration"])
                if a.command=="native-record" else metrics(payload))
        print(json.dumps(result,ensure_ascii=True,indent=2))
        return 0
    except (ValueError,TypeError,KeyError,AttributeError) as exc:
        print(json.dumps({"status":"INVALID","reason":str(exc)}),file=sys.stderr)
        return 1

if __name__=="__main__":
    sys.exit(main())
