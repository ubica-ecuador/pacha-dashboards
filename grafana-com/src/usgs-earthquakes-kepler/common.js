// ---- shared part (the same in every chart of this dashboard) ----
// The rows come from the map's query, through the "-- Dashboard --" data
// source, so USGS is asked once. The selection lives in dashboard variables,
// written by the map and by the charts alike:
//   ${mag_lo} ${mag_hi}  magnitude range (the map's magnitude filter, the histogram's brush)
//   ${t0} ${t1}          time window (the map's time filter, the timeline's brush)
//   ${event}             the picked earthquake (a click on the map or on a chart)
//   ${focus_lat} ${focus_lng}  where the map flies when a chart picks one
// Naming them here is what makes the chart redraw when one of them changes.
const chart = context.panel.chart;
const theme = context.grafana.theme;
const location = context.grafana.locationService;
const read = (name) => context.grafana.replaceVariables('${' + name + '}');
const publish = (values) =>
  location.partial(Object.fromEntries(Object.entries(values).map(([k, v]) => ['var-' + k, v])), true);

const frame = context.panel.data.series.find((f) => f.fields.some((x) => x.name === 'mag'));
const col = (name) => (frame ? Array.from(frame.fields.find((f) => f.name === name)?.values ?? []) : []);
const ids = col('id');
const mags = col('mag');
const depths = col('depth_km');
const times = col('time');
const places = col('place');
const lats = col('latitude');
const lngs = col('longitude');
const classes = col('depth_class');
const rows = ids
  .map((id, i) => ({
    id,
    mag: Number(mags[i]),
    depth: Number(depths[i]),
    time: Number(times[i]),
    place: places[i] || '',
    lat: Number(lats[i]),
    lng: Number(lngs[i]),
    cls: classes[i],
  }))
  .filter((r) => Number.isFinite(r.mag));

// The same three colours as the map's depth classes: the charts are its legend.
const DEPTH = [
  ['Shallow (0–70 km)', '#F2495C'],
  ['Intermediate (70–300 km)', '#FADE2A'],
  ['Deep (300–700 km)', '#5794F2'],
];
const depthColor = Object.fromEntries(DEPTH);

const number = (s) => (s === '' || s == null ? NaN : Number(s));
const magLo = number(read('mag_lo'));
const magHi = number(read('mag_hi'));
const t0 = Date.parse(read('t0'));
const t1 = Date.parse(read('t1'));
// A range that holds every row is no selection: the map publishes its whole
// domain when it loads, and a brush over everything would only be noise.
const extent = (key) => rows.reduce((m, r) => [Math.min(m[0], r[key]), Math.max(m[1], r[key])], [Infinity, -Infinity]);
const magExtent = extent('mag');
const timeExtent = extent('time');
const hasMag = Number.isFinite(magLo) && Number.isFinite(magHi) && !(magLo <= magExtent[0] && magHi >= magExtent[1]);
const hasTime = Number.isFinite(t0) && Number.isFinite(t1) && !(t0 <= timeExtent[0] && t1 >= timeExtent[1]);
const inMag = (r) => !hasMag || (r.mag >= magLo && r.mag <= magHi);
const inTime = (r) => !hasTime || (r.time >= t0 && r.time <= t1);
const picked = read('event');

const muted = theme.colors.text.secondary;
const grey = 'rgba(128, 128, 128, 0.22)';
const fmt = (n) => n.toLocaleString('en-US');
// ---- end of the shared part ----
