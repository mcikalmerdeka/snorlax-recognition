"""Tests for the CLI entry point and tuner defaults."""

import cv2

import main as cli


def test_cli_image_detected_exit_zero(tmp_path, capsys, blue_blob_with_cream):
    path = tmp_path / "blob.png"
    cv2.imwrite(str(path), blue_blob_with_cream)
    assert cli.main(["--image", str(path)]) == 0
    assert "Snorlax Detected" in capsys.readouterr().out


def test_cli_image_missing_exit_one(capsys):
    assert cli.main(["--image", "missing.jpg"]) == 1
    assert "Could not load image" in capsys.readouterr().err


def test_cli_use_reference_summary(tmp_path, capsys, blue_blob_with_cream):
    for index in range(2):
        cv2.imwrite(str(tmp_path / f"ref_{index + 1}.png"), blue_blob_with_cream)
    assert cli.main(["--use-reference", "--reference-dir", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "Summary: 2/2 images detected as Snorlax" in out


def test_cli_use_reference_empty_exit_one(tmp_path, capsys):
    assert cli.main(["--use-reference", "--reference-dir", str(tmp_path)]) == 1
    assert "No images found" in capsys.readouterr().err


def test_cli_camera_delegates(monkeypatch):
    recorded = {}

    class FakeCamera:
        def __init__(self, detector, camera_index=0, frame_skip=2):
            recorded["detector"] = detector
            recorded["camera_index"] = camera_index
            recorded["frame_skip"] = frame_skip

        def start(self):
            recorded["started"] = True

    monkeypatch.setattr(cli, "CameraDetector", FakeCamera)
    assert cli.main(["--camera", "--camera-index", "1", "--frame-skip", "3"]) == 0
    assert recorded["camera_index"] == 1 and recorded["frame_skip"] == 3
    assert recorded["started"] is True


def test_cli_invalid_confidence_exit_two(capsys):
    assert cli.main(["--min-confidence", "1.5"]) == 2
    assert "min_confidence" in capsys.readouterr().err


def test_cli_no_args_uses_first_reference(tmp_path, capsys, blue_blob_with_cream):
    cv2.imwrite(str(tmp_path / "ref_1.png"), blue_blob_with_cream)
    assert cli.main(["--reference-dir", str(tmp_path)]) == 0
    assert "No image specified" in capsys.readouterr().out


def test_tune_uses_detector_defaults():
    from tune import BLUE_DEFAULTS

    assert BLUE_DEFAULTS == {"h_lower": 85, "h_upper": 135, "s_min": 50, "v_min": 60}
