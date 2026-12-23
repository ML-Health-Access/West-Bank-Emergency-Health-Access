"""Adapters and result panels for the shared GIS Assistant."""
import json
import re

import streamlit as st

from emergency_health_access.gis import access_risk, candidate_ranking, closure
from emergency_health_access.gis.errors import ScenarioError
from emergency_health_access.gis.routing import GISError
from emergency_health_access.rag import engine
from emergency_health_access.ui import components as ui

EVIDENCE_QUERIES = {
    "nearest_facility": "emergency facilities road network",
    "access_risk": "PCBS access to health services survey household",
    "coverage": "community population 2017 census boundaries",
    "road_closure": "road closures access obstacles road network",
    "candidate_centres": "planning Areas A B C land cover",
}


def risk_result(root, text, level):
    data = json.loads(text) if text.strip() else access_risk.FIXTURE_EXAMPLES[0]
    if isinstance(data, list):
        return access_risk.aggregate_risk(root, data, level=level)
    return access_risk.explain_prediction(root, data)


def closure_result(root, query):
    ids = {item.upper() for item in re.findall(r"\bVCL_[A-Z0-9]+\b", query, flags=re.IGNORECASE)}
    if len(ids) > 1:
        raise GISError("INVALID_CLOSURE", "Request one hypothetical closure at a time.")
    return closure.load_closure(root, next(iter(ids), closure.CLOSURE_ID))


def scenario_evidence(root, scenario_id, question):
    try:
        return engine.retrieve(root, question.strip() or EVIDENCE_QUERIES[scenario_id], limit=4)
    except (ScenarioError, OSError, ValueError, KeyError) as exc:
        return {"warnings": [f"Evidence retrieval unavailable. {exc}"], "citations": [], "answer": None}


def show_document_evidence(result):
    if not result:
        return
    with st.expander("Cited documents"):
        if result["answer"]:
            st.write(result["answer"])
        for warning in result["warnings"]:
            st.caption(warning)
        for cite in result["citations"]:
            date = cite["publication_date"] or cite["date_note"] or "Source date unavailable"
            st.write(f"[{cite['citation']}] {cite['title']} · {cite['organization']} · {date}")
            if cite["source_url"]:
                st.link_button(f"Open citation {cite['citation']}", cite["source_url"])


def _warnings(items):
    """Every limitation in one box, so a long list does not push the figures off the screen."""
    if items:
        st.warning(items[0] if len(items) == 1 else "\n".join(f"- {item}" for item in items))


def risk_panel(result):
    model = result["model"]
    stage = " · Final synthetic test" if model["evaluation_stage"] == "final_test" else ""
    st.caption(f"{model['model_id']} · {model['mode']}{stage} · Historical PCBS context")
    if "aggregation_level" in result:
        _warnings(result["warnings"])
        st.dataframe(result["rows"], hide_index=True)
        return [{"key": "risk-aggregate", "label": "Community risk aggregates",
                 "geometry": result["layer"], "color": [122, 62, 157], "radius": 10}] if result["layer"]["features"] else []
    prediction = result["prediction"]
    probability = prediction["probability_access_difficulty"]
    value = f"{probability:.1%}" if probability is not None else f"{prediction['score']:.4f}"
    ui.metrics([("Predicted access difficulty", prediction["predicted_label"], None),
                ("Estimated probability" if probability is not None else "Decision score", value, None)])
    _warnings(result["warnings"])
    if "explanation" not in result:
        return []
    st.caption("Feature contributions use training-reference values and describe associations.")
    contributions = [
        {**item, "value": str(item["value"]), "reference_value": str(item["reference_value"])}
        for item in result["explanation"]["contributions"]
    ]
    st.dataframe(contributions, hide_index=True)
    return []


def _change(row):
    before, after = row["baseline_minutes"], row["closure_minutes"]
    if before is None:
        return "No baseline estimate"
    return f"{before:.1f} → {after:.1f} estimated min" if after is not None else f"{before:.1f} min → no access"


