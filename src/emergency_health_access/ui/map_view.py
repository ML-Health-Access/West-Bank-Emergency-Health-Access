"""The shared GIS map: layers, symbols, legend and framing.

Pages pass results in; this module only decides how they look. Layer IDs are part of the page's
contract with ``ask_gis`` (map selection) and the UI tests, so keep them stable.
"""
import base64
from functools import lru_cache
from html import escape
import math
from pathlib import Path

import pydeck as pdk
import streamlit as st

from emergency_health_access.gis.coverage import COVERAGE_COLORS
from emergency_health_access.ui import basemap

HEIGHT = 620
WEST_BANK = (34.88, 31.34, 35.58, 32.56)
ICONS = ("hospital", "emergency_center", "ambulance_center", "clinic", "destination", "closed")
ICON_PATH = Path(__file__).resolve().parent / "map_files/map_icons.png"

LOCALITY = [92, 112, 132]
MAIN_ROUTE, ALTERNATE_ROUTE = [29, 98, 214], [224, 138, 30]
WHITE = [255, 255, 255]

TOOLTIP = {
    "html": '<div style="font-weight:600">{name}</div><div style="opacity:.8;margin-top:2px">{detail}</div>',
    "style": {"backgroundColor": "#14283A", "color": "#FFFFFF", "fontSize": "13px", "lineHeight": "1.35",
              "padding": "8px 11px", "borderRadius": "8px", "maxWidth": "260px",
              "boxShadow": "0 6px 20px rgba(15,35,55,.28)"},
}


@lru_cache(maxsize=1)
def icon_sheet():
    return "data:image/png;base64," + base64.b64encode(ICON_PATH.read_bytes()).decode("ascii")


def symbol(kind, size=18):
    """One map symbol as HTML, so the legend matches the map exactly. The theme supplies the image."""
    return (f'<i class="eha-symbol" style="width:{size}px;height:{size}px;'
            f'background-size:{size * len(ICONS)}px {size}px;'
            f'background-position:-{ICONS.index(kind) * size}px 0"></i>')


def _icon_layer(layer_id, rows, *, pixels, metres=0, pickable=True):
    mapping = {kind: {"x": 96 * i, "y": 0, "width": 96, "height": 96, "mask": False,
                      "anchorY": 95 if kind == "destination" else 48} for i, kind in enumerate(ICONS)}
    low, high = pixels
    return pdk.Layer("IconLayer", rows, id=layer_id, icon_atlas=pdk.types.String(icon_sheet()),
                     icon_mapping=mapping, get_icon="icon", get_position="position",
                     size_units=pdk.types.String("meters"), get_size=metres or 1,
                     size_min_pixels=low, size_max_pixels=high, pickable=pickable)


def _population(value):
    return int(value) if str(value).isdigit() else None


def _radius(population):
    """Point radius in metres. Area grows with population, so dots compare fairly."""
    return round(130 + 3.2 * math.sqrt(population or 0))


def _points(layer_id, rows, *, color="color", opacity=1.0, outline=1.2, low=3, high=15):
    return pdk.Layer("ScatterplotLayer", rows, id=layer_id, get_position="position", get_fill_color=color,
                     get_radius="radius", radius_min_pixels=low, radius_max_pixels=high, opacity=opacity,
                     stroked=True, get_line_color=WHITE, line_width_units=pdk.types.String("pixels"),
                     get_line_width=outline, pickable=True)


def _line(layer_id, geometry, color, width, *, pickable=False, opacity=1.0):
    return pdk.Layer("GeoJsonLayer", geometry, id=layer_id, stroked=True, filled=False, get_line_color=color,
                     line_width_units=pdk.types.String("pixels"), get_line_width=width, opacity=opacity,
                     line_cap_rounded=True, line_joint_rounded=True, pickable=pickable)


