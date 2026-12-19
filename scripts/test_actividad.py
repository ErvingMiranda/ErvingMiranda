import unittest
from datetime import date
from actividad import REPOS,summarize,graph
class Stats(unittest.TestCase):
 def test_rollover(self):
  repo=list(REPOS)[0]
  def item(sha,when):return [repo,sha,when,1]
  x=item('first','2026-12-17T05:59:59Z')
  y=item('second','2026-12-17T06:00:00Z')
  state=dict(repos=list(REPOS),commits=[x,x,y],prs=[[repo,101,'2026-12-19T05:59:58Z']])
  a=summarize(state,date(2026,12,18))
  self.assertEqual([a[k] for k in ('commits','prs','active','run','best')],[2,1,3,3,3])
  self.assertTrue(a['hot'])
  # Medianoche: el fuego se apaga, pero la racha de ayer sigue viva.
  b=summarize(state,date(2026,12,19))
  self.assertEqual((b['run'],b['best'],b['hot']),(3,3,False))
  # Un día completo sin actividad la reinicia.
  c=summarize(state,date(2026,12,20))
  self.assertEqual((c['run'],c['best'],c['hot']),(0,3,False))
 def test_incomplete(self):
  with self.assertRaises(ValueError):summarize(dict(repos=[],commits=[],prs=[]),date(2026,12,18))
 def test_profile_repo(self):
  # El commit del bot vive en el repositorio del perfil: no es uno de los cinco y no puede encender la racha.
  with self.assertRaises(ValueError):summarize(dict(repos=list(REPOS),commits=[['ErvingMiranda/ErvingMiranda','bot','2026-12-18T12:00:00Z',1]],prs=[]),date(2026,12,18))
 def test_boundary(self):
  with self.assertRaises(ValueError):summarize(dict(repos=list(REPOS),commits=[],prs=[[list(REPOS)[0],1,'2026-12-19T06:00:00Z']]),date(2026,12,18))
 def test_empty(self):
  a=summarize(dict(repos=list(REPOS),commits=[],prs=[]),date(2026,12,18))
  self.assertEqual((a['best'],a['active'],a['run']),(0,0,0))
 def test_graph(self):
  a=summarize(dict(repos=list(REPOS),commits=[],prs=[[list(REPOS)[0],1,'2026-12-18T12:00:00Z']]),date(2026,12,18))
  for lang in ('es','en'):
   svg=graph(a,lang,'dark')
   self.assertEqual(svg.count('</title></rect>'),30)
   self.assertIn('#ff7a1a',svg)
  self.assertNotIn('#ff7a1a',graph(summarize(dict(repos=list(REPOS),commits=[],prs=[]),date(2026,12,18)),'es','light'))
if __name__=='__main__':unittest.main()
