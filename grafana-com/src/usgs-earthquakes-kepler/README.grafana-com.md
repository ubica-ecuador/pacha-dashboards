# Live earthquakes (USGS) on a Kepler.gl map with linked Business Charts

Every earthquake in the [USGS catalogue](https://earthquake.usgs.gov/earthquakes/search/) for the dashboard's time range, on an interactive **Kepler.gl** map: colour is depth, size is magnitude. Four **Business Charts** (ECharts) panels are linked to the map in both directions:

- **Magnitude histogram**: drag across it to filter the map; move the map's magnitude filter and the brush follows.
- **Timeline**: drag across it to set the map's time window; play the map's time slider and the charts follow.
- **Strongest earthquakes** and **depth vs magnitude**: click one to fly the map to it; click an earthquake on the map to highlight it in the charts.

No API key, no database, no collector: the Infinity data source reads the public USGS FDSN event service live.

**Live demo:** [pacha.ubica.dev](https://pacha.ubica.dev) · **Panel user guide:** [docs.ubica.dev](https://docs.ubica.dev)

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
