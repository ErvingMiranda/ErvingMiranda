"""Public activity at selected repositories. Python 3.10+, no third-party dependencies."""
from collections import Counter
from datetime import datetime, date, timedelta, timezone
import os, json, argparse, time
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parents[1]
try: TZ = ZoneInfo("America/Managua")
except KeyError: TZ = timezone(timedelta(hours=-6))  # Windows sin tzdata; Managua no cambia de horario desde 2006
USER = 'ErvingMiranda'
REPOS = {"Collado-Labs/PyGebra":"PyGebra", "ceiba-ni/moica":"Moica",
         "ErvingMiranda/Maestro-Toolbox":"Maestro", "ErvingMiranda/Maestro-CLI":"Maestro",  # el segundo está archivado
         "ErvingMiranda/MyPlanU-NullException":"MyPlanU",
         "ErvingMiranda/RedDonantes":"RedDonantes"}

def api(route, **params):
    url = 'https://api.github.com/' + route + '?' + urlencode(params)
    headers = {'Accept':'application/vnd.github+json','User-Agent':'ErvingMiranda-profile'}
    if os.environ.get('GITHUB_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    with urlopen(Request(url, headers=headers),timeout=40) as req:
        return json.load(req)

def utc(d):
    return d.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

def collect(now):
    start = (now-timedelta(days=29)).replace(hour=0,minute=0,second=0,microsecond=0)
    repos=list(REPOS)
    out = {'repos':repos,'commits':[], 'prs':[]}
    for name in repos:
        meta=api('repos/'+name)
        if meta.get('private') is not False or meta['full_name'].lower()!=name.lower():
            raise ValueError('Repository visibility or name changed')
        # Freeze the default/main/develop tips; only an absent optional branch is skipped.
        heads=set()
        seen=set()
        for branch in dict.fromkeys((meta['default_branch'], 'main', 'develop')):
            try:
                head=api('repos/'+name+'/branches/'+quote(branch,safe=''))['commit']['sha']
            except HTTPError as exc:
                if exc.code==404 and branch!=meta['default_branch']:
                    continue
                raise
            if head in heads:continue
            heads.add(head)
            for page in range(1,101):
                items=api('repos/'+name+'/commits',sha=head,since=utc(start),until=utc(now),per_page=100,page=page)
                for c in items:
                    if c['sha'] not in seen and (c.get('author') or {}).get('login','').lower()==USER.lower():
                        seen.add(c['sha'])
                        out['commits'].append([name,c['sha'],c['commit']['committer']['date'],len(c['parents'])])
                if len(items)<100:break
            else: raise RuntimeError('Too many commits for a complete count')
    # Search per repository to respect GitHub search limits.
    for name in repos:
        query=f'is:pr is:public repo:{name} author:{USER} created:{utc(start)}..{utc(now)}'
        found={}
        for page in range(1,11):
            response=api('search/issues',q=query,sort='created',order='desc',per_page=100,page=page)
            if response.get('incomplete_results') or response['total_count']>1000:
                raise RuntimeError('Incomplete search results')
            for item in response['items']:
                if item['user']['login'].lower()!=USER.lower() or not item.get('pull_request'):
                    raise ValueError('Unexpected item')
                found[item['number']]=[name,item['number'],item['created_at']]
            if len(found)==response['total_count']:break
            time.sleep(2)
        else:raise RuntimeError('Incomplete PR count')
        out['prs'].extend(found.values())
        time.sleep(2)
    return out

def summarize(raw, today):
    if set(raw['repos'])!=set(REPOS): raise ValueError('Wrong scope')
    start=today-timedelta(days=29)
    days=[0]*30
    counts=[Counter(),Counter()]
    merges=0
    for idx,kind in enumerate(['commits','prs']):
        seen=set()
        for repo,key,ts,*more in raw[kind]:
            day=datetime.fromisoformat(ts.replace('Z','+00:00')).astimezone(TZ).date()
            if repo not in REPOS or not start<=day<=today: raise ValueError('Unexpected repo or date')
            if (repo,key) in seen: continue
            seen.add((repo,key))
            days[(day-start).days]+=1
            counts[idx][repo]+=1
            if not idx and more[0]>1: merges+=1
    run=best=0
    for d in days:
        run=run+1 if d else 0
        best=max(run,best)
    # Si hoy todavía no hay actividad, la racha de ayer sigue viva (con el fuego apagado) hasta que termine el día.
    hot=bool(days[-1])
    if not hot:
        run=0
        for d in reversed(days[:-1]):
            if not d:break
            run+=1
    # Un proyecto puede haber cambiado de repositorio: se suma por nombre.
    named=[(p,*(sum(c[n] for n in REPOS if REPOS[n]==p) for c in counts)) for p in dict.fromkeys(REPOS.values())]
    rows=sorted(named,key=lambda a:(-a[1],-a[2],a[0]))
    return dict(start=start.isoformat(),end=today.isoformat(),commits=sum(counts[0].values()),merges=merges,
                prs=sum(counts[1].values()),days=days,active=sum(bool(n) for n in days),run=run,hot=hot,best=best,rows=rows)

def graph(data,lang,mode):
    en=lang=='en'
    dark=mode=='dark'
    fg,muted,accent,line=('#edf3f8','#a6b5c4','#56d991','#303b44') if dark else ('#1f2328','#475466','#09703f','#ced9de')
    levels=['#232b33','#17543a','#1f8a56','#3bbf78','#56d991'] if dark else ['#e6ecef','#a5dfbb','#5cc58a','#1f9a5a','#09703f']
    months=('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec' if en else 'ene feb mar abr may jun jul ago sep oct nov dic').split()
    def label(es,eng):return eng if en else es
    def stamp(s):
        dt=date.fromisoformat(s)
        return f'{dt.day} {months[dt.month-1]} {dt.year}'
    def days(n):return f'{n} '+(label('día','day') if n==1 else label('días','days'))
    def txt(x,y,v,size=19,c=fg,w=500,anchor='start'):
        return f'<text x="{x}" y="{y}" fill="{c}" font-size="{size}" font-weight="{w}" text-anchor="{anchor}">{v}</text>'
    def rect(x,y,w,h,c,r=3,tip=''):
        return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{c}"'+(f'><title>{tip}</title></rect>' if tip else '/>')
    p=txt(0,24,stamp(data['start'])+' – '+stamp(data['end']),20,muted,600)+txt(900,24,'Managua',20,muted,500,'end')
    # Cuadritos como el calendario de GitHub: una columna por semana, domingo arriba.
    first=date.fromisoformat(data['start'])
    offset=(first.weekday()+1)%7
    cap=max(max(data['days']),1)
    shown=set()
    for row,name in ((1,label('lun','Mon')),(3,label('mié','Wed')),(5,label('vie','Fri'))):
        p+=txt(0,105+row*34,name,14,muted)
    for i,n in enumerate(data['days']):
        day=first+timedelta(days=i)
        col,row=divmod(offset+i,7)
        if day.month not in shown and (i==0 or row==0 or day.day==1):
            shown.add(day.month)
            p+=txt(44+col*34,76,months[day.month-1],14,muted)
        level=min(4,max(1,-int(-4*(n/cap)**.65))) if n else 0
        p+=rect(44+col*34,86+row*34,28,28,levels[level],5,f'{stamp(day.isoformat())} · {n}')
    p+=txt(44,355,label('Menos','Less'),13,muted)
    for k,c in enumerate(levels):p+=rect(90+k*18,343,14,14,c,3)
    p+=txt(186,355,label('Más','More'),13,muted)
    for i,(key,s) in enumerate([('commits','Commits'),('prs',label('PR creados','PRs opened')),('active',label('Días activos','Active days'))]):
        p+=txt(290+i*205,86,data[key],44,accent if i==0 else fg,700)+txt(290+i*205,112,s,17,muted)
    # Racha con fueguito; se apaga en gris cuando la racha actual es cero.
    hot=data['hot']
    p+=f'<rect x="290" y="134" width="610" height="80" rx="12" fill="none" stroke="{line}" stroke-width="1.5"/>'
    p+=(f'<g transform="translate(306 148) scale(1.2)">'
        f'<path d="M16 1C18 9 30 14 30 27A14 14 0 0 1 2 27C2 20 6 15 9 12C9 17 11 20 14 21C12 13 13 7 16 1Z" fill="{"#ff7a1a" if hot else line}"/>'
        f'<path d="M16 20C17 25 23 28 23 33A7 7 0 0 1 9 33C9 29 13 26 16 20Z" fill="{"#ffd23f" if hot else muted}"/></g>')
    p+=txt(362,162,label('Racha actual','Current streak'),15,muted)+txt(362,200,days(data['run']),30,fg,700)
    p+=txt(884,162,label('Mejor racha','Best streak'),15,muted,500,'end')+txt(884,200,days(data['best']),26,fg,600,'end')
    p+=txt(290,256,label('Por proyecto','By project'),17,muted,600)+txt(800,256,'Commits',15,muted,500,'end')+txt(895,256,'PR',15,muted,500,'end')
    for i,(name,n,m) in enumerate(data['rows']):
        y=290+i*31
        p+=txt(290,y,name,18,fg,600)+rect(420,y-11,290,8,line,4)
        if n:p+=rect(420,y-11,max(5,round(290*n/data['rows'][0][1])),8,accent,4)
        p+=txt(800,y,n,19,fg,600,'end')+txt(893,y,m,19,fg,600,'end')
    info=f"{data['commits']} commits ({data['merges']} merges) · {data['prs']} PR · "+label('racha actual','current streak')+f" {days(data['run'])}"
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="420" viewBox="0 0 900 420" role="img" font-family="Segoe UI,Arial,sans-serif"><title>{info}</title>{p}</svg>'

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--snapshot',type=Path)
    parser.add_argument('--date',type=date.fromisoformat)
    parser.add_argument('--out',type=Path,default=HERE/'assets')
    args=parser.parse_args()
    now=datetime.now(TZ)
    if bool(args.snapshot)!=bool(args.date): parser.error('Use --date with --snapshot only')
    data=summarize(json.loads(args.snapshot.read_text()) if args.snapshot else collect(now),args.date or now.date())
    files={f'activity-{lang}-{theme}.svg':graph(data,lang,theme) for lang in ['en','es'] for theme in ['light','dark']}
    files['activity.json']=json.dumps(data,ensure_ascii=False,indent=2)+'\n'
    args.out.mkdir(parents=True,exist_ok=True)
    for name,body in files.items():
        (args.out/name).write_text(body,encoding='utf-8',newline='\n')
    print(data)
if __name__=='__main__': main()
