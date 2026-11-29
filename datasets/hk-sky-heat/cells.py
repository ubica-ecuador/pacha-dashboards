# The 1 m rasters met with Landsat's 30 m surface temperature, inside the study area (Mong Kok and Yau Ma Tei):
#   pixels.parquet  one row per Landsat pixel: its centre, temperature, and what its 900 m² hold: building cover,
#                   mean building height, the streets' mean sky view and their share in shade at the pass, and
#                   its square as GeoJSON in lon/lat.
#   cells.parquet   the same per H3 cell (resolution 10, about 15,000 m²), for the map.
import json, os
import numpy as np, rasterio, duckdb, h3
from rasterio.warp import transform
from pyproj import Transformer

WORK = os.environ.get('WORK', '/work'); OUT = os.environ.get('OUT', WORK)
IW, IS, IE, IN = map(float, os.environ.get('INNER', '114.1640,22.3050,114.1780,22.3230').split(','))
g = json.load(open(f'{WORK}/grid.json')); x0, y1, nx, ny = g['x0'], g['y1'], g['nx'], g['ny']
svf = np.load(f'{WORK}/svf.npy'); shade = np.load(f'{WORK}/shade-1052.npy'); bld = np.load(f'{WORK}/bld.npy')
u2ll = Transformer.from_crs(32650, 4326, always_xy=True)

with rasterio.open(f'{WORK}/lst.tif') as src:
    lst = src.read(1); ltr = src.transform; lcrs = src.crs
with rasterio.open(f'{WORK}/ndvi.tif') as src:
    ndvi = src.read(1)
# every 1 m cell's centre in the Landsat grid
cols, rows = np.meshgrid(np.arange(nx) + 0.5, np.arange(ny) + 0.5)
ux, uy = x0 + cols, y1 - rows
lx, ly = transform('EPSG:32650', lcrs, ux.ravel(), uy.ravel())
inv = ~ltr
pc, pr = inv * (np.array(lx), np.array(ly))
pc, pr = np.floor(pc).astype(np.int64), np.floor(pr).astype(np.int64)
lon, lat = u2ll.transform(ux.ravel(), uy.ravel())
lon, lat = np.array(lon), np.array(lat)
inside = (lon >= IW) & (lon <= IE) & (lat >= IS) & (lat <= IN) & (pr >= 0) & (pr < lst.shape[0]) & (pc >= 0) & (pc < lst.shape[1])
b = bld.ravel(); s = svf.ravel(); sh = shade.ravel()
con = duckdb.connect()
con.register('m', {
    'px': (pr * lst.shape[1] + pc)[inside], 'h3': np.array([h3.latlng_to_cell(a, o, 10) for a, o in zip(lat[inside], lon[inside])]),
    'lon': lon[inside], 'lat': lat[inside], 'bld': b[inside], 'svf': s[inside], 'shade': sh[inside],
    'lst': lst[pr[inside], pc[inside]], 'ndvi': ndvi[pr[inside], pc[inside]]})
q = """SELECT {key}, count(*) AS m2, avg(lst) AS lst_c, avg(ndvi) AS ndvi,
  avg((bld > 0)::INT) AS bld_share, avg(bld) FILTER (WHERE bld > 0) AS bld_h,
  avg(svf) FILTER (WHERE bld = 0) AS svf_street, avg(shade) FILTER (WHERE bld = 0) AS shade_street,
  avg(shade) AS shade_all, avg(lon) AS longitude, avg(lat) AS latitude
FROM m GROUP BY {key} HAVING count(*) >= {min} AND NOT isnan(avg(lst))"""
px = con.sql(q.format(key='px', min=800)).fetchnumpy()['px']
W_ = lst.shape[1]
l2ll = Transformer.from_crs(lcrs, 4326, always_xy=True)
def square(p):
    r, c = divmod(int(p), W_)
    xs, ys = zip(*[ltr * (c + dc, r + dr) for dc, dr in ((0, 0), (1, 0), (1, 1), (0, 1), (0, 0))])
    lo, la = l2ll.transform(xs, ys)
    return json.dumps({'type': 'Polygon', 'coordinates': [[[round(a, 7), round(b, 7)] for a, b in zip(lo, la)]]})
geo = {int(p): square(p) for p in px}
gtmp = f'{WORK}/pxgeo.json'; json.dump([{'px': k, 'geometry': v} for k, v in geo.items()], open(gtmp, 'w'))
con.sql(f"""SELECT a.*, g.geometry FROM ({q.format(key='px', min=800)}) a JOIN read_json('{gtmp}') g USING (px)""").write_parquet(f'{OUT}/pixels.parquet')
con.sql(q.format(key='h3', min=8000)).write_parquet(f'{OUT}/cells.parquet')
for t in ('pixels', 'cells'):
    print(t, con.sql(f"""SELECT count(*), round(corr(svf_street, lst_c), 2) AS r_svf, round(corr(shade_all, lst_c), 2) AS r_shade,
       round(corr(bld_share, lst_c), 2) AS r_bld, round(corr(bld_h, lst_c), 2) AS r_h, round(corr(ndvi, lst_c), 2) AS r_ndvi, round(min(lst_c),1), round(max(lst_c),1)
       FROM '{OUT}/{t}.parquet'""").fetchall())
