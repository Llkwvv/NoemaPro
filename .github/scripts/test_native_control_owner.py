"""Exact owner scope rejects stale/mismatched review; no signing or credentials."""
import importlib.util
from pathlib import Path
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
if __name__=='__main__':unittest.main()
