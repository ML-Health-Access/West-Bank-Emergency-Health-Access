"""Shared visual styling: CSS on top of .streamlit/config.toml.

Only presentation lives here. Pages keep their own data loading and backend calls.
"""
import streamlit as st

from emergency_health_access.gis.coverage import COVERAGE_COLORS
from emergency_health_access.ui.map_view import icon_sheet

TOKENS = {
    "canvas": "#F4F7F9", "surface": "#FFFFFF", "subtle": "#ECF1F5", "sidebar": "#0F2A43",
    "text": "#14283A", "muted": "#516274", "border": "#D9E1E8",
    "brand": "#0B7480", "brand_hover": "#085B65", "brand_soft": "#E0F1F2",
    "success": "#1B7F50", "warning": "#8F5A0A", "danger": "#B83A0F", "info": "#1D62D6",
}

_CSS = """
<style>
.block-container {{ padding-top: 2rem; padding-bottom: 3rem; max-width: 1320px; }}
.block-container:has(.st-key-gis_workspace) {{ max-width: 1760px; padding-left: 2rem; padding-right: 2rem; }}
h1 {{ font-weight: 700; letter-spacing: -0.015em; color: {text}; font-size: 1.85rem !important; padding: 0.2rem 0 0.5rem; }}
h2, h3 {{ color: {text}; letter-spacing: -0.005em; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* Sidebar navigation */
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {{ color: #A9BDCE; }}
.eha-brand {{ display: flex; align-items: center; gap: 0.7rem; margin: -0.5rem 0 0.9rem; }}
.eha-brand svg {{ width: 38px; height: 38px; flex: none; }}
.eha-brand strong {{ display: block; color: #FFFFFF; font-size: 1.02rem; line-height: 1.25; }}
.eha-brand span {{ color: #A9BDCE; font-size: 0.8rem; }}
section[data-testid="stSidebar"] [data-testid="stRadio"] [data-testid="stWidgetLabel"] p {{
    color: #A9BDCE; font-size: 0.78rem; font-weight: 600;
}}
section[data-testid="stSidebar"] [data-testid="stRadio"] > div[role="radiogroup"] {{ gap: 0.15rem; }}
section[data-testid="stSidebar"] [role="radiogroup"] label {{
    padding: 0.42rem 0.7rem; border-radius: 0.5rem; margin: 0; width: 100%; transition: background 120ms;
}}
section[data-testid="stSidebar"] [data-testid="stRadio"], section[data-testid="stSidebar"] [data-testid="stRadioGroup"],
section[data-testid="stSidebar"] [data-testid="stElementContainer"]:has([data-testid="stRadio"]),
section[data-testid="stSidebar"] [data-testid="stRadioGroup"] > div {{ width: 100% !important; }}
section[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child {{ display: none; }}
section[data-testid="stSidebar"] [role="radiogroup"] label:hover {{ background: rgba(255,255,255,0.08); }}
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {{ background: {brand}; }}
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {{ color: #FFFFFF; font-weight: 600; }}
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:focus-visible) {{ outline: 2px solid #5FD0D8; }}
.st-key-app_mode [role="radiogroup"] {{
    background: rgba(0,0,0,0.24); border-radius: 0.6rem; padding: 0.2rem; flex-wrap: nowrap;
}}
.st-key-app_mode [role="radiogroup"] label {{ justify-content: center; white-space: nowrap; }}
.st-key-app_mode [role="radiogroup"] label > div {{ width: auto; }}

/* Cards: metrics, tables, expanders */
div[data-testid="stMetric"] {{
    background: {surface}; border: 1px solid {border}; border-radius: 0.7rem; padding: 0.75rem 0.95rem; height: 100%;
}}
[data-testid="stMetricLabel"] p {{
    color: {muted}; font-size: 0.82rem; font-weight: 500; white-space: normal; line-height: 1.25;
}}
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * {{ white-space: normal; overflow: visible; }}
div[data-testid="stMetricValue"] {{ font-size: 1.5rem; font-weight: 700; color: {text}; }}
div[data-testid="stMetricValue"] * {{ white-space: normal; overflow: visible; overflow-wrap: anywhere; line-height: 1.2; }}
div[data-testid="stDataFrame"], div[data-testid="stVegaLiteChart"] {{ background: {surface}; border-radius: 0.6rem; }}
details[data-testid="stExpander"], div[data-testid="stExpander"] details {{ background: {surface}; border-radius: 0.6rem; }}
div[data-testid="stAlertContainer"] {{ padding: 0.6rem 0.85rem; }}
div[data-testid="stAlertContainer"] p {{ font-size: 0.9rem; }}
div[data-testid="stAlertContainer"] li {{ font-size: 0.9rem; margin: 0.1rem 0 0.1rem 1rem; }}
.stButton button, .stFormSubmitButton button {{ font-weight: 500; }}
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primaryFormSubmit"] {{ font-weight: 600; }}

/* Unselected radio buttons need a visible ring on the pale background. */
[data-testid="stMain"] [data-testid="stRadioOption"]:not(:has(input:checked)) > div > div:first-child {{
    box-shadow: 0 0 0 1.5px #8496A6; border-radius: 50%;
}}

/* GIS workspace: control panel beside the map */
.st-key-gis_panel {{
    background: {surface}; border: 1px solid {border}; border-radius: 0.9rem; padding: 1.1rem 1.15rem 1.25rem;
}}
.st-key-gis_panel [data-testid="stForm"] [data-testid="stHorizontalBlock"] {{ gap: 0.6rem; }}
.st-key-gis_panel [data-testid="stFormSubmitButton"] button {{ min-height: 2.9rem; padding: 0.35rem 0.55rem; }}
.st-key-gis_panel [data-testid="stForm"] [data-testid="stColumn"] button {{ min-height: 3.4rem; font-size: 0.9rem; justify-content: flex-start; }}
.st-key-gis_panel [data-testid="stForm"] [data-testid="stColumn"] button p {{ font-size: 0.9rem; }}
.st-key-gis_panel [data-testid="stFormSubmitButton"] button p {{ white-space: normal; line-height: 1.25; text-align: start; }}
.st-key-gis_panel [data-testid="stFormSubmitButton"] button * {{ overflow: visible; text-overflow: clip; }}
.eha-section {{ display: flex; align-items: center; gap: 0.55rem; font-weight: 600; font-size: 1.02rem; color: {text}; margin-bottom: 0.85rem; }}
.eha-section span {{
    display: inline-flex; align-items: center; justify-content: center; width: 1.5rem; height: 1.5rem;
    border-radius: 50%; background: {brand_soft}; color: {brand_hover}; font-size: 0.82rem; font-weight: 700;
}}
.eha-or {{ display: flex; align-items: center; gap: 0.7rem; color: {muted}; font-size: 0.82rem; margin: 0.15rem 0; }}
.eha-or::before, .eha-or::after {{ content: ""; flex: 1; height: 1px; background: {border}; }}
.st-key-gis_stage {{ gap: 0.6rem; }}
.st-key-gis_map_toolbar {{ gap: 0.6rem; }}
.st-key-gis_map_controls [data-testid="stRadio"] {{ display: flex; flex-direction: row; align-items: center; gap: 1rem; }}
.st-key-gis_map_controls [data-testid="stWidgetLabel"] {{ margin: 0; min-height: 0; }}
.eha-map-title {{ font-size: 1.15rem; font-weight: 600; color: {text}; }}
.st-key-gis_map_toolbar > div:first-child {{ flex: 1 1 auto !important; }}
.st-key-gis_map_canvas {{ position: relative; gap: 0; }}
.st-key-gis_map_canvas [data-testid="stDeckGlJsonChart"] {{
    border-radius: 0.9rem; overflow: hidden; border: 1px solid {border};
}}
.st-key-gis_map_canvas > div:has(.eha-legend) {{
    position: absolute; left: 0.8rem; bottom: 2.6rem; width: auto !important; z-index: 5; pointer-events: none;
}}
.st-key-gis_map_canvas .maplibregl-ctrl-attrib, .st-key-gis_map_canvas .mapboxgl-ctrl-attrib {{ display: none; }}
.eha-legend {{
    background: rgba(255,255,255,0.95); border: 1px solid {border}; border-radius: 0.7rem;
    padding: 0.6rem 0.8rem 0.65rem; box-shadow: 0 4px 16px rgba(20,40,58,0.12); color: {text}; font-size: 0.8rem;
}}
.eha-legend b {{ font-weight: 600; font-size: 0.8rem; }}
.eha-legend ul {{ list-style: none; margin: 0.35rem 0 0; padding: 0; display: grid; gap: 0.28rem; }}
.eha-legend li {{ display: flex; align-items: center; gap: 0.5rem; margin: 0; padding: 0; font-size: 0.8rem; line-height: 1.3; }}
.eha-legend i {{ flex: none; display: inline-block; }}
.eha-dot {{ width: 12px; height: 12px; margin: 0 3px; border-radius: 50%; border: 1.5px solid #FFFFFF; box-shadow: 0 0 0 1px rgba(20,40,58,0.25); }}
.eha-line {{ width: 18px; height: 5px; border-radius: 3px; }}
.eha-symbol {{ background-image: url({icons}); background-repeat: no-repeat; }}
.eha-credit {{ color: {muted}; font-size: 0.75rem; margin-top: 0.4rem; text-align: right; }}
.eha-credit a {{ color: inherit; }}
.eha-result {{ margin-bottom: 0.9rem; }}
.eha-result h3 {{ margin: 0; padding: 0; font-size: 1.35rem; }}
.eha-result p {{ margin: 0.15rem 0 0; color: {muted}; font-size: 0.92rem; }}
{coverage_kpis}
.eha-context {{ border-top: 1px solid {border}; padding-top: 0.7rem; }}
.eha-context b {{ font-size: 0.82rem; font-weight: 600; color: {muted}; }}
.eha-context ul {{ list-style: none; display: flex; flex-wrap: wrap; gap: 0.35rem; margin: 0.4rem 0 0; padding: 0; }}
.eha-context li {{
    background: {subtle}; border-radius: 0.45rem; padding: 0.2rem 0.55rem; margin: 0; font-size: 0.8rem;
    unicode-bidi: plaintext;
}}

/* Components from ui/components.py */
.eha-grid {{ display: grid; grid-template-columns: repeat(var(--columns), minmax(0, 1fr)); gap: 1rem; margin-bottom: 0.75rem; }}
.eha-intro {{ color: {muted}; font-size: 1rem; margin: -0.6rem 0 1rem 0; max-width: 62rem; }}
.eha-intro-pair {{ display: flex; flex-wrap: wrap; justify-content: space-between; gap: 0.2rem 1.5rem; max-width: none; margin-bottom: 0.4rem; }}
.eha-eyebrow {{ font-size: 0.82rem; font-weight: 600; color: {brand}; margin-bottom: 0.1rem; }}
.eha-badge {{
    display: inline-block; padding: 0.12rem 0.55rem; border-radius: 999px; font-size: 0.78rem;
    font-weight: 600; margin: 0 0.3rem 0.3rem 0; border: 1px solid transparent; white-space: nowrap;
}}
.eha-badge.neutral {{ background: {subtle}; color: {muted}; border-color: {border}; }}
.eha-badge.brand {{ background: {brand_soft}; color: {brand_hover}; }}
.eha-badge.success {{ background: #E3F4EB; color: {success}; }}
.eha-badge.warning {{ background: #FBF0DC; color: {warning}; }}
.eha-badge.danger {{ background: #FCE9E0; color: {danger}; }}
.eha-badge.info {{ background: #E5EDFD; color: {info}; }}
.eha-card {{
    background: {surface}; border: 1px solid {border}; border-radius: 0.75rem; padding: 1rem 1.1rem; height: 100%;
}}
.eha-card h4 {{ margin: 0 0 0.35rem 0; font-size: 1rem; color: {text}; padding: 0; }}
.eha-card p {{ margin: 0; color: {muted}; font-size: 0.9rem; line-height: 1.45; }}
.eha-card .eha-step {{
    display: inline-flex; align-items: center; justify-content: center; width: 1.6rem; height: 1.6rem;
    border-radius: 50%; background: {brand_soft}; color: {brand_hover}; font-weight: 700;
    font-size: 0.85rem; margin-bottom: 0.5rem;
}}
.eha-highlight {{ background: {brand}; color: #FFFFFF; border-radius: 0.9rem; padding: 1.2rem 1.4rem; margin-bottom: 1rem; }}
.eha-highlight .eha-eyebrow {{ color: #C9F0F2; }}
.eha-highlight h3 {{ color: #FFFFFF; margin: 0.1rem 0 0.35rem 0; padding: 0; }}
.eha-highlight p {{ color: #E8F7F8; margin: 0; }}
.eha-empty {{
    border: 1px dashed {border}; border-radius: 0.75rem; padding: 1.2rem; text-align: center;
    color: {muted}; background: {surface};
}}
.eha-empty strong {{ color: {text}; display: block; margin-bottom: 0.25rem; }}
/* Arabic typed into any field runs right-to-left automatically. */
input, textarea {{ unicode-bidi: plaintext; }}
.eha-rtl {{ direction: rtl; text-align: right; }}

@media (max-width: 1100px) {{
    .st-key-gis_workspace > [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"],
    .st-key-gis_workspace > [data-testid="stHorizontalBlock"] {{ flex-direction: column; }}
    .st-key-gis_workspace [data-testid="stColumn"]:has(> [data-testid="stVerticalBlock"] .st-key-gis_panel),
    .st-key-gis_workspace [data-testid="stColumn"]:has(> [data-testid="stVerticalBlock"] .st-key-gis_stage) {{
        width: 100% !important; flex: 1 1 auto !important; min-width: 0 !important;
    }}
}}
@media (max-width: 1100px) {{
    .st-key-gis_results [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) {{ flex-flow: row wrap; }}
    .st-key-gis_results [data-testid="stColumn"]:has([data-testid="stMetric"]) {{
        flex: 1 1 calc(50% - 1rem) !important; min-width: calc(50% - 1rem) !important; width: auto !important;
    }}
}}
@media (max-width: 640px) {{
    .eha-grid {{ grid-template-columns: minmax(0, 1fr); }}
    .st-key-gis_map_canvas > div:has(.eha-legend) {{ position: static; margin-top: 0.5rem; }}
    .block-container:has(.st-key-gis_workspace) {{ padding-left: 1rem; padding-right: 1rem; }}
}}
</style>
"""


def _coverage_kpis():
    """A top edge on each coverage card, in the same colour as its dots on the map."""
    return "\n".join(
        f'.st-key-gis_coverage_kpis [data-testid="stColumn"]:nth-child({index}) [data-testid="stMetric"] '
        f"{{ border-top: 4px solid rgb({red},{green},{blue}); }}"
        for index, (red, green, blue) in enumerate(COVERAGE_COLORS.values(), 1))


def apply():
    """Inject the shared stylesheet once per script run."""
    st.html(_CSS.format(**TOKENS, icons=icon_sheet(), coverage_kpis=_coverage_kpis()))
