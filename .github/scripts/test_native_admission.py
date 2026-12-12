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

class MigrationGitTests(unittest.TestCase):
    """Real Git objects and real Guard; no network, credentials or approvals."""
    def setUp(self):
        import tempfile, subprocess
        self.temp=tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.repo=Path(self.temp.name)/"repo"
        subprocess.run(["git","clone","--quiet","--shared","--no-checkout",str(A.ROOT),str(self.repo)],check=True)
        # Approved pre-migration snapshot, available in the full CI history.
        # Future migration/D04 checkouts must not become this fixture's input.
        self.base="ab228e215e52239d25c651be0986a44c4ab103bb"
        self.git("checkout","--quiet","-B","main",self.base)
        self.git("config","user.name","Synthetic"); self.git("config","user.email","synthetic@example.invalid")
        self.git("checkout","--quiet","-b","candidate")
        self.patch=patch.object(A,"ROOT",self.repo); self.patch.start(); self.addCleanup(self.patch.stop)
        self.H=A.hosted_module()

    def git(self,*args):
        import subprocess
        return subprocess.check_output(["git","-C",str(self.repo),*args],stderr=subprocess.PIPE,text=True).strip()

    def candidate(self, mutate=None):
        import sys
        sys.path.insert(0,str(A.GATE.parent))
        import guided_workflow
        state=self.H.read_state(self.repo,self.base)
        archived=self.repo/A.ARCHIVE_SCOPE;archived.parent.mkdir(parents=True,exist_ok=True)
        archived.write_bytes((self.repo/"AGENTS.md").read_bytes())
        for name in ("AGENTS.md","Noema/AGENTS.md"):
            path,old,new=guided_workflow.plan_agents(self.repo,name);path.write_bytes(new)
        state=A.migration_state(state)
        if mutate:mutate(state)
        (self.repo/self.H.STATE).write_text(json.dumps(state),encoding="utf-8")
        self.git("add","--",*sorted(A.MIGRATION_PATHS));self.git("commit","--quiet","-m","synthetic migration")
        return self.git("rev-parse","HEAD")

    def test_exact_migration_waits_for_independent_native_approval(self):
        head=self.candidate();self.git("checkout","--quiet","--detach",self.base)
        result=A.migration_candidate(self.base,head,58)
        self.assertEqual(result["status"],"REVIEW_REQUIRED")
        self.assertTrue(result["migration"])
        self.assertEqual(set(result["approved_stage_checks"].values()),{"PASS"})
        self.assertTrue(any(r["action"]=="stage-enter:D04" for r in result["review_requests"]))
        old=self.H.read_state(self.repo,self.base);new=self.H.read_state(self.repo,head)
        self.assertEqual(old["completed"],new["completed"])
        self.assertEqual(self.git("rev-parse",self.base+":AGENTS.md"),self.git("rev-parse",head+":"+A.ARCHIVE_SCOPE))
        # Synthetic native authority: verify the new stage entry really uses
        # the original Guard signature path, not just the state label.
        approved=A.migration_candidate(self.base,head,58,approved=True)
        self.assertEqual(approved["status"],"PASS")
        self.assertEqual(approved["approval_digest"],result["approval_digest"])
        self.assertEqual(approved["approved_stage_checks"]["enter:D04"],"PASS")

    def test_cannot_open_engineering_or_rewrite_frozen_evidence(self):
        def change(state):
            next(r for r in state["policy"]["routes"] if r["id"]=="locked-formal")["kind"]="authorized-current"
        head=self.candidate(change)
        with self.assertRaisesRegex(ValueError,"unapproved migration"):A.migration_candidate(self.base,head,58)

    def test_historical_authority_bytes_must_survive(self):
        self.candidate();p=self.repo/A.ARCHIVE_SCOPE;p.write_bytes(p.read_bytes()+b"\nchanged")
        self.git("add","--",A.ARCHIVE_SCOPE);self.git("commit","--quiet","--amend","--no-edit")
        with self.assertRaisesRegex(ValueError,"byte-identical"):A.migration_candidate(self.base,self.git("rev-parse","HEAD"),58)

    def test_agents_cannot_smuggle_new_project_instructions(self):
        self.candidate();p=self.repo/"AGENTS.md";p.write_text(p.read_text()+"\nUnexpected authority\n")
        self.git("add","AGENTS.md");self.git("commit","--quiet","--amend","--no-edit")
        with self.assertRaisesRegex(ValueError,"incremental transformation"):A.migration_candidate(self.base,self.git("rev-parse","HEAD"),58)

    def test_empty_intermediate_commit_cannot_share_migration_approval(self):
        self.git("commit","--quiet","--allow-empty","-m","intermediate")
        head=self.candidate()
        with self.assertRaisesRegex(ValueError,"one direct"):A.migration_candidate(self.base,head,58)

    def test_missing_files_and_mixed_changes_not_a_migration(self):
        head=self.candidate();p=self.repo/"Noema/docs/exploration/synthetic.md";p.parent.mkdir(exist_ok=True);p.write_text("mixed")
        self.git("add","--",str(p));self.git("commit","--quiet","--amend","--no-edit")
        self.assertIsNone(A.migration_candidate(self.base,self.git("rev-parse","HEAD"),58))

    def test_formal_drafts_stay_ordinary_and_unknown_status_fails(self):
        p=self.repo/A.D04_PATHS[0];p.write_text("---\ndocument: prd\nstatus: draft\n---\n# Synthetic PRD\n")
        self.git("add",str(p));self.git("commit","--quiet","-m","draft")
        head=self.git("rev-parse","HEAD");report={"status":"PASS","kind":"ordinary","changes":[{"path":A.D04_PATHS[0]}]}
        self.assertEqual(A.formal_candidate(self.base,head,58,report)["kind"],"ordinary")
        p.write_text("---\ndocument: prd\nstatus: unknown\n---\n# Synthetic\n");self.git("add",str(p));self.git("commit","--quiet","--amend","--no-edit")
        with self.assertRaisesRegex(ValueError,"explicit draft or confirmed"):A.formal_candidate(self.base,self.git("rev-parse","HEAD"),58,report)

    def test_invalid_confirmed_prd_does_not_become_approval_request(self):
        p=self.repo/A.D04_PATHS[0];p.write_text("---\ndocument: prd\nstatus: confirmed\n---\n# Incomplete\n")
        self.git("add",str(p));self.git("commit","--quiet","-m","invalid confirmed")
        with self.assertRaisesRegex(ValueError,"formal Guard rejected"):
            A.formal_candidate(self.base,self.git("rev-parse","HEAD"),58,{"status":"PASS","changes":[{"path":A.D04_PATHS[0]}]})

    def test_psc_draft_requires_previously_merged_confirmed_prerequisites(self):
        p=self.repo/A.D04_PATHS[2];p.parent.mkdir(parents=True,exist_ok=True);p.write_text("---\ndocument: product-spec\nstatus: draft\n---\n# PSC\n")
        self.git("add",str(p));self.git("commit","--quiet","-m","premature PSC")
        with self.assertRaisesRegex(ValueError,"actually merged confirmed"):
            A.formal_candidate(self.base,self.git("rev-parse","HEAD"),58,{"status":"PASS","changes":[{"path":A.D04_PATHS[2]}]})


    def test_valid_formal_prd_reuses_actual_guard_signature_verification(self):
        spec=importlib.util.spec_from_file_location("native_prd_fixture",A.GATE.parents[2]/"product-prd/scripts/tests/test_validate_prd.py")
        fixture=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture)
        p=self.repo/A.D04_PATHS[0];p.write_text(fixture.valid_prd(),encoding="utf-8")
        self.git("add",str(p));self.git("commit","--quiet","-m","synthetic confirmed PRD")
        head=self.git("rev-parse","HEAD");ordinary={"status":"PASS","kind":"ordinary","changes":[{"path":A.D04_PATHS[0]}]}
        pending=A.formal_candidate(self.base,head,58,ordinary)
        self.assertEqual(pending["kind"],"formal");self.assertEqual(pending["status"],"REVIEW_REQUIRED")
        self.assertEqual(pending["review_requests"][0]["action"],"confirm-prd")
        # Synthetic native authority only; exercises real OpenSSH and Guard.
        verified=A.formal_candidate(self.base,head,58,ordinary,approved=True)
        self.assertEqual(verified["status"],"PASS")
        self.assertEqual(pending["approval_digest"],verified["approval_digest"])

    def test_valid_uiux_identity_requires_design_review(self):
        p=self.repo/A.D04_PATHS[1];p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text("---\ndocument: product-ui-ux\nstatus: confirmed\n---\n# Synthetic design\n"+"Actual synthetic design evidence\n"*10)
        self.git("add",str(p));self.git("commit","--quiet","-m","synthetic UIUX")
        report=A.formal_candidate(self.base,self.git("rev-parse","HEAD"),58,{"status":"PASS","changes":[{"path":A.D04_PATHS[1]}]})
        self.assertEqual(report["status"],"REVIEW_REQUIRED")
        self.assertIn("design-quality-and-actual-prototype",report["review_requests"][0]["review_required"])


