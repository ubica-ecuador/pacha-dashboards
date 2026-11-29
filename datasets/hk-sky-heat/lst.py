# Landsat 8's surface temperature over the area, 30 September 2026, 02:52 UTC (10:52 in Hong Kong): Collection 2
# Level 2 ST_B10 (lwir11) from Microsoft's Planetary Computer, its 30 m pixels as they are (UTM 50N), and the
# clear-sky flag from QA_PIXEL. Writes lst.tif (°C, float32, NaN off clear land) and lst.json.
import json, os, urllib.request
import numpy as np, rasterio
from rasterio.windows import from_bounds
from rasterio.warp import transform_bounds

WORK = os.environ.get('WORK', '/work')
ITEM = os.environ.get('ITEM', 'LC08_L2SP_122045_20260930_02_T1')
g = json.load(open(f'{WORK}/grid.json'))
bounds = (g['x0'], g['y1'] - g['ny'], g['x0'] + g['nx'], g['y1'])   # EPSG:32650
api = 'https://planetarycomputer.microsoft.com/api'
item = json.load(urllib.request.urlopen(f'{api}/stac/v1/collections/landsat-c2-l2/items/{ITEM}'))
tok = json.load(urllib.request.urlopen(f'{api}/sas/v1/token/landsat-c2-l2'))['token']
def href(k): return item['assets'][k]['href'] + '?' + tok

with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR'):
    with rasterio.open(href('lwir11')) as st, rasterio.open(href('qa_pixel')) as qa:
        b = transform_bounds('EPSG:32650', st.crs, *bounds)
        w = from_bounds(*b, st.transform).round_offsets().round_lengths()
        dn = st.read(1, window=w).astype(np.float32); q = qa.read(1, window=w)
        # NDVI from the same scene's surface reflectance (C2: × 0.0000275 − 0.2)
        with rasterio.open(href('red')) as r, rasterio.open(href('nir08')) as n:
            red = r.read(1, window=w).astype(np.float32) * 0.0000275 - 0.2
            nir = n.read(1, window=w).astype(np.float32) * 0.0000275 - 0.2
        tr = st.window_transform(w); crs = st.crs
# Collection 2 scaling: K = DN × 0.00341802 + 149.0; QA_PIXEL bit 6 = clear, bit 7 = water
k = dn * 0.00341802 + 149.0
clear = ((q >> 6) & 1) == 1
water = ((q >> 7) & 1) == 1
c = np.where((dn > 0) & clear & ~water, k - 273.15, np.nan).astype(np.float32)
prof = dict(driver='GTiff', height=c.shape[0], width=c.shape[1], count=1, dtype='float32', crs=crs, transform=tr,
            nodata=np.nan, tiled=True, blockxsize=256, blockysize=256, compress='deflate')
with rasterio.open(f'{WORK}/lst.tif', 'w', **prof) as dst:
    dst.write(c, 1)
nd = np.where(np.isnan(c), np.nan, (nir - red) / np.maximum(nir + red, 1e-6)).astype(np.float32)
with rasterio.open(f'{WORK}/ndvi.tif', 'w', **prof) as dst:
    dst.write(nd, 1)
v = c[~np.isnan(c)]
info = {'item': ITEM, 'datetime': item['properties']['datetime'], 'crs': str(crs), 'clear_land_px': int(v.size),
        'px': int(c.size), 'p5': float(np.percentile(v, 5)), 'median': float(np.median(v)), 'p95': float(np.percentile(v, 95))}
json.dump(info, open(f'{WORK}/lst.json', 'w')); print(info)
