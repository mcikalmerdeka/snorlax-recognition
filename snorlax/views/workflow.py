"""Workflow page: explain the HSV + blob scoring pipeline."""

from __future__ import annotations

from typing import Any

import streamlit as st
from streamlit.errors import StreamlitPageNotFoundError

from .. import session, ui
from ..config import PARAMETER_INFO, DetectorConfig

PIPELINE_MERMAID = """flowchart TD
    INPUT[Input image] --> HSV[Convert BGR to HSV]
    HSV --> MASKS[Threshold blue body and cream belly]
    MASKS --> DILATE[Dilate the blue mask]
    DILATE --> CONTOURS[Find connected blue blobs]
    CONTOURS --> GATE[Skip blobs below minimum area]
    GATE --> SCORE[Score each blob]
    SCORE --> PENALTY[Apply hard-constraint penalties]
    PENALTY --> DECIDE{Best score >= threshold?}
    DECIDE -->|Yes| DETECTED[Annotate: Snorlax detected]
    DECIDE -->|No| NOTDETECTED[Annotate: No Snorlax]
"""

PIPELINE_STEPS: list[dict[str, str]] = [
    {
        "Step": "Input",
        "Purpose": "Load the image and convert RGB to OpenCV BGR",
        "Detail": "Uploads and camera snapshots are decoded with EXIF orientation applied",
    },
    {
        "Step": "HSV conversion",
        "Purpose": "Convert BGR to HSV color space",
        "Detail": "Hue separates blue from brightness, making it robust to lighting",
    },
    {
        "Step": "Masks",
        "Purpose": "Threshold the blue body range and cream belly range",
        "Detail": "Morphological open/close cleans the blue mask before contouring",
    },
    {
        "Step": "Merge fragments",
        "Purpose": "Dilate the blue mask to join nearby blue pieces",
        "Detail": "A hand splitting arms and body into separate blobs is merged back",
    },
    {
        "Step": "Contours",
        "Purpose": "Find connected blue blobs",
        "Detail": "External contours only; each blob is scored independently",
    },
    {
        "Step": "Area gate",
        "Purpose": "Skip blobs smaller than the minimum area ratio",
        "Detail": "Area is measured relative to the full frame area",
    },
    {
        "Step": "Blob scoring",
        "Purpose": "Score aspect, fill, circularity, cream center, and blue border",
        "Detail": "Cream is checked in the central 60% of the blob, not the frame center",
    },
    {
        "Step": "Penalties",
        "Purpose": "Apply hard constraints and the scattered-blue penalty",
        "Detail": "Elongated shapes, missing cream, and scattered blue pixels are penalized",
    },
    {
        "Step": "Decision",
        "Purpose": "Compare the best blob score against the confidence threshold",
        "Detail": "The threshold is configurable in the sidebar; default is 0.30",
    },
    {
        "Step": "Annotation",
        "Purpose": "Draw the status bar, bounding box, and score label",
        "Detail": "The same annotation helper is shared by the web UI and CLI camera",
    },
]

CONFIDENCE_GUIDE: list[dict[str, str]] = [
    {"Range": "≥ 60%", "Meaning": "Strong detection — close, well-lit Snorlax"},
    {"Range": "50–60%", "Meaning": "Normal distance or angle"},
    {
        "Range": "30–50%",
        "Meaning": "Smaller, angled, or partially occluded Snorlax (above default threshold)",
    },
    {"Range": "10–30%", "Meaning": "Blue object but wrong shape — below default threshold"},
    {"Range": "< 10%", "Meaning": "Little or no blue detected"},
]


def _format_value(value: Any, step: float | None = None) -> str:
    if isinstance(value, tuple):
        return f"{value[0]}–{value[1]}"
    if isinstance(value, float):
        decimals = 2
        if isinstance(step, float) and "." in str(step):
            decimals = max(2, len(str(step).split(".")[1]))
        return f"{value:.{decimals}f}"
    return str(value)


def settings_rows(config: DetectorConfig) -> list[dict[str, str]]:
    """Current session settings compared with defaults for the Workflow table."""
    rows: list[dict[str, str]] = []
    for info in PARAMETER_INFO:
        current = getattr(config, info.key)
        rows.append(
            {
                "Parameter": info.label,
                "Current": _format_value(current, info.step),
                "Default": _format_value(info.default, info.step),
                "Description": info.description,
            }
        )
    return rows


def _render_page_links() -> None:
    try:
        with st.container(horizontal=True):
            st.page_link("app_pages/detect.py", label="Open Detect", icon=":material/search:")
            st.page_link(
                "app_pages/live.py",
                label="Open Live camera",
                icon=":material/photo_camera:",
            )
    except StreamlitPageNotFoundError:
        st.caption("Open Detect and Live camera from the top navigation.")


def render() -> None:
    """Render the Workflow page."""
    session.init_state(st.session_state)
    config = session.current_config()

    st.subheader("How detection works")
    st.markdown(
        "The detector is a **blob-centric HSV** pipeline. It finds blue regions in HSV color "
        "space, groups them into connected blobs, and scores each blob for roundness, fill, "
        "circularity, a cream belly in the center, and a blue border. The best blob's score is "
        "the confidence. A frame-wide pixel count could be fooled by a blue shirt next to a "
        "white wall; scoring blobs individually requires the blue to form one round, filled "
        "shape with cream inside it."
    )
    st.mermaid_chart(PIPELINE_MERMAID, width="stretch")
    st.caption(
        "The blue mask and cream mask plus the per-component score breakdown are inspectable "
        "on the Detect page."
    )

    st.subheader("Pipeline steps")
    st.dataframe(PIPELINE_STEPS, hide_index=True, width="stretch")

    st.subheader("Scoring model")
    st.dataframe(
        ui.scoring_table_rows(),
        hide_index=True,
        width="stretch",
        column_config={"Weight": st.column_config.NumberColumn("Weight", format="%.2f")},
    )
    st.markdown("**Hard constraints and penalties**")
    st.markdown("\n".join(f"- {line}" for line in ui.penalty_lines()))

    st.subheader("Current detector settings")
    st.dataframe(settings_rows(config), hide_index=True, width="stretch")

    st.subheader("Confidence guide")
    st.dataframe(CONFIDENCE_GUIDE, hide_index=True, width="stretch")
    st.caption("Ranges assume the default threshold of 0.30; the threshold is configurable.")

    st.subheader("Limitations")
    st.markdown(
        "- Other blue round objects with cream centers can score highly (for example a blue ball).\n"
        "- Webcam color balance shifts with lighting; calibrate HSV ranges with "
        "`uv run python tune.py`.\n"
        "- Extreme lighting (very dark or washed out) reduces accuracy.\n"
        "- Heavy occlusion shrinks the blue blob below the minimum area.\n"
        "- Only the highest-scoring blob is reported; multiple plush toys are not tracked "
        "separately.\n"
        "- Non-blue Snorlax variants will not match the blue threshold.\n"
        "- Browser live camera requires localhost or HTTPS; remote WebRTC deployments usually "
        "also need TURN relays."
    )

    _render_page_links()
    st.caption("Source: `snorlax/detector.py`, `snorlax/config.py`, `snorlax/camera.py`.")