class FormalNativeBoundaryTests(unittest.TestCase):
    def exercise(self, error=None, expected=None):
        base,head,digest="a"*40,"b"*40,"d"*64
        report={"base":base,"head":head,"project_id":A.REPO,"status":"PASS","kind":"ordinary","changes":[],"approved_stage_checks":{"enter:D04":"PASS"}}
        def git(*args):
            if args[:2]==("rev-parse","HEAD"):return base
            if args[:2]==("rev-parse","FETCH_HEAD"):return head
            if args[0]=="ls-remote":return base+"\trefs/heads/main"
            return ""
        transport=[]
        def formal(b,h,n,r,approved=False):
            transport.append(approved)
            return {**r,"kind":"formal","status":"PASS" if approved else "REVIEW_REQUIRED","approval_digest":digest}
        with patch.object(A,"git",side_effect=git),patch.object(A,"migration_candidate",return_value=None),patch.object(A,"control_candidate",return_value=None),patch.object(A,"formal_candidate",side_effect=formal),patch.object(A.subprocess,"run",return_value=SimpleNamespace(returncode=0,stdout=json.dumps(report))),patch.object(A,"verify_native_review",return_value={"run_id":1},side_effect=error),patch.object(A,"verify_control_checks"),patch.dict(os.environ,{"FDE_NATIVE_EXPECTED_DIGEST":expected or digest},clear=True):
            if error or expected:
                with self.assertRaises(ValueError):A.check(base,head,58,approved=True)
                self.assertEqual(transport,[False])
            else:
                result=A.check(base,head,58,approved=True)
                self.assertTrue(result["passed"]);self.assertEqual(transport,[False,True])
                self.assertEqual(result["admission"],{"risk":"L1","next_action":"none","manual_approval_required":False,"independent_review_reused":False})
    def test_native_approval_precedes_transport(self):self.exercise()
    def test_missing_native_approval_never_signs(self):self.exercise(error=ValueError("independent approval absent"))
    def test_wrong_exact_digest_never_signs(self):self.exercise(expected="e"*64)


