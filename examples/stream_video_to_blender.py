"""
Stream video file to Blender for real-time character animation.

This script processes a video file and streams the motion data to Blender
as if it were a live capture, allowing you to animate characters with
pre-recorded video.
"""

import cv2
import time
import argparse
from pathlib import Path

from src.pose_estimation.detector import PoseDetector
from src.motion_analysis.joint_calculator import JointCalculator
from src.motion_analysis.smoother import LandmarkSmoother
from src.motion_analysis.retargeting import MotionRetargeting
from src.communication.socket_stream_fixed import MotionDataStreamer
from src.utils.config import Config
from src.utils.logger import setup_logger


def stream_video_to_blender(video_path: str, fps_limit: int = None, loop: bool = False):
    """
    Stream video to Blender for character animation.
    
    Args:
        video_path: Path to video file
        fps_limit: Limit playback FPS (None = use video FPS)
        loop: Loop video continuously
    """
    print("=" * 70)
    print("Video to Blender Streamer")
    print("=" * 70)
    
    # Check if file exists
    if not Path(video_path).exists():
        print(f"Error: Video file not found: {video_path}")
        return
    
    # Initialize logger
    logger = setup_logger("VideoStreamer", level="INFO")
    
    # Load configuration
    config = Config()
    
    # Initialize components
    logger.info("Initializing components...")
    detector = PoseDetector(config)
    calculator = JointCalculator(use_3d=True)
    smoother = LandmarkSmoother(filter_type="one_euro", min_cutoff=1.0, beta=0.007)
    retargeting = MotionRetargeting()
    
    # Initialize streaming
    logger.info("Starting socket server on localhost:9999")
    print("\n🌐 Socket server started on localhost:9999")
    print("📡 Waiting for Blender to connect...")
    print("\n" + "=" * 70)
    
    streamer = MotionDataStreamer(
        mode="server",
        host="localhost",
        port=9999,
        protocol="tcp",
        max_queue_size=30,
        heartbeat_interval=1.0
    )
    streamer.start()
    
    # CRITICAL: Wait for Blender to connect before streaming
    print("\n⏳ Waiting for Blender client to connect (timeout: 30 seconds)...")
    print("   1. Open Blender")
    print("   2. Load: blender/blender_receiver_fixed_v2.py")
    print("   3. Select armature")
    print("   4. Run script (Alt+P)")
    print("   5. Press N → Motion Capture → Start Receiving")
    print()
    
    if not streamer.wait_for_client(timeout=30.0):
        print("\n❌ ERROR: No Blender client connected after 30 seconds")
        print("   Make sure Blender is running and the receiver script is loaded.")
        cap.release()
        streamer.stop()
        return
    
    print("\n✅ CLIENT CONNECTED AND READY!")
    print("=" * 70)
    time.sleep(0.5)  # Brief pause for handshake to complete
    
    # Open video
    cap = cv2.VideoCapture(video_path)
    
    if not cap.isOpened():
        logger.error(f"Failed to open video: {video_path}")
        return
    
    # Get video properties
    video_fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    print("📹 Video Information:")
    print(f"   File: {Path(video_path).name}")
    print(f"   Resolution: {width}x{height}")
    print(f"   FPS: {video_fps:.1f}")
    print(f"   Total Frames: {total_frames}")
    print(f"   Duration: {total_frames/video_fps:.1f}s")
    
    # Determine playback FPS
    playback_fps = fps_limit if fps_limit else video_fps
    frame_delay = 1.0 / playback_fps
    
    print(f"   Playback FPS: {playback_fps:.1f}")
    
    print("\n" + "=" * 70)
    print("🎬 STREAMING TO BLENDER")
    print("=" * 70)
    print("\nControls:")
    print("  - Press 'Q' to quit")
    print("  - Press 'P' to pause/resume")
    print("  - Press 'R' to restart video")
    print("\n▶️  Playing...\n")
    
    frame_count = 0
    start_time = time.time()
    calibrated = False
    paused = False
    
    try:
        while True:
            if not paused:
                success, image = cap.read()
                
                # Handle loop or end
                if not success:
                    if loop:
                        logger.info("Looping video...")
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        frame_count = 0
                        calibrated = False
                        smoother.reset()
                        continue
                    else:
                        logger.info("Video ended")
                        break
                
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
                            logger.info("✓ Calibrated retargeting system")
                            print("✓ Calibration complete!")
                        
                        # Calculate angles
                        angles = calculator.calculate_all_angles(smoothed_landmarks)
                        
                        # Retarget to character
                        retargeted_pose = retargeting.retarget(smoothed_landmarks)
                        
                        # Prepare motion data in compatible format
                        motion_data = {
                            'frame': frame_count,
                            'timestamp': timestamp,
                            'landmarks': {},  # Add landmark data for compatibility
                            'confidence': float(smoothed_landmarks[:, 3].mean()),
                            'joint_angles': angles,
                            'bone_rotations': {k: list(v) for k, v in retargeted_pose.bone_rotations.items()},
                            'bone_quaternions': {k: list(v) for k, v in retargeted_pose.bone_quaternions.items()},
                            'root_position': list(retargeted_pose.root_position),
                            'scale_factor': float(retargeted_pose.scale_factor)
                        }
                        
                        # Add landmark positions for each detected point
                        landmark_names = [
                            'NOSE', 'LEFT_EYE_INNER', 'LEFT_EYE', 'LEFT_EYE_OUTER',
                            'RIGHT_EYE_INNER', 'RIGHT_EYE', 'RIGHT_EYE_OUTER',
                            'LEFT_EAR', 'RIGHT_EAR', 'MOUTH_LEFT', 'MOUTH_RIGHT',
                            'LEFT_SHOULDER', 'RIGHT_SHOULDER', 'LEFT_ELBOW', 'RIGHT_ELBOW',
                            'LEFT_WRIST', 'RIGHT_WRIST', 'LEFT_PINKY', 'RIGHT_PINKY',
                            'LEFT_INDEX', 'RIGHT_INDEX', 'LEFT_THUMB', 'RIGHT_THUMB',
                            'LEFT_HIP', 'RIGHT_HIP', 'LEFT_KNEE', 'RIGHT_KNEE',
                            'LEFT_ANKLE', 'RIGHT_ANKLE', 'LEFT_HEEL', 'RIGHT_HEEL',
                            'LEFT_FOOT_INDEX', 'RIGHT_FOOT_INDEX'
                        ]
                        
                        for i, name in enumerate(landmark_names):
                            if i < len(smoothed_landmarks):
                                motion_data['landmarks'][name] = {
                                    'position': {
                                        'x': float(smoothed_landmarks[i][0]),
                                        'y': float(smoothed_landmarks[i][1]),
                                        'z': float(smoothed_landmarks[i][2])
                                    },
                                    'visibility': float(smoothed_landmarks[i][3])
                                }
                        
                        # Stream to Blender
                        streamer.send_motion_frame(motion_data)
                        
                        # Update display info
                        progress = frame_count / total_frames * 100
                        print(f"\r📡 Frame {frame_count}/{total_frames} ({progress:.1f}%) | "
                              f"FPS: {detector.get_fps():.1f} | Pose: ✓", end='', flush=True)
                
                # Draw landmarks for visualization
                annotated_image = detector.draw_landmarks(image, results, mirror=False)
                
                # Add status overlay
                status_text = f"Frame: {frame_count}/{total_frames}"
                cv2.putText(annotated_image, status_text, (10, 30),
                           cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
                
                if paused:
                    cv2.putText(annotated_image, "PAUSED", (10, 70),
                               cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
                
                # Display
                cv2.imshow('Video Stream to Blender', annotated_image)
                
                frame_count += 1
                
                # Control frame rate
                elapsed = time.time() - start_time - (frame_count * frame_delay)
                if elapsed < 0:
                    time.sleep(abs(elapsed))
            
            else:
                # Paused - just show the current frame
                cv2.imshow('Video Stream to Blender', annotated_image)
            
            # Handle keyboard input
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q') or key == ord('Q'):
                logger.info("User requested exit")
                break
            elif key == ord('p') or key == ord('P'):
                paused = not paused
                print("\n⏸️  Paused" if paused else "\n▶️  Resumed")
            elif key == ord('r') or key == ord('R'):
                logger.info("Restarting video...")
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                frame_count = 0
                calibrated = False
                smoother.reset()
                start_time = time.time()
                print("\n🔄 Restarted")
    
    except KeyboardInterrupt:
        print("\n\n⏹️  Stopped by user")
    
    finally:
        # Cleanup
        cap.release()
        cv2.destroyAllWindows()
        streamer.stop()
        
        elapsed_time = time.time() - start_time
        avg_fps = frame_count / elapsed_time if elapsed_time > 0 else 0
        
        print("\n\n" + "=" * 70)
        print("📊 SESSION SUMMARY")
        print("=" * 70)
        print(f"Frames streamed: {frame_count}")
        print(f"Duration: {elapsed_time:.2f}s")
        print(f"Average FPS: {avg_fps:.2f}")
        print("=" * 70 + "\n")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Stream video file to Blender for character animation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python stream_video_to_blender.py video.mp4
  python stream_video_to_blender.py video.mp4 --fps 30
  python stream_video_to_blender.py video.mp4 --loop
  python stream_video_to_blender.py video.mp4 --fps 30 --loop
        """
    )
    
    parser.add_argument('video', type=str, help='Path to video file')
    parser.add_argument('--fps', type=int, help='Limit playback FPS (default: use video FPS)')
    parser.add_argument('--loop', action='store_true', help='Loop video continuously')
    
    args = parser.parse_args()
    
    stream_video_to_blender(args.video, args.fps, args.loop)


if __name__ == "__main__":
    main()
