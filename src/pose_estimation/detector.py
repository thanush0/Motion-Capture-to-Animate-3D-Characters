"""
Pose detection module using MediaPipe.
"""

import cv2
import mediapipe as mp
import numpy as np
from typing import Optional, Tuple, List, Dict, Any
import time

from ..utils.config import Config
from ..utils.logger import setup_logger
from .landmarks import PoseLandmark, POSE_CONNECTIONS


class PoseDetector:
    """Real-time pose detection using MediaPipe."""
    
    def __init__(self, config: Optional[Config] = None):
        """
        Initialize pose detector.
        
        Args:
            config: Configuration object
        """
        self.config = config if config else Config()
        self.logger = setup_logger("PoseDetector")
        
        # Initialize MediaPipe
        self.mp_pose = mp.solutions.pose
        self.mp_drawing = mp.solutions.drawing_utils
        self.mp_drawing_styles = mp.solutions.drawing_styles
        
        # Create pose detector
        self.pose = self.mp_pose.Pose(
            model_complexity=self.config.get('pose_detection.model_complexity', 1),
            min_detection_confidence=self.config.get('pose_detection.min_detection_confidence', 0.5),
            min_tracking_confidence=self.config.get('pose_detection.min_tracking_confidence', 0.5),
            smooth_landmarks=self.config.get('pose_detection.smooth_landmarks', True),
            enable_segmentation=self.config.get('pose_detection.enable_segmentation', False),
            static_image_mode=self.config.get('pose_detection.static_image_mode', False)
        )
        
        # Performance tracking
        self.frame_count = 0
        self.fps = 0.0
        self.last_time = time.time()
        
        self.logger.info("Pose detector initialized")
    
    def detect(self, image: np.ndarray) -> Optional[Any]:
        """
        Detect pose in a single image.
        
        Args:
            image: Input image (BGR format)
        
        Returns:
            Pose landmarks or None if no pose detected
        """
        # Convert BGR to RGB
        image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        
        # Process image
        results = self.pose.process(image_rgb)
        
        # Update FPS
        self._update_fps()
        
        return results
    
    def get_landmarks_array(self, results: Any, use_world: bool = True) -> Optional[np.ndarray]:
        """
        Extract landmarks as numpy array.
        
        Args:
            results: MediaPipe results object
            use_world: Use world landmarks (3D) if True, otherwise use image landmarks (2D)
        
        Returns:
            Numpy array of shape (33, 3) or (33, 4) with landmark coordinates
        """
        if not results.pose_landmarks:
            return None
        
        if use_world and results.pose_world_landmarks:
            landmarks = results.pose_world_landmarks.landmark
        else:
            landmarks = results.pose_landmarks.landmark
        
        # Extract coordinates
        landmark_array = []
        for landmark in landmarks:
            if use_world and results.pose_world_landmarks:
                landmark_array.append([landmark.x, landmark.y, landmark.z, landmark.visibility])
            else:
                landmark_array.append([landmark.x, landmark.y, landmark.z, landmark.visibility])
        
        return np.array(landmark_array)
    
    def get_landmark_position(self, results: Any, landmark_idx: int, 
                            use_world: bool = True) -> Optional[np.ndarray]:
        """
        Get position of a specific landmark.
        
        Args:
            results: MediaPipe results object
            landmark_idx: Landmark index
            use_world: Use world coordinates if True
        
        Returns:
            Numpy array [x, y, z] or None if not available
        """
        landmarks_array = self.get_landmarks_array(results, use_world)
        
        if landmarks_array is None or landmark_idx >= len(landmarks_array):
            return None
        
        return landmarks_array[landmark_idx, :3]  # Return x, y, z only
    
    def draw_landmarks(self, image: np.ndarray, results: Any, 
                      mirror: bool = False) -> np.ndarray:
        """
        Draw pose landmarks on image.
        
        Args:
            image: Input image
            results: MediaPipe results object
            mirror: Mirror the output
        
        Returns:
            Image with landmarks drawn
        """
        if mirror:
            image = cv2.flip(image, 1)
        
        if results.pose_landmarks:
            # Draw landmarks
            self.mp_drawing.draw_landmarks(
                image,
                results.pose_landmarks,
                self.mp_pose.POSE_CONNECTIONS,
                landmark_drawing_spec=self.mp_drawing_styles.get_default_pose_landmarks_style()
            )
        
        # Draw FPS
        if self.config.get('visualization.show_fps', True):
            cv2.putText(image, f"FPS: {self.fps:.1f}", (10, 30),
                       cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        
        return image
    
    def process_webcam(self, callback=None) -> None:
        """
        Process webcam feed in real-time.
        
        Args:
            callback: Optional callback function(image, results)
        """
        # Open webcam
        cap = cv2.VideoCapture(self.config.get('camera.device_id', 0))
        
        # Set resolution
        width = self.config.get('camera.resolution.width', 1280)
        height = self.config.get('camera.resolution.height', 720)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        
        self.logger.info(f"Started webcam capture at {width}x{height}")
        
        try:
            while cap.isOpened():
                success, image = cap.read()
                if not success:
                    self.logger.warning("Failed to read from webcam")
                    continue
                
                # Detect pose
                results = self.detect(image)
                
                # Call callback if provided
                if callback:
                    callback(image, results)
                
                # Draw landmarks
                if self.config.get('visualization.enabled', True):
                    mirror = self.config.get('visualization.mirror_display', False)
                    annotated_image = self.draw_landmarks(image, results, mirror)
                    cv2.imshow('Pose Detection', annotated_image)
                
                # Check for exit
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    self.logger.info("User requested exit")
                    break
        
        finally:
            cap.release()
            cv2.destroyAllWindows()
            self.logger.info("Webcam capture stopped")
    
    def process_video(self, video_path: str, callback=None) -> None:
        """
        Process video file.
        
        Args:
            video_path: Path to video file
            callback: Optional callback function(image, results)
        """
        # Open video
        cap = cv2.VideoCapture(video_path)
        
        if not cap.isOpened():
            self.logger.error(f"Failed to open video: {video_path}")
            return
        
        # Get video properties
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        
        self.logger.info(f"Processing video: {video_path}")
        self.logger.info(f"Resolution: {width}x{height}, FPS: {fps}, Frames: {total_frames}")
        
        frame_idx = 0
        
        try:
            while cap.isOpened():
                success, image = cap.read()
                if not success:
                    break
                
                # Detect pose
                results = self.detect(image)
                
                # Call callback if provided
                if callback:
                    callback(image, results, frame_idx)
                
                # Draw landmarks
                if self.config.get('visualization.enabled', True):
                    annotated_image = self.draw_landmarks(image, results)
                    cv2.imshow('Pose Detection', annotated_image)
                
                frame_idx += 1
                
                # Check for exit
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    self.logger.info("User requested exit")
                    break
        
        finally:
            cap.release()
            cv2.destroyAllWindows()
            self.logger.info(f"Processed {frame_idx} frames")
    
    def _update_fps(self) -> None:
        """Update FPS calculation."""
        self.frame_count += 1
        current_time = time.time()
        
        if current_time - self.last_time >= 1.0:
            self.fps = self.frame_count / (current_time - self.last_time)
            self.frame_count = 0
            self.last_time = current_time
    
    def get_fps(self) -> float:
        """Get current FPS."""
        return self.fps
    
    def __del__(self):
        """Cleanup resources."""
        if hasattr(self, 'pose'):
            self.pose.close()
