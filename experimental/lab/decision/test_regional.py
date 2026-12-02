import unittest
from regional import *

def j(name='ground',ride=60,fare=10,available=True,od='A-B'):
    return Journey(name,od,'weekday',5,5,ride,0,5,fare,0,available)

class Tests(unittest.TestCase):
    def test_total(self): self.assertEqual(j().metrics(12),dict(minutes=75,cost_usd=10,generalized_cost_usd=25))
    def test_negative(self):
        with self.assertRaises(ValueError): j(ride=-1).metrics(0)
    def test_nan(self):
        with self.assertRaises(ValueError): j(fare=float('nan')).metrics(0)
    def test_crossover(self): self.assertAlmostEqual(crossover(40,120,30),30)
    def test_no_crossover(self): self.assertIsNone(crossover(40,40,30))
    def test_ratio(self): self.assertAlmostEqual(crossover(40,120,30,1.5),40)
    def test_zero_speed(self):
        with self.assertRaises(ValueError): crossover(0,120,30)
    def test_share(self): self.assertEqual(accessibility(100,40,10)['no_vehicle_share'],.25)
    def test_zero_households(self): self.assertIsNone(accessibility(0,0,0)['no_vehicle_share'])
    def test_bad_counts(self):
        with self.assertRaises(ValueError): accessibility(100,10,11)
    def test_dominated(self): self.assertFalse(compare([j(),j('air',70,20)],0)[1]['pareto'])
    def test_tradeoff(self): self.assertTrue(all(r['pareto'] for r in compare([j(),j('air',20,50)],0)))
    def test_unknown_availability(self): self.assertIsNone(compare([j(available=None)],0)[0]['pareto'])
    def test_unmatched(self):
        with self.assertRaises(ValueError): compare([j(),j('air',od='B-C')],0)
    def test_missing(self): self.assertEqual(need_assessment({})['status'],'insufficient_evidence')
    def test_gap(self): self.assertEqual(need_assessment({'air_feasibility':False})['status'],'identified_gaps')
    def test_all(self): self.assertEqual(need_assessment(dict.fromkeys(REQUIRED,True))['status'],'further_study_supported')
    def test_no_approval(self): self.assertFalse(need_assessment(dict.fromkeys(REQUIRED,True))['approval'])
