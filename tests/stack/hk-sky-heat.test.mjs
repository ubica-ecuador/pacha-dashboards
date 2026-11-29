// hk-sky-heat: Mong Kok and Yau Ma Tei at 1 m, the sky the streets see (computed from LandsD's 3D buildings), the
// shade hour by hour on 30 September 2026 and Landsat 8's surface temperature at 10:52, from datasets/hk-sky-heat
// (build.sh). The datasets load into Chaski; the Time Brush picks the hour, a Mosaic box picks Landsat pixels. The
// figures are checked against what the area is: some 5,000 building parts up to Langham Place's 255 m, a street sky
// view about 0.6, the sun 58° up at the pass, surface temperatures of a September morning.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { api, duckdb, openDashboard, STACK_URL } from '../lib/pacha.mjs';
import { findAll, loadDashboard } from '../lib/dashboards.mjs';

const UID = 'hk-sky-heat';
const DS = 'http://feeds/datasets/hk-sky-heat';
const dashboard = loadDashboard(`dashboards/${UID}.json`);
const datasets = Object.fromEntries(findAll(dashboard, (n) => n.kind === 'dataset').map((n) => [n.name, n.source.query.rawSql]));
const provisioned = await api(STACK_URL, `/api/dashboards/uid/${UID}`);
const plus = await api(STACK_URL, '/api/plugins/ubica-keplerplus-app/settings');
const skip = plus.status === 404 && 'Kepler Plus is not mounted';
const built = await duckdb(STACK_URL, `SELECT count(*)::DOUBLE AS n FROM '${DS}/instants.parquet'`).catch(() => [{ n: 0 }]);
const unbuilt = !(built[0]?.n > 0) && 'datasets/hk-sky-heat/build.sh has not been run here';

test('follows the dashboards conventions', () => {
  assert.equal(dashboard.metadata.name, UID);
  assert.ok(dashboard.spec.description);
  assert.deepEqual(dashboard.spec.tags, ['buildings', 'chaski', 'city', 'duckdb', 'kepler', 'mosaic', 'plus', 'satellite']);
  assert.deepEqual(Object.keys(datasets).sort(), ['bldgs', 'instants', 'pixels']);
  for (const sql of Object.values(datasets)) {
    assert.match(sql, /^-- Server side/);
    for (const url of sql.match(/'[a-z]+:\/\/[^']+'/g) ?? []) assert.ok(url.startsWith(`'${DS}/`), url);
  }
  const [map] = findAll(dashboard, (n) => n.vizConfig?.group === 'ubica-keplerplus-panel');
  for (const q of map.data.spec.queries) assert.equal(q.spec.query.datasource.name, 'duckdbwasm', q.spec.refId);
  const [brush] = findAll(dashboard, (n) => n.vizConfig?.group === 'ubica-timebrush-panel');
  assert.deepEqual(brush.vizConfig.spec.options.variables, { from: 't0', to: 't1' });
  const [mosaic] = findAll(dashboard, (n) => n.vizConfig?.group === 'ubica-chaski-mosaic-panel');
  assert.match(mosaic.vizConfig.spec.options.variables, /from: \[svf_lo, lst_lo\]/);
});

test('is provisioned in Pacha dashboards', { skip }, () => {
  assert.equal(provisioned.status, 200);
  assert.equal(provisioned.json.meta.folderUid, 'dashboards');
});

test('the dataset: buildings, pixels, the day\'s instants and their rasters', { skip: unbuilt, timeout: 120_000 }, async () => {
  const [b] = await duckdb(STACK_URL, `SELECT count(*)::DOUBLE AS n, max(height_m) AS top, avg(roof_svf) AS svf,
    min(roof_lst) AS lo, max(roof_lst) AS hi FROM (${datasets.bldgs})`);
  assert.ok(b.n > 4000 && b.n < 7000, `${b.n} building parts`);
  assert.ok(b.top > 200 && b.top < 300, `the tallest ${b.top} m`);
  assert.ok(b.svf > 0.4 && b.svf < 0.9 && b.lo > 25 && b.hi < 65, JSON.stringify(b));
  const [p] = await duckdb(STACK_URL, `SELECT count(*)::DOUBLE AS n, median(lst_c) AS med, median(svf_street) AS svf,
    corr(svf_street, lst_c) FILTER (WHERE ground = 'Hard') AS r, count(*) FILTER (WHERE geometry LIKE '{"type": "Polygon"%')::DOUBLE AS squares
    FROM (${datasets.pixels})`);
  assert.ok(p.n > 2000 && p.n < 4000 && p.squares === p.n, JSON.stringify(p));
  assert.ok(p.med > 35 && p.med < 48 && p.svf > 0.3 && p.svf < 0.9, JSON.stringify(p));
  assert.ok(p.r > 0.3, `on hard ground more sky, hotter surface: r = ${p.r}`);
  const inst = await duckdb(STACK_URL, `SELECT hhmm, sun_alt, street_shade FROM (${datasets.instants}) ORDER BY time`);
  assert.deepEqual(inst.map((r) => r.hhmm), ['0700', '0800', '0900', '1000', '1052', '1100', '1200', '1300', '1400', '1500', '1600', '1700']);
  const pass = inst.find((r) => r.hhmm === '1052');
  assert.ok(Math.abs(pass.sun_alt - 58.4) < 1, `the sun at the pass ${pass.sun_alt}°`);
  const noon = inst.find((r) => r.hhmm === '1200');
  assert.ok(inst[0].street_shade > noon.street_shade * 2, 'more streets in shade at 07:00 than at noon');
  for (const r of inst) {
    const [{ ok }] = await duckdb(STACK_URL, `SELECT count(*) > 0 AS ok FROM read_blob('${DS}/pintado-shade-${r.hhmm}.tif')`);
    assert.ok(ok, `pintado-shade-${r.hhmm}.tif`);
  }
});

test('opens with no panel in error', { skip: skip || unbuilt, timeout: 240_000 }, async () => {
  const view = await openDashboard(`/d/${UID}`, { datasets: ['bldgs', 'pixels', 'instants'], timeoutMs: 180_000 });
  try {
    // The 3D map keeps the main thread busy in a headless browser without a GPU: count errors, do not scroll to panels.
    assert.equal(await view.panelErrors(), 0);
    assert.equal(await view.page.getByTestId('mosaic-error').count(), 0);
  } finally {
    await view.browser.close();
  }
});
