"""Exercise trusted adapter flow with simulated Git/API; no App key or network."""
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

P=Path(__file__).with_name("trusted-fde-admission.py")
S=importlib.util.spec_from_file_location("trusted_fde_admission",P)
A=importlib.util.module_from_spec(S);S.loader.exec_module(A)

class NativeAdapterTests(unittest.TestCase):
    base="a"*40
    head="b"*40
    digest="c"*64

    def git(self,*args):
        if args[:2]==("rev-parse","HEAD"):return self.base
        if args[:2]==("rev-parse","FETCH_HEAD"):return self.head
        if args[0]=="ls-remote":return self.base+"\trefs/heads/main"
        return ""

    def gate(self,cmd,env,**kw):
        self.calls.append(env.get("FDE_TRANSITION_APPROVAL"))
        self.assertNotIn("FDE_NATIVE_REVIEW_TOKEN",env)
        self.assertNotIn("FDE_APP_PRIVATE_KEY",env)
        approved=env.get("FDE_TRANSITION_APPROVAL")==self.digest
        report={"base":self.base,"head":self.head,"project_id":A.REPO,
                "kind":"transition","status":"PASS" if approved else "REVIEW_REQUIRED",
                "approval_digest":self.digest,"stage_checks":{"complete:A":"PASS" if approved else "REVIEW_REQUIRED",
                "enter:B":"PASS" if approved else "REVIEW_REQUIRED"}}
        return SimpleNamespace(returncode=0 if approved else 2,stdout=json.dumps(report))

    def run_check(self,approved,expected=None,review_error=None):
        self.calls=[]
        with patch.dict(os.environ,{"FDE_TRANSITION_APPROVAL":self.digest,
                "FDE_NATIVE_EXPECTED_DIGEST":expected or self.digest,
                "FDE_NATIVE_REVIEW_TOKEN":"synthetic-read-token",
                "FDE_APP_PRIVATE_KEY":"synthetic-key"},clear=True),patch.object(A,"git",side_effect=self.git), \
                patch.object(A.subprocess,"run",side_effect=self.gate), \
                patch.object(A,"verify_native_review",return_value={"run_id":1},side_effect=review_error) as review:
            r=A.check(self.base,self.head,1,approved=approved)
            return r,review.call_count

    def test_legacy_digest_ignored(self):
        r,count=self.run_check(False)
        self.assertFalse(r["passed"])
        self.assertEqual(r["status"],"REVIEW_REQUIRED")
        self.assertEqual(self.calls,[""])
        self.assertEqual(count,0)

    def test_approved_exact_digest(self):
        r,count=self.run_check(True)
        self.assertTrue(r["passed"])
        self.assertEqual(self.calls,["",self.digest])
        self.assertEqual(count,1)
        self.assertEqual(json.loads(r["stage_summary"]),{"complete:A":"PASS","enter:B":"PASS"})
        self.assertEqual(r["native_receipt"],{"run_id":1})

    def test_wrong_digest_does_not_sign(self):
        with self.assertRaises(ValueError):self.run_check(True,"d"*64)
        self.assertEqual(self.calls,[""])

    def test_missing_review_does_not_sign(self):
        with self.assertRaises(ValueError):self.run_check(True,review_error=ValueError("no review"))
        self.assertEqual(self.calls,[""])

    def test_read_only_provider_binding(self):
        run={"id":1,"run_attempt":1,"event":"pull_request_target","workflow_id":A.WORKFLOW_ID,
             "repository":{"full_name":A.REPO}}
        environment={"id":7,"name":A.REVIEW_ENV,"deployment_branch_policy":{"custom_branch_policies":True,"protected_branches":False},
                     "protection_rules":[{"type":"required_reviewers","reviewers":[{"type":"User","reviewer":{"id":A.OWNER_ID}}]}]}
        history=[{"state":"approved","user":{"id":A.OWNER_ID},"environments":[{"id":7,"name":A.REVIEW_ENV}]}]
        branches={"total_count":1,"branch_policies":[{"name":"main","type":"branch"}]}
        env={"FDE_NATIVE_REVIEW_TOKEN":"synthetic","GITHUB_RUN_ID":"1","GITHUB_RUN_ATTEMPT":"1","GITHUB_REF":"refs/heads/main"}
        with patch.dict(os.environ,env,clear=True),patch.object(A,"api",side_effect=[run,environment,history,branches]) as api:
            self.assertEqual(A.verify_native_review()["reviewer_id"],A.OWNER_ID)
            self.assertTrue(all(c.args[0]=="GET" and c.args[2]=="synthetic" for c in api.call_args_list))
        branches["branch_policies"][0]["type"]="tag"
        with patch.dict(os.environ,env,clear=True),patch.object(A,"api",side_effect=[run,environment,history,branches]):
            with self.assertRaises(ValueError):A.verify_native_review()
