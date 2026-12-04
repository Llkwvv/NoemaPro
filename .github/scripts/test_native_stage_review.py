"""Provider response contract regressions; no live credentials."""
import copy
import importlib.util
from pathlib import Path
import unittest
P=Path(__file__).resolve().parents[2]/".agents/skills/workflow-governance/scripts/native_stage_review.py"
S=importlib.util.spec_from_file_location("native_stage_review",P)
N=importlib.util.module_from_spec(S);S.loader.exec_module(N)
class NativeReviewTests(unittest.TestCase):
    def fixture(self):
        return dict(run={"id":1,"run_attempt":1,"event":"pull_request_target","workflow_id":9,
                         "repository":{"full_name":"example/repo"}},
                    history=[{"state":"approved","user":{"id":42},"environments":[{"id":7,"name":"fde-stage-review"}]}],
                    environment={"id":7,"name":"fde-stage-review","protection_rules":[{"type":"required_reviewers",
                    "reviewers":[{"type":"User","reviewer":{"id":42,"login":"owner"}}]}]},
                    run_id=1,run_attempt=1,repository="example/repo",workflow_id=9,
                    environment_name="fde-stage-review",reviewer_id=42)
    def test_valid(self):
        self.assertEqual(N.validate_review(**self.fixture())["reviewer_id"],42)
    def test_missing_history(self):
        a=self.fixture();a["history"]=[]
        with self.assertRaises(ValueError):N.validate_review(**a)
    def test_rejected(self):
        a=self.fixture();a["history"][0]["state"]="rejected"
        with self.assertRaises(ValueError):N.validate_review(**a)
    def test_wrong_user(self):
        a=self.fixture();a["history"][0]["user"]["id"]=99
        with self.assertRaises(ValueError):N.validate_review(**a)
    def test_wrong_environment(self):
        a=self.fixture();a["history"][0]["environments"][0]["id"]=8
        with self.assertRaises(ValueError):N.validate_review(**a)
    def test_no_required_reviewer(self):
        a=self.fixture();a["environment"]["protection_rules"]=[]
        with self.assertRaises(ValueError):N.validate_review(**a)
    def test_additional_reviewer(self):
        a=self.fixture();a["environment"]["protection_rules"][0]["reviewers"].append({"type":"User","reviewer":{"id":99}})
        with self.assertRaises(ValueError):N.validate_review(**a)
    def test_repeat_attempt(self):
        a=self.fixture();a["run_attempt"]=2
        with self.assertRaises(ValueError):N.validate_review(**a)
    def test_wrong_workflow(self):
        a=self.fixture();a["run"]["workflow_id"]=8
        with self.assertRaises(ValueError):N.validate_review(**a)
    def test_duplicate_or_rejected_review(self):
        a=self.fixture();r=copy.deepcopy(a["history"][0]);r["state"]="rejected";a["history"].append(r)
        with self.assertRaises(ValueError):N.validate_review(**a)
    def test_wrong_run(self):
        a=self.fixture();a["run_id"]=2
        with self.assertRaises(ValueError):N.validate_review(**a)