def _features(geometry):
    if geometry.get("type") == "FeatureCollection":
        return geometry["features"]
    if geometry.get("type") == "Feature":
        return [geometry]
    return [{"type": "Feature", "properties": {}, "geometry": geometry}]


def _described(geometry, label):
    """Copy features so each has the tooltip fields, leaving the scenario result untouched."""
    return {"type": "FeatureCollection", "features": [
        {**item, "properties": {**(item.get("properties") or {}),
                                "name": (item.get("properties") or {}).get("name") or label,
                                "detail": (item.get("properties") or {}).get("detail") or ""}}
        for item in _features(geometry)]}


def _coordinates(geometry):
    """Yield every longitude/latitude pair in a GeoJSON object."""
    if geometry.get("type") in {"Feature", "FeatureCollection"}:
        for item in _features(geometry):
            if item.get("geometry"):
                yield from _coordinates(item["geometry"])
        return
    pending = [geometry["coordinates"]]
    while pending:
        value = pending.pop()
        if value and isinstance(value[0], (int, float)):
            yield value[0], value[1]
        else:
            pending.extend(value)


def frame(points, *, width=700, height=HEIGHT, padding=70, legend=120, max_zoom=14.5):
    """Centre and zoom that keep every point visible, to the right of the legend, at about this size."""
    points = list(points)
    west, east = min(p[0] for p in points), max(p[0] for p in points)
    south, north = min(p[1] for p in points), max(p[1] for p in points)

    def mercator(latitude):
        return math.log(math.tan(math.pi / 4 + math.radians(latitude) / 2)) / (2 * math.pi)

    spans = ((width - legend - 2 * padding, (east - west) / 360), (height - 2 * padding, mercator(north) - mercator(south)))
    zoom = min([max_zoom, *(math.log2(pixels / (512 * span)) for pixels, span in spans if span > 0)])
    middle = (mercator(north) + mercator(south)) / 2
    latitude = math.degrees(2 * math.atan(math.exp(middle * 2 * math.pi)) - math.pi / 2)
    shift = legend / 2 / (512 * 2 ** zoom) * 360
    return {"longitude": round((west + east) / 2 - shift, 5), "latitude": round(latitude, 5), "zoom": round(zoom, 2)}


def _screen():
    """Map size to frame for. Phones get a narrow map with the legend underneath instead of on top."""
    if "Mobi" in (st.context.headers.get("User-Agent") or ""):
        return {"width": 350, "legend": 0}
    return {}


def _swatch(kind, value):
    if kind == "icon":
        return symbol(value)
    color = f"rgb({value[0]},{value[1]},{value[2]})"
    return f'<i class="eha-{kind}" style="background:{color}"></i>'


def _legend(entries):
    if entries:
        items = "".join(f"<li>{_swatch(kind, value)}<span>{escape(label)}</span></li>"
                        for kind, value, label in dict.fromkeys(
                            (kind, tuple(value) if isinstance(value, list) else value, label)
                            for kind, value, label in entries))
        st.markdown(f'<div class="eha-legend"><b>Legend</b><ul>{items}</ul></div>', unsafe_allow_html=True)


def _facility_rows(service):
    return [{"icon": row["facility_class"], "position": [row["longitude"], row["latitude"]],
             "name": row["facility_name"],
             "detail": f"{row['facility_class'].replace('_', ' ').capitalize()} · "
                       "emergency capability indicated, not verified"}
            for row in service.facilities.values() if row["emergency_capability_indicated"]]


def _locality_rows(service):
    rows = []
    for key, row in service.places.items():
        population = _population(row["population_2017"])
        rows.append({
            "place_id": key, "name": f"{row['community_name_en']} · {row['governorate']}",
            "detail": f"Population {population:,} (2017)" if population else "Population not recorded",
            "position": [row["longitude"], row["latitude"]], "radius": _radius(population)})
    return rows


