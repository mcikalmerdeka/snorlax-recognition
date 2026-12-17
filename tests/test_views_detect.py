"""Tests for the Detect view helpers and page flow."""

import io

import cv2
from PIL import Image
from streamlit.testing.v1 import AppTest

from snorlax import config, session
from snorlax.views.detect import DetectionPayload, build_payload, load_upload_payload

DETECT_APP = "from snorlax.views.detect import render\nrender()"


def _make_app() -> AppTest:
    return AppTest.from_string(DETECT_APP, default_timeout=30)


def test_build_payload_display_resizes(blue_blob_with_cream):
    big = cv2.resize(blue_blob_with_cream, (2560, 1920))
    payload = build_payload("big", big, config.DetectorConfig())
    assert isinstance(payload, DetectionPayload)
    assert max(payload.annotated_rgb.shape[:2]) <= 1280
    assert max(payload.blue_mask.shape[:2]) <= 1280
    assert payload.annotated_rgb.shape[2] == 3
    assert payload.detected is True
    assert payload.breakdown is not None


def test_load_upload_payload_valid_and_corrupt(blue_blob_with_cream):
    buf = io.BytesIO()
    rgb = cv2.cvtColor(blue_blob_with_cream, cv2.COLOR_BGR2RGB)
    Image.fromarray(rgb).save(buf, format="PNG")
    payload = load_upload_payload(buf.getvalue(), "blob.png", config.DetectorConfig())
    assert payload is not None
    assert payload.source_label == "blob.png" and payload.detected is True
    assert load_upload_payload(b"not an image", "x.jpg", config.DetectorConfig()) is None


def test_detect_renders_empty_state():
    app = _make_app()
    app.run()
    assert not app.exception
    assert any(button.label == "Detect Snorlax" for button in app.button)
    assert any("then select" in caption.value for caption in app.caption)


def test_detect_runs_dataset_image():
    app = _make_app()
    app.session_state[session.DETECT_SOURCE] = session.SOURCE_DATASET
    app.session_state[session.DATASET_SELECTION] = "reference/ref_1.jpg"
    app.run()
    assert not app.exception
    next(button for button in app.button if button.label == "Detect Snorlax").click().run()
    assert not app.exception
    payload = app.session_state[session.LAST_RESULT]
    assert isinstance(payload, DetectionPayload)
    assert payload.detected is True
    assert payload.breakdown is not None
    assert payload.source_label == "reference/ref_1.jpg"
    assert app.get("image")
    assert app.dataframe


def test_detect_no_input_warns():
    app = _make_app()
    app.run()
    next(button for button in app.button if button.label == "Detect Snorlax").click().run()
    assert not app.exception
    assert any(
        "Upload an image, take a snapshot, or pick a dataset image first."
        in warning.value
        for warning in app.warning
    )
    assert app.session_state[session.LAST_RESULT] is None


def test_detect_source_modes_render():
    app = _make_app()
    app.session_state[session.DETECT_SOURCE] = session.SOURCE_CAMERA
    app.run()
    assert not app.exception
    assert len(app.camera_input) == 1

    upload_app = _make_app()
    upload_app.session_state[session.DETECT_SOURCE] = session.SOURCE_UPLOAD
    upload_app.run()
    assert not upload_app.exception
    assert len(upload_app.file_uploader) == 1


def test_detect_stale_caption(blue_blob_with_cream):
    payload = build_payload("synthetic", blue_blob_with_cream, config.DetectorConfig())
    app = _make_app()
    app.session_state[session.LAST_RESULT] = payload
    app.session_state[session.MIN_CONFIDENCE] = 0.55
    app.run()
    assert not app.exception
    assert any(
        "Settings changed since this result" in caption.value for caption in app.caption
    )
