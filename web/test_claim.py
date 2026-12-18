import unittest, math, monitor as m
class Claim(unittest.TestCase):
 def test_empty(self):
  r=m.claim_advice(0,1.0,50,False,1.0);self.assertEqual(r['action'],'empty')
 def test_out_of_range(self):
  r=m.claim_advice(50,1.0,50,True,1.0);self.assertEqual(r['action'],'wait');self.assertIn('out of range',r['label'])
 def test_unknown(self):
  r=m.claim_advice(5,None,None,False,1.0);self.assertEqual(r['action'],'wait');self.assertIn('no clean',r['label'])
 def test_collect_threshold(self):
  rc=math.log(2);topt=math.sqrt(730/rc);target=max(5,topt)*1.25
  r=m.claim_advice(target+1,1.0,100,False,1.0);self.assertEqual(r['action'],'collect');self.assertAlmostEqual(r['target'],round(target,2),delta=0.02)
  r=m.claim_advice(target-0.1,1.0,100,False,1.0);self.assertEqual(r['action'],'wait');self.assertEqual(r['days'],1)
 def test_margin_floor(self):
  r=m.claim_advice(100,0.0001,1,False,2.0);self.assertGreaterEqual(r['target'],5*2*1.25-1e-6)
 def test_ratio_and_days(self):
  r=m.claim_advice(10,2.0,50,False,1.0);self.assertAlmostEqual(r['ratio'],10.0);self.assertEqual(r['action'],'wait');self.assertGreaterEqual(r['days'],1)
 def test_collect_big(self):
  r=m.claim_advice(1000,1.0,50,False,0.05);self.assertEqual(r['action'],'collect');self.assertIn('gas',r['why'])
 def test_data_claims(self):
  for p in m.pairs:
   c=p['claim'];self.assertIn(c['action'],('collect','wait','empty'));self.assertGreater(c['gas'],0)
  self.assertIn('gas',m.data)
  for g in m.data['gas'].values():self.assertGreater(g['gwei'],0);self.assertIn(g['src'],('live','fallback'))
