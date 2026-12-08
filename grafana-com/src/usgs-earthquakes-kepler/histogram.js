// Magnitude histogram whose brush filters the map.
//
// Drag across it to keep a range of magnitudes: the range goes to mag_lo and
// mag_hi, and the map's magnitude filter follows; moving that filter on the
// map moves this brush. Grey: every earthquake of the query. Purple: those in
// the time window (the timeline's brush or the map's time filter). The
// histogram never filters itself on its own range.
// @constants begin
const STEP = 0.5;
const UNIT = 'magnitude';
const ACCENT = '#B877D9';
// @constants end

//@common

const lowest = rows.length ? Math.floor(Math.min(...rows.map((r) => r.mag)) / STEP) * STEP : 0;
const highest = rows.length ? Math.max(Math.ceil(Math.max(...rows.map((r) => r.mag)) / STEP) * STEP, lowest + STEP) : 9;
const nbins = Math.round((highest - lowest) / STEP) + 1;
const count = (keep) => {
  const n = new Array(nbins).fill(0);
  rows.filter(keep).forEach((r) => {
    n[Math.min(nbins - 1, Math.floor((r.mag - lowest) / STEP + 1e-9))] += 1;
  });
  return n.map((v, i) => [lowest + i * STEP + STEP / 2, v]);
};
const all = count(() => true);
const inWindow = count(inTime);
const shown = rows.filter((r) => inTime(r) && inMag(r)).length;

// Whole bins only: a range that cuts a bar in two would count half of it.
const snap = (range) => {
  const lo = Math.floor(range[0] / STEP) * STEP;
  const hi = Math.max(Math.ceil(range[1] / STEP) * STEP, lo + STEP);
  return [lo, hi];
};
const drawBrush = (range) =>
  chart.dispatchAction({ type: 'brush', areas: range ? [{ brushType: 'lineX', xAxisIndex: 0, coordRange: range }] : [] });

chart.off('brushEnd');
chart.off('brush');
chart.on('brushEnd', (event) => {
  const area = event.areas[0];
  if (!area || !area.coordRange) {
    publish({ mag_lo: '', mag_hi: '' });
    return;
  }
  const range = snap(area.coordRange);
  publish({ mag_lo: String(range[0]), mag_hi: String(range[1]) });
  setTimeout(() => drawBrush(range), 0);
});
chart.on('brush', (event) => {
  if (event.command === 'clear') {
    publish({ mag_lo: '', mag_hi: '' });
  }
});

// Every redraw wipes the brush: draw it back from the variables, which is
// also how a shared link arrives with its range.
setTimeout(() => {
  chart.dispatchAction({ type: 'takeGlobalCursor', key: 'brush', brushOption: { brushType: 'lineX', brushMode: 'single' } });
  if (hasMag) {
    drawBrush([magLo, magHi]);
  }
}, 0);

return {
  animation: false,
  backgroundColor: 'transparent',
  title: {
    text: `${fmt(shown)} of ${fmt(rows.length)} earthquakes selected`,
    left: 4,
    top: 0,
    textStyle: { color: muted, fontSize: 12, fontWeight: 'normal' },
  },
  grid: { left: 8, right: 16, top: 30, bottom: 22, containLabel: true },
  tooltip: {
    trigger: 'axis',
    axisPointer: { type: 'none' },
    formatter: (items) => {
      const x = items[0].value[0] - STEP / 2;
      const lines = items.map((it) => `${it.marker}${it.seriesName}: <b>${fmt(it.value[1])}</b>`).join('<br/>');
      return `M ${x.toFixed(1)}–${(x + STEP).toFixed(1)}<br/>${lines}`;
    },
  },
  toolbox: {
    right: 8,
    top: 0,
    itemSize: 14,
    feature: { brush: { type: ['lineX', 'clear'], title: { lineX: 'Select a range', clear: 'Clear the filter' } } },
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
  xAxis: {
    type: 'value',
    min: lowest,
    max: highest + STEP,
    interval: 1,
    name: UNIT,
    nameLocation: 'middle',
    nameGap: 24,
    nameTextStyle: { color: muted },
    axisLabel: { color: muted },
    splitLine: { show: false },
  },
  yAxis: { type: 'value', axisLabel: { color: muted }, splitLine: { lineStyle: { opacity: 0.15 } } },
  series: [
    { name: 'All', type: 'bar', data: all, barWidth: '94%', silent: true, itemStyle: { color: grey } },
    { name: 'In the time window', type: 'bar', data: inWindow, barWidth: '94%', barGap: '-100%', itemStyle: { color: ACCENT } },
  ],
};
