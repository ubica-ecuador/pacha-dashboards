# Dashboards for grafana.com

Dashboards published in the [grafana.com dashboard gallery](https://grafana.com/grafana/dashboards/),
to show the free Kepler Geospatial Maps panel on any Grafana, with no Pacha behind it.

They differ from `../dashboards/` on purpose:

- **Classic JSON** (`schemaVersion`, `panels`, `templating`), not v2 resources, with `__inputs` and
  `__requires`: the gallery's import asks the user for each data source and lists the plugins.
- **Only data sources anyone can install**: Infinity and TestData, no Chaski, no DuckDB, no
  gateway (`http://feeds/...`), no key.
- **Only what the released free panel has** (the version in `__requires`), not Pacha's edge build.
- **Not synced**: Git Sync reads `../dashboards/` only. Nothing here shows up on Pacha.

| File | On grafana.com | What it shows | Needs |
|---|---|---|---|
| `usgs-earthquakes-kepler.json` | [26185](https://grafana.com/grafana/dashboards/26185-live-earthquakes-usgs-kepler-gl-map-with-linked-business-charts/) | Live USGS earthquakes on a Kepler map, linked both ways with Business Charts (magnitude and time brushes, click to fly) | Kepler Geospatial Maps ≥ 1.12.1, Business Charts, Infinity |

## Changing one

Each dashboard is built from `src/<uid>/`: `build.py` writes the JSON, and the chart code is in the
`.js` files beside it (`//@common` takes `common.js`). Edit those, then

```bash
python3 grafana-com/src/usgs-earthquakes-kepler/build.py grafana-com/usgs-earthquakes-kepler.json
```

Preview it on Pacha before uploading: import the JSON into a non-synced folder named
`claude-tmp-<topic>` with `POST /api/dashboards/import` (map `DS_INFINITY` to `infinity`), look at
it anonymously, delete the copy afterwards.

## Uploading

grafana.com → your organisation → **Dashboards** → **Upload dashboard**: the JSON, then screenshots
(the whole dashboard and a close-up of the map), and the README, kept beside the build as
`src/<uid>/README.grafana-com.md`. A new revision of the same dashboard is uploaded
from its page on grafana.com, so the gallery id stays the same. grafana.com adds `gnetId` to the JSON it serves; leave it
out of the file here.
