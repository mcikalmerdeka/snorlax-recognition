"""Detect page: upload, camera snapshot, or dataset image analysis."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import streamlit as st

from .. import config as config_mod
from .. import imaging, session, ui
from ..config import DetectorConfig
from ..detector import ScoreBreakdown, SnorlaxDetector


@dataclass
class DetectionPayload:
    """Display-ready result stored in session state for the result card."""

    source_label: str
    config: DetectorConfig
    detected: bool
    confidence: float
    message: str
    breakdown: ScoreBreakdown | None
    elapsed_ms: float
    annotated_rgb: np.ndarray
    blue_mask: np.ndarray
    cream_mask: np.ndarray


def build_payload(
    source_label: str, image_bgr: np.ndarray, config: DetectorConfig
) -> DetectionPayload:
    """Analyze a full-resolution BGR image and build display-sized artifacts."""
    result = SnorlaxDetector(config).analyze(image_bgr)
    annotated_rgb = imaging.resize_for_display(imaging.bgr_to_rgb(result.annotated_frame))
    blue_mask = imaging.resize_for_display(result.blue_mask)
    cream_mask = imaging.resize_for_display(result.cream_mask)
    return DetectionPayload(
        source_label=source_label,
        config=config,
        detected=result.detected,
        confidence=result.confidence,
        message=result.message,
        breakdown=result.breakdown,
        elapsed_ms=result.elapsed_ms,
        annotated_rgb=annotated_rgb,
        blue_mask=blue_mask,
        cream_mask=cream_mask,
    )


def load_upload_payload(
    data: bytes, filename: str, config: DetectorConfig
) -> DetectionPayload | None:
    """Decode uploaded bytes and build a payload; None when undecodable."""
    rgb = imaging.decode_image_bytes(data)
    if rgb is None:
        return None
    return build_payload(filename, imaging.rgb_to_bgr(rgb), config)


def dataset_options() -> list[str]:
    """Display names for every dataset image ('reference/...', 'inference/...')."""
    options: list[str] = []
    for folder_key in config_mod.DATASET_DIRS:
        folder = config_mod.folder_path(folder_key)
        for path in config_mod.discover_images(folder):
            options.append(f"{folder_key}/{path.name}")
    return options


def _render_upload() -> tuple[np.ndarray | None, str]:
    uploaded = st.file_uploader(
        "Upload a Snorlax image", type=["jpg", "jpeg", "png", "webp", "bmp"]
    )
    if uploaded is None:
        return None, ""
    rgb = imaging.decode_image_bytes(uploaded.getvalue())
    if rgb is None:
        st.error("Could not read this image. Try a JPG, PNG, WebP, or BMP file.")
        return None, ""
    st.image(
        rgb,
        caption=f"{uploaded.name} · {rgb.shape[1]}×{rgb.shape[0]}",
        width="stretch",
    )
    return imaging.rgb_to_bgr(rgb), uploaded.name


def _render_camera() -> tuple[np.ndarray | None, str]:
    snapshot = st.camera_input("Take a snapshot")
    st.caption("For continuous detection, open the Live camera page.")
    if snapshot is None:
        return None, ""
    rgb = imaging.decode_image_bytes(snapshot.getvalue())
    if rgb is None:
        st.error("Could not read this image. Try a JPG, PNG, WebP, or BMP file.")
        return None, ""
    st.caption(f"Snapshot size: {rgb.shape[1]}×{rgb.shape[0]}")
    return imaging.rgb_to_bgr(rgb), "Camera snapshot"


def _render_dataset() -> tuple[np.ndarray | None, str]:
    options = dataset_options()
    if not options:
        st.caption("No dataset images found in data/.")
        return None, ""
    selection = st.session_state.get(session.DATASET_SELECTION)
    if selection not in options:
        selection = options[0]
        st.session_state[session.DATASET_SELECTION] = selection
    if st.session_state.get(session.DETECT_DATASET_WIDGET) not in options:
        st.session_state[session.DETECT_DATASET_WIDGET] = selection
    chosen = st.selectbox(
        "Choose a dataset image", options, key=session.DETECT_DATASET_WIDGET
    )
    st.session_state[session.DATASET_SELECTION] = chosen
    try:
        resolved = config_mod.resolve_dataset_name(chosen)
    except ValueError:
        resolved = None
    image_bgr = imaging.load_image_bgr(resolved) if resolved is not None else None
    if image_bgr is None:
        st.error("Could not read the selected dataset image.")
        return None, ""
    preview_rgb = imaging.bgr_to_rgb(imaging.resize_for_display(image_bgr))
    st.image(
        preview_rgb,
        caption=f"{chosen} · {image_bgr.shape[1]}×{image_bgr.shape[0]}",
        width="stretch",
    )
    return image_bgr, chosen


def _render_result_card(payload: DetectionPayload | None, config: DetectorConfig) -> None:
    with st.container(border=True):
        st.subheader("Result")
        if payload is None:
            st.caption(
                "Upload an image, take a camera snapshot, or pick a dataset image, "
                "then select **Detect Snorlax**."
            )
            return
        st.image(payload.annotated_rgb, width="stretch")
        st.caption(
            f"{payload.source_label} · analyzed in {ui.format_elapsed_ms(payload.elapsed_ms)}"
        )
        with st.container(horizontal=True, vertical_alignment="center"):
            ui.status_badge(payload.detected)
            st.badge(
                f"Confidence {ui.format_confidence(payload.confidence)}",
                icon=":material/target:",
                color="blue",
            )
            st.badge(
                f"Threshold {payload.config.min_confidence:.0%}",
                icon=":material/tune:",
                color="gray",
            )
        margin = payload.confidence - payload.config.min_confidence
        st.caption(f"Margin over threshold: {ui.format_delta(margin)}")
        if payload.config != config:
            st.caption("Settings changed since this result — run detection again to update.")
        with st.expander("Score breakdown", icon=":material/analytics:"):
            ui.render_score_breakdown(payload.breakdown)
        with st.expander("Debug masks", icon=":material/layers:"):
            ui.render_masks(payload.blue_mask, payload.cream_mask)


def render() -> None:
    """Render the Detect page."""
    session.init_state(st.session_state)
    config = session.current_config()
    left, right = st.columns([5, 6])

    with left:
        with st.container(border=True):
            st.subheader("Input")
            current_source = st.session_state.get(session.DETECT_SOURCE, session.SOURCE_UPLOAD)
            if current_source not in session.SOURCE_OPTIONS:
                current_source = session.SOURCE_UPLOAD
            if session.DETECT_SOURCE_WIDGET not in st.session_state:
                st.session_state[session.DETECT_SOURCE_WIDGET] = current_source
            source = st.segmented_control(
                "Image source",
                session.SOURCE_OPTIONS,
                key=session.DETECT_SOURCE_WIDGET,
                required=True,
            )
            if source is not None:
                st.session_state[session.DETECT_SOURCE] = source
            if source == session.SOURCE_CAMERA:
                pending_bgr, source_label = _render_camera()
            elif source == session.SOURCE_DATASET:
                pending_bgr, source_label = _render_dataset()
            else:
                pending_bgr, source_label = _render_upload()

            clicked = st.button(
                "Detect Snorlax",
                type="primary",
                icon=":material/search:",
                width="stretch",
            )
            if clicked:
                if pending_bgr is None:
                    st.warning(
                        "Upload an image, take a snapshot, or pick a dataset image first."
                    )
                else:
                    st.session_state[session.LAST_RESULT] = build_payload(
                        source_label, pending_bgr, config
                    )

    with right:
        payload = st.session_state.get(session.LAST_RESULT)
        _render_result_card(payload, config)
