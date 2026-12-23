"""Posición en committers.top (commits públicos, último año). Python 3.10+, sin dependencias.

committers.json es el endpoint de Shields, que no admite campos extra; la fecha de la
fuente va en committers-data.json. Ante cualquier fallo no se escribe nada.
"""
import json, re
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ASSETS = Path(__file__).resolve().parents[1] / 'assets'
SOURCE = 'https://committers.top/rank_only/nicaragua.json'
USER = 'ErvingMiranda'

def parse_date(value):
    return datetime.strptime(value, '%Y-%m-%d %H:%M:%S %z')

def build(data, previous=None, now=None):
    """Devuelve (badge, metadata) o lanza si la fuente no es fiable."""
    if not isinstance(data, dict) or data.get('title') != 'Nicaragua':
        raise ValueError('La fuente no es el ranking de Nicaragua')
    users, asof = data.get('user'), data.get('data_asof')
    # ponytail: la lista trae hasta 256; menos de 100 se trata como respuesta incompleta.
    if not isinstance(users, list) or not 100 <= len(users) <= 256:
        raise ValueError('Lista ausente o de tamaño inesperado')
    if not all(isinstance(u, str) and re.fullmatch(r'[A-Za-z0-9-]{1,39}', u) for u in users):
        raise ValueError('Nombre de usuario inválido')
    names = [u.lower() for u in users]
    if len(set(names)) != len(names):
        raise ValueError('Usuarios duplicados')
    if not isinstance(asof, str):
        raise ValueError('Fecha ausente')
    date = parse_date(asof)
    if date > (now or datetime.now(timezone.utc)):
        raise ValueError('Fecha en el futuro')
    if previous and date < parse_date(previous['data_asof']):
        raise ValueError('Fuente más antigua que la publicada')
    rank = names.index(USER.lower()) + 1 if USER.lower() in names else None
    badge = {'schemaVersion': 1, 'label': 'Nicaragua', 'message': f'#{rank}' if rank else '—',
             'color': '157A45' if rank else '59636E', 'labelColor': '24292F',
             'namedLogo': 'github', 'logoColor': 'white', 'style': 'flat'}
    meta = {'source': SOURCE, 'data_asof': asof, 'user': USER,
            'metric': 'public commits, last year', 'rank': rank, 'listed_users': len(users)}
    return badge, meta

def main(out=ASSETS):
    meta_path = out / 'committers-data.json'
    previous = json.loads(meta_path.read_text(encoding='utf-8')) if meta_path.exists() else None
    with urlopen(Request(SOURCE, headers={'User-Agent': 'profile-badge'}), timeout=30) as response:
        data = json.load(response)
    badge, meta = build(data, previous)
    for path, body in ((out / 'committers.json', badge), (meta_path, meta)):
        path.write_text(json.dumps(body, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(meta)

if __name__ == '__main__':
    main()
