# The finest building tiles of LandsD's 3D Spatial Data (Cesium 3D Tiles, WGS84) that touch the study area,
# downloaded once into $WORK/b3dm/. Every box is in the frame of the root's transform (a translation to ECEF).
# Needs HK3D_KEY (the API key LandsD's API documentation gives) in the environment.
import json, os, sys, time, math, urllib.request, urllib.parse
import numpy as np
from pyproj import Transformer

WORK = os.environ.get('WORK', '/work')
KEY = os.environ['HK3D_KEY']
BASE = 'https://data.map.gov.hk/api/3d-data/3dsd/WGS84/building/'
# Mong Kok and Yau Ma Tei, and 250 m round them for the horizon
W, S, E, N = map(float, os.environ.get('BBOX', '114.1615,22.3027,114.1805,22.3253').split(','))
os.makedirs(f'{WORK}/b3dm', exist_ok=True)
ecef2ll = Transformer.from_crs(4978, 4979, always_xy=True)


def get(path):
    url = BASE + urllib.parse.quote(path) + f'?key={KEY}'
    for k in range(5):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'pacha-dataset-build'})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:
            print('retry', path, e, file=sys.stderr); time.sleep(2 + 3 * k)
    raise RuntimeError(path)


def touches(box, origin):
    """A 3D Tiles box (centre + three half-axes) against the lon/lat bbox: its centre and its radius in degrees."""
    c = np.array(box[:3]) + origin
    r = sum(np.linalg.norm(box[3 + 3 * i:6 + 3 * i]) for i in range(3))
    lon, lat, _ = ecef2ll.transform(*c)
    dlat = r / 111_320; dlon = r / (111_320 * math.cos(math.radians(lat)))
    return lon + dlon >= W and lon - dlon <= E and lat + dlat >= S and lat - dlat <= N


leaves = []
def walk(node, base, origin):
    if not touches(node['boundingVolume']['box'], origin):
        return
    uri = node.get('content', {}).get('uri')
    kids = node.get('children', [])
    if uri and uri.endswith('.json'):
        path = os.path.normpath(os.path.join(base, uri))
        sub = json.loads(get(path))
        walk(sub['root'], os.path.dirname(path), origin)
        return
    if kids:
        for k in kids:
            walk(k, base, origin)
    elif uri:
        leaves.append(os.path.normpath(os.path.join(base, uri)))


idx = f'{WORK}/b3dm/index.json'
if os.path.exists(idx):
    leaves = json.load(open(idx))['leaves']
else:
    root = json.loads(get('tileset.json'))
    origin = np.array(root['root']['transform'][12:15])
    for ch in root['root']['children']:
        walk(ch, '', origin)
    json.dump({'origin': origin.tolist(), 'leaves': leaves}, open(idx, 'w'))
print(len(leaves), 'leaf tiles', flush=True)
from concurrent.futures import ThreadPoolExecutor
def fetch(p):
    out = f'{WORK}/b3dm/' + p.replace('/', '__')
    if not os.path.exists(out):
        data = get(p)
        open(out + '.part', 'wb').write(data); os.replace(out + '.part', out)
with ThreadPoolExecutor(8) as ex:
    for i, _ in enumerate(ex.map(fetch, leaves)):
        if i % 200 == 0: print(i, flush=True)
print('done')
