import csv
import json
import unittest
import numpy as np
from verify import RAW,SAT,calibrations,distances,masks,pixels,compare


class Satellite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=json.loads((SAT/'report.json').read_text())
        cls.sites=cls.report['sites']

    def test_mask(self):
        bands=np.zeros((4,64,64))
        bands[:]=np.array([400,1700,1200,5100])[:,None,None]
        scl=np.full((64,64),4)
        scl[32,32]=9
        ok,mask,_=masks(bands,scl)
        self.assertFalse(ok[32,32])
        self.assertFalse(mask[32,32])
        self.assertTrue(mask[15,15])
        self.assertFalse(np.isfinite(distances(np.zeros_like(ok))).any())
        self.assertTrue((mask<=ok).all())

    def test_raw(self):
        _,cal=calibrations()
        self.assertEqual(cal['n'],859)
        self.assertEqual(len(self.sites),8)
        self.assertEqual(len({s['site'] for s in self.sites}),8)
        for s in self.sites:
            self.assertLessEqual(s['lag'],5)
            self.assertGreaterEqual(s['clear'],.70)
            x,y=pixels(s,s['lon'],s['lat'])
            self.assertTrue(abs(x-250)<=.5 and abs(y-250)<=.5)
            with np.load(RAW/'satellite'/(s['site']+'.npz')) as archive:
                for key in archive.files:
                    self.assertEqual(archive[key].shape,(500,500))
            for points in s['models'].values():
                for p in points:
                    if 'x' in p:
                        px,py=pixels(s,p['lon'],p['lat'])
                        self.assertLess(np.hypot(px-p['x'],py-p['y']),.02)

    def test_summary(self):
        with (SAT/'matches.csv').open() as f:
            rows=list(csv.DictReader(f))
        for name in self.report['params']:
            group=[r for r in rows if r['model']==name]
            self.assertEqual(len({r['id'] for r in group}),125)
            valid=[r for r in group if r['status'] in ('hit','miss')]
            test=self.report['summary'][name][0]
            self.assertEqual(len(valid),test['n'])
            self.assertEqual(sum(r['status']=='hit' for r in valid),test['hits'])
            self.assertAlmostEqual(sum(float(r['control']) for r in valid),test['expected'])
            self.assertEqual(test['informative'],['BEL','SOM'])

    def test_rotation(self):
        # Half the ring has a target, with one quarter of all directions masked.
        quality=np.r_[np.ones(270)*500,np.zeros(90)]
        near=np.r_[np.zeros(180),np.ones(180)*500]
        s=compare({'A':[(quality,near,300)]},200)
        self.assertAlmostEqual(s['baseline'],2/3)
        self.assertEqual(s['hits'],1)

if __name__=='__main__':
    unittest.main()
