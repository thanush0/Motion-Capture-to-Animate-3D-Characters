"""
Joint angle calculation and bone rotation analysis.
"""

import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, asdict

from ..utils.math_utils import (
    calculate_angle_3d, calculate_angle_2d, 
    calculate_bone_rotation, normalize_vector,
    calculate_quaternion, quaternion_to_euler
)
from ..pose_estimation.landmarks import (
    PoseLandmark, JOINT_ANGLES, BONE_CHAINS
)


@dataclass
class JointRotation:
    """Represents a joint rotation."""
    joint_name: str
    angle_degrees: float
    rotation_axis: Tuple[float, float, float]
    rotation_radians: float
    quaternion: Optional[Tuple[float, float, float, float]] = None
    euler_angles: Optional[Tuple[float, float, float]] = None
    
    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return asdict(self)


@dataclass
class MotionFrame:
    """Represents motion data for a single frame."""
    frame_number: int
    timestamp: float
    joint_rotations: Dict[str, JointRotation]
    landmark_positions: np.ndarray
    confidence: float
    
    def to_dict(self) -> Dict:
        """Convert to dictionary."""
        return {
            'frame_number': self.frame_number,
            'timestamp': self.timestamp,
            'joint_rotations': {k: v.to_dict() for k, v in self.joint_rotations.items()},
            'landmark_positions': self.landmark_positions.tolist(),
            'confidence': self.confidence
        }


