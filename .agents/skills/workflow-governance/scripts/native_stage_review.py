#!/usr/bin/env python3
"""Validate GitHub's independent environment review history for a trusted run.

Caller must run protected workflow code, revalidate exact base/head and use
a read-only Actions token. Never accept candidate supplied API responses.
No network or permission mutation here; provider API access is injected.
"""
from __future__ import annotations
import re

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def validate_review(*, run, history, environment, run_id, run_attempt,
                    repository, workflow_id, environment_name, reviewer_id):
    require(type(run_id) is int and run_id>0 and type(run_attempt) is int and run_attempt==1,
            "native review requires fresh first-attempt trusted run")
    require(isinstance(run,dict) and run.get("id")==run_id and run.get("run_attempt")==run_attempt
            and run.get("event")=="pull_request_target" and run.get("workflow_id")==workflow_id
            and run.get("repository",{}).get("full_name")==repository,
            "unexpected trusted workflow run identity")
    require(isinstance(environment,dict) and environment.get("name")==environment_name
            and type(environment.get("id")) is int and environment["id"]>0,
            "expected review environment missing")
    rules=environment.get("protection_rules")
    require(isinstance(rules,list),"review protection rules not visible")
    reviewers=[r for r in rules if r.get("type")=="required_reviewers"]
    require(len(reviewers)==1 and type(reviewer_id) is int and reviewer_id>0,
            "required owner reviewer protection missing")
    people=reviewers[0].get("reviewers")
    require(isinstance(people,list) and len(people)==1 and people[0].get("type")=="User"
            and people[0].get("reviewer",{}).get("id")==reviewer_id,
            "reviewer list does not match independent authority")
    # A main-only deployment branch restriction must also be independently
    # verified at deployment; exact PR base/ref checks remain mandatory.
    require(isinstance(history,list),"approval history unavailable")
    relevant=[]
    for record in history:
        envs=record.get("environments",[])
        require(isinstance(envs,list),"invalid approval environments")
        if any(e.get("id")==environment["id"] and e.get("name")==environment_name for e in envs):
            relevant.append(record)
    require(len(relevant)==1,"require exactly one explicit environment review on this fresh run")
    review=relevant[0]
    require(review.get("state")=="approved" and review.get("user",{}).get("id")==reviewer_id,
            "independent owner approval missing, rejected or wrong reviewer")
    return {"run_id":run_id,"run_attempt":run_attempt,"environment":environment_name,
            "environment_id":environment["id"],"reviewer_id":reviewer_id}
