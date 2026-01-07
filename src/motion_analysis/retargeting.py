"""
Motion retargeting module to map human motion to 3D character rigs.
"""

import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass

from ..utils.math_utils import (
    normalize_vector, calculate_quaternion, quaternion_to_euler,
    calculate_bone_rotation, slerp
)
from ..pose_estimation.landmarks import PoseLandmark


@dataclass
class BoneMapping:
    """Maps human joint to character bone."""
    bone_name: str
    source_landmarks: List[int]  # Landmark indices to use
    parent_bone: Optional[str] = None
    rotation_offset: Tuple[float, float, float] = (0, 0, 0)  # Euler offset
    scale: float = 1.0


@dataclass
class RetargetedPose:
    """Retargeted pose data for a 3D character."""
    bone_rotations: Dict[str, Tuple[float, float, float]]  # Bone name -> Euler angles
    bone_quaternions: Dict[str, Tuple[float, float, float, float]]  # Bone name -> Quaternion
    root_position: Tuple[float, float, float]
    scale_factor: float


class MotionRetargeting:
    """Retarget human motion to 3D character rig."""
    
    def __init__(self, bone_mapping: Optional[Dict[str, BoneMapping]] = None):
        """
        Initialize motion retargeting.
        
        Args:
            bone_mapping: Custom bone mapping (uses default if None)
        """
        self.bone_mapping = bone_mapping if bone_mapping else self._create_default_mapping()
        self.reference_pose = None
        self.scale_factor = 1.0
    
    def _create_default_mapping(self) -> Dict[str, BoneMapping]:
        """Create default bone mapping for humanoid rig."""
        mapping = {
            # Root / Hips
            'hips': BoneMapping(
                bone_name='hips',
                source_landmarks=[int(PoseLandmark.LEFT_HIP), int(PoseLandmark.RIGHT_HIP)],
                parent_bone=None
            ),
            
            # Spine
            'spine': BoneMapping(
                bone_name='spine',
                source_landmarks=[int(PoseLandmark.LEFT_HIP), int(PoseLandmark.RIGHT_HIP),
                                int(PoseLandmark.LEFT_SHOULDER), int(PoseLandmark.RIGHT_SHOULDER)],
                parent_bone='hips'
            ),
            
            'chest': BoneMapping(
                bone_name='chest',
                source_landmarks=[int(PoseLandmark.LEFT_SHOULDER), int(PoseLandmark.RIGHT_SHOULDER)],
                parent_bone='spine'
            ),
            
            'neck': BoneMapping(
                bone_name='neck',
                source_landmarks=[int(PoseLandmark.LEFT_SHOULDER), int(PoseLandmark.RIGHT_SHOULDER),
                                int(PoseLandmark.NOSE)],
                parent_bone='chest'
            ),
            
            'head': BoneMapping(
                bone_name='head',
                source_landmarks=[int(PoseLandmark.NOSE), int(PoseLandmark.LEFT_EAR), 
                                int(PoseLandmark.RIGHT_EAR)],
                parent_bone='neck'
            ),
            
            # Left Arm
            'left_shoulder': BoneMapping(
                bone_name='left_shoulder',
                source_landmarks=[int(PoseLandmark.LEFT_SHOULDER), int(PoseLandmark.LEFT_ELBOW)],
                parent_bone='chest',
                rotation_offset=(0, 0, 90)
            ),
            
            'left_upper_arm': BoneMapping(
                bone_name='left_upper_arm',
                source_landmarks=[int(PoseLandmark.LEFT_SHOULDER), int(PoseLandmark.LEFT_ELBOW)],
                parent_bone='left_shoulder'
            ),
            
            'left_forearm': BoneMapping(
                bone_name='left_forearm',
                source_landmarks=[int(PoseLandmark.LEFT_ELBOW), int(PoseLandmark.LEFT_WRIST)],
                parent_bone='left_upper_arm'
            ),
            
            'left_hand': BoneMapping(
                bone_name='left_hand',
                source_landmarks=[int(PoseLandmark.LEFT_WRIST), int(PoseLandmark.LEFT_INDEX)],
                parent_bone='left_forearm'
            ),
            
            # Right Arm
            'right_shoulder': BoneMapping(
                bone_name='right_shoulder',
                source_landmarks=[int(PoseLandmark.RIGHT_SHOULDER), int(PoseLandmark.RIGHT_ELBOW)],
                parent_bone='chest',
                rotation_offset=(0, 0, -90)
            ),
            
            'right_upper_arm': BoneMapping(
                bone_name='right_upper_arm',
                source_landmarks=[int(PoseLandmark.RIGHT_SHOULDER), int(PoseLandmark.RIGHT_ELBOW)],
                parent_bone='right_shoulder'
            ),
            
            'right_forearm': BoneMapping(
                bone_name='right_forearm',
                source_landmarks=[int(PoseLandmark.RIGHT_ELBOW), int(PoseLandmark.RIGHT_WRIST)],
                parent_bone='right_upper_arm'
            ),
            
            'right_hand': BoneMapping(
                bone_name='right_hand',
                source_landmarks=[int(PoseLandmark.RIGHT_WRIST), int(PoseLandmark.RIGHT_INDEX)],
                parent_bone='right_forearm'
            ),
            
            # Left Leg
            'left_upper_leg': BoneMapping(
                bone_name='left_upper_leg',
                source_landmarks=[int(PoseLandmark.LEFT_HIP), int(PoseLandmark.LEFT_KNEE)],
                parent_bone='hips',
                rotation_offset=(0, 0, -90)
            ),
            
            'left_lower_leg': BoneMapping(
                bone_name='left_lower_leg',
                source_landmarks=[int(PoseLandmark.LEFT_KNEE), int(PoseLandmark.LEFT_ANKLE)],
                parent_bone='left_upper_leg'
            ),
            
            'left_foot': BoneMapping(
                bone_name='left_foot',
                source_landmarks=[int(PoseLandmark.LEFT_ANKLE), int(PoseLandmark.LEFT_FOOT_INDEX)],
                parent_bone='left_lower_leg'
            ),
            
            # Right Leg
            'right_upper_leg': BoneMapping(
                bone_name='right_upper_leg',
                source_landmarks=[int(PoseLandmark.RIGHT_HIP), int(PoseLandmark.RIGHT_KNEE)],
                parent_bone='hips',
                rotation_offset=(0, 0, 90)
            ),
            
            'right_lower_leg': BoneMapping(
                bone_name='right_lower_leg',
                source_landmarks=[int(PoseLandmark.RIGHT_KNEE), int(PoseLandmark.RIGHT_ANKLE)],
                parent_bone='right_upper_leg'
            ),
            
            'right_foot': BoneMapping(
                bone_name='right_foot',
                source_landmarks=[int(PoseLandmark.RIGHT_ANKLE), int(PoseLandmark.RIGHT_FOOT_INDEX)],
                parent_bone='right_lower_leg'
            ),
        }
        
        return mapping
    
    def calibrate(self, landmarks: np.ndarray) -> None:
        """
        Calibrate retargeting using a reference pose (T-pose or A-pose).
        
        Args:
            landmarks: Reference pose landmarks
        """
        self.reference_pose = landmarks.copy()
        
        # Calculate scale factor from reference pose
        self.scale_factor = self._calculate_scale_factor(landmarks)
    
    def _calculate_scale_factor(self, landmarks: np.ndarray) -> float:
        """Calculate overall scale factor from body proportions."""
        # Calculate body height (hip to head)
        left_hip = landmarks[int(PoseLandmark.LEFT_HIP), :3]
        right_hip = landmarks[int(PoseLandmark.RIGHT_HIP), :3]
        nose = landmarks[int(PoseLandmark.NOSE), :3]
        
        hip_center = (left_hip + right_hip) / 2
        body_height = np.linalg.norm(nose - hip_center)
        
        return body_height
    
    def retarget(self, landmarks: np.ndarray) -> RetargetedPose:
        """
        Retarget pose landmarks to character rig.
        
        Args:
            landmarks: Current pose landmarks
        
        Returns:
            RetargetedPose with bone rotations
        """
        bone_rotations = {}
        bone_quaternions = {}
        
        # Calculate root position
        root_position = self._calculate_root_position(landmarks)
        
        # Process each bone in the mapping
        for bone_key, bone_map in self.bone_mapping.items():
            try:
                # Get landmark positions
                positions = [landmarks[idx, :3] for idx in bone_map.source_landmarks]
                
                # Calculate bone rotation
                rotation = self._calculate_bone_rotation(positions, bone_map)
                
                # Apply rotation offset
                rotation_with_offset = self._apply_rotation_offset(
                    rotation, bone_map.rotation_offset
                )
                
                # Convert to quaternion
                quaternion = self._euler_to_quaternion(rotation_with_offset)
                
                bone_rotations[bone_map.bone_name] = rotation_with_offset
                bone_quaternions[bone_map.bone_name] = quaternion
            
            except (IndexError, ValueError) as e:
                # Use default rotation if calculation fails
                bone_rotations[bone_map.bone_name] = (0, 0, 0)
                bone_quaternions[bone_map.bone_name] = (1, 0, 0, 0)
        
        return RetargetedPose(
            bone_rotations=bone_rotations,
            bone_quaternions=bone_quaternions,
            root_position=root_position,
            scale_factor=self.scale_factor
        )
    
    def _calculate_root_position(self, landmarks: np.ndarray) -> Tuple[float, float, float]:
        """Calculate root (hip) position."""
        left_hip = landmarks[int(PoseLandmark.LEFT_HIP), :3]
        right_hip = landmarks[int(PoseLandmark.RIGHT_HIP), :3]
        
        hip_center = (left_hip + right_hip) / 2
        return tuple(hip_center)
    
    def _calculate_bone_rotation(self, positions: List[np.ndarray], 
                                 bone_map: BoneMapping) -> Tuple[float, float, float]:
        """Calculate bone rotation from landmark positions."""
        if len(positions) == 2:
            # Simple bone: parent -> child
            parent_pos = positions[0]
            child_pos = positions[1]
            
            # Calculate rotation
            axis, angle = calculate_bone_rotation(parent_pos, child_pos)
            
            # Convert to Euler angles (simplified)
            direction = normalize_vector(child_pos - parent_pos)
            
            # Calculate Euler angles from direction vector
            yaw = np.degrees(np.arctan2(direction[0], direction[2]))
            pitch = np.degrees(np.arcsin(-direction[1]))
            roll = 0.0  # Simplified, no roll information from single bone
            
            return (pitch, yaw, roll)
        
        elif len(positions) >= 3:
            # Complex bone: calculate from multiple points
            # Use first two points for primary direction
            primary_dir = normalize_vector(positions[1] - positions[0])
            
            # Use third point for orientation
            if len(positions) > 2:
                secondary_dir = normalize_vector(positions[2] - positions[0])
                
                # Calculate cross product for perpendicular axis
                normal = np.cross(primary_dir, secondary_dir)
                
                if np.linalg.norm(normal) > 1e-6:
                    normal = normalize_vector(normal)
                    
                    # Calculate rotation from normal
                    yaw = np.degrees(np.arctan2(normal[0], normal[2]))
                    pitch = np.degrees(np.arcsin(-primary_dir[1]))
                    roll = np.degrees(np.arctan2(normal[1], np.sqrt(normal[0]**2 + normal[2]**2)))
                    
                    return (pitch, yaw, roll)
            
            # Fallback to simple calculation
            yaw = np.degrees(np.arctan2(primary_dir[0], primary_dir[2]))
            pitch = np.degrees(np.arcsin(-primary_dir[1]))
            return (pitch, yaw, 0.0)
        
        return (0, 0, 0)
    
    def _apply_rotation_offset(self, rotation: Tuple[float, float, float],
                               offset: Tuple[float, float, float]) -> Tuple[float, float, float]:
        """Apply rotation offset to Euler angles."""
        return (
            rotation[0] + offset[0],
            rotation[1] + offset[1],
            rotation[2] + offset[2]
        )
    
    def _euler_to_quaternion(self, euler: Tuple[float, float, float]) -> Tuple[float, float, float, float]:
        """Convert Euler angles to quaternion."""
        pitch, yaw, roll = np.radians(euler)
        
        cy = np.cos(yaw * 0.5)
        sy = np.sin(yaw * 0.5)
        cp = np.cos(pitch * 0.5)
        sp = np.sin(pitch * 0.5)
        cr = np.cos(roll * 0.5)
        sr = np.sin(roll * 0.5)
        
        w = cr * cp * cy + sr * sp * sy
        x = sr * cp * cy - cr * sp * sy
        y = cr * sp * cy + sr * cp * sy
        z = cr * cp * sy - sr * sp * cy
        
        return (w, x, y, z)
    
    def interpolate_poses(self, pose1: RetargetedPose, pose2: RetargetedPose, 
                         t: float) -> RetargetedPose:
        """
        Interpolate between two retargeted poses.
        
        Args:
            pose1: First pose
            pose2: Second pose
            t: Interpolation parameter [0, 1]
        
        Returns:
            Interpolated pose
        """
        interpolated_rotations = {}
        interpolated_quaternions = {}
        
        # Interpolate each bone
        for bone_name in pose1.bone_rotations.keys():
            if bone_name in pose2.bone_rotations:
                # Interpolate using SLERP on quaternions
                q1 = np.array(pose1.bone_quaternions[bone_name])
                q2 = np.array(pose2.bone_quaternions[bone_name])
                
                q_interp = slerp(q1, q2, t)
                interpolated_quaternions[bone_name] = tuple(q_interp)
                
                # Convert back to Euler (approximate)
                euler = quaternion_to_euler(q_interp)
                interpolated_rotations[bone_name] = euler
            else:
                interpolated_rotations[bone_name] = pose1.bone_rotations[bone_name]
                interpolated_quaternions[bone_name] = pose1.bone_quaternions[bone_name]
        
        # Interpolate root position
        root_pos = tuple(
            (1 - t) * np.array(pose1.root_position) + t * np.array(pose2.root_position)
        )
        
        # Interpolate scale
        scale = (1 - t) * pose1.scale_factor + t * pose2.scale_factor
        
        return RetargetedPose(
            bone_rotations=interpolated_rotations,
            bone_quaternions=interpolated_quaternions,
            root_position=root_pos,
            scale_factor=scale
        )
    
    def export_to_dict(self, pose: RetargetedPose) -> Dict[str, Any]:
        """
        Export retargeted pose to dictionary format.
        
        Args:
            pose: Retargeted pose
        
        Returns:
            Dictionary representation
        """
        return {
            'bone_rotations': {k: list(v) for k, v in pose.bone_rotations.items()},
            'bone_quaternions': {k: list(v) for k, v in pose.bone_quaternions.items()},
            'root_position': list(pose.root_position),
            'scale_factor': pose.scale_factor
        }