class PostD04AgentsRefreshTests(unittest.TestCase):
    """Exact frozen-safe one-time AGENTS refresh, actual Git objects and gate."""
    def setUp(self):
        MigrationGitTests.setUp(self)
        self.base="b3e6dca63147bef45e9739d98f3078c9b2163cde"
        self.git("checkout","--quiet","-B","main",self.base)
        self.git("checkout","--quiet","-B","candidate",self.base)

    git = MigrationGitTests.git

    def refresh(self):
        for name in A.AGENTS_REFRESH_PINS:
            p=self.repo/name
            p.write_bytes(A.refresh_agents_bytes(p.read_bytes()))
        self.git("add","--",*sorted(A.AGENTS_REFRESH_PINS))
        self.git("commit","--quiet","-m","synthetic exact refresh")
        return self.git("rev-parse","HEAD")

    def report(self,head):
        return self.H.evaluate(self.repo,A.REPO,self.base,head)

    def test_exact_refresh_requires_independent_review(self):
        head=self.refresh()
        report=self.report(head)
        result=A.agents_refresh_candidate(self.base,head,61,report)
        self.assertEqual(result["status"],"REVIEW_REQUIRED")
        self.assertEqual(result["kind"],"control")
        self.assertEqual(result["approved_stage_checks"]["enter:D04"],"PASS")
        self.assertEqual(self.H.read_state(self.repo,self.base),self.H.read_state(self.repo,head))
        self.assertEqual(self.git("rev-parse",self.base+":"+A.ARCHIVE_SCOPE),
                         self.git("rev-parse",head+":"+A.ARCHIVE_SCOPE))
        for path,(_,after) in A.AGENTS_REFRESH_PINS.items():
            self.assertEqual(self.git("rev-parse",head+":"+path),after)

    def test_modified_agents_rejected(self):
        self.refresh();p=self.repo/"AGENTS.md";p.write_bytes(p.read_bytes()+b"extra authority")
        self.git("add","AGENTS.md");self.git("commit","--quiet","--amend","--no-edit")
        head=self.git("rev-parse","HEAD")
        with self.assertRaisesRegex(ValueError,"blob differs"):
            A.agents_refresh_candidate(self.base,head,61,self.report(head))

    def test_mixed_business_changes_not_refresh(self):
        self.refresh();p=self.repo/A.D04_PATHS[0];p.write_bytes(p.read_bytes()+b"\n# unrelated\n")
        self.git("add","--",A.D04_PATHS[0]);self.git("commit","--quiet","--amend","--no-edit")
        head=self.git("rev-parse","HEAD")
        self.assertIsNone(A.agents_refresh_candidate(self.base,head,61,self.report(head)))

    def test_draft_formal_prd_gate_works_without_client(self):
        p=self.repo/A.D04_PATHS[0]
        p.write_bytes(p.read_bytes()+b"\n<!-- synthetic candidate, never merge -->\n")
        self.git("add","--",A.D04_PATHS[0]);self.git("commit","--quiet","-m","synthetic ordinary draft")
        head=self.git("rev-parse","HEAD")
        report=self.report(head)
        self.assertEqual(report["status"],"PASS",report)
        self.assertEqual(A.formal_candidate(self.base,head,61,report)["kind"],"ordinary")


