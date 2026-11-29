# What the dashboard draws, from the work files of dsm.py, svf.py, lst.py and cells.py:
#   pintado-svf.tif    streets' sky view at 1 m, one byte per cell (its class; 0 = a building) and the colour table
#   pintado-shade-<HHMM>.tif  sun or shade at 1 m on 30 September 2026, every hour 07:00–17:00 and 10:52 (1 street in sun,
#                      2 street in shade, 3 roof in sun, 4 roof in shade)
#   pintado-veil-<HHMM>.tif   the streets in shade at that instant, dark and see-through, to lay over the other rasters
#   pintado-lst.tif    Landsat 8's surface temperature at 30 m, by class
#   classes.parquet    every set's classes: from, to, colour, label (the legend)
#   instants.parquet  the instants of the shade, with the sun's position and the share of streets in shade
#   buildings.parquet  the buildings of the study area as polygons with their height (from the 1 m surface model),
#                      their roof's sky view, Landsat's temperature over them and their roof's share in shade each hour
# COGs in UTM (the tile server reprojects). Pacha's tile server paints them from their colour tables (rasterPainted).
import json, os, shutil
import numpy as np, rasterio, duckdb
from rasterio.transform import from_origin
from rasterio.features import shapes
from shapely.geometry import shape
from shapely.ops import transform as stransform
from pyproj import Transformer

WORK = os.environ.get('WORK', '/work'); OUT = os.environ.get('OUT', WORK)
IW, IS, IE, IN = map(float, os.environ.get('INNER', '114.1640,22.3050,114.1780,22.3230').split(','))
g = json.load(open(f'{WORK}/grid.json')); x0, y1, nx, ny = g['x0'], g['y1'], g['nx'], g['ny']
tr = from_origin(x0, y1, 1, 1)
svf = np.load(f'{WORK}/svf.npy'); bld = np.load(f'{WORK}/bld.npy')
import glob
SHADES = {os.path.basename(f)[6:10]: np.load(f) for f in sorted(glob.glob(f'{WORK}/shade-*.npy'))}

PAL = {
    'svf': ([0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.85, None],
            ['#08306B', '#08519C', '#2171B5', '#4292C6', '#6BAED6', '#9ECAE1', '#C6DBEF', '#F2F8FF'],
            ['< 0.2', '0.2–0.3', '0.3–0.4', '0.4–0.5', '0.5–0.6', '0.6–0.7', '0.7–0.85', '≥ 0.85']),
    'lst': ([37, 38, 39, 40, 41, 42, 43, 44, 46, None],
            ['#000004', '#1B0C41', '#4A0C6B', '#781C6D', '#A52C60', '#CF4446', '#ED6925', '#FB9B06', '#F7D13D', '#FCFFA4'],
            ['< 37 °C', '37–38 °C', '38–39 °C', '39–40 °C', '40–41 °C', '41–42 °C', '42–43 °C', '43–44 °C', '44–46 °C', '≥ 46 °C']),
    'shade': ([1, 2, 3, 4], ['#F6E7B0', '#2A3A5C', '#8E8A80', '#3E4250'],
              ['Street in sun', 'Street in shade', 'Roof in sun', 'Roof in shade']),
}


def classify(v, ups):
    k = np.zeros(v.shape, dtype=np.uint8)
    ok = ~np.isnan(v)
    edges = [u for u in ups if u is not None]
    k[ok] = (np.searchsorted(np.array(edges), v[ok], side='right') + 1).astype(np.uint8)
    return k


def cmap(colors, alpha=None):
    return {i + 1: tuple(int(c[j:j + 2], 16) for j in (1, 3, 5)) + ((alpha or {}).get(i + 1, 255),) for i, c in enumerate(colors)} | {0: (0, 0, 0, 0)}


def write(name, arr, transform, crs, colors, alpha=None):
    tmp = f'{WORK}/{name}.tmp.tif'
    with rasterio.open(tmp, 'w', driver='GTiff', height=arr.shape[0], width=arr.shape[1], count=1, dtype='uint8',
                       crs=crs, transform=transform, nodata=0) as dst:
        dst.write(arr, 1); dst.write_colormap(1, cmap(colors, alpha))
    with rasterio.open(tmp) as src:
        prof = src.profile | {'driver': 'COG', 'compress': 'deflate', 'overview_resampling': 'nearest'}
        with rasterio.open(f'{OUT}/{name}.tif', 'w', **prof) as dst:
            dst.write(src.read()); dst.write_colormap(1, src.colormap(1))
    os.remove(tmp)


