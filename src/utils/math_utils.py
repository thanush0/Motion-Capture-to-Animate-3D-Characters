"""
Mathematical utilities for motion analysis and joint angle calculation.
"""

import numpy as np
from typing import Tuple, List, Optional


def calculate_angle_3d(point1: np.ndarray, point2: np.ndarray, point3: np.ndarray) -> float:
    """
    Calculate angle at point2 formed by three 3D points.
    
    Args:
        point1: First point (x, y, z)
        point2: Vertex point (x, y, z)
        point3: Third point (x, y, z)
    
    Returns:
        Angle in degrees
    """
    # Create vectors
    vector1 = point1 - point2
    vector2 = point3 - point2
    
    # Calculate angle using dot product
    cos_angle = np.dot(vector1, vector2) / (np.linalg.norm(vector1) * np.linalg.norm(vector2))
    
    # Clamp to avoid numerical errors
    cos_angle = np.clip(cos_angle, -1.0, 1.0)
    
    # Return angle in degrees
    angle = np.arccos(cos_angle)
    return np.degrees(angle)


def calculate_angle_2d(point1: np.ndarray, point2: np.ndarray, point3: np.ndarray) -> float:
    """
    Calculate angle at point2 formed by three 2D points.
    
    Args:
        point1: First point (x, y)
        point2: Vertex point (x, y)
        point3: Third point (x, y)
    
    Returns:
        Angle in degrees
    """
    # Create vectors
    vector1 = point1 - point2
    vector2 = point3 - point2
    
    # Calculate angle
    angle = np.arctan2(vector2[1], vector2[0]) - np.arctan2(vector1[1], vector1[0])
    
    # Normalize to [0, 360]
    angle = np.degrees(angle)
    if angle < 0:
        angle += 360
    
    return angle


def calculate_rotation_matrix(axis: np.ndarray, angle: float) -> np.ndarray:
    """
    Calculate rotation matrix for rotation around arbitrary axis.
    
    Args:
        axis: Rotation axis (normalized vector)
        angle: Rotation angle in radians
    
    Returns:
        3x3 rotation matrix
    """
    # Normalize axis
    axis = axis / np.linalg.norm(axis)
    
    # Rodrigues' rotation formula
    cos_angle = np.cos(angle)
    sin_angle = np.sin(angle)
    
    K = np.array([
        [0, -axis[2], axis[1]],
        [axis[2], 0, -axis[0]],
        [-axis[1], axis[0], 0]
    ])
    
    R = np.eye(3) + sin_angle * K + (1 - cos_angle) * np.dot(K, K)
    
    return R


def calculate_euler_angles(rotation_matrix: np.ndarray) -> Tuple[float, float, float]:
    """
    Extract Euler angles (X, Y, Z) from rotation matrix.
    
    Args:
        rotation_matrix: 3x3 rotation matrix
    
    Returns:
        Tuple of (roll, pitch, yaw) in degrees
    """
    sy = np.sqrt(rotation_matrix[0, 0]**2 + rotation_matrix[1, 0]**2)
    
    singular = sy < 1e-6
    
    if not singular:
        x = np.arctan2(rotation_matrix[2, 1], rotation_matrix[2, 2])
        y = np.arctan2(-rotation_matrix[2, 0], sy)
        z = np.arctan2(rotation_matrix[1, 0], rotation_matrix[0, 0])
    else:
        x = np.arctan2(-rotation_matrix[1, 2], rotation_matrix[1, 1])
        y = np.arctan2(-rotation_matrix[2, 0], sy)
        z = 0
    
    return np.degrees(x), np.degrees(y), np.degrees(z)


def calculate_quaternion(axis: np.ndarray, angle: float) -> np.ndarray:
    """
    Calculate quaternion from axis-angle representation.
    
    Args:
        axis: Rotation axis (normalized vector)
        angle: Rotation angle in radians
    
    Returns:
        Quaternion [w, x, y, z]
    """
    axis = axis / np.linalg.norm(axis)
    half_angle = angle / 2
    
    w = np.cos(half_angle)
    x = axis[0] * np.sin(half_angle)
    y = axis[1] * np.sin(half_angle)
    z = axis[2] * np.sin(half_angle)
    
    return np.array([w, x, y, z])


def quaternion_to_euler(quaternion: np.ndarray) -> Tuple[float, float, float]:
    """
    Convert quaternion to Euler angles.
    
    Args:
        quaternion: [w, x, y, z]
    
    Returns:
        Tuple of (roll, pitch, yaw) in degrees
    """
    w, x, y, z = quaternion
    
    # Roll (x-axis rotation)
    sinr_cosp = 2 * (w * x + y * z)
    cosr_cosp = 1 - 2 * (x**2 + y**2)
    roll = np.arctan2(sinr_cosp, cosr_cosp)
    
    # Pitch (y-axis rotation)
    sinp = 2 * (w * y - z * x)
    if abs(sinp) >= 1:
        pitch = np.copysign(np.pi / 2, sinp)
    else:
        pitch = np.arcsin(sinp)
    
    # Yaw (z-axis rotation)
    siny_cosp = 2 * (w * z + x * y)
    cosy_cosp = 1 - 2 * (y**2 + z**2)
    yaw = np.arctan2(siny_cosp, cosy_cosp)
    
    return np.degrees(roll), np.degrees(pitch), np.degrees(yaw)


