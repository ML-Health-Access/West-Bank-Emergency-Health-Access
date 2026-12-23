"""Shared local GIS map and results for the five scenario interfaces."""
from collections import Counter

import streamlit as st

from emergency_health_access.gis.coverage import (
    COVERAGE_COLORS, THRESHOLDS, coverage_view, load_coverage,
)
from emergency_health_access.gis.candidate_ranking import community_risk_from_aggregate
from emergency_health_access.gis.errors import ScenarioError
from emergency_health_access.gis.routing import FACILITY_CLASSES, GISError, routing_service
from emergency_health_access.gis.scenario_requests import SCENARIOS, dispatch
from emergency_health_access.registry.gis_catalog import CatalogError
from emergency_health_access.ui import components as ui
from emergency_health_access.ui import map_view
from emergency_health_access.ui.pages import ask_gis, gis_results


def show_evidence(sources):
    if not sources:
        return
    with st.expander("Retrieved evidence"):
        for source in sources:
            st.write(f"**{source['title']}** · {source['source_date'] or 'Source date unavailable'}")
            st.write(source["rag_summary"])
            st.caption(source["source_date_note"])
            for link in source["source_urls"]:
                st.link_button("Open source", link)


def route_panel(data, alternate=None):
    facility = data["facility"]
    ui.result_header(SCENARIOS["nearest_facility"], facility["facility_name"],
                     f"{facility['facility_class'].replace('_', ' ').capitalize()} · "
                     f"Facility record verification: {facility['verification_status'].replace('_', ' ')}")
    figures = [("Network distance", f"{data['total_length_m'] / 1000:.2f} km", None),
               ("Estimated network time", f"{data['total_minutes']:.1f} min", None)]
    if alternate:
        extra = alternate["total_minutes"] - data["total_minutes"]
        figures += [("Alternate distance", f"{alternate['total_length_m'] / 1000:.2f} km", None),
                    ("Alternate time", f"{alternate['total_minutes']:.1f} min",
                     f"{extra:.2f} estimated minutes longer than the main route.")]
    ui.metrics(figures)
    for warning in data["warnings"]:
        st.warning(warning)
    st.caption(f"Route status: {data['verification_status'].replace('_', ' ')} · "
               f"Facility source: {facility['source_dataset']} ({facility['source_date']}) · "
               f"Emergency capability: {facility['emergency_capability_verification'].replace('_', ' ')}")


def coverage_panel(root, coverage, controls, *, snapshot=False):
    if snapshot:
        threshold = coverage["threshold_min"]
        rows = coverage["rows"]
        snap_limit = coverage["snap_limit_m"]
        controls.caption(f"Coverage threshold · {threshold} minutes")
    else:
        threshold = controls.radio("Coverage threshold (minutes)", THRESHOLDS, horizontal=True,
                                   key="gis_coverage_threshold")
        rows = coverage_view(coverage, threshold)
        snap_limit = coverage["snap_limit"]
        ask_gis.context()["measurement"]["threshold_min"] = threshold
    counts = Counter(row["Coverage"] for row in rows)
    with st.container(key="gis_coverage_kpis"):
        for column, status in zip(st.columns(len(COVERAGE_COLORS)), COVERAGE_COLORS):
            column.metric(status, counts[status])
    metadata = coverage["metadata"]
    st.caption(f"Baseline reviewed {metadata['review_date']} · "
               f"Population reference {metadata['population_reference_year']} · "
               "WGS84 community points (EPSG:4326)")
    st.warning("Estimated origin-to-centre travel times use assumed road speeds and directions. "
               "Facility availability is unknown. "
               f"Communities beyond the {snap_limit:g} m road-network snap limit are unassessed.")
    st.dataframe(rows, hide_index=True, column_order=[
        "Community", "Governorate", "Coverage", "Estimated minutes", "Network snap (m)",
        "Community ID", "Nearest centre ID",
    ])
    overlay = None
    if st.checkbox("Show reachable road segments", key="coverage_show_service_area"):
        overlay = gis_results.service_area_overlay(root, threshold)
    return rows, overlay


