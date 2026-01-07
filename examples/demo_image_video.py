"""
Demo script for testing with image or video files.

This allows you to test the motion capture system without a webcam.
"""

import cv2
import sys
import argparse
from pathlib import Path

from src.pose_estimation.detector import PoseDetector
from src.motion_analysis.joint_calculator import JointCalculator
from src.utils.config import Config


def process_image(image_path: str):
    """Process a single image file."""
    print("=" * 60)
    print(f"Processing Image: {Path(image_path).name}")
    print("=" * 60)
    
    # Initialize
    config = Config()
    detector = PoseDetector(config)
    calculator = JointCalculator(use_3d=True)
    
    # Read image
    image = cv2.imread(image_path)
    if image is None:
        print(f"Error: Cannot read image from {image_path}")
        return
    
    print(f"Image size: {image.shape[1]}x{image.shape[0]}")
    print("\nProcessing...")
    
    # Detect pose
    results = detector.detect(image)
    
    # Draw landmarks
    annotated_image = detector.draw_landmarks(image, results, mirror=False)
    
    # Calculate angles if pose detected
    if results.pose_landmarks:
        landmarks = detector.get_landmarks_array(results, use_world=True)
        angles = calculator.calculate_all_angles(landmarks)
        
        print("\n✓ Pose detected successfully!")
        print(f"  Landmarks: {len(landmarks)}")
        print("\nJoint Angles:")
        for joint_name, angle in sorted(angles.items()):
            print(f"  {joint_name:20s}: {angle:6.1f}°")
        
        # Add angle text to image
        y = 30
        for joint_name, angle in list(angles.items())[:8]:  # Show first 8
            text = f"{joint_name}: {angle:.1f}"
            cv2.putText(annotated_image, text, (10, y),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
            y += 25
    else:
        print("\n✗ No pose detected in image")
        print("Tips:")
        print("  - Use image with full body visible")
        print("  - Ensure good lighting")
        print("  - Person should face camera")
    
    # Save result
    output_path = f"output_{Path(image_path).stem}_annotated.jpg"
    cv2.imwrite(output_path, annotated_image)
    print(f"\n✓ Saved annotated image: {output_path}")
    
    # Display
    print("\nDisplaying result (press any key to close)...")
    cv2.imshow('Pose Detection Result', annotated_image)
    cv2.waitKey(0)
    cv2.destroyAllWindows()


def process_video(video_path: str, max_frames: int = None):
    """Process a video file."""
    print("=" * 60)
    print(f"Processing Video: {Path(video_path).name}")
    print("=" * 60)
    
    # Initialize
    config = Config()
    detector = PoseDetector(config)
    calculator = JointCalculator(use_3d=True)
    
    # Open video
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"Error: Cannot open video {video_path}")
        return
    
    # Get video info
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    print(f"Video info:")
    print(f"  Resolution: {width}x{height}")
    print(f"  FPS: {fps:.1f}")
    print(f"  Total frames: {total_frames}")
    print(f"  Duration: {total_frames/fps:.1f}s")
    
    if max_frames:
        print(f"  Processing: First {max_frames} frames")
    
    print("\nProcessing (press 'Q' to quit)...")
    
    frame_count = 0
    poses_detected = 0
    
    # Optional: Create video writer
    output_path = f"output_{Path(video_path).stem}_annotated.mp4"
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
    
    try:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break
            
            # Process frame
            results = detector.detect(frame)
            annotated_frame = detector.draw_landmarks(frame, results, mirror=False)
            
            # Track statistics
            if results.pose_landmarks:
                poses_detected += 1
            
            # Add info overlay
            info_text = f"Frame: {frame_count}/{total_frames} | Poses: {poses_detected}"
            cv2.putText(annotated_frame, info_text, (10, 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)
            
            # Write to output video
            out.write(annotated_frame)
            
            # Display
            cv2.imshow('Video Processing', annotated_frame)
            
            frame_count += 1
            
            # Check for exit
            if cv2.waitKey(1) & 0xFF == ord('q'):
                print("\nStopped by user")
                break
            
            # Limit frames if specified
            if max_frames and frame_count >= max_frames:
                print(f"\nReached frame limit ({max_frames})")
                break
    
    finally:
        cap.release()
        out.release()
        cv2.destroyAllWindows()
    
    # Summary
    print("\n" + "=" * 60)
    print("PROCESSING COMPLETE")
    print("=" * 60)
    print(f"Frames processed: {frame_count}")
    print(f"Poses detected: {poses_detected}")
    print(f"Detection rate: {poses_detected/frame_count*100:.1f}%")
    print(f"\n✓ Saved annotated video: {output_path}")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Test motion capture with image or video files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python demo_image_video.py --image person.jpg
  python demo_image_video.py --video dance.mp4
  python demo_image_video.py --video dance.mp4 --max-frames 100
        """
    )
    
    parser.add_argument('--image', type=str, help='Path to image file')
    parser.add_argument('--video', type=str, help='Path to video file')
    parser.add_argument('--max-frames', type=int, help='Maximum frames to process (video only)')
    
    args = parser.parse_args()
    
    # Check if file specified
    if not args.image and not args.video:
        # Interactive mode
        print("=" * 60)
        print("Image/Video Processing Demo")
        print("=" * 60)
        print("\nSelect input type:")
        print("1. Image file")
        print("2. Video file")
        
        try:
            choice = input("\nEnter choice (1/2): ").strip()
            
            if choice == "1":
                image_path = input("Enter path to image: ").strip().strip('"')
                if image_path and Path(image_path).exists():
                    process_image(image_path)
                else:
                    print("Error: Image file not found")
                    
            elif choice == "2":
                video_path = input("Enter path to video: ").strip().strip('"')
                if video_path and Path(video_path).exists():
                    max_frames_input = input("Max frames to process (or press Enter for all): ").strip()
                    max_frames = int(max_frames_input) if max_frames_input else None
                    process_video(video_path, max_frames)
                else:
                    print("Error: Video file not found")
            else:
                print("Invalid choice")
                
        except KeyboardInterrupt:
            print("\n\nCancelled by user")
            sys.exit(0)
    
    elif args.image:
        if not Path(args.image).exists():
            print(f"Error: Image file not found: {args.image}")
            sys.exit(1)
        process_image(args.image)
    
    elif args.video:
        if not Path(args.video).exists():
            print(f"Error: Video file not found: {args.video}")
            sys.exit(1)
        process_video(args.video, args.max_frames)


if __name__ == "__main__":
    main()
