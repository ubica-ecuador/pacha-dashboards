// Depth against magnitude, coloured by depth as on the map.
//
// Grey: every earthquake of the query. In colour: those in the magnitude range
// and the time window. Click a point to pick the earthquake and fly the map to
// it; the picked one (from here or from the map) is ringed.
// @constants begin
const SYMBOL = (mag) => Math.max(3, (mag - 1) * 2.2);
// @constants end

//@common

const selected = rows.filter((r) => inTime(r) && inMag(r));
const byClass = DEPTH.map(([name]) => selected.filter((r) => r.cls === name));
const pick = rows.find((r) => r.id === picked);

chart.off('click');
chart.on('click', (event) => {
  const k = DEPTH.findIndex(([name]) => name === event.seriesName);
  const r = k >= 0 ? byClass[k][event.dataIndex] : undefined;
  if (!r) {
    return;
  }
  if (r.id === picked) {
    publish({ event: '' });
  } else {
    publish({ event: r.id, focus_lat: r.lat.toFixed(4), focus_lng: r.lng.toFixed(4) });
  }
});

const when = (ms) => new Date(ms).toISOString().slice(0, 16).replace('T', ' ');
const tip = (r) => `<b>M ${r.mag.toFixed(1)}</b> · ${r.place}<br/>${when(r.time)} UTC · ${r.depth.toFixed(0)} km deep`;

return {
  animation: false,
  backgroundColor: 'transparent',
  grid: { left: 8, right: 16, top: 48, bottom: 22, containLabel: true },
  legend: { data: DEPTH.map(([name]) => name), top: 0, left: 0, itemWidth: 10, itemHeight: 10, textStyle: { color: muted, fontSize: 11 }, selectedMode: false },
  tooltip: {
    trigger: 'item',
    formatter: (it) => {
      const k = DEPTH.findIndex(([name]) => name === it.seriesName);
      if (k >= 0) {
        return tip(byClass[k][it.dataIndex]);
      }
      return pick ? tip(pick) : '';
    },
  },
  xAxis: {
    type: 'value',
    name: 'magnitude',
    nameLocation: 'middle',
    nameGap: 24,
    nameTextStyle: { color: muted },
    axisLabel: { color: muted },
    splitLine: { lineStyle: { opacity: 0.15 } },
    scale: true,
  },
  yAxis: {
    type: 'value',
    inverse: true,
    min: 0,
    name: 'depth (km)',
    nameTextStyle: { color: muted },
    axisLabel: { color: muted },
    splitLine: { lineStyle: { opacity: 0.15 } },
  },
  series: [
    {
      name: 'All',
      type: 'scatter',
      silent: true,
      data: rows.map((r) => [r.mag, r.depth]),
      symbolSize: 3,
      itemStyle: { color: grey },
    },
    ...DEPTH.map(([name, color], k) => ({
      name,
      type: 'scatter',
      cursor: 'pointer',
      data: byClass[k].map((r) => [r.mag, r.depth]),
      symbolSize: (v) => SYMBOL(v[0]),
      itemStyle: { color, opacity: 0.75 },
    })),
    {
      name: 'Picked',
      type: 'scatter',
      silent: true,
      data: pick ? [[pick.mag, pick.depth]] : [],
      symbolSize: pick ? SYMBOL(pick.mag) + 10 : 0,
      itemStyle: { color: 'transparent', borderColor: theme.colors.text.primary, borderWidth: 2 },
      z: 10,
    },
  ],
};