write('pintado-svf', classify(np.where(bld > 0, np.nan, svf), PAL['svf'][0]), tr, 'EPSG:32650', PAL['svf'][1])
for hhmm, shade in SHADES.items():
    sh = np.where(bld > 0, np.where(shade > 0, 4, 3), np.where(shade > 0, 2, 1)).astype(np.uint8)
    write(f'pintado-shade-{hhmm}', sh, tr, 'EPSG:32650', PAL['shade'][1])
    # the same shade as a veil over any other ground: streets in shade dark and see-through, the rest transparent
    write(f'pintado-veil-{hhmm}', np.where((bld == 0) & (shade > 0), 1, 0).astype(np.uint8), tr, 'EPSG:32650', ['#0A0E1E'], alpha={1: 150})
with rasterio.open(f'{WORK}/lst.tif') as src:
    lst = src.read(1); write('pintado-lst', classify(lst, PAL['lst'][0]), src.transform, src.crs, PAL['lst'][1])

rows = []
for k, (ups, cols, labels) in PAL.items():
    lo = None
    for i, (u, c, l) in enumerate(zip(ups, cols, labels)):
        rows.append({'set': k, 'class': i + 1, 'from': lo, 'to': u, 'color': c, 'label': l}); lo = u
con = duckdb.connect()
def to_parquet(records, path, cols):
    tmp = f'{WORK}/tmp.json'; json.dump(records, open(tmp, 'w'))
    con.sql(f"SELECT {cols} FROM read_json('{tmp}')").write_parquet(path)
to_parquet(rows, f'{OUT}/classes.parquet', '"set", "class"::INTEGER AS "class", "from"::DOUBLE AS "from", "to"::DOUBLE AS "to", color, label')

# The buildings: the surface model's building cells, by height in 3 m steps, as polygons in lon/lat, each with its
# roof's mean sky view, Landsat's temperature over it (its 30 m pixels, as they fall on the roof) and the share of the
# roof in shade at every time.
from scipy import ndimage
from rasterio.warp import reproject, Resampling
u2ll = Transformer.from_crs(32650, 4326, always_xy=True)
ll2u = Transformer.from_crs(4326, 32650, always_xy=True)
(ax, bx), (ay, by) = ll2u.transform([IW - 0.001, IE + 0.001], [IS - 0.001, IN + 0.001])
c0, c1 = int(max(0, ax - x0)), int(min(nx, bx - x0)); r0, r1 = int(max(0, y1 - by)), int(min(ny, y1 - ay))
sub = bld[r0:r1, c0:c1]
q = np.where(sub > 0, np.maximum(1, np.round(sub / 3)), 0).astype(np.int32)
lab = np.zeros(q.shape, dtype=np.int32); n = 0
for v in np.unique(q[q > 0]):
    l, k = ndimage.label(q == v)
    lab[l > 0] = l[l > 0] + n; n += k
lst1 = np.full(bld.shape, np.nan, dtype=np.float32)
with rasterio.open(f'{WORK}/lst.tif') as src:
    reproject(rasterio.band(src, 1), lst1, dst_transform=tr, dst_crs='EPSG:32650', resampling=Resampling.nearest, dst_nodata=np.nan)
def mean_by(a):
    a = a[r0:r1, c0:c1].astype(np.float64); ok = ~np.isnan(a) & (lab > 0)
    s_ = np.bincount(lab[ok], a[ok], n + 1); c_ = np.bincount(lab[ok], minlength=n + 1)
    return np.where(c_ > 0, s_ / np.maximum(c_, 1), np.nan)
stats = {'roof_svf': mean_by(svf), 'roof_lst': mean_by(lst1)} | {f'shade_{k}': mean_by(v) for k, v in SHADES.items()}
hv = ndimage.maximum(q, lab, index=np.arange(n + 1))   # each part's height step
rows_b = []
for gj, v in shapes(lab, mask=lab > 0, transform=from_origin(x0 + c0, y1 - r0, 1, 1)):
    v = int(v); p = shape(gj).simplify(0.5)
    if p.area < 8:
        continue
    rec = {'wkt': stransform(lambda x, y: u2ll.transform(x, y), p).wkt, 'height_m': float(hv[v]) * 3}
    for k, a in stats.items():
        x = a[v]; rec[k] = None if np.isnan(x) else round(float(x), 3)
    rows_b.append(rec)
cols = ', '.join(['wkt', 'height_m::DOUBLE AS height_m'] + [f'{k}::DOUBLE AS {k}' for k in stats])
to_parquet(rows_b, f'{OUT}/buildings.parquet', cols)
geo = rows_b
for f in ('sun.json', 'lst.json'):   # cells.py writes its tables to OUT itself
    if os.path.exists(f'{WORK}/{f}') and os.path.abspath(WORK) != os.path.abspath(OUT):
        shutil.copy(f'{WORK}/{f}', f'{OUT}/{f}')
# The instants of the shade (svf.py's sun.json) as a table: the gateway serves datasets' Parquet, not JSON.
con.sql(f"SELECT local, time::TIMESTAMPTZ AS time, altitude_deg, azimuth_deg, street_shade FROM read_json('{WORK}/sun.json')").write_parquet(f'{OUT}/instants.parquet')
print(len(geo), 'building parts')