def draw_map(service, primary, alternate, extra, picked, *, toolbar, coverage_rows=None,
             title="West Bank overview"):
    picking = st.session_state.get("gis_origin_mode") == "On map"
    selected = map_view.draw(service, primary, alternate, extra, picked, toolbar=toolbar,
                             coverage_rows=coverage_rows, title=title, picking=picking)
    if selected and selected[0].get("place_id") in service.places:
        ask_gis.sync_map_place(service.places[selected[0]["place_id"]])
        if not picking:
            st.caption(f"Map selection: {selected[0]['name']}. Choose On map to use it as the starting point.")
    else:
        ask_gis.sync_map_place(None)


def render(*, root, selection, scenario_handlers=None, **_):
    try:
        service = routing_service(root)

        def baseline_coverage(_request):
            try:
                return {"coverage": load_coverage(root)}
            except (OSError, ValueError) as exc:
                raise GISError("COVERAGE_DATA_UNAVAILABLE", f"Coverage data unavailable. {exc}") from exc

        handlers = {"coverage": baseline_coverage, **(scenario_handlers or {})}
        _render(service, selection, handlers)
    except (CatalogError, OSError, ValueError) as exc:
        st.error(f"GIS data unavailable. {exc}")


def _origin_controls(service):
    ui.section("1", "Choose a starting point")
    mode = st.segmented_control("Origin input", ["Locality", "Coordinates", "On map"], default="Locality",
                                key="gis_origin_mode", label_visibility="collapsed", width="stretch") or "Locality"
    if mode == "Locality":
        place_id = st.selectbox("Locality", list(service.places), index=None, key="gis_locality",
                                placeholder=f"Search {len(service.places)} localities",
                                format_func=lambda key: (f"{service.places[key]['community_name_en']} · "
                                                         f"{service.places[key]['governorate']} · {key}"))
        return service.places.get(place_id)
    if mode == "Coordinates":
        lon, lat = st.columns(2)
        return {"longitude": lon.number_input("Longitude", -180.0, 180.0, 35.24, format="%.6f"),
                "latitude": lat.number_input("Latitude", -90.0, 90.0, 31.93, format="%.6f")}
    place = service.places.get(st.session_state.get("gis_map_place"))
    if place:
        st.success(f"{place['community_name_en']} · {place['governorate']}", icon=":material/location_on:")
    else:
        st.info("Click a locality dot on the map.", icon=":material/touch_app:")
    return place


