// The hitchhiking-rides dashboard: the Hitchhiking Rides Dataset (Hitchwiki, on Hugging Face), one row
// per ride since 2005. Its Chaski dataset reads datasets/hitchhiking/rides.parquet on the server; three
// small datasets in the browser keep the rows a chart counts (waits, departures, ways of asking).
// The source grows every week, so the counts here are floors, not exact figures. Without the built
// file, the data tests skip.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { api, compose, duckdb, openDashboard, STACK_URL } from '../lib/pacha.mjs';
import { findAll, loadDashboard, panelsByType } from '../lib/dashboards.mjs';

const UID = 'hitchhiking-rides';
const FILE = 'http://feeds/datasets/hitchhiking/rides.parquet';
const dashboard = loadDashboard(`dashboards/${UID}.json`);
const dataset = findAll(dashboard, (n) => n.kind === 'dataset' && n.name === 'rides')[0];
const sql = dataset.source.query.rawSql;
const built = () =>
  compose(['exec', '-T', 'grafana', 'curl', '-s', '-o', '/dev/null', '-w', '%{http_code}', FILE]) === '200';

test('follows the dashboards conventions', () => {
  assert.equal(dashboard.metadata.name, UID);
  assert.ok(dashboard.spec.description);
  assert.deepEqual(dashboard.spec.tags, ['chaski', 'duckdb', 'kepler', 'mobility', 'mosaic']);
  assert.equal(dataset.source.type, 'datasource');
  assert.equal(dataset.source.datasource.uid, 'duckdb');
  assert.deepEqual(sql.match(/'[a-z]+:\/\/[^']+'/g), [`'${FILE}'`]);
  // The free map, so the dashboard works without Kepler Plus.
  assert.equal(panelsByType(dashboard, 'ubica-keplergl-panel').length, 1);
  assert.equal(panelsByType(dashboard, 'ubica-keplerplus-panel').length, 0);
  const { from, to, timezone } = dashboard.spec.timeSettings;
  assert.ok(from.startsWith('2005') && to.startsWith('2026'), `${from} to ${to}`);
  assert.equal(timezone, 'utc');
});

test('is provisioned in Pacha dashboards', async () => {
  const { status, json } = await api(STACK_URL, `/api/dashboards/uid/${UID}`);
  assert.equal(status, 200);
  assert.equal(json.meta.folderUid, 'dashboards');
});

test('the rides are sane and the rating follows the wait', { timeout: 120_000 }, async (t) => {
  if (!built()) return t.skip('no datasets/hitchhiking on this instance: run its build.sh');
  const [all] = await duckdb(STACK_URL, `WITH r AS (${sql})
    SELECT count(*) AS n, count(wait_min) AS waits, min(time) AS t0, max(time) AS t1,
           count(*) FILTER (WHERE latitude IS NULL OR longitude IS NULL) AS no_place,
           count(*) FILTER (WHERE country = 'At sea or unmapped') AS unmapped,
           max(wait_min) AS longest, max(wait_c) AS longest_c,
           count(*) FILTER (WHERE wait_min IS NULL AND wait_c IS NOT NULL) AS invented_waits,
           median(wait_min) AS median_wait
    FROM r`);
  assert.ok(Number(all.n) >= 86800, `${all.n} rides`);
  assert.ok(Number(all.waits) >= 53000, `${all.waits} waits`);
  assert.equal(new Date(Number(all.t0)).getUTCFullYear(), 2005, `first ride ${all.t0}`);
  assert.equal(Number(all.no_place), 0);
  assert.ok(Number(all.unmapped) < Number(all.n) / 1000, `${all.unmapped} spots without a country`);
  assert.ok(Number(all.longest) <= 1440, 'waits over a day are left out');
  assert.equal(Number(all.longest_c), 180);
  assert.equal(Number(all.invented_waits), 0, 'a ride with no wait gets no capped wait');
  assert.ok(Number(all.median_wait) >= 10 && Number(all.median_wait) <= 30, `median ${all.median_wait} min`);
  // The headline: a five-star spot is a fast one, a one-star spot a slow one.
  const stars = await duckdb(STACK_URL, `WITH r AS (${sql})
    SELECT rating, median(wait_min) AS m FROM r WHERE rating IS NOT NULL GROUP BY 1 ORDER BY 1`);
  const m = stars.map((s) => Number(s.m));
  assert.deepEqual([...m].sort((a, b) => b - a), m, `median wait by rating 1..5: ${m}`);
  assert.ok(m[0] >= 5 * m[4], `one star ${m[0]} min, five stars ${m[4]} min`);
});

test('opens with every panel drawn and no error', { timeout: 400_000 }, async (t) => {
  if (!built()) return t.skip('no datasets/hitchhiking on this instance');
  const view = await openDashboard(`/d/${UID}`, { datasets: ['rides', 'waited', 'departures', 'asked'], timeoutMs: 180_000 });
  view.page.setDefaultTimeout(240_000);
  try {
    // Every dated ride is counted, then the card stays filled.
    await view.page.waitForFunction(() => /([\d,]+) of \1 rides/.test(document.body.innerText), null, { polling: 500 });
    const count = async () => Number((await (await view.panel('Dated rides in view')).innerText()).replace(/\D/g, ''));
    assert.ok((await count()) >= 79000, `${await count()} dated rides`);
    for (const title of ['How long they waited', 'The rating they gave the spot', 'How they asked', 'When the ride left']) {
      await (await view.panel(title)).getByTestId('mosaic-panel').locator('svg').first().waitFor();
    }
    // statNumber would read "20 min" as 20 million: take the minutes from the text.
    const median = Number((await (await view.panel('Median wait')).innerText()).match(/(\d+)\s*min/)?.[1]);
    assert.ok(median >= 10 && median <= 30, `median wait ${median}`);
    const rows = await (await view.panel('Countries with 100+ waits, fastest first')).locator('[role="row"]').count();
    assert.ok(rows > 10, `${rows} rows of countries`);
    assert.equal(await view.panelErrors(), 0);
    assert.deepEqual(await view.page.getByTestId('mosaic-error').allInnerTexts(), []);
  } finally {
    await view.browser.close();
  }
});
