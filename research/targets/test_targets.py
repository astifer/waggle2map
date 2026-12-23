import csv
import json
import unittest
import numpy as np
from analyze import PUBLIC, HERE, folds, past, virginia, germany, predict, temporal


class Targets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.va = virginia()
        cls.de = germany()

    def test_sources(self):
        self.assertEqual(len(set(self.va['bee'])), 73)
        self.assertEqual(len(self.va['site']), 859)
        self.assertEqual(len(self.de['site']), 2403)
        self.assertEqual(len(germany(subset=True)['site']), 2270)
        for d in (self.va,self.de):
            np.testing.assert_allclose(abs(d['u']),1)
            self.assertTrue(np.all(d['x']>0))

    def test_disjoint(self):
        for d,g in [(self.va,None),(self.de,None),(self.va,'bee'),(self.va,'hive')]:
            seen = np.zeros(len(d['x']))
            for train,test in folds(d,g):
                seen[test] += 1
                for col in ['site']+([g] if g else []):
                    self.assertFalse(set(d[col][train]) & set(d[col][test]))
            np.testing.assert_equal(seen,1)

    def test_no_target_leakage(self):
        for d,va in [(self.va,True),(self.de,False)]:
            mask = d['site']==d['site'][-1]
            perturbed = d['truth'].copy()
            perturbed[mask] *= 5j
            a = predict(d,va)
            b = predict(dict(d,truth=perturbed),va)
            for k in a:
                np.testing.assert_allclose(a[k][mask],b[k][mask])

    def test_time(self):
        d = self.va
        for i,idx in enumerate(past(d,10)):
            delta = d['time'][i]-d['time'][idx[1:]]
            self.assertTrue(np.all((delta>0)&(delta<=600)))
            self.assertTrue(np.all(d['hive'][idx]==d['hive'][i]))
            self.assertTrue(1<=len(idx)<=5 and idx[0]==i)
        info,single,smooth,n = temporal(d,10)
        self.assertEqual(info['mixed'],0)
        np.testing.assert_allclose(single,predict(d,True,'hive')['linear'])
        np.testing.assert_allclose(smooth[n==1],single[n==1])

    def test_distances(self):
        with (PUBLIC/'predictions.csv').open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows),3262)
        for r in rows:
            x,y = float(r['target_e']),float(r['target_n'])
            for col in ('reference','linear','curve','fixed_direction','no_dance'):
                dx = float(r[col+'_east'])-x
                dy = float(r[col+'_north'])-y
                self.assertAlmostEqual(np.hypot(dx,dy),float(r[col+'_miss']),places=5)

    def test_summary(self):
        results = json.loads((HERE/'results.json').read_text())
        self.assertAlmostEqual(results['VA']['models']['linear']['hit100'],493/859)
        self.assertAlmostEqual(results['VA']['models']['curve']['hit100'],496/859)
        self.assertEqual(round(results['DE']['models']['linear']['median']),466)


if __name__=='__main__':
    unittest.main()
