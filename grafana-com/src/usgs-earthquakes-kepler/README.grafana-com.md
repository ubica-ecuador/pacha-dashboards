# Live earthquakes (USGS) on a Kepler.gl map with linked Business Charts

Every earthquake in the [USGS catalogue](https://earthquake.usgs.gov/earthquakes/search/) for the dashboard's time range, on an interactive **Kepler.gl** map: colour is depth, size is magnitude. Four **Business Charts** (ECharts) panels are linked to the map in both directions:

- **Magnitude histogram**: drag across it to filter the map; move the map's magnitude filter and the brush follows.
- **Timeline**: drag across it to set the map's time window; play the map's time slider and the charts follow.
- **Strongest earthquakes** and **depth vs magnitude**: click one to fly the map to it; click an earthquake on the map to highlight it in the charts.

No API key, no database, no collector: the Infinity data source reads the public USGS FDSN event service live.

**Live demo:** [pacha.ubica.dev/d/usgs-earthquakes-kepler](https://pacha.ubica.dev/d/usgs-earthquakes-kepler/) · **Panel user guide:** [docs.ubica.dev](https://docs.ubica.dev)

## Requirements

| | Version | Install |
|---|---|---|
| Grafana | 12.0.10 or later | |
| [Kepler Geospatial Maps](https://grafana.com/grafana/plugins/ubica-keplergl-panel/) (panel) | 1.12.1 or later | `grafana cli plugins install ubica-keplergl-panel` |
| [Business Charts](https://grafana.com/grafana/plugins/volkovlabs-echarts-panel/) (panel) | 6.0 or later | `grafana cli plugins install volkovlabs-echarts-panel` |
| [Infinity](https://grafana.com/grafana/plugins/yesoreyeram-infinity-datasource/) (data source) | 3.0 or later | `grafana cli plugins install yesoreyeram-infinity-datasource` |

Restart Grafana after installing with the CLI. On Grafana Cloud, install the three plugins from **Administration → Plugins and data → Plugins**. With Docker:

```bash
docker run -d -p 3000:3000 \
  -e GF_PLUGINS_PREINSTALL=ubica-keplergl-panel,volkovlabs-echarts-panel,yesoreyeram-infinity-datasource \
  grafana/grafana:latest
```

## Setting up the data source

1. **Connections → Data sources → Add data source → Infinity.**
2. Leave the defaults and click **Save & test**. No URL, authentication or key is needed: the dashboard writes the full USGS URL in its query.
3. If you restrict Infinity with **Allowed hosts**, add `https://earthquake.usgs.gov`.

The query runs on the Grafana server, so the server needs outbound HTTPS to `earthquake.usgs.gov`. The base map is loaded by the browser from `tiles.openfreemap.org`.

## Importing

1. **Dashboards → New → Import**, then paste this dashboard's ID (`26185`) or upload the JSON.
2. Under **Infinity**, pick the data source you created.
3. Click **Import**.

## Building it with Grafana Assistant

Importing gives you this exact dashboard. To build your own version, or to adapt it to other data, you can ask [Grafana Assistant](https://grafana.com/docs/grafana-cloud/machine-learning/assistant/) (Grafana Cloud) instead. The Kepler panel tells the Assistant what each map shows. Two short skill texts teach it the panel's saved-map format: add them to the Assistant's instructions first, as described in [Grafana Assistant · Kepler Geospatial Maps](https://docs.ubica.dev/guide/dashboard/grafana-assistant).

Build it one step at a time and check each panel before asking for the next. Prompts that follow this dashboard:

**1. Data and map**

```text
Create a dashboard "Live earthquakes". Add a custom variable minmag with the values 1, 2.5, 4.5, 6 (default 2.5).
Add a Kepler Geospatial Maps panel with an Infinity query: JSON, backend parser, GET
https://earthquake.usgs.gov/fdsnws/event/1/query with the parameters format=geojson,
starttime=${__from:date:iso}, endtime=${__to:date:iso}, minmagnitude=${minmag}, orderby=time, limit=20000.
Root selector "features"; columns id, properties.time as time (timestamp_epoch), geometry.coordinates.1 as latitude,
geometry.coordinates.0 as longitude, geometry.coordinates.2 as depth_km, properties.mag as mag, properties.place as place.
On the map: a dark base map, one point layer coloured by depth_km and sized by mag.
```

**2. The map writes its selection to variables**

```text
Add hidden textbox variables mag_lo, mag_hi, t0, t1 and event. On the Kepler panel set timeSync to "variables" with
timeVariables from t0 and to t1, add a range filter on mag, and add variableMappings: the filter on mag to
mag_lo/mag_hi, and a click on a point writing its id to event.
```

**3. Linked charts**

```text
Add a Business Charts panel on the "-- Dashboard --" data source, reading the map panel's query. Draw a histogram of
mag in 0.5 steps with a horizontal brush; when the brush ends, write its range to mag_lo and mag_hi with
locationService.partial. Highlight the bars inside ${mag_lo}..${mag_hi}.
```

Repeat step 3 for a timeline (earthquakes per hour or per day, its brush writes `t0`/`t1`) and for a ranking of the strongest earthquakes (a click writes `event`).

The Assistant's answers vary from one run to the next. Compare its result with the imported dashboard, which is the reference. If the map ignores its saved style, check that `mapConfig` starts with `"version": "v1"`.

## Using it

- **Minimum magnitude** (top left) and the **time picker** decide what USGS is asked for: 30 days at M2.5+ is about 2,000 earthquakes. The query returns at most 20,000, so lower the magnitude only over short ranges.
- The dashboard refreshes every 5 minutes.
- Each chart has a toolbox at its top right; its last button clears the brush.
- Selections live in hidden dashboard variables (`mag_lo`, `mag_hi`, `t0`, `t1`, `event`), so a shared link opens with the same selection.

## Troubleshooting

- **The map is empty or shows default colours**: check that Kepler Geospatial Maps is 1.12.1 or later and Grafana 12.0.10 or later.
- **"No data" everywhere**: open the map panel's query inspector. A network error means Grafana cannot reach `earthquake.usgs.gov` (proxy, firewall or Infinity's allowed hosts).
- **The charts are blank but the map works**: update Business Charts. The charts read the map's data through the built-in `-- Dashboard --` data source, so they need no query of their own.

## Data and credits

Earthquake data: U.S. Geological Survey, ANSS Comprehensive Catalog (ComCat), public domain. Magnitudes mix scales (`ml`, `mb`, `mww`…; see the `mag_type` column). Depth classes split at 70 and 300 km, as is usual in seismology.

Map: [Kepler Geospatial Maps](https://grafana.com/grafana/plugins/ubica-keplergl-panel/) by [Ubica](https://ubica.dev), built on [kepler.gl](https://kepler.gl). Base map © [OpenFreeMap](https://openfreemap.org), © OpenMapTiles, data © OpenStreetMap contributors.

Questions and issues: [github.com/ubica-ecuador/keplergl-grafana-panel](https://github.com/ubica-ecuador/keplergl-grafana-panel/issues).
