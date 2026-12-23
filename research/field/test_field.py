"""Independent checks for the reported summaries and the rendered layers."""
import unittest
import csv
import json
import numpy as np
from scipy.stats import spearmanr
from scipy.spatial.distance import cdist
from analyze import PUBLIC, ROOT, tail, holm, sessions, summarize
from probability import mass

class FieldTests(unittest.TestCase):
    def test_selection(self):
        with (ROOT/'dances.csv').open() as f:
            d=list(csv.DictReader(f))
        self.assertEqual(len(d),732)
        self.assertEqual(sum(int(r['in_range']) for r in d),657)
        self.assertEqual(sum(float(r['nearest_m'] or 'inf')<=200 for r in d),124)
        self.assertEqual(len(set(r['id'] for r in d)),732)

    def test_rotations(self):
        v=[np.array([1.,0.,2.]),np.array([2.,0.,1.]),np.array([1.,0.,1.])]
        self.assertAlmostEqual(tail(v),np.mean(sum(np.ix_(*v))>=4))
        self.assertEqual(holm([.02,.01,.8]),[.04,.03,.8])

    def test_published_numbers(self):
        result=summarize(sessions())
        for k,expected in zip(['H1','H2','H3','within'],[596.7536,.277939,.025329,.168909]):
            self.assertAlmostEqual(result[k]['actual'],expected,places=4)
        for k,expected in zip(['H1','H2','H3'],[.66772,.44799,.41538]):
            self.assertAlmostEqual(result[k]['p'],expected,places=4)
        self.assertEqual([result[k]['days'] for k in ['H1','H2','H3']],[13,7,9])

    def test_maps_and_endpoints(self):
        maps=json.loads((PUBLIC/'maps.js').read_text().split('=',1)[1].strip().rstrip(';'))
        with (PUBLIC/'sessions.csv').open() as f:table=list(csv.DictReader(f))
        self.assertEqual(len(maps),13)
        with np.load(ROOT/'probability.npz') as raw:
            for row,m in zip(table,maps,strict=True):
                P=np.array(m['points'])
                D=np.array(m['dances'])
                dist=cdist(D,P[:,:2])
                self.assertAlmostEqual(dist.min(1).mean(),float(row['H1']),delta=.02)
                self.assertTrue(np.array_equal((dist<=200).sum(0),P[:,3]))
                if row['H2']:
                    U=P[P[:,2]==3,:2]
                    cos=(D/np.linalg.norm(D,axis=1)[:,None])@(U/np.linalg.norm(U,axis=1)[:,None]).T
                    self.assertAlmostEqual(float(row['H2']),(cos.max(1)>=np.cos(np.pi/8)).mean(),places=4)
                if row['H3']:
                    corr=spearmanr(P[:,2],P[:,3]).statistic if np.ptp(P[:,3]) else 0.
                    self.assertAlmostEqual(float(row['H3']),corr,places=4)
                grid=raw[m['site']+'_'+m['date']]
                self.assertEqual(grid.shape,(120,120))
                self.assertAlmostEqual(grid.sum(),m['mass'])
                self.assertAlmostEqual(sum(m['grid'])/1e8,m['mass'],delta=.0001)
                y,x=np.mgrid[0:120,0:120]
                xy=np.c_[x.ravel()-59.5,59.5-y.ravel()]*25
                near=cdist(xy,P[:,:2]).min(axis=1)<=200
                self.assertAlmostEqual(grid.ravel()[near].sum()/grid.sum(),m['near'],delta=.025)

    def test_direction_of_rotation(self):
        # A northbound dance should point east after a clockwise quarter turn.
        region=np.zeros((150,360))
        region[:,90]=1
        q=mass(region,np.array([0.]),np.array([500.]))
        self.assertEqual(q.argmax(),90)
        self.assertAlmostEqual(q.sum(),1.)

if __name__=='__main__': unittest.main()
