import unittest, pathlib, json
class Snapshot(unittest.TestCase):
 def test_networks(self):
  f=pathlib.Path('Pocket-LP.html'); self.assertTrue(f.exists()); data=json.loads(f.read_text(encoding='utf8').split('const DATA=')[1].split(';\n')[0]);p=data['pairs']
  self.assertGreaterEqual(len(p),1); self.assertTrue({x['chain'] for x in p}<={'Ethereum','Polygon','Robinhood Chain'})
  self.assertFalse(any(x['key'].split(':')[-1] in ('514868','485492') for x in p))
  self.assertNotIn('7d',next(x for x in p if '568618' in x['key'])['windows'])
  self.assertNotIn('7d',next(x for x in p if '3010283' in x['key'])['windows'])
  for x in p:
   self.assertAlmostEqual(x['principal']+x['unclaimed'],x['value']);self.assertAlmostEqual(sum(q*z for q,z in zip(x['tokens'],x['prices'])),x['unclaimed'],delta=0.02)
   for w in x['windows'].values():self.assertAlmostEqual(sum(q*z for q,z in zip(w['tokens'],x['prices'])),w['fees']);self.assertGreaterEqual(w['fees'],0)
 def test_events(self):
  data=json.loads(pathlib.Path('Pocket-LP.html').read_text(encoding='utf8').split('const DATA=')[1].split(';\n')[0]);e=data.get('events',[]);self.assertGreaterEqual(len(e),5);self.assertTrue(all({'ts','key','type','usd','pair','chain','tid'}<=set(v) for v in e));self.assertTrue(any(v['type']=='deposit' for v in e))
 def test_ui_copy(self):
  h=pathlib.Path('Pocket-LP.html').read_text(encoding='utf8')
  self.assertIn('id=setBtn',h); self.assertIn('id=settings',h); self.assertIn('id=histBtn',h); self.assertIn('id=faqBtn',h); self.assertIn('Collect fees advisor',h); self.assertNotIn('How are returns calculated?</summary>',h.split('id=main')[1].split('id=detail')[0] if 'id=main' in h else ''); self.assertIn('id=setTheme',h); self.assertIn('id=walletInput',h); self.assertIn('id=strategyBody',h); self.assertNotIn('Needs more history',h); self.assertNotIn('Not profit.</small>',h)