def _route_layers(primary, alternate, legend):
    layers = []
    for data in (alternate, primary):
        if not data or data["geometry"] is None:
            continue
        kind, is_main = data["route_kind"], data["route_kind"] != "alternate"
        color = MAIN_ROUTE if is_main else ALTERNATE_ROUTE
        label = "Main route" if is_main else "Alternate route"
        geometry = _described({"type": "Feature", "geometry": data["geometry"], "properties": {
            "name": label, "detail": f"{data['total_length_m'] / 1000:.2f} km · {data['total_minutes']:.1f} "
                                     "estimated min"}}, label)
        # The alternate is wider and sits underneath, so shared stretches still show both.
        layers += [_line(f"{kind}-casing", geometry, WHITE, 9 if is_main else 14, opacity=0.95),
                   _line(kind, geometry, color, 5 if is_main else 10, pickable=True)]
        legend.append(("line", color, label))
    return layers


def _centre_labels(*, light):
    """Governorate centres, above the symbols so the main cities can always be read."""
    rows = [{"text": item["properties"]["name"], "position": item["geometry"]["coordinates"]}
            for item in basemap.context()["places"]["features"] if item["properties"]["centre"]]
    return pdk.Layer("TextLayer", rows, id="gis-centre-labels", get_position="position", get_text="text",
                     get_size=14, get_color=WHITE if light else [20, 40, 58], font_weight=700,
                     font_family=pdk.types.String("IBM Plex Sans Arabic, sans-serif"),
                     font_settings={"sdf": True, "radius": 14, "buffer": 8}, outline_width=5,
                     outline_color=[15, 28, 40, 230] if light else [255, 255, 255, 245],
                     get_pixel_offset=[0, -15])


def _endpoint_layers(primary, legend):
    origin, facility = primary["origin"], primary["facility"]
    start = [origin["longitude"], origin["latitude"]]
    end = [facility["longitude"], facility["latitude"]]
    minutes = primary["total_minutes"]
    time = f"{minutes:.0f} min" if minutes >= 1 else "under 1 min"
    legend += [("dot", MAIN_ROUTE, "Origin"), ("icon", "destination", "Selected facility")]
    return [
        pdk.Layer("ScatterplotLayer", [{"position": start}], id="gis-origin-halo", get_position="position",
                  get_fill_color=[*MAIN_ROUTE, 50], get_radius=1, radius_min_pixels=19, radius_max_pixels=19),
        pdk.Layer("ScatterplotLayer", [{"position": start, "name": "Origin", "detail": "Start of the estimate"}],
                  id="gis-endpoints", get_position="position", get_fill_color=MAIN_ROUTE, get_radius=1,
                  radius_min_pixels=8, radius_max_pixels=8, stroked=True, get_line_color=WHITE,
                  line_width_units=pdk.types.String("pixels"), get_line_width=3, pickable=True),
        _icon_layer("gis-destination", [{"icon": "destination", "position": end, "name": facility["facility_name"],
                                         "detail": facility["facility_class"].replace("_", " ").capitalize()}],
                    pixels=(42, 42)),
        _tag("gis-route-label", end, f"{primary['total_length_m'] / 1000:.1f} km · "
                                     f"{time} estimated",
             leftwards=end[0] >= start[0], above=end[1] >= start[1]),
    ]


def _tag(layer_id, position, text, *, leftwards, above):
    """A small white label on the destination pin.

    It extends sideways towards the route so the map edge cannot cut it, and sits above the pin when the
    route arrives from below, so a short route cannot put it over the origin.
    """
    return pdk.Layer("TextLayer", [{"position": position, "text": text}], id=layer_id,
                     get_position="position", get_text="text", get_size=13, get_color=[20, 40, 58],
                     font_weight=600, font_family=pdk.types.String("IBM Plex Sans Arabic, sans-serif"),
                     background=True, get_background_color=[255, 255, 255, 240], background_padding=[8, 5],
                     get_border_color=[205, 214, 223], get_border_width=1,
                     get_pixel_offset=[22 if leftwards else -22, -56 if above else 20],
                     get_text_anchor=pdk.types.String("end" if leftwards else "start"),
                     character_set=pdk.types.String("auto"))


