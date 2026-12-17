"""Tests for image decoding, color conversion, and display helpers."""

import io

import cv2
import numpy as np
from PIL import Image

from snorlax import imaging


def _png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_decode_rgb_rgba_grayscale():
    rgb = Image.new("RGB", (32, 24), (10, 20, 30))
    arr = imaging.decode_image_bytes(_png_bytes(rgb))
    assert arr.shape == (24, 32, 3)
    assert tuple(arr[0, 0]) == (10, 20, 30)
    rgba = Image.new("RGBA", (16, 16), (40, 50, 60, 128))
    assert imaging.decode_image_bytes(_png_bytes(rgba)).shape == (16, 16, 3)
    gray = Image.new("L", (16, 16), 120)
    out = imaging.decode_image_bytes(_png_bytes(gray))
    assert out.shape == (16, 16, 3)
    assert tuple(out[0, 0]) == (120, 120, 120)


def test_decode_invalid_bytes_returns_none():
    assert imaging.decode_image_bytes(b"not an image") is None


def test_decode_applies_exif_orientation():
    img = Image.new("RGB", (40, 20), (1, 2, 3))
    exif = img.getexif()
    exif[274] = 6
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    out = imaging.decode_image_bytes(buf.getvalue())
    assert out.shape[:2] == (40, 20)


def test_rgb_bgr_roundtrip():
    arr = np.array([[[10, 20, 30]]], dtype=np.uint8)
    assert tuple(imaging.rgb_to_bgr(arr)[0, 0]) == (30, 20, 10)
    assert np.array_equal(imaging.bgr_to_rgb(imaging.rgb_to_bgr(arr)), arr)


def test_resize_for_display_bounds_and_no_upscale():
    big = np.zeros((1000, 2000, 3), dtype=np.uint8)
    assert imaging.resize_for_display(big, 1280).shape[:2] == (640, 1280)
    small = np.zeros((480, 640, 3), dtype=np.uint8)
    assert imaging.resize_for_display(small, 1280).shape == small.shape


def test_mask_to_rgb_and_load_image_bgr(tmp_path):
    mask = np.array([[0, 255]], dtype=np.uint8)
    assert imaging.mask_to_rgb(mask).shape == (1, 2, 3)
    path = tmp_path / "img.png"
    cv2.imwrite(str(path), np.full((10, 12, 3), 77, dtype=np.uint8))
    loaded = imaging.load_image_bgr(path)
    assert loaded.shape == (10, 12, 3)
    assert imaging.load_image_bgr(tmp_path / "missing.png") is None
    bad = tmp_path / "bad.jpg"
    bad.write_bytes(b"nope")
    assert imaging.load_image_bgr(bad) is None


def test_decode_decompression_bomb_returns_none(monkeypatch):
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    img = Image.new("RGB", (40, 40), (1, 2, 3))
    assert imaging.decode_image_bytes(_png_bytes(img)) is None
