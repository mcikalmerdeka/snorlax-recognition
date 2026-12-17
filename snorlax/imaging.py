"""Image decoding, color conversion, and display helpers."""

from __future__ import annotations

import io
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError


def decode_image_bytes(data: bytes) -> np.ndarray | None:
    """Decode image bytes to an RGB uint8 array, applying EXIF orientation.

    Returns None when the bytes cannot be read as an image.
    """
    try:
        with Image.open(io.BytesIO(data)) as image:
            transposed = ImageOps.exif_transpose(image)
            rgb = transposed.convert("RGB")
            return np.array(rgb, dtype=np.uint8)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
        return None


def load_image_bgr(path: str | Path) -> np.ndarray | None:
    """Load an image from disk as a BGR uint8 array; None when unreadable."""
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    return image if image is not None else None


def rgb_to_bgr(image: np.ndarray) -> np.ndarray:
    """Convert an RGB array to BGR for OpenCV processing."""
    return cv2.cvtColor(image, cv2.COLOR_RGB2BGR)


def bgr_to_rgb(image: np.ndarray) -> np.ndarray:
    """Convert a BGR array to RGB for display."""
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def resize_for_display(image: np.ndarray, max_dim: int = 1280) -> np.ndarray:
    """Downscale an image so its longest side is at most max_dim (never upscales)."""
    height, width = image.shape[:2]
    longest = max(height, width)
    if longest <= max_dim:
        return image
    scale = max_dim / longest
    new_width = max(1, round(width * scale))
    new_height = max(1, round(height * scale))
    return cv2.resize(image, (new_width, new_height), interpolation=cv2.INTER_AREA)


def mask_to_rgb(mask: np.ndarray) -> np.ndarray:
    """Convert a single-channel mask to 3-channel RGB for image display."""
    if mask.ndim == 2:
        return cv2.cvtColor(mask, cv2.COLOR_GRAY2RGB)
    if mask.ndim == 3 and mask.shape[2] == 1:
        return cv2.cvtColor(mask[:, :, 0], cv2.COLOR_GRAY2RGB)
    return mask
