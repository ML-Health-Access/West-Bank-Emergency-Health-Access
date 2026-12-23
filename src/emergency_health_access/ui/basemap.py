"""Basemap styles for the GIS map.

"Map" is a quiet MapLibre style: the West Bank stays clear, everything outside it is faded, and
labels come from the project's own community table. Results are drawn on top by ``map_view``.
Tiles are requested by the browser; nothing here calls a network service.
"""
import base64
from functools import lru_cache
import json
from pathlib import Path

CONTEXT_PATH = Path(__file__).resolve().parent / "map_files/map_context.json"
BASEMAPS = ("Map", "Satellite")

OSM = '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
CREDITS = {
    "Map": f'{OSM} · <a href="https://openfreemap.org">OpenFreeMap</a> · '
           '<a href="https://openmaptiles.org">OpenMapTiles</a>',
    "Satellite": "Imagery © Esri, Maxar, Earthstar Geographics",
}

LAND, WATER, GREEN, TOWN = "#F7F5F0", "#BFD8E6", "#E3EBDA", "#EBE6DC"
FADE, OUTLINE, BORDER, INK = "#E9EEF2", "#3D5266", "#8496A6", "#24384B"


@lru_cache(maxsize=1)
def context():
    return json.loads(CONTEXT_PATH.read_text(encoding="utf-8"))


def _by_zoom(*stops):
    return ["interpolate", ["linear"], ["zoom"], *stops]


def _road(name, classes, color, widths, *, minzoom, casing=None):
    """One road class, drawn as a soft casing plus a fill."""
    common = {"type": "line", "source": "tiles", "source-layer": "transportation", "minzoom": minzoom,
              "filter": ["match", ["get", "class"], classes, True, False],
              "layout": {"line-cap": "round", "line-join": "round"}}
    casing_widths = [value + 1.6 if index % 2 else value for index, value in enumerate(widths)]
    layers = []
    if casing:
        layers.append({**common, "id": f"{name}-casing",
                       "paint": {"line-color": casing, "line-width": _by_zoom(*casing_widths)}})
    return [*layers, {**common, "id": name, "paint": {"line-color": color, "line-width": _by_zoom(*widths)}}]


def _labels(*, light):
    """Community labels. Larger places appear first and the renderer drops overlaps.

    Governorate centres are drawn by ``map_view`` instead, above the result symbols.
    """
    paint = {"text-color": "#FFFFFF" if light else INK,
             "text-halo-color": "rgba(15,28,40,0.85)" if light else "rgba(255,255,255,0.92)",
             "text-halo-width": 1.5}
    population = ["get", "population"]
    tiers = (
        ("places-small", 11.5, ["all", ["!", ["get", "centre"]], ["<", population, 2500]], 11, "Noto Sans Regular"),
        ("places-medium", 10.3, ["all", ["!", ["get", "centre"]], [">=", population, 2500], ["<", population, 12000]],
         11.5, "Noto Sans Regular"),
        ("places-large", 9.2, ["all", ["!", ["get", "centre"]], [">=", population, 12000]], 12, "Noto Sans Regular"),
    )
    return [{
        "id": name, "type": "symbol", "source": "places", "minzoom": minzoom, "filter": rule,
        "layout": {"text-field": ["get", "name"], "text-font": [font],
                   "text-size": _by_zoom(8, size, 13, size + 3), "symbol-sort-key": ["-", 0, population],
                   "text-variable-anchor": ["top", "bottom", "left", "right"], "text-radial-offset": 1,
                   "text-max-width": 8, "text-padding": 3},
        "paint": paint,
    } for name, minzoom, rule, size, font in tiers]


