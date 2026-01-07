"""
Main application entry point for Human Motion Capture System.

Usage:
    python main.py --mode live                    # Live webcam mode
    python main.py --mode video --input video.mp4 # Video file mode
    python main.py --mode live --stream socket    # With socket streaming
"""

import argparse
import sys
import time
import numpy as np
from pathlib import Path

from src.utils.config import Config, ensure_directories
from src.utils.logger import setup_logger, PerformanceLogger
from src.pose_estimation.detector import PoseDetector
from src.motion_analysis.joint_calculator import JointCalculator
from src.motion_analysis.smoother import LandmarkSmoother
from src.motion_analysis.retargeting import MotionRetargeting
from src.communication.socket_stream import MotionDataStreamer
from src.communication.osc_stream import OSCStreamer
from src.communication.file_writer import MotionWriter


class MotionCaptureApp:
    """Main application for motion capture system."""
    
    def __init__(self, config_path: str = "config.yaml"):
        """
        Initialize motion capture application.
        
        Args:
            config_path: Path to configuration file
        """
        # Load configuration
        self.config = Config(config_path)
        
        # Set up logging
        self.logger = setup_logger(
            "MotionCapture",
            log_file=self.config.get('debug.log_file'),
            level=self.config.get('debug.log_level', 'INFO')
        )
        self.perf_logger = PerformanceLogger(self.logger)
        
        # Initialize components
        self.logger.info("Initializing motion capture system...")
        
        self.detector = PoseDetector(self.config)
        self.joint_calculator = JointCalculator(
            use_3d=self.config.get('motion_analysis.angles.use_3d', True)
        )
        
        # Initialize smoother
        smoothing_config = self.config.get('motion_analysis.smoothing', {})
        if smoothing_config.get('enabled', True):
            self.smoother = LandmarkSmoother(
                filter_type=smoothing_config.get('type', 'one_euro'),
                min_cutoff=smoothing_config.get('min_cutoff', 1.0),
                beta=smoothing_config.get('beta', 0.007)
            )
        else:
            self.smoother = None
        
        # Initialize retargeting
        self.retargeting = MotionRetargeting()
        
        # Initialize communication
        self.streamer = None
        self.writer = None
        
        # State
        self.frame_count = 0
        self.start_time = None
        self.calibrated = False
        
        self.logger.info("Motion capture system initialized")
    
    def setup_streaming(self, mode: str = "socket") -> None:
        """
        Set up data streaming.
        
        Args:
            mode: Streaming mode ('socket', 'osc', 'file', 'none')
        """
        if mode == "socket":
            socket_config = self.config.get('communication.socket', {})
            self.streamer = MotionDataStreamer(
                mode="server",
                host=socket_config.get('host', 'localhost'),
                port=socket_config.get('port', 9999),
                protocol=socket_config.get('protocol', 'tcp')
            )
            self.streamer.start()
            self.logger.info("Socket streaming enabled")
        
        elif mode == "osc":
            osc_config = self.config.get('communication.osc', {})
            self.streamer = OSCStreamer(
                host=osc_config.get('host', 'localhost'),
                port=osc_config.get('port', 8000)
            )
            self.logger.info("OSC streaming enabled")
        
        elif mode == "file":
            file_config = self.config.get('communication.file', {})
            self.writer = MotionWriter(
                output_dir=file_config.get('output_dir', 'output'),
                format=file_config.get('format', 'json')
            )
            self.logger.info("File output enabled")
    
    def process_frame(self, image: np.ndarray, frame_idx: int = 0) -> dict:
        """
        Process a single frame.
        
        Args:
            image: Input image
            frame_idx: Frame index
        
        Returns:
            Motion data dictionary
        """
        start_time = time.time()
        
        # Detect pose
        results = self.detector.detect(image)
        
        if not results.pose_landmarks:
            self.logger.debug(f"Frame {frame_idx}: No pose detected")
            return None
        
        # Get landmarks
        landmarks = self.detector.get_landmarks_array(results, use_world=True)
        
        if landmarks is None:
            return None
        
        # Apply smoothing
        if self.smoother:
            timestamp = time.time() - self.start_time if self.start_time else 0
            landmarks = self.smoother.smooth(landmarks, timestamp)
        
        # Calibrate on first valid frame
        if not self.calibrated and self.frame_count == 0:
            self.retargeting.calibrate(landmarks)
            self.calibrated = True
            self.logger.info("Calibrated retargeting system")
        
        # Calculate joint angles
        angles = self.joint_calculator.calculate_all_angles(landmarks)
        
        # Create motion frame
        timestamp = time.time() - self.start_time if self.start_time else 0
        motion_frame = self.joint_calculator.create_motion_frame(
            landmarks, frame_idx, timestamp
        )
        
        # Retarget to 3D character
        retargeted_pose = self.retargeting.retarget(landmarks)
        
        # Build data package
        motion_data = {
            'frame_number': frame_idx,
            'timestamp': timestamp,
            'confidence': np.mean(landmarks[:, 3]) if landmarks.shape[1] > 3 else 1.0,
            'landmark_positions': landmarks[:, :3].tolist(),
            'joint_angles': angles,
            'bone_rotations': retargeted_pose.bone_rotations,
            'bone_quaternions': retargeted_pose.bone_quaternions,
            'root_position': retargeted_pose.root_position,
            'scale_factor': retargeted_pose.scale_factor
        }
        
        # Log performance
        process_time = (time.time() - start_time) * 1000
        self.perf_logger.log_processing_time("frame", process_time)
        self.perf_logger.log_fps(self.detector.get_fps())
        
        self.frame_count += 1
        
        return motion_data
    
    def run_webcam(self, stream_mode: str = "none") -> None:
        """
        Run motion capture on webcam feed.
        
        Args:
            stream_mode: Data streaming mode
        """
        self.logger.info("Starting webcam motion capture")
        self.start_time = time.time()
        
        # Setup streaming
        self.setup_streaming(stream_mode)
        
        # Define callback for frame processing
        def frame_callback(image, results):
            motion_data = self.process_frame(image, self.frame_count)
            
            if motion_data:
                # Stream data
                if self.streamer and hasattr(self.streamer, 'send_motion_frame'):
                    self.streamer.send_motion_frame(motion_data)
                elif self.streamer and hasattr(self.streamer, 'send_pose_data'):
                    self.streamer.send_pose_data("/pose", motion_data)
                
                # Write to file
                if self.writer:
                    self.writer.write_frame(motion_data)
        
        # Process webcam
        try:
            self.detector.process_webcam(callback=frame_callback)
        finally:
            self._cleanup()
    
    def run_video(self, video_path: str, stream_mode: str = "none") -> None:
        """
        Run motion capture on video file.
        
        Args:
            video_path: Path to video file
            stream_mode: Data streaming mode
        """
        self.logger.info(f"Starting video motion capture: {video_path}")
        self.start_time = time.time()
        
        # Setup streaming
        self.setup_streaming(stream_mode)
        
        # Define callback for frame processing
        def frame_callback(image, results, frame_idx):
            motion_data = self.process_frame(image, frame_idx)
            
            if motion_data:
                # Stream data
                if self.streamer and hasattr(self.streamer, 'send_motion_frame'):
                    self.streamer.send_motion_frame(motion_data)
                elif self.streamer and hasattr(self.streamer, 'send_pose_data'):
                    self.streamer.send_pose_data("/pose", motion_data)
                
                # Write to file
                if self.writer:
                    self.writer.write_frame(motion_data)
        
        # Process video
        try:
            self.detector.process_video(video_path, callback=frame_callback)
        finally:
            self._cleanup()
    
    def _cleanup(self) -> None:
        """Clean up resources."""
        # Save file output
        if self.writer:
            output_path = self.writer.save()
            self.logger.info(f"Motion data saved to: {output_path}")
        
        # Stop streaming
        if self.streamer:
            self.streamer.stop()
        
        # Log final statistics
        total_time = time.time() - self.start_time if self.start_time else 0
        avg_fps = self.frame_count / total_time if total_time > 0 else 0
        
        self.logger.info(f"Session complete: {self.frame_count} frames in {total_time:.2f}s (avg {avg_fps:.2f} FPS)")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Human Motion Driven 3D Model Control System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py --mode live
  python main.py --mode live --stream socket
  python main.py --mode video --input dance.mp4 --stream file
  python main.py --mode video --input video.mp4 --config custom_config.yaml
        """
    )
    
    parser.add_argument(
        '--mode',
        type=str,
        choices=['live', 'video'],
        default='live',
        help='Capture mode: live webcam or video file'
    )
    
    parser.add_argument(
        '--input',
        type=str,
        help='Input video file path (required for video mode)'
    )
    
    parser.add_argument(
        '--stream',
        type=str,
        choices=['socket', 'osc', 'file', 'none'],
        default='none',
        help='Data streaming mode'
    )
    
    parser.add_argument(
        '--config',
        type=str,
        default='config.yaml',
        help='Configuration file path'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        help='Output directory for saved data'
    )
    
    args = parser.parse_args()
    
    # Validate arguments
    if args.mode == 'video' and not args.input:
        parser.error("--input is required for video mode")
    
    if args.mode == 'video' and not Path(args.input).exists():
        parser.error(f"Video file not found: {args.input}")
    
    # Ensure directories exist
    ensure_directories()
    
    # Create application
    try:
        app = MotionCaptureApp(args.config)
        
        # Override output directory if specified
        if args.output:
            app.config.set('communication.file.output_dir', args.output)
        
        # Run application
        if args.mode == 'live':
            app.run_webcam(stream_mode=args.stream)
        elif args.mode == 'video':
            app.run_video(args.input, stream_mode=args.stream)
    
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(0)
    
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