def _overlay_layers(item, layer_id, legend):
    """Draw one scenario overlay. Optional keys: width, casing, feature_color, radius, icon, ranks."""
    color, label = item.get("color", [102, 51, 153]), item["label"]
    interactive = item.get("interactive", True)
    geometry = _described(item["geometry"], label) if interactive else item["geometry"]
    kinds = {part["geometry"]["type"] for part in _features(geometry) if part.get("geometry")}
    if kinds and all("Line" in kind for kind in kinds):
        width = item.get("line_width", 5)
        layers = [_line(layer_id, geometry, color, width, pickable=interactive, opacity=item.get("opacity", 1.0))]
        if item.get("casing"):
            layers.insert(0, _line(f"{layer_id}-casing", geometry, WHITE, width + 4, opacity=0.95))
        if item.get("icon"):
            points = list(_coordinates(geometry))
            layers.append(_icon_layer(f"{layer_id}-icon", [{
                "icon": item["icon"], "position": list(points[len(points) // 2]), "name": label, "detail": ""}],
                pixels=(28, 28)))
            legend.append(("icon", item["icon"], label))
        else:
            legend.append(("line", color, label))
        return layers
    layers = [pdk.Layer(
        "GeoJsonLayer", geometry, id=layer_id, pickable=interactive, stroked=True, filled=True,
        get_fill_color="properties.color" if item.get("feature_color") else [*color, 210],
        get_line_color=WHITE, line_width_units=pdk.types.String("pixels"), get_line_width=1.5,
        point_radius_units=pdk.types.String("pixels"),
        get_point_radius="properties.radius" if item.get("feature_color") else item.get("radius", 7))]
    if item.get("ranks"):
        layers.append(pdk.Layer("TextLayer", item["ranks"], id=f"{layer_id}-rank", get_position="position",
                                get_text="text", get_size=11, get_color=WHITE, font_weight=700,
                                font_family=pdk.types.String("IBM Plex Sans Arabic, sans-serif")))
    legend.extend(item.get("legend_items") or [("dot", color, label)])
    return layers


def _coverage_layer(service, rows, legend):
    points = []
    for row in rows:
        place = service.places.get(row["Community ID"], {})
        minutes = row["Estimated minutes"]
        points.append({
            "place_id": row["Community ID"], "name": f"{row['Community']} · {row['Governorate']}",
            "detail": f"{row['Coverage']} · {minutes:.1f} estimated min" if minutes is not None else row["Coverage"],
            "status": row["Coverage"], "position": [row["Longitude"], row["Latitude"]],
            "color": COVERAGE_COLORS[row["Coverage"]],
            "radius": _radius(_population(place.get("population_2017")))})
    legend.extend(("dot", color, status) for status, color in COVERAGE_COLORS.items())
    return _points("gis-coverage-community", points, low=4)


def draw(service, primary, alternate, extra, picked, *, toolbar, coverage_rows=None, title="West Bank overview",
         picking=False):
    """Draw the map with its toolbar and legend, and return the locality selection.

    ``picking`` makes the locality dots large enough to click while the user chooses a starting point.
    """
    with toolbar:
        st.markdown(f'<div class="eha-map-title">{escape(title)}</div>', unsafe_allow_html=True)
        style = st.segmented_control("Basemap", basemap.BASEMAPS, default=basemap.BASEMAPS[0], key="gis_basemap",
                                     label_visibility="collapsed") or basemap.BASEMAPS[0]
        layer_menu = st.popover("Layers", icon=":material/layers:")
    analysis = bool(coverage_rows or extra)
    picking = picking and not (analysis or primary or picked)
    mode = "analysis" if analysis else "picking" if picking else "base"
    with layer_menu:
        show_places = st.checkbox("Localities", value=True, key="gis_show_places")
        # Off by default during an analysis so its results stay readable, and while picking a locality.
        show_facilities = st.checkbox("Emergency facilities", value=mode == "base",
                                      key=f"gis_show_facilities_{mode}")
        show_routes = st.checkbox("Routes", value=True, key="gis_show_routes")
        show_endpoints = st.checkbox("Route endpoints", value=True, key="gis_show_facility")
        visible = [(item, layer_id) for i, item in enumerate(extra)
                   for layer_id in [item.get("key", f"gis-overlay-{i}")]
                   if st.checkbox(item["label"], value=True, key=f"gis_overlay_{layer_id}")]

    layers, legend, focus = [], [], []
    if show_places and not coverage_rows:  # Coverage draws its own dot for every locality.
        # Kept under results so a locality can still be picked, but quiet enough not to compete.
        layers.append(_points("gis-localities", _locality_rows(service), color=LOCALITY,
                              low=4 if picking else 1.8, high=16 if picking else 11,
                              opacity=0.25 if analysis else 0.45 if primary else 0.85 if picking else 0.55,
                              outline=1.2 if picking else 0.5))
        legend.append(("dot", LOCALITY, "Locality, sized by population"))
    background = [item for item in visible if not item[0].get("interactive", True)]
    for item, layer_id in background:
        layers += _overlay_layers(item, layer_id, legend)
    if coverage_rows:
        layers.append(_coverage_layer(service, coverage_rows, legend))
    if show_facilities:
        rows = _facility_rows(service)
        layers.append(_icon_layer("gis-facilities", rows, pixels=(8, 26), metres=900))
        shown = {row["icon"] for row in rows}
        legend += [("icon", kind, kind.replace("_", " ").capitalize())
                   for kind in ICONS if kind in shown]
    for item, layer_id in visible:
        if item.get("interactive", True):
            layers += _overlay_layers(item, layer_id, legend)
            if item.get("focus"):
                focus += _coordinates(item["geometry"])
    layers.append(_centre_labels(light=style == "Satellite"))
    if show_routes:
        layers += _route_layers(primary, alternate, legend)
    if show_endpoints and primary:
        layers += _endpoint_layers(primary, legend)

    if primary:
        focus = [(point["longitude"], point["latitude"]) for point in (primary["origin"], primary["facility"])]
        for data in (primary, alternate):
            if data and data["geometry"]:
                focus += _coordinates(data["geometry"])
    elif not focus and picked and not analysis:
        focus = [(picked["longitude"], picked["latitude"])]
        layers.append(pdk.Layer("ScatterplotLayer", [{"position": list(focus[0])}], id="gis-active-place",
                                get_position="position", get_fill_color=[*MAIN_ROUTE, 40], get_radius=1,
                                radius_min_pixels=20, radius_max_pixels=20, stroked=True,
                                get_line_color=MAIN_ROUTE, line_width_units=pdk.types.String("pixels"),
                                get_line_width=2.5))
        legend.append(("dot", MAIN_ROUTE, "Active place"))
    view = (frame(focus, max_zoom=12 if len(focus) == 1 else 14.5, **_screen()) if focus
            else frame([WEST_BANK[:2], WEST_BANK[2:]], padding=16, **_screen()))

    with st.container(key="gis_map_canvas"):
        event = st.pydeck_chart(
            pdk.Deck(layers=layers, map_provider="carto", map_style=basemap.style_url(style), tooltip=TOOLTIP,
                     initial_view_state=pdk.ViewState(**view, min_zoom=7, max_zoom=17)),
            key="gis_map", height=HEIGHT, selection_mode="single-object", on_select="rerun",
        )
        _legend(legend)
        st.markdown(f'<div class="eha-credit">{basemap.CREDITS[style]} · Boundaries GeoMOLG · '
                    'Facilities and place names PRCS</div>', unsafe_allow_html=True)
    return event["selection"]["objects"].get("gis-localities", [])
