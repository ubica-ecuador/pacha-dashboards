# A 1 m surface model of Mong Kok and Yau Ma Tei (and 250 m round them) from LandsD's 3D buildings, on LandsD's
# 5 m terrain. UTM 50N (EPSG:32650). Writes $WORK/grid.json, ground.npy (terrain, m), dsm.npy (terrain or roof,
# whichever is higher, m) and bld.npy (building height over the terrain, m; 0 off buildings).
import glob, json, os, sys
import numpy as np, rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import reproject, Resampling
from shapely.geometry import Polygon
from pyproj import Transformer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from b3dm import triangles

WORK = os.environ.get('WORK', '/work')
W, S, E, N = map(float, os.environ.get('BBOX', '114.1615,22.3027,114.1805,22.3253').split(','))
ll2u = Transformer.from_crs(4326, 32650, always_xy=True)
ecef = Transformer.from_crs(4978, 4979, always_xy=True)
xs, ys = ll2u.transform([W, E, W, E], [S, S, N, N])
x0, x1, y0, y1 = np.floor(min(xs)), np.ceil(max(xs)), np.floor(min(ys)), np.ceil(max(ys))
nx, ny = int(x1 - x0), int(y1 - y0)
tr = from_origin(x0, y1, 1, 1)
print('grid', nx, ny, flush=True)

# The terrain, 5 m, HK1980 Grid and HK Principal Datum, to the 1 m grid
with rasterio.open(f'{WORK}/dtm/Whole_HK_DTM_5m.asc') as src:
    ground = np.full((ny, nx), np.nan, dtype=np.float32)
    # the ASC has no CRS: read the window round the area and hand its transform over
    from rasterio.windows import from_bounds
    hk = Transformer.from_crs(4326, 2326, always_xy=True)
    hx, hy = hk.transform([W, E, W, E], [S, S, N, N])
    win = from_bounds(min(hx) - 100, min(hy) - 100, max(hx) + 100, max(hy) + 100, src.transform).round_offsets().round_lengths()
    a = src.read(1, window=win).astype(np.float32)
    reproject(a, ground, src_transform=src.window_transform(win), src_crs='EPSG:2326', dst_transform=tr,
              dst_crs='EPSG:32650', resampling=Resampling.bilinear, src_nodata=-9999, dst_nodata=np.nan)

# The buildings: every triangle with a footprint, at its highest vertex (roofs here are flat)
origin = np.array(json.load(open(f'{WORK}/b3dm/index.json'))['origin'])
polys, zs, low = [], [], []
for f in sorted(glob.glob(f'{WORK}/b3dm/*.b3dm')):
    t = triangles(open(f, 'rb').read(), origin)
    if not len(t):
        continue
    v = t.reshape(-1, 3)
    lon, lat, h = ecef.transform(v[:, 0], v[:, 1], v[:, 2])
    x, y = ll2u.transform(lon, lat)
    x, y, h = x.reshape(-1, 3), y.reshape(-1, 3), h.reshape(-1, 3)
    area = 0.5 * np.abs((x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0]))
    keep = (area > 0.05) & (x.max(1) > x0) & (x.min(1) < x1) & (y.max(1) > y0) & (y.min(1) < y1)
    for k in np.nonzero(keep)[0]:
        polys.append(Polygon(zip(x[k], y[k]))); zs.append(h[k].max())
    # each tile's lowest vertices stand on the ground: for the datum offset
    c = ((x.mean(1) - x0).astype(int).clip(0, nx - 1), (y1 - y.mean(1)).astype(int).clip(0, ny - 1))
    low.append(np.percentile(h.min(1) - ground[c[1], c[0]], 2))
print(len(polys), 'roof triangles', flush=True)
off = float(np.nanmedian(low))
print('ellipsoid minus HKPD at the buildings\' feet: %.2f m' % off, flush=True)
order = np.argsort(zs)
roof = rasterize(((polys[i], zs[i] - off) for i in order), out_shape=(ny, nx), transform=tr, fill=np.nan,
                 dtype='float32', merge_alg=rasterio.enums.MergeAlg.replace)
ground = np.where(np.isnan(ground), np.nanmin(ground), ground)
bld = np.where(np.isnan(roof), 0, np.maximum(roof - ground, 0)).astype(np.float32)
bld[bld < 2.5] = 0   # canopies, kiosks and footbridge decks are not buildings
dsm = (ground + bld).astype(np.float32)
np.save(f'{WORK}/ground.npy', ground); np.save(f'{WORK}/dsm.npy', dsm); np.save(f'{WORK}/bld.npy', bld)
json.dump({'x0': x0, 'y1': y1, 'nx': nx, 'ny': ny, 'crs': 'EPSG:32650', 'offset': off}, open(f'{WORK}/grid.json', 'w'))
print('buildings cover %.1f %%, median height %.1f m, max %.1f m' % (100 * (bld > 0).mean(), np.median(bld[bld > 0]), bld.max()))