def normalize_vector(vector: np.ndarray) -> np.ndarray:
    """
    Normalize a vector to unit length.
    
    Args:
        vector: Input vector
    
    Returns:
        Normalized vector
    """
    norm = np.linalg.norm(vector)
    if norm < 1e-10:
        return vector
    return vector / norm


def calculate_distance(point1: np.ndarray, point2: np.ndarray) -> float:
    """
    Calculate Euclidean distance between two points.
    
    Args:
        point1: First point
        point2: Second point
    
    Returns:
        Distance
    """
    return np.linalg.norm(point2 - point1)


def interpolate_points(point1: np.ndarray, point2: np.ndarray, t: float) -> np.ndarray:
    """
    Linear interpolation between two points.
    
    Args:
        point1: Start point
        point2: End point
        t: Interpolation parameter [0, 1]
    
    Returns:
        Interpolated point
    """
    return point1 + t * (point2 - point1)


def slerp(q1: np.ndarray, q2: np.ndarray, t: float) -> np.ndarray:
    """
    Spherical linear interpolation between two quaternions.
    
    Args:
        q1: First quaternion [w, x, y, z]
        q2: Second quaternion [w, x, y, z]
        t: Interpolation parameter [0, 1]
    
    Returns:
        Interpolated quaternion
    """
    # Normalize quaternions
    q1 = q1 / np.linalg.norm(q1)
    q2 = q2 / np.linalg.norm(q2)
    
    # Calculate dot product
    dot = np.dot(q1, q2)
    
    # If dot product is negative, negate one quaternion
    if dot < 0:
        q2 = -q2
        dot = -dot
    
    # If quaternions are very close, use linear interpolation
    if dot > 0.9995:
        result = q1 + t * (q2 - q1)
        return result / np.linalg.norm(result)
    
    # Calculate angle between quaternions
    theta = np.arccos(dot)
    sin_theta = np.sin(theta)
    
    # Perform slerp
    w1 = np.sin((1 - t) * theta) / sin_theta
    w2 = np.sin(t * theta) / sin_theta
    
    return w1 * q1 + w2 * q2


def project_point_to_plane(point: np.ndarray, plane_normal: np.ndarray, 
                          plane_point: np.ndarray) -> np.ndarray:
    """
    Project a point onto a plane.
    
    Args:
        point: Point to project
        plane_normal: Normal vector of the plane
        plane_point: A point on the plane
    
    Returns:
        Projected point
    """
    plane_normal = normalize_vector(plane_normal)
    distance = np.dot(point - plane_point, plane_normal)
    return point - distance * plane_normal


def calculate_bone_rotation(parent_pos: np.ndarray, child_pos: np.ndarray,
                           reference_direction: np.ndarray = np.array([0, 1, 0])) -> Tuple[np.ndarray, float]:
    """
    Calculate bone rotation from parent to child position.
    
    Args:
        parent_pos: Parent joint position
        child_pos: Child joint position
        reference_direction: Reference direction (default: Y-up)
    
    Returns:
        Tuple of (rotation_axis, rotation_angle_radians)
    """
    # Calculate bone direction
    bone_direction = normalize_vector(child_pos - parent_pos)
    
    # Calculate rotation axis (cross product)
    rotation_axis = np.cross(reference_direction, bone_direction)
    
    # If vectors are parallel, return no rotation
    if np.linalg.norm(rotation_axis) < 1e-6:
        return np.array([1, 0, 0]), 0.0
    
    rotation_axis = normalize_vector(rotation_axis)
    
    # Calculate rotation angle
    cos_angle = np.dot(reference_direction, bone_direction)
    cos_angle = np.clip(cos_angle, -1.0, 1.0)
    rotation_angle = np.arccos(cos_angle)
    
    return rotation_axis, rotation_angle


def smooth_value(values: List[float], window_size: int = 5) -> float:
    """
    Apply moving average smoothing to a list of values.
    
    Args:
        values: List of values
        window_size: Size of smoothing window
    
    Returns:
        Smoothed value (average of last N values)
    """
    if len(values) == 0:
        return 0.0
    
    window = values[-window_size:]
    return np.mean(window)


def clamp(value: float, min_value: float, max_value: float) -> float:
    """
    Clamp a value between min and max.
    
    Args:
        value: Input value
        min_value: Minimum value
        max_value: Maximum value
    
    Returns:
        Clamped value
    """
    return max(min_value, min(max_value, value))


def map_range(value: float, from_min: float, from_max: float,
              to_min: float, to_max: float) -> float:
    """
    Map a value from one range to another.
    
    Args:
        value: Input value
        from_min: Input range minimum
        from_max: Input range maximum
        to_min: Output range minimum
        to_max: Output range maximum
    
    Returns:
        Mapped value
    """
    from_range = from_max - from_min
    to_range = to_max - to_min
    
    if from_range == 0:
        return to_min
    
    return (value - from_min) * to_range / from_range + to_min
