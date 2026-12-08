// The strongest earthquakes of the selection, coloured by depth as on the map.
//
// Only those in the magnitude range and the time window. Click a bar to pick
// the earthquake (event) and fly the map to it; click it again to let go.
// A click on the map picks one too, and it is outlined here if it is listed.
// @constants begin
const TOP = 10;
// @constants end

//@common

const top = rows
  .filter((r) => inTime(r) && inMag(r))
  .sort((a, b) => b.mag - a.mag || b.time - a.time)
  .slice(0, TOP);

chart.off('click');
chart.on('click', (event) => {
  const r = top[event.dataIndex];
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

return {
  animation: false,
  backgroundColor: 'transparent',
  grid: { left: 10, right: 36, top: 8, bottom: 8, containLabel: true },
  tooltip: {
    trigger: 'item',
    formatter: (it) => {
      const r = top[it.dataIndex];
      return `<b>M ${r.mag.toFixed(1)}</b> · ${r.place}<br/>${when(r.time)} UTC · ${r.depth.toFixed(0)} km deep<br/><i>Click to fly the map there</i>`;
    },
  },
  xAxis: { type: 'value', show: false, max: (v) => v.max * 1.02 },
  yAxis: {
    type: 'category',
    inverse: true,
    data: top.map((r) => r.place || r.id),
    axisTick: { show: false },
    axisLine: { show: false },
    axisLabel: { color: theme.colors.text.primary, width: 175, overflow: 'truncate' },
  },
  series: [
    {
      type: 'bar',
      barWidth: '70%',
      cursor: 'pointer',
      data: top.map((r) => ({
        value: r.mag,
        itemStyle: {
          color: depthColor[r.cls] || muted,
          opacity: picked && picked !== r.id ? 0.35 : 1,
          borderColor: picked === r.id ? theme.colors.text.primary : 'transparent',
          borderWidth: 2,
        },
      })),
      label: { show: true, position: 'right', color: muted, formatter: (it) => Number(it.value).toFixed(1) },
    },
  ],
};
