"""End-to-end AppTest smoke coverage for the Streamlit entrypoint."""

import tomllib
from pathlib import Path

from streamlit.testing.v1 import AppTest

from snorlax import session
from snorlax.views import live as live_view

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "streamlit_app.py"


def _app() -> AppTest:
    return AppTest.from_file(APP, default_timeout=60)


def test_entrypoint_boots_with_title_and_navigation():
    app = _app()
    app.run()
    assert not app.exception
    assert app.title[0].value == "Snorlax Recognition"
    assert any(slider.label == "Confidence threshold" for slider in app.slider)


def test_detect_flow_via_entrypoint():
    app = _app()
    app.session_state[session.DETECT_SOURCE] = session.SOURCE_DATASET
    app.session_state[session.DATASET_SELECTION] = "reference/ref_1.jpg"
    app.run()
    assert not app.exception
    next(button for button in app.button if button.label == "Detect Snorlax").click().run()
    assert not app.exception
    payload = app.session_state[session.LAST_RESULT]
    assert payload.detected is True
    assert app.dataframe


def test_all_pages_render_via_navigation(monkeypatch):
    calls = []
    monkeypatch.setattr(live_view, "webrtc_streamer", lambda **kwargs: calls.append(kwargs))
    app = _app()
    app.run()
    assert not app.exception

    app.switch_page("app_pages/live.py").run()
    assert not app.exception
    assert any(header.value == "Live camera" for header in app.subheader)
    assert len(calls) == 1

    app.switch_page("app_pages/dataset.py").run()
    assert not app.exception
    assert any(header.value == "Dataset" for header in app.subheader)

    app.switch_page("app_pages/workflow.py").run()
    assert not app.exception
    assert any(header.value == "How detection works" for header in app.subheader)


def test_reset_settings_restores_defaults():
    app = _app()
    app.session_state[session.MIN_CONFIDENCE] = 0.55
    app.run()
    reset_button = next(
        (button for button in app.button if button.label == "Reset settings"), None
    )
    assert reset_button is not None
    reset_button.click().run()
    assert not app.exception
    assert app.session_state[session.MIN_CONFIDENCE] == 0.30


def test_theme_config_has_light_and_dark():
    data = tomllib.loads((ROOT / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert "light" in data["theme"] and "dark" in data["theme"]
    assert data["theme"]["light"]["primaryColor"] == "#1E40AF"
    assert data["theme"]["dark"]["backgroundColor"] == "#0B1220"


def test_sidebar_workflow_link_renders():
    app = _app()
    app.run()
    assert not app.exception
    assert any(link.value == "How detection works" for link in app.page_link)


def test_dataset_open_in_detect_uses_selected_image():
    app = _app()
    app.run()
    app.switch_page("app_pages/dataset.py").run()
    assert not app.exception

    folder_control = next(control for control in app.segmented_control if control.label == "Folder")
    folder_control.set_value(session.FOLDER_INFERENCE).run()
    assert not app.exception
    next(button for button in app.button if button.label == "Run evaluation").click().run()
    assert not app.exception
    summary = app.session_state[session.BATCH_RESULT]
    assert summary.folder == "inference" and summary.total == 2

    inspect = next(box for box in app.selectbox if box.label == "Inspect an image")
    inspect.set_value("inference/inf_2.jpg").run()
    assert not app.exception
    next(button for button in app.button if button.label == "Open in Detect").click().run()
    assert not app.exception

    detect_select = next(box for box in app.selectbox if box.label == "Choose a dataset image")
    assert detect_select.value == "inference/inf_2.jpg"
    next(button for button in app.button if button.label == "Detect Snorlax").click().run()
    assert not app.exception
    payload = app.session_state[session.LAST_RESULT]
    assert payload.source_label == "inference/inf_2.jpg"


def test_page_state_survives_navigation():
    app = _app()
    app.run()
    app.switch_page("app_pages/dataset.py").run()
    assert not app.exception
    folder_control = next(control for control in app.segmented_control if control.label == "Folder")
    folder_control.set_value(session.FOLDER_INFERENCE).run()
    assert not app.exception
    next(button for button in app.button if button.label == "Run evaluation").click().run()
    assert not app.exception

    app.switch_page("app_pages/workflow.py").run()
    app.switch_page("app_pages/dataset.py").run()
    assert not app.exception
    folder_after = next(control for control in app.segmented_control if control.label == "Folder")
    assert folder_after.value == session.FOLDER_INFERENCE
    assert not any("No evaluation yet for this folder." in caption.value for caption in app.caption)

    app.switch_page("app_pages/detect.py").run()
    assert not app.exception
    source_control = next(
        control for control in app.segmented_control if control.label == "Image source"
    )
    source_control.set_value(session.SOURCE_DATASET).run()
    assert not app.exception
    dataset_box = next(box for box in app.selectbox if box.label == "Choose a dataset image")
    dataset_box.set_value("inference/inf_2.jpg").run()
    assert not app.exception
    app.switch_page("app_pages/workflow.py").run()
    app.switch_page("app_pages/detect.py").run()
    assert not app.exception
    assert (
        next(box for box in app.selectbox if box.label == "Choose a dataset image").value
        == "inference/inf_2.jpg"
    )
