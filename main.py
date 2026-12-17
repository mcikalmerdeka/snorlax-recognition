"""Snorlax Recognition - command line interface."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from snorlax.camera import CameraDetector
from snorlax.config import DetectorConfig, discover_images
from snorlax.detector import SnorlaxDetector
from snorlax.evaluation import evaluate_paths


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Detect Snorlax in images using computer vision"
    )
    parser.add_argument("--image", "-i", type=str, help="Path to image to analyze")
    parser.add_argument(
        "--reference-dir",
        "-r",
        type=str,
        default="data/reference",
        help="Directory containing reference Snorlax images (default: data/reference)",
    )
    parser.add_argument(
        "--use-reference",
        action="store_true",
        help="Test detection on reference images themselves",
    )
    parser.add_argument(
        "--min-confidence",
        type=float,
        default=0.30,
        help="Minimum confidence threshold 0-1 (default: 0.30)",
    )
    parser.add_argument(
        "--camera", "-c", action="store_true", help="Run live camera detection"
    )
    parser.add_argument(
        "--camera-index",
        type=int,
        default=0,
        help="Camera index to use (default: 0)",
    )
    parser.add_argument(
        "--frame-skip",
        type=int,
        default=2,
        help="Process every Nth frame for performance (default: 2)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = DetectorConfig(min_confidence=args.min_confidence)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    detector = SnorlaxDetector(config)
    if args.camera:
        CameraDetector(
            detector=detector,
            camera_index=args.camera_index,
            frame_skip=args.frame_skip,
        ).start()
        return 0

    reference_dir = Path(args.reference_dir)
    if args.use_reference:
        paths = discover_images(reference_dir)
        if not paths:
            print("No images found in reference directory", file=sys.stderr)
            return 1
        summary = evaluate_paths(paths, config, folder="reference")
        for row in summary.rows:
            print(f"{row.name}: {row.message}")
        for name in summary.skipped:
            print(f"{name}: Could not load image", file=sys.stderr)
        detected = summary.detected_count
        print(f"Summary: {detected}/{summary.total} images detected as Snorlax")
        return 0

    if args.image:
        result = detector.analyze_path(args.image)
        if result is None:
            print(f"Could not load image: {args.image}", file=sys.stderr)
            return 1
        print(result.message)
        return 0 if result.detected else 1

    paths = discover_images(reference_dir)
    if not paths:
        print("No images found. Use --image or --use-reference", file=sys.stderr)
        return 1
    test_image = paths[0]
    print(f"No image specified. Testing with reference image: {test_image.name}")
    result = detector.analyze_path(test_image)
    if result is None:
        print(f"Could not load image: {test_image}", file=sys.stderr)
        return 1
    print(result.message)
    return 0 if result.detected else 1


if __name__ == "__main__":
    raise SystemExit(main())
