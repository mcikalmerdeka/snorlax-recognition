"""Snorlax Recognition — Streamlit composition root."""

import streamlit as st

from snorlax import config, session, ui
from snorlax.config import PARAMETER_INFO

_INFO = {info.key: info for info in PARAMETER_INFO}

st.set_page_config(
    page_title="Snorlax Recognition",
    page_icon=":material/pets:",
    layout="wide",
)

session.init_session_state()

paths = config.dataset_paths()
counts = {"reference": len(paths["reference"]), "inference": len(paths["inference"])}

pages = [
    st.Page("app_pages/detect.py", title="Detect", icon=":material/search:"),
    st.Page("app_pages/live.py", title="Live camera", icon=":material/photo_camera:"),
    st.Page("app_pages/dataset.py", title="Dataset", icon=":material/photo_library:"),
    st.Page("app_pages/workflow.py", title="Workflow", icon=":material/schema:"),
]
page = st.navigation(pages, position="top")

with st.sidebar:
    st.caption("HSV + blob shape · runs locally")
    st.slider(
        _INFO[session.MIN_CONFIDENCE].label,
        min_value=0.05,
        max_value=0.95,
        step=0.05,
        key=session.MIN_CONFIDENCE,
        help=_INFO[session.MIN_CONFIDENCE].description,
    )
    with st.popover("Advanced settings", icon=":material/tune:", width="stretch"):
        st.slider(
            _INFO[session.BLUE_HUE_RANGE].label,
            min_value=0,
            max_value=179,
            step=1,
            key=session.BLUE_HUE_RANGE,
            help=_INFO[session.BLUE_HUE_RANGE].description,
        )
        st.slider(
            _INFO[session.BLUE_SAT_MIN].label,
            min_value=0,
            max_value=255,
            step=1,
            key=session.BLUE_SAT_MIN,
            help=_INFO[session.BLUE_SAT_MIN].description,
        )
        st.slider(
            _INFO[session.BLUE_VAL_MIN].label,
            min_value=0,
            max_value=255,
            step=1,
            key=session.BLUE_VAL_MIN,
            help=_INFO[session.BLUE_VAL_MIN].description,
        )
        st.slider(
            _INFO[session.CREAM_SAT_MAX].label,
            min_value=0,
            max_value=255,
            step=1,
            key=session.CREAM_SAT_MAX,
            help=_INFO[session.CREAM_SAT_MAX].description,
        )
        st.slider(
            _INFO[session.CREAM_VAL_MIN].label,
            min_value=0,
            max_value=255,
            step=1,
            key=session.CREAM_VAL_MIN,
            help=_INFO[session.CREAM_VAL_MIN].description,
        )
        st.slider(
            _INFO[session.MIN_BLOB_AREA_RATIO].label,
            min_value=0.005,
            max_value=0.15,
            step=0.005,
            format="%.3f",
            key=session.MIN_BLOB_AREA_RATIO,
            help=_INFO[session.MIN_BLOB_AREA_RATIO].description,
        )
        st.slider(
            _INFO[session.MORPH_KERNEL_SIZE].label,
            min_value=1,
            max_value=15,
            step=2,
            key=session.MORPH_KERNEL_SIZE,
            help=_INFO[session.MORPH_KERNEL_SIZE].description,
        )
        st.caption("Calibrate HSV ranges with `uv run python tune.py`.")
        reset_clicked = st.button(
            "Reset settings",
            icon=":material/restart_alt:",
            type="tertiary",
            width="stretch",
            on_click=session.reset_settings,
        )
        if reset_clicked:
            st.toast("Settings reset to defaults.")
    st.caption(f"{counts['reference']} reference · {counts['inference']} inference images")
    st.page_link("app_pages/workflow.py", label="How detection works", icon=":material/schema:")

current = session.current_config()

st.title("Snorlax Recognition")
st.caption(
    "Detect Snorlax plush toys in images and live webcam video with HSV color + blob shape "
    "analysis."
)
ui.render_header_badges(current, counts)

page.run()
