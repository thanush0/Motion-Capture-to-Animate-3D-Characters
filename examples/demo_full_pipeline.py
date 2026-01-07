"""
Full pipeline demo: Camera -> Pose Detection -> Motion Retargeting -> Streaming

This demonstrates the complete end-to-end workflow.
"""

import cv2
import time
import numpy as np

from src.pose_estimation.detector import PoseDetector
from src.motion_analysis.joint_calculator import JointCalculator
from src.motion_analysis.smoother import LandmarkSmoother
from src.motion_analysis.retargeting import MotionRetargeting
from src.communication.socket_stream import MotionDataStreamer
from src.utils.config import Config
from src.utils.logger import setup_logger


def main():
    """Run full pipeline demo."""
    print("=" * 70)
    print("Full Pipeline Demo: Motion Capture + Retargeting + Streaming")
    print("=" * 70)
    print("\nThis demo shows the complete pipeline:")
    print("  1. Pose detection from webcam")
    print("  2. Joint angle calculation")
    print("  3. Motion smoothing")
    print("  4. Retargeting to 3D character")
    print("  5. Streaming via socket (localhost:9999)")
    print("\nPress 'Q' to quit\n")
    
    # Initialize logger
    logger = setup_logger("FullPipelineDemo", level="INFO")
    
    # Load configuration
    config = Config()
    
    # Initialize components
    logger.info("Initializing components...")
    detector = PoseDetector(config)
    joint_calculator = JointCalculator(use_3d=True)
    smoother = LandmarkSmoother(filter_type="one_euro", min_cutoff=1.0, beta=0.007)
    retargeting = MotionRetargeting()
    
    # Initialize streaming
    logger.info("Starting socket server on localhost:9999")
    print("\nSocket server started on localhost:9999")
    print("You can now run the Blender receiver to see the animation!\n")
    
    streamer = MotionDataStreamer(
        mode="server",
        host="localhost",
        port=9999,
        protocol="tcp"
    )
    streamer.start()
    
    # Open webcam
    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    
    frame_count = 0
    start_time = time.time()
    calibrated = False
    
    try:
        while cap.isOpened():
            success, image = cap.read()
            if not success:
                continue
            
            # Detect pose
            results = detector.detect(image)
            
            if results.pose_landmarks:
                # Get landmarks
                landmarks = detector.get_landmarks_array(results, use_world=True)
                
                if landmarks is not None:
                    # Smooth landmarks
                    timestamp = time.time() - start_time
                    smoothed_landmarks = smoother.smooth(landmarks, timestamp)
                    
                    # Calibrate on first frame
                    if not calibrated:
                        retargeting.calibrate(smoothed_landmarks)
                        calibrated = True
                        logger.info("Calibrated retargeting system")
                        print("✓ Calibration complete!\n")
                    
                    # Calculate joint angles
                    angles = joint_calculator.calculate_all_angles(smoothed_landmarks)
                    
                    # Retarget to character
                    retargeted_pose = retargeting.retarget(smoothed_landmarks)
                    
                    # Prepare motion data
                    motion_data = {
                        'frame_number': frame_count,
                        'timestamp': timestamp,
                        'confidence': float(np.mean(smoothed_landmarks[:, 3])),
                        'joint_angles': angles,
                        'bone_rotations': {k: list(v) for k, v in retargeted_pose.bone_rotations.items()},
                        'bone_quaternions': {k: list(v) for k, v in retargeted_pose.bone_quaternions.items()},
                        'root_position': list(retargeted_pose.root_position),
                        'scale_factor': float(retargeted_pose.scale_factor)
                    }
                    
                    # Stream data
                    streamer.send_motion_frame(motion_data)
                    
                    # Display info on frame
                    cv2.putText(
                        image,
                        f"Streaming to Blender - Frame: {frame_count}",
                        (10, 40),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 255, 0),
                        2
                    )
                    
                    cv2.putText(
                        image,
                        f"Bones: {len(retargeted_pose.bone_rotations)}",
                        (10, 70),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (0, 255, 0),
                        2
                    )
            
            # Draw landmarks
            annotated_image = detector.draw_landmarks(image, results, mirror=True)
            
            # Display
            cv2.imshow('Full Pipeline Demo', annotated_image)
            
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
            
            frame_count += 1
    
    finally:
        # Cleanup
        cap.release()
        cv2.destroyAllWindows()
        streamer.stop()
        
        elapsed_time = time.time() - start_time
        avg_fps = frame_count / elapsed_time if elapsed_time > 0 else 0
        
        print(f"\n{'=' * 70}")
        print(f"Session Summary:")
        print(f"  Frames processed: {frame_count}")
        print(f"  Duration: {elapsed_time:.2f}s")
        print(f"  Average FPS: {avg_fps:.2f}")
        print(f"{'=' * 70}\n")


if __name__ == "__main__":
    main()
