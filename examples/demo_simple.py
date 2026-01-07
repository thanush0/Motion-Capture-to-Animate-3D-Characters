"""
Simple demo script for quick testing of the motion capture system.

This script provides a minimal example of using the motion capture system.
"""

import cv2
from src.pose_estimation.detector import PoseDetector
from src.utils.config import Config


def main():
    """Run simple pose detection demo."""
    print("=" * 60)
    print("Simple Motion Capture Demo")
    print("=" * 60)
    print("\nControls:")
    print("  - Press 'Q' to quit")
    print("  - Press 'S' to take screenshot")
    print("\nStarting webcam...\n")
    
    # Create detector with default config
    config = Config()
    detector = PoseDetector(config)
    
    # Open webcam
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    
    frame_count = 0
    
    try:
        while cap.isOpened():
            success, image = cap.read()
            if not success:
                print("Failed to read from webcam")
                break
            
            # Detect pose
            results = detector.detect(image)
            
            # Draw landmarks
            annotated_image = detector.draw_landmarks(image, results, mirror=True)
            
            # Show joint angles if pose detected
            if results.pose_landmarks:
                landmarks = detector.get_landmarks_array(results, use_world=True)
                
                # Display info
                cv2.putText(
                    annotated_image,
                    f"Frame: {frame_count}",
                    (10, 70),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2
                )
                
                cv2.putText(
                    annotated_image,
                    "Pose Detected!",
                    (10, 100),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2
                )
            else:
                cv2.putText(
                    annotated_image,
                    "No pose detected",
                    (10, 100),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 0, 255),
                    2
                )
            
            # Display
            cv2.imshow('Motion Capture Demo', annotated_image)
            
            # Handle keyboard input
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q') or key == ord('Q'):
                print("\nExiting...")
                break
            elif key == ord('s') or key == ord('S'):
                filename = f"screenshot_{frame_count}.jpg"
                cv2.imwrite(filename, annotated_image)
                print(f"Screenshot saved: {filename}")
            
            frame_count += 1
    
    finally:
        cap.release()
        cv2.destroyAllWindows()
        print(f"\nProcessed {frame_count} frames")
        print("Demo complete!")


if __name__ == "__main__":
    main()
