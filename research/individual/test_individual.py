import csv
import json
import unittest

import numpy as np
from analyze import PUBLIC, HERE, context, load, predict, pairs, prior, compensation, heading, vector, wrap
from controls import shuffle_profiles, profiles


class Individual(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = load()
        cls.ctx = context(cls.d)
        cls.out, cls.detail = predict(cls.d, cls.ctx)

    def test_reference(self):
        with (PUBLIC.parent/'landscape/predictions.csv').open() as f:
            ref = {int(row['dance']): row for row in csv.DictReader(f)}
        for i, code in enumerate(self.d['id']):
            for key in ['single', 'history']:
                p = ref[code]
                z = complex(float(p[key+'_east']), float(p[key+'_north']))
                self.assertLess(abs(z-self.out[key][i]), 1e-5)

    def test_compensation(self):
        self.assertEqual(wrap(359-1), -2)
        self.assertAlmostEqual(heading(vector(5, 359)), 359)
        p = pairs(self.d)
        self.assertEqual(compensation(p, 10)['n'], 127)
        self.assertTrue(all(r['minutes'] >= 0 for r in p))

    def test_temporal_order(self):
        d = self.d
        past, peers, _, _ = self.ctx
        for i, window in enumerate(past):
            self.assertEqual(i, window[0])
            self.assertLessEqual(len(window), 5)
            self.assertNotIn(d['bee'][i], d['bee'][peers[i]])
            self.assertEqual(len(peers[i]), len(set(d['bee'][peers[i]])))
            for j in [*window[1:], *peers[i]]:
                self.assertTrue(0 < d['sec'][i]-d['sec'][j] <= 600)
                self.assertEqual(d['hive'][j], d['hive'][i])
            ix = prior(d, i, d['site'][i])
            self.assertTrue(np.all(d['day'][ix] < d['day'][i]))
            self.assertNotIn(d['site'][i], d['site'][ix])

    def test_no_answers(self):
        d = self.d
        # Change the target at all hives and other labels from the test hive
        # on or after the test date. Every prediction for this fold must survive.
        target = (d['hive']=='A') & (d['day']=='2017-07-25') & (d['site']=='5')
        self.assertTrue(target.any())
        truth = d['truth'].copy()
        truth[(d['site']=='5') | ((d['hive']=='A') & (d['day']>='2017-07-25'))] *= 2j
        changed, _ = predict(dict(d, truth=truth), self.ctx)
        for key in self.out:
            np.testing.assert_allclose(changed[key][target], self.out[key][target])
        # Label-free model may never use even earlier answers from this hive.
        truth[d['hive']=='A'] *= 3j
        changed, _ = predict(dict(d, truth=truth), self.ctx)
        for key in ['peer', 'peer_history']:
            np.testing.assert_allclose(changed[key][target], self.out[key][target])

    def test_forward(self):
        d = self.d
        early = d['day'] <= '2017-07-25'
        out, _ = predict(d, self.ctx, True)
        self.assertEqual(np.isfinite(out['single']).sum(), 585)
        t, z = d['t'].copy(), d['truth'].copy()
        t[~early] *= 2
        z[~early] *= 3j
        other = dict(d, truth=z, t=t)
        changed, _ = predict(other, context(other), True)
        for key in out:
            np.testing.assert_allclose(changed[key][early], out[key][early])

    def test_cold_starts(self):
        for n, key in [('n_label', 'personal'), ('n_peer', 'peer')]:
            cold = self.detail[n] == 0
            self.assertTrue(cold.any())
            np.testing.assert_allclose(self.out[key][cold], self.out['single'][cold])
        np.testing.assert_equal(np.isfinite(self.detail['lag_min']).sum(), 343)

    def test_control(self):
        for key, r in shuffle_profiles(self.d, self.ctx, 5).items():
            self.assertAlmostEqual(r['actual'], np.median(abs(self.out[key]-self.d['truth'])))

    def test_exports(self):
        archive = json.loads((PUBLIC/'view.js').read_text().split('=', 1)[1].strip().rstrip(';'))
        self.assertEqual(len(archive), 73)
        rows = {r['id']: r for records in archive.values() for r in records}
        self.assertEqual(len(rows), 859)
        for k in ['single', 'peer', 'personal', 'history', 'peer_history', 'personal_history']:
            np.testing.assert_allclose([rows[i][k][2] for i in self.d['id']],
                                       abs(self.out[k]-self.d['truth']), atol=.006)
        self.assertEqual(profiles(self.d, self.ctx), json.loads((HERE/'profiles.json').read_text()))


if __name__ == '__main__':
    unittest.main()
