"""
Snorlax Recognition - Main Entry Point

Run Snorlax detection on images.
"""

import argparse
import sys
from pathlib import Path

from src.detector import SnorlaxDetector
from src.camera import CameraDetector


def main():
    parser = argparse.ArgumentParser(
        description="Detect Snorlax in images using computer vision"
    )
    parser.add_argument(
        "--image", "-i",
        type=str,
        help="Path to image to analyze"
    )
    parser.add_argument(
        "--reference-dir", "-r",
        type=str,
        default="data/reference",
        help="Directory containing reference Snorlax images (default: data/reference)"
    )
    parser.add_argument(
        "--use-reference",
        action="store_true",
        help="Test detection on reference images themselves"
    )
    parser.add_argument(
        "--min-confidence",
        type=float,
        default=0.30,
        help="Minimum confidence threshold 0-1 (default: 0.30)"
    )
    parser.add_argument(
        "--camera", "-c",
        action="store_true",
        help="Run live camera detection"
    )
    parser.add_argument(
        "--camera-index",
        type=int,
        default=0,
        help="Camera index to use (default: 0)"
    )
    parser.add_argument(
        "--frame-skip",
        type=int,
        default=2,
        help="Process every Nth frame for performance (default: 2)"
    )
    
    args = parser.parse_args()
    
    print("=" * 50)
    print("Snorlax Recognition System")
    print("=" * 50)
    
    # Initialize detector
    print(f"\nLoading reference images from: {args.reference_dir}")
    try:
        detector = SnorlaxDetector(
            reference_dir=args.reference_dir,
            min_confidence=args.min_confidence
        )
    except Exception as e:
        print(f"Error initializing detector: {e}", file=sys.stderr)
        sys.exit(1)
    
    # Determine what to analyze
    if args.camera:
        # Live camera detection
        camera = CameraDetector(
            detector=detector,
            camera_index=args.camera_index,
            frame_skip=args.frame_skip
        )
        camera.start()
        
    elif args.use_reference:
        # Test on reference images themselves
        reference_dir = Path(args.reference_dir)
        image_paths = [
            str(f) for f in reference_dir.iterdir()
            if f.is_file() and f.suffix.lower() in {'.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.webp'}
        ]
        
        if not image_paths:
            print("No images found in reference directory", file=sys.stderr)
            sys.exit(1)
        
        print(f"\nAnalyzing {len(image_paths)} reference images...\n")
        results = detector.detect_batch(image_paths)
        
        # Summary
        detected_count = sum(1 for r in results if r[0])
        print(f"\n{'=' * 50}")
        print(f"Summary: {detected_count}/{len(results)} images detected as Snorlax")
        print('=' * 50)
        
    elif args.image:
        # Analyze single image
        print(f"\nAnalyzing image: {args.image}")
        print('-' * 50)
        
        detected, confidence, message = detector.detect(args.image)
        
        print('\n' + '=' * 50)
        print(message)
        print('=' * 50)
        
        # Return exit code based on detection
        sys.exit(0 if detected else 1)
        
    else:
        # No image specified - test on a random reference image
        reference_dir = Path(args.reference_dir)
        image_paths = [
            str(f) for f in reference_dir.iterdir()
            if f.is_file() and f.suffix.lower() in {'.jpg', '.jpeg', '.png', '.bmp', '.tiff', '.webp'}
        ]
        
        if image_paths:
            test_image = image_paths[0]
            print(f"\nNo image specified. Testing with reference image: {test_image}")
            print('-' * 50)
            
            detected, confidence, message = detector.detect(test_image)
            
            print('\n' + '=' * 50)
            print(message)
            print('=' * 50)
            
            sys.exit(0 if detected else 1)
        else:
            print("No images found. Use --image or --use-reference", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