class JointCalculator:
    """Calculate joint angles and rotations from pose landmarks."""
    
    def __init__(self, use_3d: bool = True):
        """
        Initialize joint calculator.
        
        Args:
            use_3d: Use 3D coordinates if available
        """
        self.use_3d = use_3d
        self.frame_count = 0
    
    def calculate_all_angles(self, landmarks: np.ndarray) -> Dict[str, float]:
        """
        Calculate all joint angles.
        
        Args:
            landmarks: Landmark positions array (N, 3 or 4)
        
        Returns:
            Dictionary mapping joint names to angles in degrees
        """
        angles = {}
        
        for joint_name, (idx1, idx2, idx3) in JOINT_ANGLES.items():
            try:
                angle = self.calculate_joint_angle(
                    landmarks[idx1, :3],
                    landmarks[idx2, :3],
                    landmarks[idx3, :3]
                )
                angles[joint_name] = angle
            except (IndexError, ValueError) as e:
                angles[joint_name] = 0.0
        
        return angles
    
    def calculate_joint_angle(self, point1: np.ndarray, 
                             point2: np.ndarray, 
                             point3: np.ndarray) -> float:
        """
        Calculate angle at point2 formed by three points.
        
        Args:
            point1: First point
            point2: Vertex point
            point3: Third point
        
        Returns:
            Angle in degrees
        """
        if self.use_3d and len(point1) >= 3:
            return calculate_angle_3d(point1, point2, point3)
        else:
            return calculate_angle_2d(point1[:2], point2[:2], point3[:2])
    
    def calculate_bone_rotations(self, landmarks: np.ndarray) -> Dict[str, JointRotation]:
        """
        Calculate bone rotations for all bone chains.
        
        Args:
            landmarks: Landmark positions array
        
        Returns:
            Dictionary of joint rotations
        """
        rotations = {}
        
        # Calculate rotations for each bone chain
        for chain_name, chain_landmarks in BONE_CHAINS.items():
            chain_rotations = self._calculate_chain_rotations(
                landmarks, chain_landmarks, chain_name
            )
            rotations.update(chain_rotations)
        
        # Calculate additional joint rotations
        angle_rotations = self._calculate_angle_based_rotations(landmarks)
        rotations.update(angle_rotations)
        
        return rotations
    
    def _calculate_chain_rotations(self, landmarks: np.ndarray,
                                   chain: List[int],
                                   chain_name: str) -> Dict[str, JointRotation]:
        """Calculate rotations for a bone chain."""
        rotations = {}
        
        for i in range(len(chain) - 1):
            parent_idx = chain[i]
            child_idx = chain[i + 1]
            
            # Skip if landmarks not available
            if parent_idx >= len(landmarks) or child_idx >= len(landmarks):
                continue
            
            parent_pos = landmarks[parent_idx, :3]
            child_pos = landmarks[child_idx, :3]
            
            # Calculate bone rotation
            rotation_axis, rotation_angle = calculate_bone_rotation(parent_pos, child_pos)
            
            # Calculate quaternion
            quat = calculate_quaternion(rotation_axis, rotation_angle)
            
            # Calculate Euler angles
            euler = quaternion_to_euler(quat)
            
            # Create joint rotation object
            bone_name = f"{chain_name}_{i}"
            rotation = JointRotation(
                joint_name=bone_name,
                angle_degrees=np.degrees(rotation_angle),
                rotation_axis=tuple(rotation_axis),
                rotation_radians=rotation_angle,
                quaternion=tuple(quat),
                euler_angles=euler
            )
            
            rotations[bone_name] = rotation
        
        return rotations
    
    def _calculate_angle_based_rotations(self, landmarks: np.ndarray) -> Dict[str, JointRotation]:
        """Calculate rotations based on joint angles."""
        rotations = {}
        angles = self.calculate_all_angles(landmarks)
        
        for joint_name, angle in angles.items():
            # Determine rotation axis based on joint
            axis = self._get_rotation_axis(joint_name)
            
            # Convert angle to radians
            angle_rad = np.radians(angle)
            
            # Calculate quaternion
            quat = calculate_quaternion(axis, angle_rad)
            
            # Calculate Euler angles
            euler = quaternion_to_euler(quat)
            
            rotation = JointRotation(
                joint_name=joint_name,
                angle_degrees=angle,
                rotation_axis=tuple(axis),
                rotation_radians=angle_rad,
                quaternion=tuple(quat),
                euler_angles=euler
            )
            
            rotations[joint_name] = rotation
        
        return rotations
    
    def _get_rotation_axis(self, joint_name: str) -> np.ndarray:
        """Get default rotation axis for a joint."""
        # Map joint names to rotation axes
        axis_map = {
            'elbow': np.array([0, 0, 1]),  # Z-axis (twist)
            'knee': np.array([1, 0, 0]),   # X-axis (bend)
            'shoulder': np.array([0, 1, 0]), # Y-axis
            'hip': np.array([1, 0, 0]),     # X-axis
        }
        
        # Find matching axis
        for key, axis in axis_map.items():
            if key in joint_name.lower():
                return axis
        
        # Default to Y-axis
        return np.array([0, 1, 0])
    
    def calculate_body_orientation(self, landmarks: np.ndarray) -> Dict[str, Any]:
        """
        Calculate overall body orientation.
        
        Args:
            landmarks: Landmark positions array
        
        Returns:
            Dictionary with body orientation information
        """
        # Calculate center of mass (approximate)
        left_hip = landmarks[int(PoseLandmark.LEFT_HIP), :3]
        right_hip = landmarks[int(PoseLandmark.RIGHT_HIP), :3]
        left_shoulder = landmarks[int(PoseLandmark.LEFT_SHOULDER), :3]
        right_shoulder = landmarks[int(PoseLandmark.RIGHT_SHOULDER), :3]
        
        center_hips = (left_hip + right_hip) / 2
        center_shoulders = (left_shoulder + right_shoulder) / 2
        
        # Body forward direction (perpendicular to shoulder line)
        shoulder_vec = right_shoulder - left_shoulder
        up_vec = center_shoulders - center_hips
        
        # Calculate forward vector (cross product)
        forward_vec = normalize_vector(np.cross(shoulder_vec, up_vec))
        
        # Calculate body angles
        yaw = np.degrees(np.arctan2(forward_vec[0], forward_vec[2]))
        pitch = np.degrees(np.arcsin(forward_vec[1]))
        
        # Calculate hip-shoulder distance (body lean)
        body_lean = np.linalg.norm(center_shoulders - center_hips)
        
        return {
            'center_of_mass': center_hips.tolist(),
            'forward_direction': forward_vec.tolist(),
            'yaw': yaw,
            'pitch': pitch,
            'body_lean': body_lean,
            'shoulder_width': np.linalg.norm(shoulder_vec),
            'torso_height': np.linalg.norm(up_vec)
        }
    
    def create_motion_frame(self, landmarks: np.ndarray, 
                           frame_number: int,
                           timestamp: float,
                           confidence: float = 1.0) -> MotionFrame:
        """
        Create a complete motion frame with all calculated data.
        
        Args:
            landmarks: Landmark positions
            frame_number: Frame number
            timestamp: Timestamp in seconds
            confidence: Detection confidence
        
        Returns:
            MotionFrame object
        """
        joint_rotations = self.calculate_bone_rotations(landmarks)
        
        motion_frame = MotionFrame(
            frame_number=frame_number,
            timestamp=timestamp,
            joint_rotations=joint_rotations,
            landmark_positions=landmarks,
            confidence=confidence
        )
        
        self.frame_count += 1
        
        return motion_frame
    
    def calculate_velocity(self, current_landmarks: np.ndarray,
                          previous_landmarks: np.ndarray,
                          delta_time: float) -> np.ndarray:
        """
        Calculate landmark velocities.
        
        Args:
            current_landmarks: Current frame landmarks
            previous_landmarks: Previous frame landmarks
            delta_time: Time difference in seconds
        
        Returns:
            Velocity array (N, 3)
        """
        if delta_time <= 0:
            return np.zeros_like(current_landmarks[:, :3])
        
        displacement = current_landmarks[:, :3] - previous_landmarks[:, :3]
        velocity = displacement / delta_time
        
        return velocity
    
    def calculate_acceleration(self, current_velocity: np.ndarray,
                              previous_velocity: np.ndarray,
                              delta_time: float) -> np.ndarray:
        """
        Calculate landmark accelerations.
        
        Args:
            current_velocity: Current velocity
            previous_velocity: Previous velocity
            delta_time: Time difference in seconds
        
        Returns:
            Acceleration array (N, 3)
        """
        if delta_time <= 0:
            return np.zeros_like(current_velocity)
        
        velocity_change = current_velocity - previous_velocity
        acceleration = velocity_change / delta_time
        
        return acceleration
