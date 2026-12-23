import csv
import json
import unittest
import numpy as np
from analyze import PUBLIC, compose,data,stack,folds,history,reweight,pixels,decode,predict,summarise


class Landscape(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = data()
        cls.out,cls.n,cls.maps,cls.cover=predict(cls.d)

    def test_research04(self):
        with (PUBLIC.parent/'targets/history.csv').open() as f:
            rows={r['dance']:r for r in csv.DictReader(f)}
        for i,code in enumerate(self.d['id']):
            a=rows[code]
            self.assertEqual(int(a['n']),self.n[i])
            for key,old in [('single','single'),('history','recent')]:
                v=complex(float(a[old+'_e']),float(a[old+'_n']))
                self.assertLess(abs(v-self.out[key][i]),1e-5)

    def test_no_target(self):
        d=self.d
        seen=np.zeros(len(self.n))
        for tr,ts in folds(d):
            for field in ('hive','site'):
                self.assertFalse(set(d[field][tr])&set(d[field][ts]))
            seen[ts]+=1
        np.testing.assert_equal(seen,1)
        altered=d['truth'].copy()
        altered[d['site']=='2']*=2j
        change,_=decode(dict(d,truth=altered))
        for k in change:
            np.testing.assert_allclose(change[k][d['site']=='2'],self.out[k][d['site']=='2'])

    def test_time(self):
        d=self.d
        for i,idx in enumerate(history(d)):
            lag=d['sec'][i]-d['sec'][idx[1:]]
            self.assertTrue(np.all((lag>0)&(lag<=600)))
            self.assertTrue(np.all(d['hive'][idx]==d['hive'][i]))
            self.assertEqual(idx[0],i)
        layers=list(stack())
        self.assertEqual(len(layers),7)
        for day,image in self.maps.items():
            age=image['age']
            self.assertTrue(np.all((age>=0)&(age<=45)))
            earlier=[v for v in layers if v[0].strftime('%Y%m%d')<day]
            np.testing.assert_array_equal(compose(earlier,day)['rgb'],image['rgb'])

    def test_raster(self):
        p=pixels(self.d['origin'][0])
        self.assertLess(abs(p-130-130j),2)
        self.assertLess(abs(abs(pixels(self.d['origin'][0]+100)-p)-10),.02)
        for _,arr,ok in stack():
            self.assertEqual(arr.shape,(260,260,4))
            self.assertTrue(np.all(arr[ok]>0))

    def test_no_effect(self):
        o=self.d['origin'][0]
        a=dict(self.maps['20170724'])
        a['ndvi']=np.ones_like(a['ndvi'])*.62
        z=128+24j
        self.assertLess(abs(reweight(z,o,a)[0]-z),1e-5)
        a['age']=np.zeros_like(a['age'])
        self.assertEqual(reweight(z,o,a)[0],z)
        mask=self.cover['combined']<.70
        np.testing.assert_array_equal(self.out['combined'][mask],self.out['history'][mask])

    def test_metrics(self):
        r=summarise(self.d,self.out,self.cover)
        self.assertEqual(r['history']['within100'],560)
        self.assertEqual(r['combined']['within100'],537)
        self.assertEqual(r['combined']['eligible'],843)
        self.assertEqual(r['paired']['better']+r['paired']['worse'],843)
        ui=json.loads((PUBLIC/'view.js').read_text().split('=',1)[1].strip()[:-1])
        rows=[r for g in ui['groups'].values() for r in g['rows']]
        self.assertEqual(len(set(r['id'] for r in rows)),859)
        for key in ('single','history','image','combined'):
            self.assertEqual(sum(row['pred'][key][2]<=100 for row in rows),r[key]['within100'])
        for row in rows:
            for x,y,m in row['pred'].values():
                self.assertAlmostEqual(np.hypot(x-row['target'][0],y-row['target'][1])*10,m,delta=.4)


if __name__=='__main__':
    unittest.main()
