"""
Debug tool for tuning Snorlax detection.

Shows live camera feed with blue mask overlay so you can
tune HSV parameters for your specific webcam.
"""

import sys

import cv2
import numpy as np


def main():
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    
    # Tunable HSV parameters
    blue_h_lower = 85
    blue_h_upper = 145
    blue_s_min = 30
    blue_v_min = 30
    
    print("=" * 50)
    print("Snorlax Detection Tuner")
    print("=" * 50)
    print("Trackbars: adjust to find your Snorlax's blue")
    print("Press 'q' to quit, 'r' to reset")
    print("-" * 50)
    
    cv2.namedWindow("Controls", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("Controls", 400, 200)
    
    cv2.createTrackbar("H lower", "Controls", blue_h_lower, 179, lambda x: None)
    cv2.createTrackbar("H upper", "Controls", blue_h_upper, 179, lambda x: None)
    cv2.createTrackbar("S min", "Controls", blue_s_min, 255, lambda x: None)
    cv2.createTrackbar("V min", "Controls", blue_v_min, 255, lambda x: None)
    
    while True:
        ret, frame = cap.read()
        if not ret:
            continue
        
        # Get trackbar values
        h_l = cv2.getTrackbarPos("H lower", "Controls")
        h_u = cv2.getTrackbarPos("H upper", "Controls")
        s_m = cv2.getTrackbarPos("S min", "Controls")
        v_m = cv2.getTrackbarPos("V min", "Controls")
        
        # Create blue mask
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        lower = np.array([h_l, s_m, v_m])
        upper = np.array([h_u, 255, 255])
        mask = cv2.inRange(hsv, lower, upper)
        
        # Stats
        blue_pixels = cv2.countNonZero(mask)
        total_pixels = mask.shape[0] * mask.shape[1]
        blue_pct = blue_pixels / total_pixels * 100
        
        # Create visualization
        mask_bgr = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
        
        # Add stats text
        stats_text = f"Blue: {blue_pct:.1f}% | H:{h_l}-{h_u} S>{s_m} V>{v_m}"
        cv2.putText(mask_bgr, stats_text, (10, 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
        
        # Show both
        display = np.hstack([frame, mask_bgr])
        cv2.imshow("Original (left) | Blue Mask (right) - Press 'q' to quit", display)
        
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            print(f"\nFinal values: H:{h_l}-{h_u} S>{s_m} V>{v_m}")
            print(f"Blue percentage: {blue_pct:.1f}%")
            break
        elif key == ord('r'):
            cv2.setTrackbarPos("H lower", "Controls", 85)
            cv2.setTrackbarPos("H upper", "Controls", 145)
            cv2.setTrackbarPos("S min", "Controls", 30)
            cv2.setTrackbarPos("V min", "Controls", 30)
    
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