def _render(service, selection, scenario_handlers):
    ui.bilingual_intro("Find the nearest facility, check coverage, compare a road closure or rank new centres.",
                       "مساعد التخطيط للوصول الصحي الطارئ في الضفة الغربية")
    with st.container(key="gis_workspace"):
        panel, stage = st.columns([0.33, 0.67], gap="medium")
    with panel.container(key="gis_panel"):
        place = _origin_controls(service)
        ask_gis.sync_control_place(place)
        ui.section("2", "Run an analysis")
        manual_tab, ask_tab = st.tabs([":material/tune: Analyses", ":material/forum: Ask GIS · اسأل"])

    with manual_tab:
        with st.form("gis_request", border=False):
            query = st.text_input("GIS request", placeholder="Nearest hospital from Nablus")
            facility_class = st.selectbox("Facility class", [None, *FACILITY_CLASSES],
                                          format_func=lambda value: value.replace("_", " ").title()
                                          if value else "Any emergency-indicated facility")
            find_alternate = st.checkbox("Show an alternate route if available", value=True)
            submitted = st.form_submit_button("Run GIS request", type="primary", width="stretch",
                                              icon=":material/route:")
            st.markdown('<div class="eha-or"><span>or analyse the whole West Bank</span></div>',
                        unsafe_allow_html=True)
            left, right = st.columns(2, gap="small")
            show_coverage = left.form_submit_button("Show coverage gaps", width="stretch",
                                                    icon=":material/radar:")
            show_closure = right.form_submit_button("Compare road closure", width="stretch",
                                                    icon=":material/block:")
            show_risk = left.form_submit_button("Analyze access risk", width="stretch",
                                                icon=":material/monitoring:")
            show_ranking = right.form_submit_button("Rank candidate centres", width="stretch",
                                                    icon=":material/add_location_alt:")
            with st.expander("Risk, ranking and evidence options"):
                risk_level = st.selectbox("Risk aggregation", ["community", "governorate"])
                ranking_threshold = st.selectbox("Candidate coverage threshold (minutes)", THRESHOLDS, index=2)
                use_risk = st.checkbox("Use the last community risk aggregate for ranking")
                evidence_question = st.text_input(
                    "Evidence question", placeholder="Use the default evidence query for the selected scenario")
        with st.expander("Demo or synthetic risk inputs"):
            risk_input = st.text_area(
                "Risk inputs (JSON)", key="gis_risk_inputs",
                help="Enter synthetic features or community records. A blank input uses a packaged example.",
            )
        notices = st.container()
    if show_coverage:
        query = "coverage"
    if show_closure:
        query = "road closure"
    if show_risk:
        query = "access risk"
    if show_ranking:
        query = "candidate centres"

    def rank(_request):
        risk = st.session_state.get("gis_community_risk") if use_risk else None
        if use_risk and not risk:
            raise GISError("INVALID_RISK", "Run a community risk aggregation with enough records per "
                           "community first, or clear the risk option.")
        return {"ranking": gis_results.rank_sites(service.root, ranking_threshold, risk)}

    handlers = {
        "access_risk": lambda _request: {"risk": gis_results.risk_result(service.root, risk_input, risk_level)},
        "road_closure": lambda request: {"closure": gis_results.closure_result(service.root, request["query"])},
        "candidate_centres": rank,
        **scenario_handlers,
    }
    if submitted or show_coverage or show_closure or show_risk or show_ranking:
        st.session_state.pop("gis_result", None)
        st.session_state.pop(ask_gis.TURN, None)
        try:
            if query.strip():
                result = dispatch(service, query, origin=place, facility_class=facility_class,
                                  handlers=handlers)
            elif place:
                result = {"scenario_id": "nearest_facility", "status": "complete",
                          "route": service.nearest_facility(place, facility_class)}
            else:
                raise GISError("INVALID_QUERY", "Choose an origin or enter a GIS request.")
            if find_alternate and result.get("route"):
                primary = result["route"]
                try:
                    result["alternate"] = service.calculate_alternative_route(
                        primary["origin"], primary["facility"]["facility_id"]
                    )
                except GISError as exc:
                    if exc.code != "NO_ALTERNATE":
                        raise
                    result["alternate_warning"] = str(exc)
            risk = result.get("risk")
            if risk and risk.get("aggregation_level") == "community":
                st.session_state["gis_community_risk"] = community_risk_from_aggregate(risk)
            result["cited_documents"] = gis_results.scenario_evidence(
                service.root, result["scenario_id"], evidence_question,
            )
            st.session_state["gis_result"] = result
            threshold = (ranking_threshold if "ranking" in result
                         else st.session_state.get("gis_coverage_threshold") if "coverage" in result
                         else None)
            if route := result.get("route"):
                origin = route["origin"]
                matching_places = [
                    item for item in service.places.values()
                    if (item["longitude"], item["latitude"]) == (origin["longitude"], origin["latitude"])
                ]
                if len(matching_places) == 1:
                    place = matching_places[0]
                elif not place or (place["longitude"], place["latitude"]) != (origin["longitude"], origin["latitude"]):
                    place = origin
            ask_gis.sync_manual_result(result, place, threshold=threshold, facility_class=facility_class)
        except (GISError, ScenarioError) as exc:
            notices.error(str(exc))
        except (OSError, ValueError, KeyError) as exc:
            notices.error(f"GIS scenario could not run. {exc}")

    with ask_tab:
        ask_gis.controls(service.root, risk_input)
        response = ask_gis.response_panel(service.root, risk_input)
        ask_gis.context_panel(service.sources)
    if response:
        result = ask_gis.scenario_result(response)
        risk = result.get("risk", {})
        if risk.get("aggregation_level") == "community":
            st.session_state["gis_community_risk"] = community_risk_from_aggregate(risk)
            st.session_state["gis_community_risk_score_method"] = risk["model"]["score_method"]
    else:
        result = st.session_state.get("gis_result", {})
    primary, alternate = result.get("route"), result.get("alternate")
    coverage_rows = None
    overlays = list(result.get("layers", []))
    title = SCENARIOS[result["scenario_id"]] if result else "West Bank overview"
    # Results are computed first because their controls decide what the map shows.
    map_area, results_area = stage.container(key="gis_stage"), stage.container(key="gis_results")
    toolbar = map_area.container(key="gis_map_toolbar", horizontal=True, vertical_alignment="center")
    map_controls = map_area.container(key="gis_map_controls")
    with results_area:
        if result:
            if primary:
                route_panel(primary, alternate)
                if result.get("alternate_warning"):
                    st.info(result["alternate_warning"])
                show_evidence(primary["evidence"])
            else:
                ui.result_header("Results", title)
                if result["status"] == "awaiting_backend":
                    st.info("Scenario selected. Results will appear when its backend is connected.")
                for warning in result.get("warnings", []):
                    st.warning(warning)
                coverage = result.get("coverage")
                snapshot = result.get("coverage_snapshot")
                if coverage is not None or snapshot is not None:
                    coverage_rows, coverage_overlay = coverage_panel(
                        service.root, snapshot if snapshot is not None else coverage, map_controls,
                        snapshot=snapshot is not None,
                    )
                    if coverage_overlay:
                        overlays.append(coverage_overlay)
                if result.get("rows"):
                    st.dataframe(result["rows"])
                if "closure" in result:
                    overlays.extend(gis_results.closure_panel(service.root, result["closure"]))
                for key, panel in (("risk", gis_results.risk_panel), ("ranking", gis_results.ranking_panel)):
                    if key in result:
                        overlays.extend(panel(result[key]))
                show_evidence(result.get("evidence", []))
            gis_results.show_document_evidence(result.get("cited_documents"))
        else:
            ui.empty("Pick a starting point or run an analysis",
                     "The map shows emergency-indicated facilities and localities. Results appear here.")
    with map_area:
        draw_map(service, primary, alternate, overlays, ask_gis.context()["active_place"],
                 toolbar=toolbar, coverage_rows=coverage_rows, title=title)
    _source_panel(service, selection)


def _source_panel(service, selection):
    spatial = [s for s in service.sources.values() if s.geometry_type != "none"]
    if not spatial:
        return
    with st.expander("About the spatial data sources", icon=":material/database:"):
        ids = [s.dataset_id for s in spatial]
        current = selection.gis_source_id
        def select_source():
            ask_gis.context()["source_ids"] = [st.session_state["gis_spatial_source"]]

        layer_id = st.selectbox("Spatial source", ids, index=ids.index(current) if current in ids else 0,
                                key="gis_spatial_source", on_change=select_source,
                                format_func=lambda key: service.sources[key].title)
        selection.gis_source_id = layer_id
        record = service.describe_spatial_layer(layer_id)
        st.write(record["rag_summary"])
        source_date = record["source_date"] or "Source date unknown"
        st.caption(f"{record['source_name']} · {source_date} · {record['data_status']}")
        st.caption(record["source_date_note"])
        for index, url in enumerate(record["source_urls"], 1):
            st.link_button(f"Open spatial source {index}", url)
        for limitation in record["limitations"]:
            st.write(limitation)
        if record["warning"]:
            st.warning(record["warning"])