class AutomaticTechnicalAuthorizationTests(unittest.TestCase):
    base="a"*40
    head="b"*40
    def observations(self, owner=A.OWNER_ID, state="success", app=15368, pr_head=None):
        repo={"full_name":A.REPO}
        pr={"number":61,"state":"open","draft":False,"user":{"id":owner},
            "base":{"sha":self.base,"ref":"main","repo":repo},
            "head":{"sha":pr_head or self.head,"repo":repo}}
        rows=[{"name":name,"head_sha":self.head,"app":{"id":app},
               "status":"completed","conclusion":state}
              for name in ("candidate-control-preflight","noema-phase-gate")]
        return pr,{"total_count":len(rows),"check_runs":rows}
    def observe(self, **kw):
        pr,checks=self.observations(**kw)
        with patch.dict(os.environ,{"FDE_NATIVE_REVIEW_TOKEN":"synthetic"},clear=True),patch.object(A,"api",side_effect=[pr,checks]),patch.object(A,"git",return_value=self.base+" refs/heads/main"):
            return A.verify_technical_checks(self.base,self.head,61)
    def test_automatic_technical_review_is_not_human_receipt(self):
        result=self.observe()
        self.assertEqual(result["kind"],"standing_owner_technical_authorization")
        self.assertFalse(result["human_review_performed"])
    def test_wrong_owner_stale_head_failed_check_wrong_app_fail(self):
        for kwargs in ({"owner":1},{"pr_head":"c"*40},{"state":"failure"},{"app":1}):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                self.observe(**kwargs)
    def test_control_check_without_native_approval(self):
        fixture=ControlReviewTests()
        fixture.calls=[]
        receipt={"kind":"standing_owner_technical_authorization","human_review_performed":False}
        with patch.dict(os.environ,{},clear=True),patch.object(A,"git",side_effect=fixture.git),patch.object(A.subprocess,"run",side_effect=fixture.gate),patch.object(A,"verify_technical_checks",return_value=receipt) as auto,patch.object(A,"verify_native_review") as native,patch.object(A,"agents_refresh_candidate",return_value=None):
            result=A.check(fixture.base,fixture.head,61,technical_auto=True)
            self.assertTrue(result["passed"])
            self.assertEqual(result["technical_receipt"],receipt)
            self.assertEqual(result["native_receipt"],{})
            auto.assert_called_once();native.assert_not_called()
    def test_formal_or_transition_is_not_automatically_semantically_approved(self):
        fixture=NativeAdapterTests()
        fixture.calls=[]
        with patch.dict(os.environ,{},clear=True),patch.object(A,"git",side_effect=fixture.git),patch.object(A.subprocess,"run",side_effect=fixture.gate),patch.object(A,"verify_technical_checks") as auto,patch.object(A,"verify_native_review") as native,patch.object(A,"agents_refresh_candidate",return_value=None):
            result=A.check(fixture.base,fixture.head,61,technical_auto=True)
            self.assertFalse(result["passed"])
            self.assertEqual(result["status"],"REVIEW_REQUIRED")
            auto.assert_not_called();native.assert_not_called()