def closure_panel(root, result):
    summary = result["summary"]
    closure_id = summary["closure"]["virtual_closure_id"]
    example = summary["example_route_same_facility"]
    effect = summary["effect"]
    ui.metrics([
        ("Communities affected", effect["communities_with_increased_or_lost_access"],
         "Communities whose estimated time rises, or that lose access, under this closure."),
        (f"{example['community_name']} before", f"{example['baseline_time_min']:.1f} min", None),
        (f"{example['community_name']} after", f"{example['detour_time_min']:.1f} min", None),
        ("Newly unreachable", effect["new_unreachable_communities"], None),
    ])
    st.warning(f"{closure_id} is a hypothetical closure. Travel times use assumed speeds and directions.")
    st.caption(f"Reviewed {summary['metadata']['review_date']} · WGS84 points and routes · Estimated minutes")
    st.table([{
        "Threshold (min)": limit,
        "Before": summary["baseline"][f"within_{limit}_min_communities"],
        "After": summary["after_closure"][f"within_{limit}_min_communities"],
    } for limit in (10, 20, 30)])
    affected_only = st.checkbox("Affected communities only", value=True, key="closure_affected_only")
    rows = [row for row in result["rows"] if row["affected"] or not affected_only]
    st.dataframe([{
        "Community ID": row["place_id"], "Community": row["name"],
        "Before (min)": row["baseline_minutes"], "After (min)": row["closure_minutes"],
        "Change (min)": row["delta_minutes"], "Before coverage": closure.LABELS[row["baseline_band"]],
        "After coverage": closure.LABELS[row["closure_band"]],
        "Before centre": row["baseline_centre_id"], "After centre": row["closure_centre_id"],
    } for row in rows], hide_index=True, column_order=[
        "Community", "Before (min)", "After (min)", "Change (min)", "Before coverage", "After coverage",
        "Before centre", "After centre", "Community ID",
    ])
    points = {"type": "FeatureCollection", "features": [{
        "type": "Feature", "geometry": {"type": "Point", "coordinates": row["position"]},
        "properties": {"place_id": row["place_id"],
                       "name": f"{row['name']} · {closure.LABELS[row['closure_band']]}", "affected": row["affected"],
                       "detail": _change(row)},
    } for row in rows]}
    overlays = [
        # The detour is wider and drawn first, so shared stretches still show both routes.
        {"key": "closure-detour", "label": "Urif simulated detour", "geometry": result["detour_route"],
         "color": [224, 138, 30], "casing": True, "line_width": 11, "focus": True},
        {"key": "closure-baseline", "label": "Urif baseline route", "geometry": result["baseline_route"],
         "color": [29, 98, 214], "focus": True},
        {"key": "closure-segment", "label": "Simulated closed segment", "geometry": result["closed_segment"],
         "color": [194, 38, 62], "line_width": 8, "casing": True, "icon": "closed"},
        {"key": "closure-communities", "label": "Compared communities", "geometry": points,
         "color": [122, 62, 157], "radius": 8 if affected_only else 5},
    ]
    if st.checkbox("Show baseline and detour service areas", key="closure_show_service_areas"):
        threshold = st.selectbox("Service area threshold (minutes)", (10, 20, 30))
        service_areas = []
        for after, label, color in (
            (False, "Baseline reachable roads", [105, 113, 129]),
            (True, "After-closure reachable roads", [9, 117, 103]),
        ):
            layer = service_area_overlay(root, threshold, after=after, label=label, color=color)
            if layer:
                service_areas.append(layer)
        overlays = service_areas + overlays
    return overlays


def service_area_overlay(root, threshold, *, after=False, label="Reachable roads",
                         color=(9, 117, 103)):
    try:
        geometry = closure.service_area_layer(root, threshold, after_closure=after)
    except (GISError, OSError, ValueError, KeyError, TypeError) as exc:
        st.error(f"Service area unavailable. {exc}")
        return None
    return {"key": "service-area-after" if after else "service-area-baseline", "label": label,
            "geometry": geometry, "color": list(color), "interactive": False, "line_width": 1.6,
            "opacity": 0.75}


def ranking_panel(result):
    if result["ranked"]:
        best = result["ranked"][0]
        ui.metrics([
            ("Top candidate", best["name"], f"{best['candidate_id']}. Indicative, not an approved site."),
            ("Score", f"{best['score']:.2f}", "Weighted sum of the ranking criteria, from 0 to 1."),
            ("Added population (2017)", f"{best['benefits']['additional_population_covered']:,}", None),
            ("Candidates ranked", result["ranked_total"], f"{len(result['excluded'])} more were excluded."),
        ])
    st.caption(f"Indicative ranking · {result['threshold_min']}-minute threshold · "
               f"{result['communities']['assessed']} assessed communities")
    _warnings(result["warnings"])
    rows = [{
        "Candidate ID": row["candidate_id"], "Candidate": row["name"], "Rank": row["rank"],
        "Score": row["score"], "Planning screen": row["planning"]["status"],
        "Added population (2017)": row["benefits"]["additional_population_covered"],
        "Resident-minutes saved": row["benefits"]["population_weighted_minutes_saved"],
        "Explanation": " ".join(row["explanation"]),
    } for row in result["ranked"]]
    rows.extend({
        "Candidate ID": row["candidate_id"], "Candidate": row["name"], "Rank": None, "Score": None,
        "Planning screen": row["planning"]["status"], "Added population (2017)": None,
        "Resident-minutes saved": None, "Explanation": " ".join(row["exclusion_reasons"]),
    } for row in result["excluded"])
    if not rows:
        st.info("No candidate locations could be evaluated.")
    else:
        st.dataframe(rows, hide_index=True, column_order=[
            "Rank", "Candidate", "Score", "Added population (2017)", "Resident-minutes saved",
            "Planning screen", "Explanation", "Candidate ID",
        ])
    return [_candidate_overlay(result["layer"])]


def _candidate_overlay(layer):
    """Emphasise the ten best candidates with their rank; keep the rest and the excluded quieter."""
    top, ranked, excluded = [0, 115, 106], [104, 174, 166], [160, 168, 178]
    features, ranks = [], []
    for item in layer["features"]:
        site = item["properties"]
        rank = site["rank"]
        is_top = rank is not None and rank <= 10
        features.append({**item, "properties": {
            **site, "color": top if is_top else ranked if rank else excluded,
            "radius": 11 if is_top else 7 if rank else 5,
            "detail": f"Rank {rank} · score {site['score']:.2f} · indicative" if rank
                      else "Excluded by the planning or access screen"}})
        if is_top:
            ranks.append({"position": item["geometry"]["coordinates"], "text": str(rank)})
    # Best ranks are drawn last so they stay on top where sites overlap.
    features.sort(key=lambda item: -(item["properties"]["rank"] or 1000))
    return {"key": "candidate-sites", "label": "Ranked and excluded candidates",
            "geometry": {**layer, "features": features}, "color": top, "feature_color": True, "ranks": ranks,
            "legend_items": [("dot", top, "Top 10 candidate"), ("dot", ranked, "Other ranked candidate"),
                             ("dot", excluded, "Excluded candidate")]}


def rank_sites(root, threshold, risk):
    return candidate_ranking.rank_candidates(root, threshold_min=threshold,
                                             limit=candidate_ranking.MAX_CANDIDATES, community_risk=risk)