def _frame(*, light):
    """West Bank focus: faded surroundings, governorate borders and a clear outline."""
    edge = "#FFFFFF" if light else OUTLINE
    return [
        {"id": "outside", "type": "fill", "source": "outside",
         "paint": {"fill-color": "#0F1C28" if light else FADE, "fill-opacity": 0.55 if light else 0.72}},
        {"id": "governorates", "type": "line", "source": "governorates",
         "layout": {"line-join": "round"},
         "paint": {"line-color": "#FFFFFF" if light else BORDER, "line-opacity": 0.75,
                   "line-width": _by_zoom(8, 0.9, 12, 1.6), "line-dasharray": [3, 2]}},
        {"id": "outline-glow", "type": "line", "source": "outline",
         "paint": {"line-color": edge, "line-opacity": 0.16, "line-width": _by_zoom(8, 6, 12, 12)}},
        {"id": "outline", "type": "line", "source": "outline", "layout": {"line-join": "round"},
         "paint": {"line-color": edge, "line-width": _by_zoom(8, 1.5, 12, 2.6)}},
    ]


def _style(name, sources, layers):
    data = context()
    project = {"outside": data["outside"], "outline": data["outline"], "places": data["places"],
               "governorates": data["governorate_borders"]}
    return {
        "version": 8, "name": name, "glyphs": "https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf",
        "sources": {**sources, **{key: {"type": "geojson", "data": value} for key, value in project.items()}},
        "layers": layers,
    }


def _map_style():
    def area(name, layer, color, *, rule=None, minzoom=0, opacity=1):
        item = {"id": name, "type": "fill", "source": "tiles", "source-layer": layer, "minzoom": minzoom,
                "paint": {"fill-color": color, "fill-opacity": opacity}}
        return {**item, "filter": rule} if rule else item

    neighbours = {
        "id": "neighbour-cities", "type": "symbol", "source": "tiles", "source-layer": "place",
        # Only far-away orientation labels; places inside the West Bank come from the project table.
        "filter": ["all", ["==", ["get", "class"], "city"],
                   ["any", ["<", ["get", "rank"], 8], ["==", ["get", "capital"], 2]],
                   ["!", ["within", context()["outline"]["geometry"]]]],
        "layout": {"text-field": ["coalesce", ["get", "name:en"], ["get", "name"]],
                   "text-font": ["Noto Sans Regular"], "text-size": 11.5, "text-padding": 12},
        "paint": {"text-color": "#8493A1", "text-halo-color": "rgba(255,255,255,0.8)", "text-halo-width": 1},
    }
    layers = [
        {"id": "background", "type": "background", "paint": {"background-color": LAND}},
        area("green", "landcover", GREEN, rule=["match", ["get", "class"], ["wood", "grass"], True, False],
             opacity=0.75),
        area("town", "landuse", TOWN, rule=["==", ["get", "class"], "residential"], opacity=0.9),
        area("water", "water", WATER),
        area("building", "building", "#DED8CB", minzoom=14, opacity=0.8),
        *_road("road-minor", ["minor", "service", "tertiary"], "#FFFFFF", (11, 0.5, 14, 3.5, 17, 11),
               minzoom=11, casing="#DDD7CB"),
        *_road("road-secondary", ["secondary"], "#FFFFFF", (9, 0.7, 12, 2.4, 16, 10), minzoom=9,
               casing="#D3CCBE"),
        *_road("road-main", ["motorway", "trunk", "primary"], "#F6D58E", (7, 0.7, 10, 1.7, 13, 4.2, 16, 13),
               minzoom=7, casing="#D9B467"),
        *_frame(light=False),
        neighbours,
        *_labels(light=False),
    ]
    return _style("West Bank planning map",
                  {"tiles": {"type": "vector", "url": "https://tiles.openfreemap.org/planet"}}, layers)


def _satellite_style():
    imagery = {"type": "raster", "tileSize": 256, "maxzoom": 18,
               "tiles": ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"]}
    layers = [{"id": "imagery", "type": "raster", "source": "imagery",
               "paint": {"raster-saturation": -0.2, "raster-brightness-max": 0.92}},
              *_frame(light=True), *_labels(light=True)]
    return _style("West Bank satellite", {"imagery": imagery}, layers)


@lru_cache(maxsize=None)
def style_url(name):
    """Return a style the map component can load, carried in a data URL so no hosting is needed."""
    style = _satellite_style() if name == "Satellite" else _map_style()
    body = json.dumps(style, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return "data:application/json;base64," + base64.b64encode(body).decode("ascii")
