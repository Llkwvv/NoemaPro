"""Exact owner scope rejects stale/mismatched review; no signing or credentials."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
S=importlib.util.spec_from_file_location('owner_control',Path(__file__).with_name('owner-approve-control.py'))
M=importlib.util.module_from_spec(S);S.loader.exec_module(M)
class ScopeTests(unittest.TestCase):
 def data(self,base='a'*40,head='b'*40,state='open'):
  return {'state':state,'draft':True,'base':{'sha':base},'head':{'sha':head}}
 def test_exact(self):
  with patch.object(M,'gh',side_effect=[self.data(),{'object':{'sha':'a'*40}}]):self.assertEqual(M.scope(44,'a'*40,'b'*40)['state'],'open')
 def test_stale_main(self):
  with patch.object(M,'gh',side_effect=[self.data(),{'object':{'sha':'c'*40}}]):
   with self.assertRaises(ValueError):M.scope(44,'a'*40,'b'*40)
 def test_changed_head(self):
  with patch.object(M,'gh',side_effect=[self.data(head='c'*40),{'object':{'sha':'a'*40}}]):
   with self.assertRaises(ValueError):M.scope(44,'a'*40,'b'*40)
 def test_closed(self):
  with patch.object(M,'gh',side_effect=[self.data(state='closed'),{'object':{'sha':'a'*40}}]):
   with self.assertRaises(ValueError):M.scope(44,'a'*40,'b'*40)
class SigningBoundaryReached(Exception):
 pass

class WorkflowRunTests(unittest.TestCase):
 base='a'*40
 head='b'*40
 def run_data(self,sha=None,number=44,head=None,status='completed',ident=1):
  return {'id':ident,'head_sha':sha or self.base,'status':status,
          'pull_requests':[{'number':number,'head':{'sha':head or self.head}}]}
 def exercise(self,runs,accepted,draft=False,prior=None,preflight='success',pending=False):
  args=SimpleNamespace(pr=44,base=self.base,head=self.head,key_file='never-read',approve_exact_candidate=True)
  item={'draft':draft}
  calls=0
  def api(path):
   nonlocal calls
   if '/actions/workflows/' in path:
    calls+=1
    return {'workflow_runs':prior if draft and calls==1 else runs}
   return {'check_runs':[{'name':'candidate-control-preflight','status':'completed','conclusion':preflight}]+
           ([{'name':'other','status':'in_progress'}] if pending else [])}
  with patch.object(M,'scope',return_value=item),patch.object(M,'gh',side_effect=api), \
       patch.object(M.time,'sleep'),patch.object(M,'review_ready') as review,patch.object(M.subprocess,'run') as ready, \
       patch.object(M.Path,'read_bytes',side_effect=SigningBoundaryReached) as key, \
       patch.object(M,'request') as publish:
   with self.assertRaises(SigningBoundaryReached if accepted else ValueError):M.approve(args)
   self.assertEqual(key.call_count,1 if accepted else 0)
   publish.assert_not_called()
   self.assertEqual(review.call_count,1 if accepted else 0)
   self.assertEqual(ready.call_count,1 if draft else 0)
 def test_completed_base_run(self):self.exercise([self.run_data()],True)
 def test_completed_candidate_run(self):self.exercise([self.run_data(sha=self.head)],True)
 def test_unrelated_workflow_sha(self):self.exercise([self.run_data(sha='c'*40)],False)
 def test_other_pr(self):self.exercise([self.run_data(number=45)],False)
 def test_stale_candidate(self):self.exercise([self.run_data(head='c'*40)],False)
 def test_running_workflow(self):self.exercise([self.run_data(status='in_progress')],False)
 def test_failed_preflight(self):self.exercise([self.run_data()],False,preflight='failure')
 def test_pending_check(self):self.exercise([self.run_data()],False,pending=True)
 def test_draft_old_run_excluded(self):
  run=self.run_data()
  self.exercise([run],False,draft=True,prior=[run])
 def test_draft_fresh_run(self):
  self.exercise([self.run_data(ident=2)],True,draft=True,prior=[self.run_data()])

class ReviewTests(unittest.TestCase):
 def receipt(self,head='b'*40,status='completed',unresolved=False,login='chatgpt-codex-connector[bot]'):
  return {'user':{'login':login,'type':'Bot'},'body':'<!-- codex-review-state:v1 '+json.dumps({'code_review':{'commit_sha':head,'status':status,'has_unresolved_findings':unresolved}})+' -->'}
 def threads(self,resolved=True,more=False):
  return {'nodes':[{'isResolved':resolved}],'pageInfo':{'hasNextPage':more}}
 def test_exact_completed(self):M.review_state([self.receipt()],self.threads(),'b'*40)
 def test_reject_incomplete_or_wrong_review(self):
  for comments in ([],[self.receipt(head='c'*40)],[self.receipt(status='running')],[self.receipt(unresolved=True)],[self.receipt(login='other')]):
   with self.subTest(comments=comments),self.assertRaises(ValueError):M.review_state(comments,self.threads(),'b'*40)
 def test_reject_unresolved_or_unread_threads(self):
  for threads in (self.threads(resolved=False),self.threads(more=True)):
   with self.subTest(threads=threads),self.assertRaises(ValueError):M.review_state([self.receipt()],threads,'b'*40)
 def test_review_failure_prevents_key_access(self):
  # Reuse the actual approval path and prove review failure precedes key access.
  def fail(*args):raise ValueError('unresolved review')
  with patch.object(M,'review_ready',side_effect=fail),patch.object(M,'scope',return_value={'draft':False}),patch.object(M,'gh',side_effect=lambda p:{'workflow_runs':[WorkflowRunTests().run_data()]} if '/actions/' in p else {'check_runs':[{'name':'candidate-control-preflight','status':'completed','conclusion':'success'}]}),patch.object(M.Path,'read_bytes') as key,patch.object(M,'request') as publish:
   with self.assertRaises(ValueError):M.approve(SimpleNamespace(pr=44,base='a'*40,head='b'*40,key_file='never-read',approve_exact_candidate=True))
   key.assert_not_called();publish.assert_not_called()

if __name__=='__main__':unittest.main()
