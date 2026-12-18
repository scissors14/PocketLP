import unittest,monitor as m
class Chart(unittest.TestCase):
 def test_daily(self):
  self.assertIn('1d',m.periods)
  seen=0
  for x in m.pairs:
   if '1d' not in x['windows']:continue
   seen+=1
   d=x['windows']['1d'];self.assertAlmostEqual(d['days'],1,delta=.02);self.assertAlmostEqual(d['change'],x['value']-d['startValue']);self.assertAlmostEqual(d['satChange'],1e8*(x['value']/m.btc(m.now)-d['startValue']/m.btc(m.runs[m.datetime.fromisoformat(d['start'])])),places=3)
  self.assertGreaterEqual(seen,4)
 def test_graph(self):
  self.assertIn('charts',m.data); self.assertGreater(len(m.data['charts']['1d']),20)
  for key,pts in m.data['charts'].items():
   self.assertTrue(all(p[1]>0 for p in pts));self.assertEqual(len(pts[-1]),len(m.pairs)+3);self.assertTrue(all(abs(a-b)<0.01 for a,b in zip(pts[-1][2:2+len(m.pairs)],[p['value'] for p in m.pairs])));self.assertAlmostEqual(pts[-1][-1],sum(p['value'] for p in m.pairs),2);self.assertTrue(all(a[0]<b[0] for a,b in zip(pts,pts[1:])))
 def test_no_fabricated_annual(self):
  for p in m.pairs:self.assertFalse({'30d','365d'} & p['windows'].keys())
 def test_hist_compact(self):
  h=m.data['hist'];self.assertTrue(h);self.assertTrue(all(len(r)==9 and 0<=r[0]<len(m.pairs) for r in h));self.assertNotIn('history',m.data)
