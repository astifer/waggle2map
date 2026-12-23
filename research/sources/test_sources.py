import csv
import json
import unittest
from collections import Counter
import numpy as np
from scipy.spatial.distance import cdist
from analyze import PUBLIC, HERE,read_data,build,case,targets,score
from models import Batch,infer,temporal


class Sources(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = read_data()
        cls.batches = list(build(cls.d))
        cls.scenes = json.loads((PUBLIC/'scenes.js').read_text().split('=',1)[1].strip().rstrip(';'))

    def test_cases(self):
        self.assertEqual(Counter(a for a,_,_,_ in self.batches),
                         dict(days=11,shuffle=11,campaign=3,mix18=240,mix60=160,germany=60))
        used = []
        for suite,tag,idx,t in self.batches:
            self.assertEqual(len(idx),len(set(idx)))
            self.assertEqual(len(set(self.d['hive'][idx])),1)
            self.assertTrue(np.all(np.diff(t)>=0))
            if suite=='days':
                used.extend(idx)
            if suite in ['mix18','mix60','germany']:
                self.assertEqual(len(idx),18 if suite=='mix18' else 60)
                self.assertGreaterEqual(min(Counter(self.d['station'][idx]).values()),3)
        self.assertEqual(sorted(used),list(range(859)))

    def test_label_blind(self):
        for suite in ['days','mix18','germany']:
            _,_,idx,t = next(a for a in self.batches if a[0]==suite)
            original = case(self.d,idx,t)
            stripped = case({k:self.d[k] for k in ('bee','hive','signal','angle')},idx,t)
            self.assertEqual(set(vars(original)),{'xy','bee','time'})
            for k,v in infer(original).items():
                np.testing.assert_allclose(v,infer(stripped)[k])

    def test_matching(self):
        truth = np.array([[0,0],[100,0]])
        a,p = score(truth,np.array([[45,0]]))
        self.assertEqual((a['all100'],len(p),a['ospa']),(0,1,122.5))
        a,p = score(truth,np.array([[45,0],[-90,0]]))
        self.assertEqual((a['all100'],len(p)),(1,2))
        b,_ = score(truth,np.array([[0,0],[100,0],[400,0]]))
        self.assertFalse(b['all100'])
        self.assertAlmostEqual(b['ospa'],200/3)

    def test_single(self):
        b = Batch(np.array([[123.,0.]]),np.array([1.]),None)
        for val in infer(b).values():
            self.assertEqual(val.shape,(1,2))
            self.assertTrue(np.isfinite(val).all())

    def test_time(self):
        b = Batch(np.array([[1.,0],[3.,0],[5.,0]]),np.array([0.,20.,41.]),None)
        np.testing.assert_allclose(temporal(b),[[2.,0],[5.,0]])

    def test_spatial_control(self):
        a,b = [[r for r in self.scenes if r['suite']==k] for k in ('mix18','rotated')]
        self.assertEqual(len(a),len(b))
        for x,y in zip(a,b):
            for key in ('xy','truth'):
                np.testing.assert_allclose(np.linalg.norm(x[key],axis=1),np.linalg.norm(y[key],axis=1),atol=.02)
            self.assertEqual(x['time'],y['time'])

    def test_export(self):
        with (PUBLIC/'scores.csv').open() as f:
            rows = {(a['code'],a['model']):a for a in csv.DictReader(f) if not a['suite'].endswith('_alt')}
        for s in self.scenes:
            for name,m in s['models'].items():
                r = rows[s['code'],name]
                self.assertEqual(int(r['found']),len(m['p']))
                self.assertEqual(int(r['hits100']),len(m['pairs']))
                for i,j in m['pairs']:
                    self.assertLessEqual(np.linalg.norm(np.subtract(s['truth'][i],m['p'][j])),100.02)
                self.assertAlmostEqual(float(r['ospa']),m['loss'],delta=.051)


if __name__=='__main__':
    unittest.main()
