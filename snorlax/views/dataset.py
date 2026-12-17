"""Dataset page: inventory, folder evaluation, and inspect handoff."""

from __future__ import annotations

from typing import Any

import streamlit as st
from streamlit.errors import StreamlitPageNotFoundError

from .. import config as config_mod
from .. import runtime, session, ui
from ..evaluation import EvaluationSummary


def rows_from_summary(summary: EvaluationSummary) -> list[dict[str, Any]]:
    """Flatten an evaluation summary into dataframe rows."""
    rows: list[dict[str, Any]] = []
    for row in summary.rows:
        metrics = row.breakdown.metrics if row.breakdown is not None else {}
        rows.append(
            {
                "Image": row.name,
                "Detected": row.detected,
                "Confidence": row.confidence,
                "Aspect": metrics.get("aspect_ratio"),
                "Fill": metrics.get("fill_ratio"),
                "Circularity": metrics.get("circularity"),
                "Cream": metrics.get("cream_ratio"),
                "Border": metrics.get("border_score"),
                "Area": metrics.get("area_ratio"),
                "Analysis ms": row.elapsed_ms,
            }
        )
    return rows


def _render_summary(stored: EvaluationSummary, config: config_mod.DetectorConfig) -> None:
    if stored.config != config:
        with st.container(horizontal=True, vertical_alignment="center"):
            st.badge("Settings changed", icon=":material/warning:", color="orange")
            st.caption("Run evaluation again to update these results.")
    all_detected = stored.total > 0 and stored.detected_count == stored.total
    with st.container(horizontal=True, vertical_alignment="center"):
        st.badge(
            f"{stored.detected_count}/{stored.total} detected",
            icon=":material/check_circle:" if all_detected else ":material/warning:",
            color="green" if all_detected else "orange",
        )
        if stored.mean_confidence is not None:
            st.badge(
                f"Mean confidence {stored.mean_confidence:.1%}",
                icon=":material/analytics:",
                color="blue",
            )
        if stored.min_confidence is not None:
            st.badge(
                f"Min confidence {stored.min_confidence:.1%}",
                icon=":material/trending_down:",
                color="gray",
            )
        st.badge(
            f"Elapsed {ui.format_elapsed_ms(stored.elapsed_ms)}",
            icon=":material/timer:",
            color="gray",
        )
    if stored.skipped:
        st.caption("Skipped unreadable files: " + ", ".join(stored.skipped))
    st.dataframe(
        rows_from_summary(stored),
        hide_index=True,
        width="stretch",
        column_config={
            "Detected": st.column_config.CheckboxColumn("Detected"),
            "Confidence": st.column_config.ProgressColumn(
                "Confidence", min_value=0.0, max_value=1.0, format="percent"
            ),
            "Aspect": st.column_config.NumberColumn("Aspect", format="%.3f"),
            "Fill": st.column_config.NumberColumn("Fill", format="%.3f"),
            "Circularity": st.column_config.NumberColumn("Circularity", format="%.3f"),
            "Cream": st.column_config.NumberColumn("Cream", format="%.3f"),
            "Border": st.column_config.NumberColumn("Border", format="%.3f"),
            "Area": st.column_config.NumberColumn("Area", format="%.3f"),
            "Analysis ms": st.column_config.NumberColumn("Analysis ms", format="%.1f"),
        },
    )
    st.subheader("Inspect an image")
    names = [row.name for row in stored.rows]
    if not names:
        st.caption("No images were evaluated.")
        return
    selection = st.session_state.get(session.DATASET_SELECTION)
    if selection not in names:
        selection = names[0]
        st.session_state[session.DATASET_SELECTION] = selection
    if st.session_state.get(session.INSPECT_DATASET_WIDGET) not in names:
        st.session_state[session.INSPECT_DATASET_WIDGET] = selection
    selected_name = st.selectbox(
        "Inspect an image", names, key=session.INSPECT_DATASET_WIDGET
    )
    st.session_state[session.DATASET_SELECTION] = selected_name
    if st.button("Open in Detect", icon=":material/arrow_forward:"):
        session.set_dataset_selection(selected_name)
        try:
            st.switch_page("app_pages/detect.py")
        except StreamlitPageNotFoundError:
            st.caption("Image selected. Open the Detect page from the top navigation.")


def render() -> None:
    """Render the Dataset page."""
    session.init_state(st.session_state)
    config = session.current_config()
    reference_paths = config_mod.discover_images(config_mod.folder_path("reference"))
    inference_paths = config_mod.discover_images(config_mod.folder_path("inference"))

    st.subheader("Dataset")
    st.caption(
        "Reference and inference images under `data/`. Evaluate the current detector "
        "settings across a folder."
    )
    columns = st.columns(4)
    columns[0].metric("Reference images", len(reference_paths))
    columns[1].metric("Inference images", len(inference_paths))
    columns[2].metric("Threshold", f"{config.min_confidence:.2f}")
    stored = st.session_state.get(session.BATCH_RESULT)
    if stored is not None:
        columns[3].metric(
            "Last evaluation", f"{stored.detected_count}/{stored.total} detected"
        )
    else:
        columns[3].metric("Last evaluation", "Not run")

    st.subheader("Batch evaluation")
    current_folder = st.session_state.get(session.BATCH_FOLDER, session.FOLDER_REFERENCE)
    if current_folder not in session.FOLDER_KEYS:
        current_folder = session.FOLDER_REFERENCE
    if session.BATCH_FOLDER_WIDGET not in st.session_state:
        st.session_state[session.BATCH_FOLDER_WIDGET] = current_folder
    folder_label = st.segmented_control(
        "Folder",
        session.FOLDER_OPTIONS,
        key=session.BATCH_FOLDER_WIDGET,
        required=True,
    )
    if folder_label is None:
        folder_label = current_folder
    elif folder_label not in session.FOLDER_KEYS:
        folder_label = session.FOLDER_REFERENCE
    else:
        st.session_state[session.BATCH_FOLDER] = folder_label
    folder_key = session.FOLDER_KEYS[folder_label]
    paths = config_mod.discover_images(config_mod.folder_path(folder_key))
    clicked = st.button(
        "Run evaluation",
        type="primary",
        icon=":material/play_arrow:",
        disabled=not paths,
        width="stretch",
    )
    if clicked:
        if not paths:
            st.warning("No images found in this folder.")
        else:
            with st.spinner("Evaluating images…"):
                summary = runtime.cached_evaluate_folder(folder_key, config)
            st.session_state[session.BATCH_RESULT] = summary
            st.toast(f"Evaluated {summary.total} images.")
    if not paths:
        st.caption("No images found in this folder.")

    stored = st.session_state.get(session.BATCH_RESULT)
    if stored is None or stored.folder != folder_key:
        st.caption("No evaluation yet for this folder.")
        return
    _render_summary(stored, config)
