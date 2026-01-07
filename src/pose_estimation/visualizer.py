"""
Visualization utilities for pose detection.
"""

import cv2
import numpy as np
from typing import Optional, List, Tuple, Dict, Any

from .landmarks import PoseLandmark, POSE_CONNECTIONS, get_landmark_name


class PoseVisualizer:
    """Advanced visualization for pose detection."""
    
    def __init__(self, show_angles: bool = False, show_3d: bool = False):
        """
        Initialize visualizer.
        
        Args:
            show_angles: Show joint angles
            show_3d: Show 3D visualization
        """
        self.show_angles = show_angles
        self.show_3d = show_3d
        
        # Colors (BGR format)
        self.colors = {
            'landmarks': (0, 255, 0),      # Green
            'connections': (255, 255, 255), # White
            'left_side': (0, 255, 255),     # Yellow
            'right_side': (255, 0, 255),    # Magenta
            'angles': (0, 0, 255),          # Red
            'text': (255, 255, 255),        # White
        }
    
    def draw_landmarks_custom(self, image: np.ndarray, 
                            landmarks_array: np.ndarray,
                            connections: Optional[List[Tuple[int, int]]] = None,
                            angles: Optional[Dict[str, float]] = None) -> np.ndarray:
        """
        Draw landmarks with custom styling.
        
        Args:
            image: Input image
            landmarks_array: Numpy array of landmarks (N, 3 or 4)
            connections: List of connection pairs
            angles: Dictionary of joint angles
        
        Returns:
            Annotated image
        """
        height, width = image.shape[:2]
        annotated = image.copy()
        
        # Draw connections
        if connections is None:
            connections = POSE_CONNECTIONS
        
        for start_idx, end_idx in connections:
            if start_idx >= len(landmarks_array) or end_idx >= len(landmarks_array):
                continue
            
            start_landmark = landmarks_array[start_idx]
            end_landmark = landmarks_array[end_idx]
            
            # Check visibility
            if len(start_landmark) > 3 and start_landmark[3] < 0.5:
                continue
            if len(end_landmark) > 3 and end_landmark[3] < 0.5:
                continue
            
            # Convert normalized coordinates to pixel coordinates
            start_pos = (int(start_landmark[0] * width), int(start_landmark[1] * height))
            end_pos = (int(end_landmark[0] * width), int(end_landmark[1] * height))
            
            # Determine color based on side
            if self._is_left_landmark(start_idx):
                color = self.colors['left_side']
            elif self._is_right_landmark(start_idx):
                color = self.colors['right_side']
            else:
                color = self.colors['connections']
            
            cv2.line(annotated, start_pos, end_pos, color, 2)
        
        # Draw landmarks
        for idx, landmark in enumerate(landmarks_array):
            # Check visibility
            if len(landmark) > 3 and landmark[3] < 0.5:
                continue
            
            # Convert to pixel coordinates
            pos = (int(landmark[0] * width), int(landmark[1] * height))
            
            # Determine color and size
            if self._is_left_landmark(idx):
                color = self.colors['left_side']
            elif self._is_right_landmark(idx):
                color = self.colors['right_side']
            else:
                color = self.colors['landmarks']
            
            cv2.circle(annotated, pos, 5, color, -1)
            cv2.circle(annotated, pos, 6, (0, 0, 0), 1)
        
        # Draw angles if provided
        if self.show_angles and angles:
            self._draw_angles(annotated, landmarks_array, angles, width, height)
        
        return annotated
    
    def _draw_angles(self, image: np.ndarray, landmarks_array: np.ndarray,
                    angles: Dict[str, float], width: int, height: int) -> None:
        """Draw joint angles on image."""
        y_offset = 30
        
        for joint_name, angle in angles.items():
            text = f"{joint_name}: {angle:.1f}°"
            cv2.putText(image, text, (width - 250, y_offset),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.colors['angles'], 1)
            y_offset += 25
    
    def _is_left_landmark(self, idx: int) -> bool:
        """Check if landmark is on left side."""
        name = get_landmark_name(idx)
        return 'LEFT' in name
    
    def _is_right_landmark(self, idx: int) -> bool:
        """Check if landmark is on right side."""
        name = get_landmark_name(idx)
        return 'RIGHT' in name
    
    def draw_skeleton_3d(self, landmarks_array: np.ndarray, 
                        size: Tuple[int, int] = (800, 800)) -> np.ndarray:
        """
        Draw 3D skeleton view (top-down and side views).
        
        Args:
            landmarks_array: World landmarks array (N, 3)
            size: Output image size
        
        Returns:
            3D visualization image
        """
        width, height = size
        canvas = np.zeros((height, width, 3), dtype=np.uint8)
        
        # Split canvas into two views
        half_width = width // 2
        
        # Top view (X-Z plane)
        self._draw_projection(canvas, landmarks_array, 
                            (0, half_width, 0, height),
                            axes=(0, 2), title="Top View (X-Z)")
        
        # Side view (Y-Z plane)
        self._draw_projection(canvas, landmarks_array,
                            (half_width, width, 0, height),
                            axes=(1, 2), title="Side View (Y-Z)")
        
        return canvas
    
    def _draw_projection(self, canvas: np.ndarray, landmarks: np.ndarray,
                        region: Tuple[int, int, int, int],
                        axes: Tuple[int, int], title: str) -> None:
        """Draw 2D projection of 3D landmarks."""
        x_start, x_end, y_start, y_end = region
        width = x_end - x_start
        height = y_end - y_start
        
        # Extract relevant axes
        ax1, ax2 = axes
        points_2d = landmarks[:, [ax1, ax2]]
        
        # Normalize to canvas region
        min_vals = points_2d.min(axis=0)
        max_vals = points_2d.max(axis=0)
        range_vals = max_vals - min_vals
        
        if range_vals[0] > 0 and range_vals[1] > 0:
            normalized = (points_2d - min_vals) / range_vals
            pixel_coords = normalized * np.array([width * 0.8, height * 0.8])
            pixel_coords += np.array([x_start + width * 0.1, y_start + height * 0.1])
            pixel_coords = pixel_coords.astype(int)
            
            # Draw connections
            for start_idx, end_idx in POSE_CONNECTIONS:
                if start_idx < len(pixel_coords) and end_idx < len(pixel_coords):
                    cv2.line(canvas, 
                            tuple(pixel_coords[start_idx]),
                            tuple(pixel_coords[end_idx]),
                            self.colors['connections'], 1)
            
            # Draw landmarks
            for point in pixel_coords:
                cv2.circle(canvas, tuple(point), 3, self.colors['landmarks'], -1)
        
        # Draw title
        cv2.putText(canvas, title, (x_start + 10, y_start + 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, self.colors['text'], 2)
    
    def create_info_panel(self, info: Dict[str, Any], 
                         size: Tuple[int, int] = (400, 600)) -> np.ndarray:
        """
        Create information panel with stats.
        
        Args:
            info: Dictionary of information to display
            size: Panel size
        
        Returns:
            Info panel image
        """
        width, height = size
        panel = np.zeros((height, width, 3), dtype=np.uint8)
        
        # Title
        cv2.putText(panel, "Motion Capture Info", (10, 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, self.colors['text'], 2)
        
        # Draw separator
        cv2.line(panel, (10, 40), (width - 10, 40), self.colors['text'], 1)
        
        # Display information
        y_pos = 70
        for key, value in info.items():
            text = f"{key}: {value}"
            cv2.putText(panel, text, (10, y_pos),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.colors['text'], 1)
            y_pos += 30
        
        return panel
