"""Tests for the live camera view and WebRTC frame callback."""

import logging

import av
import numpy as np
from streamlit.testing.v1 import AppTest

from snorlax import config, session
from snorlax.views import live

LIVE_APP = "from snorlax.views.live import render\nrender()"


def _frame() -> av.VideoFrame:
    arr = np.zeros((120, 160, 3), dtype=np.uint8)
    return av.VideoFrame.from_ndarray(arr, format="bgr24")


def test_callback_returns_annotated_video_frame():
    holder = session.LiveSettings(config.DetectorConfig())
    callback = live.make_video_callback(holder)
    out = callback(_frame())
    assert isinstance(out, av.VideoFrame)
    arr = out.to_ndarray(format="bgr24")
    assert arr.shape == (120, 160, 3)


def test_callback_rebuilds_detector_only_on_config_change(monkeypatch):
    created = []
    real = live.SnorlaxDetector

    def factory(cfg):
        created.append(cfg)
        return real(cfg)

    monkeypatch.setattr(live, "SnorlaxDetector", factory)
    holder = session.LiveSettings(config.DetectorConfig())
    callback = live.make_video_callback(holder)
    callback(_frame())
    callback(_frame())
    assert len(created) == 1
    holder.update(config.DetectorConfig(min_confidence=0.5))
    callback(_frame())
    assert len(created) == 2 and created[-1].min_confidence == 0.5


def test_callback_failure_returns_original_frame_and_logs(monkeypatch, caplog):
    class Boom:
        def __init__(self, cfg):
            pass

        def analyze(self, image):
            raise RuntimeError("boom")

    monkeypatch.setattr(live, "SnorlaxDetector", Boom)
    holder = session.LiveSettings(config.DetectorConfig())
    callback = live.make_video_callback(holder)
    frame = _frame()
    with caplog.at_level(logging.ERROR):
        out = callback(frame)
    assert out is frame
    assert "Live frame processing failed" in caplog.text


def test_live_render_calls_streamer_with_expected_kwargs(monkeypatch):
    calls = []
    monkeypatch.setattr(live, "webrtc_streamer", lambda **kwargs: calls.append(kwargs))
    app = AppTest.from_string(LIVE_APP, default_timeout=30)
    app.run()
    assert not app.exception and len(calls) == 1
    assert calls[0]["key"] == "snorlax-live"
    assert calls[0]["media_stream_constraints"] == {"video": True, "audio": False}
    assert calls[0]["async_processing"] is True
    assert callable(calls[0]["video_frame_callback"])
    app.run()
    assert not app.exception and len(calls) == 2
    assert calls[1]["video_frame_callback"] is calls[0]["video_frame_callback"]
