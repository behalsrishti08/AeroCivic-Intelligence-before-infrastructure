import unittest
from decision import *
class Tests(unittest.TestCase):
 def c(self,name,cost,p=20,eng=True,ev=True,cap=10,scope='x'):
  return Candidate(Alternative(name,scope,cost,p,20,True),eng,ev,cap)
 def j(self,name,t,c,available=True): return Journey(name,'od','s',0,0,t,0,0,c,0,available)
 def test_minimum(self): self.assertEqual(minimum_infrastructure([self.c('a',50),self.c('b',20)],100)['winners'],['b'])
 def test_insufficient(self): self.assertEqual(minimum_infrastructure([self.c('a',1,2)],100)['winners'],[])
 def test_unknown(self): self.assertEqual(minimum_infrastructure([self.c('a',1,eng=None)],100)['winners'],[])
 def test_evidence(self): self.assertEqual(minimum_infrastructure([self.c('a',1,ev=False)],100)['winners'],[])
 def test_budget(self): self.assertEqual(minimum_infrastructure([self.c('a',1,cap=101)],100)['winners'],[])
 def test_tie(self): self.assertEqual(minimum_infrastructure([self.c('b',1),self.c('a',1)],100)['winners'],['a','b'])
 def test_scope(self):
  with self.assertRaises(ValueError): minimum_infrastructure([self.c('a',1),self.c('b',2,scope='y')],100)
 def test_whatif(self):
  j=self.j('a',60,15); r=what_if_journey(j,{'wait':10},60); self.assertEqual(r['delta']['generalized_cost_usd'],10); self.assertEqual(j.wait,0)
 def test_whatif_invalid(self):
  with self.assertRaises(ValueError): what_if_journey(self.j('a',1,1),{'available':True},1)
 def test_reversal(self): self.assertAlmostEqual(reversal(self.j('g',77.5,15),self.j('a',52.5,72),20)['equal_cost_value_of_time'],136.8)
 def test_unavailable(self): self.assertIsNone(reversal(self.j('g',77.5,15),self.j('a',52.5,72,None),20)['preference'])
 def test_equal(self): self.assertTrue(reversal(self.j('g',10,5),self.j('a',10,5),20)['equal_for_all_values_of_time'])
 def test_negative_threshold(self): self.assertIsNone(reversal(self.j('g',10,5),self.j('a',20,10),20)['equal_cost_value_of_time'])
if __name__=='__main__': unittest.main()
