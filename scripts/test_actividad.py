import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch
from urllib.error import HTTPError
from actividad import REPOS,collect,summarize,graph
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
 def test_moved_project_is_one_row(self):
  when='2026-12-18T12:00:00Z'
  commits=[['ErvingMiranda/Maestro-CLI','a',when,1],['ErvingMiranda/Maestro-Toolbox','b',when,1]]
  rows=summarize(dict(repos=list(REPOS),commits=commits,prs=[]),date(2026,12,18))['rows']
  self.assertEqual((rows[0],len(rows)),(('Maestro',2,0),5))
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
 def test_collect_includes_develop_without_double_counting(self):
  moica='ceiba-ni/moica'
  when='2026-12-22T12:00:00Z'
  def commit(sha,login='ErvingMiranda',parents=1):
   return {'sha':sha,'author':{'login':login},'commit':{'committer':{'date':when}},'parents':[{}]*parents}
  def fake_api(route, **params):
   if route=='search/issues':
    return {'incomplete_results':False,'total_count':0,'items':[]}
   for repo in REPOS:
    root='repos/'+repo
    if route==root:
     return {'private':False,'full_name':repo,'default_branch':'main'}
    if route in (root+'/branches/main',root+'/commits/main'):
     return {'sha':'main-tip','commit':{'sha':'main-tip'}}
    if route==root+'/branches/develop':
     if repo!=moica:
      raise HTTPError(route,404,'Not Found',None,None)
     return {'commit':{'sha':'develop-tip'}}
    if route==root+'/commits':
     if repo!=moica:return []
     if params['sha']=='main-tip':return [commit('shared')]
     if params['sha']=='develop-tip':return [commit('shared'),commit('development'),commit('merge',parents=2),commit('other','OtherUser')]
   raise AssertionError(route)
  with patch('actividad.api',side_effect=fake_api),patch('actividad.time.sleep'):
   raw=collect(datetime(2026,12,22,17,tzinfo=timezone.utc))
  self.assertEqual({row[1] for row in raw['commits']},{'shared','development','merge'})
  self.assertEqual(len(raw['commits']),3)
  data=summarize(raw,date(2026,12,22))
  self.assertEqual([r for r in data['rows'] if r[0]=='Moica'],[('Moica',3,0)])
  self.assertEqual(data['merges'],1)
 def test_optional_branch_permission_error_is_not_silenced(self):
  repo=list(REPOS)[0]
  def fake_api(route, **params):
   if route=='repos/'+repo:return {'private':False,'full_name':repo,'default_branch':'main'}
   if route=='repos/'+repo+'/branches/main':return {'commit':{'sha':'main-tip'}}
   if route=='repos/'+repo+'/branches/develop':raise HTTPError(route,403,'Forbidden',None,None)
   if route=='repos/'+repo+'/commits':return []
   raise AssertionError(route)
  with patch('actividad.api',side_effect=fake_api),patch('actividad.time.sleep'):
   with self.assertRaises(HTTPError):collect(datetime(2026,12,22,17,tzinfo=timezone.utc))
if __name__=='__main__':unittest.main()
