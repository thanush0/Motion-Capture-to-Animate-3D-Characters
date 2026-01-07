"""
Demo script to visualize joint angles in real-time.

This shows how joint angles are calculated and displays them on screen.
"""

import cv2
import numpy as np

from src.pose_estimation.detector import PoseDetector
from src.motion_analysis.joint_calculator import JointCalculator
from src.utils.config import Config


def draw_angle_info(image, angles, x_start=10, y_start=100):
    """Draw joint angles on the image."""
    y_offset = y_start
    
    # Group angles
    arm_angles = {k: v for k, v in angles.items() if 'elbow' in k or 'shoulder' in k}
    leg_angles = {k: v for k, v in angles.items() if 'knee' in k or 'hip' in k}
    
    # Draw arms section
    cv2.putText(image, "ARM ANGLES:", (x_start, y_offset),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
    y_offset += 25
    
    for joint_name, angle in arm_angles.items():
        text = f"{joint_name}: {angle:.1f}°"
        color = (0, 255, 0) if 30 < angle < 150 else (0, 165, 255)
        cv2.putText(image, text, (x_start + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        y_offset += 25
    
    y_offset += 10
    
    # Draw legs section
    cv2.putText(image, "LEG ANGLES:", (x_start, y_offset),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
    y_offset += 25
    
    for joint_name, angle in leg_angles.items():
        text = f"{joint_name}: {angle:.1f}°"
        color = (0, 255, 0) if 30 < angle < 150 else (0, 165, 255)
        cv2.putText(image, text, (x_start + 10, y_offset),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        y_offset += 25


def main():
    """Run angle visualization demo."""
    print("=" * 60)
    print("Joint Angle Visualization Demo")
    print("=" * 60)
    print("\nThis demo shows joint angles calculated in real-time.")
    print("\nControls:")
    print("  - Press 'Q' to quit")
    print("\nStarting...\n")
    
    # Initialize components
    config = Config()
    detector = PoseDetector(config)
    joint_calculator = JointCalculator(use_3d=True)
    
    # Open webcam
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    
    try:
        while cap.isOpened():
            success, image = cap.read()
            if not success:
                continue
            
            # Detect pose
            results = detector.detect(image)
            
            # Draw landmarks
            annotated_image = detector.draw_landmarks(image, results, mirror=True)
            
            # Calculate and display angles
            if results.pose_landmarks:
                landmarks = detector.get_landmarks_array(results, use_world=True)
                
                if landmarks is not None:
                    angles = joint_calculator.calculate_all_angles(landmarks)
                    
                    # Draw angle information
                    draw_angle_info(annotated_image, angles)
                    
                    # Draw status
                    cv2.putText(
                        annotated_image,
                        "Angles Detected!",
                        (10, 70),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 255, 0),
                        2
                    )
            
            # Display
            cv2.imshow('Joint Angle Visualization', annotated_image)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
    
    finally:
        cap.release()
        cv2.destroyAllWindows()
        print("\nDemo complete!")


if __name__ == "__main__":
    main()
