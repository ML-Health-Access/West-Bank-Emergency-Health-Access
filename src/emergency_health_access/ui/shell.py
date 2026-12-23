"""Shared navigation and per-browser-session selections."""
from dataclasses import dataclass
import json
from pathlib import Path

import streamlit as st

from emergency_health_access.contracts.model_runtime import Predictor, load_registry
from emergency_health_access.gis.access_risk import EVALUATED_MODEL
from emergency_health_access.ui import components as ui
from emergency_health_access.ui import theme
from emergency_health_access.ui.pages import (
    data_explorer, feature_importance, gis_about, gis_assistant, gis_catalogue, overview,
    preprocessing, registry_prediction, results_explainability, saved_models, training_tuning,
)


@dataclass
class Selections:
    ml_page: str = "Overview"
    gis_page: str = "GIS Assistant"
    dataset_id: str | None = None
    model_id: str | None = None
    gis_source_id: str | None = None
    request: dict | None = None
    response: dict | None = None

    def select_model(self, model_id):
        if self.model_id != model_id:
            self.response = None
        self.model_id = model_id


ML_PAGES = {
    "Overview": overview,
    "Data Explorer": data_explorer,
    "Preprocessing": preprocessing,
    "Training & Tuning": training_tuning,
    "Results & Explainability": results_explainability,
    "Feature Importance": feature_importance,
    "Registry & Prediction": registry_prediction,
    "Saved Models": saved_models,
}
GIS_PAGES = {
    "GIS Assistant": gis_assistant,
    "Data catalogue": gis_catalogue,
    "About & methodology": gis_about,
}
PAGES = {**ML_PAGES, **GIS_PAGES}

# Pages that predate the redesign get their one-line description here.
DESCRIPTIONS = {
    "Data Explorer": "Choose the packaged household dataset or upload a CSV, then check rows, "
                     "missing values, the class balance and feature distributions.",
    "Training & Tuning": "Train the five models with the shared 5-fold stratified CV engine, or "
                         "review the approved tuning results and best hyperparameters.",
    "Results & Explainability": "Compare cross-validation and locked-test results, inspect each "
                                "model's confusion matrix and ROC curve, and see why the best "
                                "model was selected.",
    "Registry & Prediction": "Enter household values and run a registered pipeline. The model "
                             "selected by the final evaluation is preselected.",
}

BRAND = """<div class="eha-brand"><svg viewBox="0 0 38 38" aria-hidden="true">
<rect width="38" height="38" rx="10" fill="#0B7480"/>
<path d="M19 6c-5.5 0-9.5 4.1-9.5 9.4C9.5 22.300 19 32 19 32s9.500-9.700 9.500-16.600C28.500 10.100 24.500 6 19 6Z" fill="#fff"/>
<path d="M17.200 10.500h3.600v3.400h3.400v3.600h-3.400v3.400h-3.600v-3.400h-3.400v-3.600h3.400z" fill="#0B7480"/></svg>
<div><strong>Emergency Health Access</strong><span>West Bank · ML and GIS</span></div></div>"""


def _sidebar_radio(label, pages, current, key):
    names = list(pages)
    return st.sidebar.radio(label, names, index=names.index(current) if current in names else 0,
                            key=key)


def render(root: Path, predictor: Predictor | None = None, *, scenario_handlers=None):
    theme.apply()
    if "selections" not in st.session_state:
        st.session_state.selections = Selections()
    selection = st.session_state.selections
    try:
        registry = load_registry(root / "artifacts" / "models")
    except (OSError, ValueError) as exc:
        registry = {}
        st.error(f"Model registry unavailable. {exc}")

    if selection.model_id not in registry:
        selection.select_model(None)

    st.sidebar.markdown(BRAND, unsafe_allow_html=True)
    mode = st.sidebar.radio("Mode", ["Machine Learning", "GIS"], key="app_mode", horizontal=True)
    if mode == "Machine Learning":
        page = _sidebar_radio("ML page", ML_PAGES, selection.ml_page, "ml_page_widget")
        selection.ml_page = page
    else:
        page = _sidebar_radio("GIS page", GIS_PAGES, selection.gis_page, "gis_page_widget")
        selection.gis_page = page
    st.sidebar.divider()
    st.sidebar.caption("Synthetic ML data · modelled GIS travel times. "
                       "Results support planning; they are not live conditions.")

    st.title(page)
    if page in DESCRIPTIONS:
        ui.intro(DESCRIPTIONS[page])
    if page == "GIS Assistant":
        gis_assistant.render(root=root, selection=selection, scenario_handlers=scenario_handlers)
    elif mode == "GIS":
        GIS_PAGES[page].render(root=root, selection=selection)
    else:
        preferred_model_id = None
        if page == "Registry & Prediction" and (root / EVALUATED_MODEL).is_file():
            try:
                preferred_model_id = json.loads((root / EVALUATED_MODEL).read_text(encoding="utf-8"))["model_id"]
            except (OSError, ValueError, KeyError, TypeError) as exc:
                st.error(f"Selected model metadata unavailable. {exc}")
        ML_PAGES[page].render(root=root, selection=selection, registry=registry, predictor=predictor,
                              preferred_model_id=preferred_model_id)
