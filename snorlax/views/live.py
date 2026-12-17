"""Live camera page powered by streamlit-webrtc."""

from __future__ import annotations

import logging
from typing import Any, Callable

import av
import cv2
import streamlit as st
from streamlit_webrtc import webrtc_streamer

from .. import session
from ..detector import SnorlaxDetector

logger = logging.getLogger(__name__)


def make_video_callback(
    holder: session.LiveSettings,
) -> Callable[[av.VideoFrame], av.VideoFrame]:
    """Build a thread-safe frame callback that reads settings from the holder."""
    state: dict[str, Any] = {"config": None, "detector": None}

    def callback(frame: av.VideoFrame) -> av.VideoFrame:
        try:
            config = holder.snapshot()
            if config != state["config"]:
                state["detector"] = SnorlaxDetector(config)
                state["config"] = config
            image = frame.to_ndarray(format="bgr24")
            image = cv2.flip(image, 1)
            result = state["detector"].analyze(image)
            return av.VideoFrame.from_ndarray(result.annotated_frame, format="bgr24")
        except Exception:
            logger.exception("Live frame processing failed")
            return frame

    return callback


def render() -> None:
    """Render the Live camera page."""
    session.init_state(st.session_state)
    holder = session.get_live_holder()
    holder.update(session.current_config())
    callback = st.session_state.get(session.LIVE_CALLBACK)
    if callback is None:
        callback = make_video_callback(holder)
        st.session_state[session.LIVE_CALLBACK] = callback

    st.subheader("Live camera")
    st.caption(
        "Select **Start** below and allow camera access. Detection runs on every frame with a "
        "bounding box, status bar, and confidence drawn on the video. The preview is mirrored "
        "for a natural selfie-style view."
    )
    st.caption(
        "Camera access requires localhost or HTTPS. Stop the stream when done; changes to the "
        "confidence threshold in the sidebar apply live."
    )
    webrtc_streamer(
        key="snorlax-live",
        video_frame_callback=callback,
        media_stream_constraints={"video": True, "audio": False},
        async_processing=True,
    )
    st.caption("Prefer a desktop window? Run `uv run python main.py --camera`.")
