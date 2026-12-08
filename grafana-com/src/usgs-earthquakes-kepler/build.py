"""Writes the grafana.com edition of the live earthquakes dashboard (classic JSON, __inputs).

Chart code lives in the .js files beside this script; //@common is replaced by common.js.
Usage: python3 build.py <out.json>
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
COMMON = (HERE / 'common.js').read_text()
DS = {'type': 'yesoreyeram-infinity-datasource', 'uid': '${DS_INFINITY}'}
DASH = {'type': 'datasource', 'uid': '-- Dashboard --'}
MAP_ID = 2


def code(name):
    return (HERE / f'{name}.js').read_text().replace('//@common\n', COMMON)


def echarts(pid, title, description, name, grid):
    return {
        'id': pid,
        'type': 'volkovlabs-echarts-panel',
        'title': title,
        'description': description,
        'gridPos': grid,
        'datasource': DASH,
        'targets': [{'datasource': DASH, 'panelId': MAP_ID, 'refId': 'A', 'withTransforms': False}],
        'fieldConfig': {'defaults': {}, 'overrides': []},
        'options': {
            'baidu': {'callback': 'bmapReady', 'key': ''},
            'editor': {'format': 'auto'},
            'editorMode': 'code',
            'gaode': {'key': '', 'plugin': 'AMap.Scale,AMap.ToolBar'},
            'getOption': code(name),
            'google': {'callback': 'gmapReady', 'key': ''},
            'map': 'none',
            'renderer': 'canvas',
            'themeEditor': {'config': '{}', 'name': 'default'},
            'visualEditor': {'code': '', 'dataset': [], 'series': []},
        },
    }


def stat(pid, title, description, field, calc, unit, grid, decimals=None):
    defaults = {'thresholds': {'mode': 'absolute', 'steps': [{'color': 'text', 'value': None}]}, 'unit': unit}
    if decimals is not None:
        defaults['decimals'] = decimals
    return {
        'id': pid,
        'type': 'stat',
        'title': title,
        'description': description,
        'gridPos': grid,
        'datasource': DASH,
        'targets': [{'datasource': DASH, 'panelId': MAP_ID, 'refId': 'A', 'withTransforms': False}],
        'fieldConfig': {'defaults': defaults, 'overrides': []},
        'options': {
            'colorMode': 'none', 'graphMode': 'none', 'justifyMode': 'auto', 'orientation': 'auto',
            'percentChangeColorMode': 'standard', 'showPercentChange': False, 'textMode': 'value',
            'wideLayout': True,
            'reduceOptions': {'calcs': [calc], 'fields': f'/^{field}$/', 'values': False},
        },
    }


COLUMNS = [
    ('id', 'id', 'string'),
    ('properties.time', 'time', 'timestamp_epoch'),
    ('geometry.coordinates.1', 'latitude', 'number'),
    ('geometry.coordinates.0', 'longitude', 'number'),
    ('geometry.coordinates.2', 'depth_km', 'number'),
    ('properties.mag', 'mag', 'number'),
    ('properties.magType', 'mag_type', 'string'),
    ('properties.place', 'place', 'string'),
    ('properties.tsunami', 'tsunami', 'number'),
    ('properties.url', 'url', 'string'),
]
DEPTH_CLASS = ("depth_km < 70 ? 'Shallow (0–70 km)' : "
               "(depth_km < 300 ? 'Intermediate (70–300 km)' : 'Deep (300–700 km)')")

QUERY = {
    'datasource': DS,
    'refId': 'A',
    'type': 'json',
    'source': 'url',
    'parser': 'backend',
    'format': 'table',
    'root_selector': 'features',
    'url': 'https://earthquake.usgs.gov/fdsnws/event/1/query',
    'url_options': {'method': 'GET', 'data': '', 'params': [
        {'key': 'format', 'value': 'geojson'},
        {'key': 'starttime', 'value': '${__from:date:iso}'},
        {'key': 'endtime', 'value': '${__to:date:iso}'},
        {'key': 'minmagnitude', 'value': '${minmag}'},
        {'key': 'orderby', 'value': 'time'},
        {'key': 'limit', 'value': '20000'},
    ]},
    'columns': [{'selector': s, 'text': t, 'type': ty} for s, t, ty in COLUMNS],
    'computed_columns': [{'selector': DEPTH_CLASS, 'text': 'depth_class', 'type': 'string'}],
    'filters': [],
}

DEPTH = [('Deep (300–700 km)', '#5794F2'), ('Intermediate (70–300 km)', '#FADE2A'), ('Shallow (0–70 km)', '#F2495C')]
TEXT_LABEL = [{'alignment': 'center', 'anchor': 'start', 'background': False, 'backgroundColor': [0, 0, 200, 255],
               'collisionEnabled': False, 'color': [255, 255, 255], 'offset': [0, 0],
               'outlineColor': [255, 0, 0, 255], 'outlineWidth': 0, 'size': 18, 'weight': 400}]
MAP_CONFIG = {
    'version': 'v1',
    'config': {
        'mapStyle': {'styleType': 'openfreemap-dark', 'visibleLayerGroups': {'label': True, 'road': False,
                     'border': True, 'building': False, 'water': True, 'land': True}},
        'visState': {
            'filters': [
                {'id': 'time-window', 'dataId': ['grafana-A'], 'name': ['time'], 'type': 'timeRange',
                 'value': [0, 4102444800000], 'view': 'minified', 'enabled': True, 'animationWindow': 'free',
                 'speed': 1, 'plotType': {'type': 'histogram', 'interval': '6-hour', 'aggregation': 'sum'}},
                {'id': 'magnitude', 'dataId': ['grafana-A'], 'name': ['mag'], 'type': 'range',
                 'value': [0, 10], 'view': 'side', 'enabled': True},
            ],
            'layers': [{
                'id': 'quakes',
                'type': 'point',
                'config': {
                    'dataId': 'grafana-A',
                    'label': 'Earthquakes by depth',
                    'color': [242, 73, 92],
                    'columnMode': 'points',
                    'columns': {'lat': 'latitude', 'lng': 'longitude'},
                    'isVisible': True,
                    'hidden': False,
                    'highlightColor': [255, 255, 255, 255],
                    'textLabel': TEXT_LABEL,
                    'visConfig': {
                        'radius': 10, 'fixedRadius': False, 'opacity': 0.75, 'outline': True, 'thickness': 0.5,
                        'strokeColor': [20, 20, 20], 'filled': True, 'radiusRange': [1.5, 26],
                        'allowHover': True, 'showHighlightColor': True,
                        'colorRange': {'name': 'Depth', 'type': 'custom', 'category': 'Custom',
                                       'colors': [c for _, c in DEPTH],
                                       'colorMap': [[n, c] for n, c in DEPTH]},
                    },
                },
                'visualChannels': {
                    'colorField': {'name': 'depth_class', 'type': 'string'}, 'colorScale': 'customOrdinal',
                    'sizeField': {'name': 'mag', 'type': 'real'}, 'sizeScale': 'sqrt',
                },
            }],
            'interactionConfig': {
                'tooltip': {'enabled': True, 'compareMode': False, 'compareType': 'absolute',
                            'fieldsToShow': {'grafana-A': [{'name': 'place'}, {'name': 'mag'},
                                                           {'name': 'depth_km'}, {'format': 'L LTS', 'name': 'time'},
                                                           {'name': 'id'}]}},
                'brush': {'enabled': False, 'size': 0.5},
                'geocoder': {'enabled': False},
                'coordinate': {'enabled': False},
            },
            'layerBlending': 'normal',
        },
    },
}

MAP = {
    'id': MAP_ID,
    'type': 'ubica-keplergl-panel',
    'title': 'Earthquakes, coloured by depth and sized by magnitude',
    'description': 'Each earthquake of the USGS catalogue in the dashboard\'s time range. Click one to pick it in '
                   'the charts; the time slider and the magnitude filter drive the charts too.',
    'gridPos': {'h': 19, 'w': 16, 'x': 0, 'y': 4},
    'datasource': DS,
    'targets': [QUERY],
    'fieldConfig': {'defaults': {}, 'overrides': []},
    'options': {
        'basemap': 'openfreemap-dark',
        'followGrafanaTheme': True,
        'showSidePanel': False,
        'timeSync': 'variables',
        'timeVariables': {'from': 't0', 'to': 't1'},
        'publishWhilePlaying': True,
        'publishIntervalMs': 1500,
        'peerTimeSync': False,
        'tripLayerMode': 'table',
        'clickConfirm': False,
        'hoverSync': False,
        'variableMappings': [
            {'field': 'mag', 'source': 'filter', 'variable': 'mag_lo', 'variableTo': 'mag_hi'},
            {'field': 'id', 'source': 'click', 'variable': 'event'},
            {'source': 'center', 'variable': 'focus_lat', 'variableTo': 'focus_lng', 'zoom': 5},
        ],
        'mapConfig': MAP_CONFIG,
    },
}

ABOUT = """### How to use it

