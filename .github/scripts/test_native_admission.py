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

class ControlReviewTests(unittest.TestCase):
    base=NativeAdapterTests.base
    head=NativeAdapterTests.head
    def git(self,*args):
        if args[0]=='diff':return '.github/scripts/trusted-fde-admission.py'
        return NativeAdapterTests.git(self,*args)

    def gate(self,cmd,env,**kw):
        self.calls.append(env.get('FDE_TRANSITION_APPROVAL'))
        report={'base':self.base,'head':self.head,'project_id':A.REPO,
                'kind':'ordinary','status':'BLOCKED','changes':[],
                'approved_stage_checks':{'enter:REVIEW':'PASS'}}
        return SimpleNamespace(returncode=1,stdout=json.dumps(report))

    def control(self,approved=True,error=None,expected=None):
        self.calls=[]
        report=json.loads(self.gate([],{}).stdout)
        with patch.object(A,'git',side_effect=self.git):
            digest=A.control_candidate(self.base,self.head,1,report)['approval_digest']
        self.calls=[]
        with patch.dict(os.environ,{'FDE_NATIVE_EXPECTED_DIGEST':expected or digest},clear=True),patch.object(A,'git',side_effect=self.git),patch.object(A.subprocess,'run',side_effect=self.gate),patch.object(A,'verify_native_review',return_value={'run_id':1}) as review,patch.object(A,'verify_control_checks',side_effect=error) as checks:
            result=A.check(self.base,self.head,1,approved=approved)
            return result,review.call_count,checks.call_count

    def test_control_waits_without_approval(self):
        result,reviews,checks=self.control(False)
        self.assertFalse(result['passed']);self.assertEqual(result['kind'],'control')
        self.assertEqual((reviews,checks),(0,0))
    def test_control_approved_exact(self):
        result,reviews,checks=self.control()
        self.assertTrue(result['passed']);self.assertEqual(result['kind'],'control')
        self.assertEqual((reviews,checks),(1,1))
    def test_control_wrong_digest_rejected(self):
        with self.assertRaises(ValueError):self.control(expected='d'*64)
    def test_control_unresolved_review_rejected(self):
        with self.assertRaises(ValueError):self.control(error=ValueError('review unresolved'))
    def test_control_never_includes_business_state_or_unknown_paths(self):
        report={'kind':'ordinary','status':'BLOCKED','approved_stage_checks':{'enter:REVIEW':'PASS'}}
        for path in ('.github/fde-stage-state.json','Noema/docs/04_frontend-prototype/assets/app.js','Noema/backend/app.py','unknown',''):
            with self.subTest(path=path),patch.object(A,'git',return_value=path):
                self.assertIsNone(A.control_candidate(self.base,self.head,1,report))
    def test_control_requires_valid_baseline_checks(self):
        for stages in ({},{'enter:REVIEW':'BLOCKED'}):
            with patch.object(A,'git',side_effect=self.git):
                self.assertIsNone(A.control_candidate(self.base,self.head,1,{'kind':'ordinary','status':'BLOCKED','approved_stage_checks':stages}))

    def test_preflight_rejects_wrong_app_stale_or_pending(self):
        good={'name':'candidate-control-preflight','app':{'id':15368},'head_sha':self.head,'status':'completed','conclusion':'success'}
        for changes in ({'app':{'id':1}},{'head_sha':'e'*40},{'status':'in_progress'},{'conclusion':'failure'}):
            with self.subTest(changes=changes),patch.dict(os.environ,{'FDE_NATIVE_REVIEW_TOKEN':'synthetic'},clear=True),patch.object(A,'api',return_value={'total_count':1,'check_runs':[{**good,**changes}]}):
                with self.assertRaises(ValueError):A.verify_control_checks(self.head,1)

    def test_control_rejects_reverted_business_change_in_history(self):
        report={'kind':'ordinary','status':'BLOCKED','approved_stage_checks':{'enter:REVIEW':'PASS'},'changes':[{'path':'.github/fde-stage-state.json'}]}
        with patch.object(A,'git',side_effect=self.git):
            self.assertIsNone(A.control_candidate(self.base,self.head,1,report))



class ControlScopeTests(unittest.TestCase):
    def candidate(self, paths, stages=None, status="BLOCKED", kind="ordinary"):
        report={"kind":kind,"status":status,"approved_stage_checks":stages if stages is not None else {"BU":"PASS","REVIEW":"PASS"}}
        with patch.object(A,"git",return_value="\n".join(paths)):
            return A.control_candidate("a"*40,"b"*40,54,report)

    def test_skill_sync_requires_independent_review(self):
        result=self.candidate([".agents/skills/product-prd/SKILL.md"])
        self.assertEqual(result["status"],"REVIEW_REQUIRED")
        self.assertEqual(result["kind"],"control")
        self.assertEqual(len(result["approval_digest"]),64)

    def test_skill_and_adapter_sync(self):
        self.assertIsNotNone(self.candidate([".agents/skills/workflow-governance/scripts/guard.py", ".github/scripts/trusted-fde-admission.py"]))

    def test_unrelated_or_frozen_paths_rejected(self):
        for path in ["Noema/docs/PRD.md",".github/fde-stage-state.json","AGENTS.md","Noema/docs/03_prototype-design/verification.md",".agents/skills-evil/file","Noema/frontend/app.js"]:
            with self.subTest(path=path):
                self.assertIsNone(self.candidate([".agents/skills/product-prd/SKILL.md",path]))

    def test_incomplete_stage_evidence_rejected(self):
        for stages in [{},{"REVIEW":"BLOCKED"},{"BU":"PASS","REVIEW":"REVIEW_REQUIRED"}]:
            self.assertIsNone(self.candidate([".agents/skills/product-prd/SKILL.md"],stages=stages))

    def test_not_an_ordinary_blocked_candidate(self):
        self.assertIsNone(self.candidate([],status="BLOCKED"))
        self.assertIsNone(self.candidate([".agents/skills/product-prd/SKILL.md"],kind="transition"))
        self.assertIsNone(self.candidate([".agents/skills/product-prd/SKILL.md"],status="PASS"))

    def test_digest_binds_exact_paths_and_head(self):
        one=self.candidate([".agents/skills/product-prd/SKILL.md"])
        two=self.candidate([".agents/skills/product-spec/SKILL.md"])
        self.assertNotEqual(one["approval_digest"],two["approval_digest"])
