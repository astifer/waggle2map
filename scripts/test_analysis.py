from itertools import combinations
import math
import unittest
import analyze


class TestStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = list(analyze.extract(analyze.DATA/"source.xlsx"))
        cls.groups = analyze.by_site(cls.rows)

    def test_geography(self):
        self.assertEqual(len(self.groups),20)
        self.assertEqual(len(self.rows),2827)
        self.assertEqual([r['id'] for r in self.rows if r['bearing'] is None],[595,596,1688])
        for rows in self.groups.values():
            self.assertEqual(len({(r['lat'], r['lon'], r['area']) for r in rows}),1)
        self.assertAlmostEqual(self.rows[0]['bearing'],171.18)
        self.assertTrue(all(0<=r['bearing']<360 for r in self.rows if r['sun'] is not None))

    def test_permutation(self):
        result = analyze.landscape(self.groups)
        self.assertEqual(result['draws'],184756)
        self.assertAlmostEqual(result['delta'],0.406)
        self.assertAlmostEqual(result['p'],4112/184756)

    def test_pair_average(self):
        by_site = []
        for rows in self.groups.values():
            pairs = [math.cos(math.radians(i['bearing']-j['bearing']))
                     for i,j in combinations(rows,2) if i['date']==j['date']
                     and i['bearing'] is not None and j['bearing'] is not None]
            by_site.append(sum(pairs)/len(pairs))
        for monthly in (False,True):
            r = analyze.alignment(self.groups,monthly=monthly)
            self.assertAlmostEqual(r['actual'],sum(by_site)/len(by_site))
            self.assertGreaterEqual(r['p'],1/(analyze.REPEATS+1))

if __name__ == "__main__":
    unittest.main()