Everything is linked through dashboard variables, both ways:

- **Drag across the histogram** to keep a range of magnitudes: the map filters to it. Move the map's magnitude filter and the brush follows.
- **Drag across the timeline**, or play the map's time slider: the window goes to the map and to the other charts.
- **Click a bar or a point** in the charts to fly the map to that earthquake. Click an earthquake on the map to pick it in the charts.
- The toolbox at the top right of each chart clears its brush. *Minimum magnitude* and the time picker change what USGS is asked for.

### About the data

The [USGS earthquake catalogue](https://earthquake.usgs.gov/fdsnws/event/1/) (ComCat), asked live through its FDSN event web service for the dashboard's time range, up to 20,000 events. US Geological Survey data, public domain. Magnitudes mix scales (ml, mb, mww…: the column `mag_type`); depth classes follow the usual seismological split at 70 and 300 km.

Built with the free [Kepler Geospatial Maps](https://grafana.com/grafana/plugins/ubica-keplergl-panel/) panel ([user guide](https://docs.ubica.dev)), [Business Charts](https://grafana.com/grafana/plugins/volkovlabs-echarts-panel/) and [Infinity](https://grafana.com/grafana/plugins/yesoreyeram-infinity-datasource/). More examples run live at [pacha.ubica.dev](https://pacha.ubica.dev)."""

PANELS = [
    stat(3, 'Earthquakes', 'Earthquakes returned by USGS for the time range and minimum magnitude.',
         'mag', 'count', 'none', {'h': 4, 'w': 4, 'x': 0, 'y': 0}),
    stat(4, 'Strongest', 'The largest magnitude in the time range.',
         'mag', 'max', 'none', {'h': 4, 'w': 4, 'x': 4, 'y': 0}, decimals=1),
    stat(5, 'Latest earthquake', 'How long ago the most recent earthquake in the catalogue happened.',
         'time', 'max', 'dateTimeFromNow', {'h': 4, 'w': 4, 'x': 8, 'y': 0}),
    {
        'id': 6, 'type': 'text', 'title': '', 'gridPos': {'h': 4, 'w': 12, 'x': 12, 'y': 0},
        'options': {'mode': 'markdown', 'code': {'language': 'plaintext', 'showLineNumbers': False,
                                                 'showMiniMap': False},
                    'content': '**Live earthquakes from USGS on a Kepler.gl map.** Drag across the histogram or '
                               'the timeline, play the map\'s time slider, click an earthquake: the map and the '
                               'charts follow each other. Colour is depth, size is magnitude.'},
    },
    MAP,
    echarts(7, 'Strongest earthquakes of the selection',
            'The ten largest in the magnitude range and time window. Click one to fly the map there.',
            'strongest', {'h': 10, 'w': 8, 'x': 16, 'y': 4}),
    echarts(8, 'Magnitude', 'Drag across it to filter the map by magnitude.',
            'histogram', {'h': 9, 'w': 8, 'x': 16, 'y': 14}),
    echarts(9, 'Over time', 'Drag across it to set the map\'s time window.',
            'timeline', {'h': 8, 'w': 16, 'x': 0, 'y': 23}),
    echarts(10, 'Depth and magnitude', 'Each earthquake by its magnitude and depth. Click one to fly the map there.',
            'depth', {'h': 8, 'w': 8, 'x': 16, 'y': 23}),
    {
        'id': 11, 'type': 'text', 'title': 'About this dashboard', 'gridPos': {'h': 9, 'w': 24, 'x': 0, 'y': 31},
        'options': {'mode': 'markdown', 'code': {'language': 'plaintext', 'showLineNumbers': False,
                                                 'showMiniMap': False}, 'content': ABOUT},
    },
]


def hidden(name):
    return {'type': 'textbox', 'name': name, 'hide': 2, 'query': '', 'current': {'text': '', 'value': ''},
            'options': [{'selected': True, 'text': '', 'value': ''}], 'skipUrlSync': False}


MINMAG = ['1', '2.5', '4.5', '6']
VARIABLES = [{
    'type': 'custom', 'name': 'minmag', 'label': 'Minimum magnitude', 'hide': 0, 'multi': False,
    'includeAll': False, 'query': ','.join(MINMAG),
    'current': {'selected': True, 'text': '2.5', 'value': '2.5'},
    'options': [{'selected': v == '2.5', 'text': v, 'value': v} for v in MINMAG],
    'skipUrlSync': False,
}] + [hidden(n) for n in ['mag_lo', 'mag_hi', 't0', 't1', 'event', 'focus_lat', 'focus_lng']]

DASHBOARD = {
    '__inputs': [{'name': 'DS_INFINITY', 'label': 'Infinity', 'description': 'Reads the USGS web service.',
                  'type': 'datasource', 'pluginId': 'yesoreyeram-infinity-datasource', 'pluginName': 'Infinity'}],
    '__elements': {},
    '__requires': [
        {'type': 'grafana', 'id': 'grafana', 'name': 'Grafana', 'version': '12.0.10'},
        {'type': 'datasource', 'id': 'yesoreyeram-infinity-datasource', 'name': 'Infinity', 'version': '3.0.0'},
        {'type': 'panel', 'id': 'ubica-keplergl-panel', 'name': 'Kepler Geospatial Maps', 'version': '1.12.1'},
        {'type': 'panel', 'id': 'volkovlabs-echarts-panel', 'name': 'Business Charts', 'version': '6.0.0'},
        {'type': 'panel', 'id': 'stat', 'name': 'Stat', 'version': ''},
        {'type': 'panel', 'id': 'text', 'name': 'Text', 'version': ''},
    ],
    'annotations': {'list': [{'builtIn': 1, 'datasource': {'type': 'grafana', 'uid': '-- Grafana --'},
                              'enable': True, 'hide': True, 'iconColor': 'rgba(0, 211, 255, 1)',
                              'name': 'Annotations & Alerts', 'type': 'dashboard'}]},
    'description': 'Live earthquakes from the USGS catalogue on a Kepler.gl map, coloured by depth and sized by '
                   'magnitude, linked both ways with Business Charts: brush magnitudes and time, click to fly '
                   'the map. Infinity only, no key.',
    'editable': True,
    'fiscalYearStartMonth': 0,
    'graphTooltip': 0,
    'id': None,
    'links': [{'title': 'Kepler Geospatial Maps user guide', 'type': 'link', 'url': 'https://docs.ubica.dev',
               'targetBlank': True, 'icon': 'doc', 'asDropdown': False, 'includeVars': False, 'keepTime': False,
               'tags': [], 'tooltip': ''}],
    'panels': PANELS,
    'refresh': '5m',
    'schemaVersion': 41,
    'tags': ['earthquakes', 'usgs', 'geospatial', 'kepler', 'map', 'business-charts', 'infinity'],
    'templating': {'list': VARIABLES},
    'time': {'from': 'now-30d', 'to': 'now'},
    'timepicker': {'refresh_intervals': ['1m', '5m', '15m', '1h']},
    'timezone': 'utc',
    'title': 'Live earthquakes (USGS) — Kepler.gl map with linked Business Charts',
    'uid': 'usgs-earthquakes-kepler',
    'version': 1,
    'weekStart': '',
}

Path(sys.argv[1]).write_text(json.dumps(DASHBOARD, indent=2, ensure_ascii=False, sort_keys=True))
