#!/bin/sh
# Mong Kok and Yau Ma Tei: the sky the streets see and the heat of the ground, for dashboard hk-sky-heat
# (#30DayMapChallenge day 29, Raster).
#   tiles.py  LandsD's 3D Spatial Data, the building tiles over the area (Cesium 3D Tiles; needs HK3D_KEY)
#   dsm.py    the buildings rasterised at 1 m (UTM 50N) on LandsD's 5 m terrain -> surface model
#   svf.py    sky view of the streets at eye height (72 azimuths, 300 m) and shade at Landsat 8's pass
#   lst.py    Landsat 8 Collection 2 Level 2 surface temperature and NDVI, 30 September 2026 (Planetary Computer)
#   cells.py  the 1 m rasters per Landsat pixel and per H3 cell -> pixels.parquet, cells.parquet
#   paint.py  the painted COGs, the legend's classes and the buildings as polygons
# Writes pintado-{svf,shade,lst}.tif, classes.parquet, buildings.parquet, pixels.parquet, cells.parquet, sun.json
# and lst.json here, which the gateway serves at http://feeds/datasets/hk-sky-heat/. Downloads some 75 MB (2,371
# building tiles, the territory's DTM) into $KEEP (kept for the next run) or a temporary folder. About 10 minutes,
# most of it the sky view. Needs curl, unzip and docker (or PY=<a python with the packages below>).
#
# Data: Lands Department, HKSAR Government (3D Spatial Data, 5 m DTM; free use with acknowledgement);
# Landsat 8 courtesy of the U.S. Geological Survey, via Microsoft's Planetary Computer.
# HK3D_KEY: the key LandsD's 3D Spatial Data API documentation gives
# (https://portal.csdi.gov.hk/csdi-webpage/apidoc/3d-spatial-data-api).
set -eu
here=$(cd "$(dirname "$0")" && pwd)
: "${HK3D_KEY:?set HK3D_KEY, the key in LandsD's 3D Spatial Data API documentation}"
PACKAGES='numpy==2.5.5 rasterio==1.5.2 shapely==2.2.0 pyproj==3.8.0 duckdb==2.0.1 h3==4.5.1 scipy==1.16.3'
if [ -n "${KEEP:-}" ]; then work=$KEEP; mkdir -p "$work"; else work=$(mktemp -d); trap 'rm -rf "$work"' EXIT; fi

if [ ! -s "$work/dtm/Whole_HK_DTM_5m.asc" ]; then
  echo "LandsD's 5 m terrain ..."
  mkdir -p "$work/dtm"
  curl -fsSL -A 'pacha-dataset-build' -o "$work/dtm/dtm.zip" https://www.landsd.gov.hk/landsd_psi_data/SMO/data/Whole_HK_DTM_5m.zip
  (cd "$work/dtm" && unzip -o -q dtm.zip)
fi

run() {
  if [ -n "${PY:-}" ]; then
    for s in "$@"; do WORK=$work OUT=$here HK3D_KEY=$HK3D_KEY "$PY" -I "$here/$s"; done
  else
    docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -e WORK=/work -e OUT=/out -e HK3D_KEY \
      -v "$work:/work" -v "$here:/out" python:3.12-slim sh -eu -c "
        pip install -q --disable-pip-version-check --target /tmp/py $PACKAGES
        for s in $*; do PYTHONPATH=/tmp/py:/out python -P -s /out/\$s; done"
  fi
}
run tiles.py dsm.py svf.py lst.py cells.py paint.py
ls -l "$here"/*.tif "$here"/*.parquet
