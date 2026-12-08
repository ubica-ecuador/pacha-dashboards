// Earthquakes over time, whose brush sets the map's time window.
//
// Drag across it to keep a window: it goes to t0 and t1 (UTC ISO 8601), and
// the map's time filter follows; moving or playing that filter on the map
// moves this brush. Grey: every earthquake of the query. Purple: those in the
// magnitude range (the histogram's brush or the map's magnitude filter). The
// bars are an hour, six hours, a day or a week wide, by the dashboard's range.
// @constants begin
const ACCENT = '#B877D9';
// @constants end

//@common

const HOUR = 3600000;
const from = Number(read('__from'));
const to = Number(read('__to'));
const span = to - from;
const size = span <= 3 * 24 * HOUR ? HOUR : span <= 14 * 24 * HOUR ? 6 * HOUR : span <= 120 * 24 * HOUR ? 24 * HOUR : 7 * 24 * HOUR;
const start = Math.floor(from / size) * size;
const nbins = Math.max(1, Math.ceil((to - start) / size));
const count = (keep) => {
  const n = new Array(nbins).fill(0);
  rows.filter(keep).forEach((r) => {
    const i = Math.floor((r.time - start) / size);
    if (i >= 0 && i < nbins) {
      n[i] += 1;
    }
  });
  return n.map((v, i) => [start + i * size + size / 2, v]);
};
const all = count(() => true);
const inRange = count(inMag);

const snap = (range) => {
  const lo = Math.floor(range[0] / size) * size;
  const hi = Math.max(Math.ceil(range[1] / size) * size, lo + size);
  return [lo, hi];
};
const drawBrush = (range) =>
  chart.dispatchAction({ type: 'brush', areas: range ? [{ brushType: 'lineX', xAxisIndex: 0, coordRange: range }] : [] });

chart.off('brushEnd');
chart.off('brush');
chart.on('brushEnd', (event) => {
  const area = event.areas[0];
  if (!area || !area.coordRange) {
    publish({ t0: '', t1: '' });
    return;
  }
  const range = snap(area.coordRange);
  publish({ t0: new Date(range[0]).toISOString(), t1: new Date(range[1]).toISOString() });
  setTimeout(() => drawBrush(range), 0);
});
chart.on('brush', (event) => {
  if (event.command === 'clear') {
    publish({ t0: '', t1: '' });
  }
});

setTimeout(() => {
  chart.dispatchAction({ type: 'takeGlobalCursor', key: 'brush', brushOption: { brushType: 'lineX', brushMode: 'single' } });
  if (hasTime) {
    drawBrush([t0, t1]);
  }
}, 0);

const label = size === HOUR ? 'per hour' : size === 6 * HOUR ? 'per 6 hours' : size === 24 * HOUR ? 'per day' : 'per week';
const when = (ms) => new Date(ms).toISOString().slice(0, 16).replace('T', ' ');

return {
  animation: false,
  backgroundColor: 'transparent',
  title: { text: `Earthquakes ${label} (UTC)`, left: 4, top: 0, textStyle: { color: muted, fontSize: 12, fontWeight: 'normal' } },
  grid: { left: 8, right: 16, top: 30, bottom: 8, containLabel: true },
  tooltip: {
    trigger: 'axis',
    axisPointer: { type: 'none' },
    formatter: (items) => {
      const at = items[0].value[0] - size / 2;
      const lines = items.map((it) => `${it.marker}${it.seriesName}: <b>${fmt(it.value[1])}</b>`).join('<br/>');
      return `${when(at)} – ${when(at + size)} UTC<br/>${lines}`;
    },
  },
  toolbox: {
    right: 8,
    top: 0,
    itemSize: 14,
    feature: { brush: { type: ['lineX', 'clear'], title: { lineX: 'Select a window', clear: 'Clear the window' } } },
  },
  brush: {
    xAxisIndex: 0,
    seriesIndex: [1],
    brushType: 'lineX',
    brushMode: 'single',
    transformable: true,
    brushStyle: { color: 'rgba(128, 128, 128, 0.12)', borderColor: muted, borderWidth: 1 },
    outOfBrush: { colorAlpha: 0.25 },
  },
  xAxis: { type: 'time', min: start, max: start + nbins * size, axisLabel: { color: muted, hideOverlap: true }, splitLine: { show: false } },
  yAxis: { type: 'value', axisLabel: { color: muted }, splitLine: { lineStyle: { opacity: 0.15 } } },
  series: [
    { name: 'All', type: 'bar', data: all, barWidth: '90%', silent: true, itemStyle: { color: grey } },
    { name: 'In the magnitude range', type: 'bar', data: inRange, barWidth: '90%', barGap: '-100%', itemStyle: { color: ACCENT } },
  ],
};
