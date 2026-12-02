import unittest
from economics import *

class Tests(unittest.TestCase):
    def test_battery(self): self.assertAlmostEqual(energy_cost(100,.1253,basis='battery',efficiency=.9)['energy_cost_usd'],13.9222222222)
    def test_grid(self): self.assertEqual(energy_cost(100,.1253,basis='grid')['energy_cost_usd'],12.53)
    def test_double_loss(self):
        with self.assertRaises(ValueError): energy_cost(100,.1,basis='grid',efficiency=.9)
    def test_zero_efficiency(self):
        with self.assertRaises(ValueError): energy_cost(100,.1,basis='battery',efficiency=0)
    def test_nan(self):
        with self.assertRaises(ValueError): energy_cost(float('nan'),.1,basis='grid')
    def test_demand(self): self.assertEqual(demand_charge(500,12),6000)
    def test_lifecycle(self): self.assertAlmostEqual(lifecycle_cost(250000,[15000]*5,.08),309890.650556,places=5)
    def test_zero_discount(self): self.assertEqual(lifecycle_cost(10,[2,3],0),15)
    def test_missing_cost(self):
        with self.assertRaises(ValueError): lifecycle_cost(None,[1],0)
    def test_fare(self): self.assertEqual(affordability(19200,100,4,300,8,30)['journey_usd'],72)
    def test_empty(self): self.assertIsNone(affordability(100,10,4,0,0,30)['fare_usd'])
    def test_capacity(self):
        with self.assertRaises(ValueError): affordability(100,10,4,41,0,30)
    def test_budget(self): self.assertFalse(affordability(19200,100,4,300,8,30)['budget_possible_at_capacity'])
    def test_zero_budget(self): self.assertIsNone(affordability(100,10,4,10,8,8)['required_annual_passengers'])
    def test_frontier(self):
        a=Alternative('a','x',10,5,20,True); b=Alternative('b','x',20,4,20,True); c=Alternative('c','x',30,20,20,True)
        self.assertEqual(pareto_frontier([a,b,c]),[a,c])
    def test_ties(self): self.assertEqual(len(pareto_frontier([Alternative(n,'x',10,20,20,True) for n in ['a','b']])),2)
    def test_insufficient(self): self.assertIsNone(intelligence_value(Alternative('a','x',100,20,20,True),Alternative('b','x',10,2,20,True))['roi'])
    def test_other_gate(self): self.assertIsNone(intelligence_value(Alternative('a','x',100,20,20,True),Alternative('b','x',10,20,20,False))['lifecycle_difference_usd'])
    def test_scope(self):
        with self.assertRaises(ValueError): intelligence_value(Alternative('a','x',100,20,20,True),Alternative('b','y',10,20,20,True))
    def test_savings(self): self.assertEqual(intelligence_value(Alternative('a','x',100,20,20,True),Alternative('b','x',10,20,20,True))['lifecycle_difference_usd'],90)
    def test_negative_savings(self): self.assertEqual(intelligence_value(Alternative('a','x',10,20,20,True),Alternative('b','x',100,20,20,True))['lifecycle_difference_usd'],-90)
    def test_zero_roi_denominator(self): self.assertIsNone(intelligence_value(Alternative('a','x',10,20,20,True),Alternative('b','x',0,20,20,True))['roi'])
    def test_bad_counts(self):
        with self.assertRaises(ValueError): Alternative('a','x',10,21,20,True)

if __name__=='__main__': unittest.main()
