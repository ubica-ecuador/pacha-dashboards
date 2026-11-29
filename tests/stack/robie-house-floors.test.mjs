// robie-house-floors: the Robie House's three hand-drawn HABS floor plans (1963) as Kepler Plus floors, placed by
// control points on the house, beside Google Photorealistic 3D in a split map, and photographs of the house.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { api, openDashboard, STACK_URL } from '../lib/pacha.mjs';
import { findAll, loadDashboard } from '../lib/dashboards.mjs';

const UID = 'robie-house-floors';
const dashboard = loadDashboard(`dashboards/${UID}.json`);
const [map] = findAll(dashboard, (n) => n.vizConfig?.group === 'ubica-keplerplus-panel');
const o = map.vizConfig.spec.options;
const provisioned = await api(STACK_URL, `/api/dashboards/uid/${UID}`);
const plus = await api(STACK_URL, '/api/plugins/ubica-keplerplus-app/settings');
const skip = plus.status === 404 && 'Kepler Plus is not mounted';

test('follows the dashboards conventions', () => {
  assert.equal(dashboard.metadata.name, UID);
  assert.ok(dashboard.spec.description);
  assert.deepEqual(dashboard.spec.tags, ['buildings', 'cartography', 'duckdb', 'kepler', 'plus']);
  for (const q of map.data.spec.queries) assert.equal(q.spec.query.datasource.name, 'duckdb');
});

test('three floors of one building, each with a plan placed by three points on the house', () => {
  const f = o.floors;
  assert.equal(f.enabled, true);
  assert.deepEqual(f.declaredFloors.map((d) => d.level), ['0', '1', '2']);
  for (const d of f.declaredFloors) {
    const id = `${d.building}/${d.level}`;
    assert.match(f.plans[id], /^data:image\/png;base64,/);
    assert.ok(f.plans[id].length < 1_400_000, `${id}: the plan is ${f.plans[id].length} characters`);
    assert.equal(f.planPoints[id].length, 3);
    for (const p of f.planPoints[id]) {
      assert.ok(p.u >= 0 && p.u <= 1 && p.v >= 0 && p.v <= 1);
      // on the house: 5757 South Woodlawn Avenue, within some 60 m
      assert.ok(Math.abs(p.latitude - 41.7898) < 0.0006 && Math.abs(p.longitude + 87.596) < 0.0008, JSON.stringify(p));
    }
  }
});

test('a split map: the plans on the left, Google Photorealistic 3D on the right, views locked', () => {
  const cfg = o.mapConfig.config;
  assert.equal(cfg.mapState.isSplit, true);
  assert.equal(cfg.mapState.isViewportSynced, true);
  const tile = cfg.visState.layers.find((l) => l.type === 'tile3d');
  const plans = cfg.visState.layers.find((l) => l.type === 'floorplan');
  const [left, right] = cfg.visState.splitMaps;
  assert.deepEqual([left.layers[plans.id], left.layers[tile.id], right.layers[plans.id], right.layers[tile.id]], [true, false, false, true]);
  const ds = o.mapConfig.datasets.find((d) => d.data.id === tile.config.dataId);
  assert.equal(ds.data.metadata.tile3dProvider, 'google');
  assert.ok(!JSON.stringify(dashboard).includes('key='), 'no API key in the dashboard');
});

test('is provisioned in Pacha dashboards', { skip }, () => {
  assert.equal(provisioned.status, 200);
  assert.equal(provisioned.json.meta.folderUid, 'dashboards');
});

test('opens with no panel in error', { skip, timeout: 240_000 }, async () => {
  const view = await openDashboard(`/d/${UID}`, { chaski: false, timeoutMs: 180_000 });
  try {
    assert.equal(await view.panelErrors(), 0);
  } finally {
    await view.browser.close();
  }
});
