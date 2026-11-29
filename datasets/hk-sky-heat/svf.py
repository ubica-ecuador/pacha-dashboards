# Sky view factor (1 m) and shade through 30 September 2026, from dsm.py's surface model:
#   svf    (1/2π)∫cos²h dφ over 72 azimuths (5°), h the highest obstruction out to 300 m: in the streets at eye height
#          (1.1 m over the terrain), on the roofs 0.1 m over them.
#   shade  1 where the sun was behind a building (ground and roofs at 0.1 m over them), every hour from 07:00 to 17:00
#          Hong Kong time and at 10:52, when Landsat 8 passed (02:52 UTC).
# Writes svf.npy, shade-<HHMM>.npy (local time) and sun.json.
import json, math, os
from datetime import datetime, timezone
import numpy as np

WORK = os.environ.get('WORK', '/work')
g = json.load(open(f'{WORK}/grid.json')); nx, ny = g['nx'], g['ny']
dsm = np.load(f'{WORK}/dsm.npy'); ground = np.load(f'{WORK}/ground.npy'); bld = np.load(f'{WORK}/bld.npy')
EYE = 1.1
AZ = np.deg2rad(np.arange(0, 360, 5.0))
DIST = np.unique(np.concatenate([np.arange(1, 20, 1.0), np.arange(20, 60, 2.0), np.arange(60, 120, 5.0),
                                 np.arange(120, 301, 10.0)]))
pad = int(DIST.max()) + 2
P = np.pad(dsm, pad, mode='edge')
eye = np.where(bld > 0, dsm + 0.1, ground + EYE)


def shifted(a, d):
    dc, dr = int(round(d * math.sin(a))), int(round(-d * math.cos(a)))
    return P[pad + dr:pad + dr + ny, pad + dc:pad + dc + nx]


svf = np.zeros((ny, nx), dtype=np.float32)
REUSE = os.environ.get('REUSE_SVF') == '1' and os.path.exists(f'{WORK}/svf.npy')
for i, a in enumerate([] if REUSE else AZ):
    best = np.zeros((ny, nx), dtype=np.float32)
    for d in DIST:
        np.maximum(best, (shifted(a, d) - eye) / d, out=best)
    svf += np.cos(np.arctan(best)) ** 2
    if i % 12 == 0:
        print('azimuth', i, flush=True)
if REUSE:
    svf = np.load(f'{WORK}/svf.npy')
else:
    svf /= len(AZ)
    np.save(f'{WORK}/svf.npy', svf)


def sun(t, lat, lon):
    """Solar altitude and azimuth (from north, clockwise), NOAA's formulae."""
    n = t.timetuple().tm_yday; hour = t.hour + t.minute / 60
    gam = 2 * math.pi / 365 * (n - 1 + (hour - 12) / 24)
    eot = 229.18 * (0.000075 + 0.001868 * math.cos(gam) - 0.032077 * math.sin(gam) - 0.014615 * math.cos(2 * gam)
                    - 0.040849 * math.sin(2 * gam))
    dec = (0.006918 - 0.399912 * math.cos(gam) + 0.070257 * math.sin(gam) - 0.006758 * math.cos(2 * gam)
           + 0.000907 * math.sin(2 * gam) - 0.002697 * math.cos(3 * gam) + 0.00148 * math.sin(3 * gam))
    tst = hour * 60 + eot + 4 * lon
    ha = math.radians(tst / 4 - 180); la = math.radians(lat)
    cz = math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha)
    alt = math.asin(cz)
    az = math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(la) - math.tan(dec) * math.cos(la))) + 180
    return alt, math.radians(az % 360)


base = np.where(bld > 0, dsm, ground) + 0.1
# shadows of a low sun reach far: a wider pad of their own
pad = 1502
P = np.pad(dsm, pad, mode='edge')
TIMES = [(h, 0) for h in range(7, 18)] + [(10, 52)]
suns = []
for hh, mm in sorted(TIMES):
    t = datetime(2026, 9, 30, hh - 8 if hh >= 8 else hh + 16, mm, tzinfo=timezone.utc)
    if hh < 8:
        t = t.replace(day=29)
    alt, saz = sun(t, 22.314, 114.171)
    tan_alt = math.tan(alt)
    blocked = np.zeros((ny, nx), dtype=bool)
    for d in np.arange(1, 1500, 1.0):
        if d * tan_alt > 260:   # past the tallest roof's reach
            break
        blocked |= (shifted(saz, d) - base) / d > tan_alt
    np.save(f'{WORK}/shade-{hh:02d}{mm:02d}.npy', blocked.astype(np.float32))
    suns.append({'local': f'{hh:02d}:{mm:02d}', 'time': t.isoformat(), 'altitude_deg': math.degrees(alt), 'azimuth_deg': math.degrees(saz),
                 'street_shade': float(blocked[bld == 0].mean())})
    print(suns[-1], flush=True)
json.dump(suns, open(f'{WORK}/sun.json', 'w'))
print('street svf median %.2f, p10 %.2f' % (np.nanmedian(svf[bld == 0]), np.nanpercentile(svf[bld == 0], 10)))
