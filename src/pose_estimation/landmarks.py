"""
MediaPipe Pose landmark definitions and utilities.
"""

from enum import IntEnum
from typing import List, Tuple


class PoseLandmark(IntEnum):
    """MediaPipe Pose landmark indices."""
    NOSE = 0
    LEFT_EYE_INNER = 1
    LEFT_EYE = 2
    LEFT_EYE_OUTER = 3
    RIGHT_EYE_INNER = 4
    RIGHT_EYE = 5
    RIGHT_EYE_OUTER = 6
    LEFT_EAR = 7
    RIGHT_EAR = 8
    MOUTH_LEFT = 9
    MOUTH_RIGHT = 10
    LEFT_SHOULDER = 11
    RIGHT_SHOULDER = 12
    LEFT_ELBOW = 13
    RIGHT_ELBOW = 14
    LEFT_WRIST = 15
    RIGHT_WRIST = 16
    LEFT_PINKY = 17
    RIGHT_PINKY = 18
    LEFT_INDEX = 19
    RIGHT_INDEX = 20
    LEFT_THUMB = 21
    RIGHT_THUMB = 22
    LEFT_HIP = 23
    RIGHT_HIP = 24
    LEFT_KNEE = 25
    RIGHT_KNEE = 26
    LEFT_ANKLE = 27
    RIGHT_ANKLE = 28
    LEFT_HEEL = 29
    RIGHT_HEEL = 30
    LEFT_FOOT_INDEX = 31
    RIGHT_FOOT_INDEX = 32


# Define pose connections for visualization
POSE_CONNECTIONS = [
    # Face
    (PoseLandmark.LEFT_EYE_INNER, PoseLandmark.LEFT_EYE),
    (PoseLandmark.LEFT_EYE, PoseLandmark.LEFT_EYE_OUTER),
    (PoseLandmark.LEFT_EYE_OUTER, PoseLandmark.LEFT_EAR),
    (PoseLandmark.RIGHT_EYE_INNER, PoseLandmark.RIGHT_EYE),
    (PoseLandmark.RIGHT_EYE, PoseLandmark.RIGHT_EYE_OUTER),
    (PoseLandmark.RIGHT_EYE_OUTER, PoseLandmark.RIGHT_EAR),
    (PoseLandmark.MOUTH_LEFT, PoseLandmark.MOUTH_RIGHT),
    
    # Torso
    (PoseLandmark.LEFT_SHOULDER, PoseLandmark.RIGHT_SHOULDER),
    (PoseLandmark.LEFT_SHOULDER, PoseLandmark.LEFT_HIP),
    (PoseLandmark.RIGHT_SHOULDER, PoseLandmark.RIGHT_HIP),
    (PoseLandmark.LEFT_HIP, PoseLandmark.RIGHT_HIP),
    
    # Left arm
    (PoseLandmark.LEFT_SHOULDER, PoseLandmark.LEFT_ELBOW),
    (PoseLandmark.LEFT_ELBOW, PoseLandmark.LEFT_WRIST),
    (PoseLandmark.LEFT_WRIST, PoseLandmark.LEFT_PINKY),
    (PoseLandmark.LEFT_WRIST, PoseLandmark.LEFT_INDEX),
    (PoseLandmark.LEFT_WRIST, PoseLandmark.LEFT_THUMB),
    (PoseLandmark.LEFT_PINKY, PoseLandmark.LEFT_INDEX),
    
    # Right arm
    (PoseLandmark.RIGHT_SHOULDER, PoseLandmark.RIGHT_ELBOW),
    (PoseLandmark.RIGHT_ELBOW, PoseLandmark.RIGHT_WRIST),
    (PoseLandmark.RIGHT_WRIST, PoseLandmark.RIGHT_PINKY),
    (PoseLandmark.RIGHT_WRIST, PoseLandmark.RIGHT_INDEX),
    (PoseLandmark.RIGHT_WRIST, PoseLandmark.RIGHT_THUMB),
    (PoseLandmark.RIGHT_PINKY, PoseLandmark.RIGHT_INDEX),
    
    # Left leg
    (PoseLandmark.LEFT_HIP, PoseLandmark.LEFT_KNEE),
    (PoseLandmark.LEFT_KNEE, PoseLandmark.LEFT_ANKLE),
    (PoseLandmark.LEFT_ANKLE, PoseLandmark.LEFT_HEEL),
    (PoseLandmark.LEFT_ANKLE, PoseLandmark.LEFT_FOOT_INDEX),
    (PoseLandmark.LEFT_HEEL, PoseLandmark.LEFT_FOOT_INDEX),
    
    # Right leg
    (PoseLandmark.RIGHT_HIP, PoseLandmark.RIGHT_KNEE),
    (PoseLandmark.RIGHT_KNEE, PoseLandmark.RIGHT_ANKLE),
    (PoseLandmark.RIGHT_ANKLE, PoseLandmark.RIGHT_HEEL),
    (PoseLandmark.RIGHT_ANKLE, PoseLandmark.RIGHT_FOOT_INDEX),
    (PoseLandmark.RIGHT_HEEL, PoseLandmark.RIGHT_FOOT_INDEX),
]


# Define joint triplets for angle calculation
# Format: (joint1, vertex_joint, joint3) - angle is measured at vertex_joint
JOINT_ANGLES = {
    # Arms
    'left_shoulder': (PoseLandmark.LEFT_HIP, PoseLandmark.LEFT_SHOULDER, PoseLandmark.LEFT_ELBOW),
    'right_shoulder': (PoseLandmark.RIGHT_HIP, PoseLandmark.RIGHT_SHOULDER, PoseLandmark.RIGHT_ELBOW),
    'left_elbow': (PoseLandmark.LEFT_SHOULDER, PoseLandmark.LEFT_ELBOW, PoseLandmark.LEFT_WRIST),
    'right_elbow': (PoseLandmark.RIGHT_SHOULDER, PoseLandmark.RIGHT_ELBOW, PoseLandmark.RIGHT_WRIST),
    
    # Legs
    'left_hip': (PoseLandmark.LEFT_SHOULDER, PoseLandmark.LEFT_HIP, PoseLandmark.LEFT_KNEE),
    'right_hip': (PoseLandmark.RIGHT_SHOULDER, PoseLandmark.RIGHT_HIP, PoseLandmark.RIGHT_KNEE),
    'left_knee': (PoseLandmark.LEFT_HIP, PoseLandmark.LEFT_KNEE, PoseLandmark.LEFT_ANKLE),
    'right_knee': (PoseLandmark.RIGHT_HIP, PoseLandmark.RIGHT_KNEE, PoseLandmark.RIGHT_ANKLE),
    
    # Torso
    'left_torso': (PoseLandmark.LEFT_ELBOW, PoseLandmark.LEFT_SHOULDER, PoseLandmark.LEFT_HIP),
    'right_torso': (PoseLandmark.RIGHT_ELBOW, PoseLandmark.RIGHT_SHOULDER, PoseLandmark.RIGHT_HIP),
}


# Define bone chains for IK and retargeting
BONE_CHAINS = {
    'spine': [
        PoseLandmark.LEFT_HIP,  # Pelvis (midpoint calculated)
        PoseLandmark.LEFT_SHOULDER,  # Mid-spine (midpoint calculated)
        PoseLandmark.NOSE,  # Head
    ],
    'left_arm': [
        PoseLandmark.LEFT_SHOULDER,
        PoseLandmark.LEFT_ELBOW,
        PoseLandmark.LEFT_WRIST,
    ],
    'right_arm': [
        PoseLandmark.RIGHT_SHOULDER,
        PoseLandmark.RIGHT_ELBOW,
        PoseLandmark.RIGHT_WRIST,
    ],
    'left_leg': [
        PoseLandmark.LEFT_HIP,
        PoseLandmark.LEFT_KNEE,
        PoseLandmark.LEFT_ANKLE,
        PoseLandmark.LEFT_FOOT_INDEX,
    ],
    'right_leg': [
        PoseLandmark.RIGHT_HIP,
        PoseLandmark.RIGHT_KNEE,
        PoseLandmark.RIGHT_ANKLE,
        PoseLandmark.RIGHT_FOOT_INDEX,
    ],
}


def get_landmark_name(index: int) -> str:
    """
    Get landmark name from index.
    
    Args:
        index: Landmark index
    
    Returns:
        Landmark name
    """
    try:
        return PoseLandmark(index).name
    except ValueError:
        return f"UNKNOWN_{index}"


def get_connection_pairs() -> List[Tuple[int, int]]:
    """
    Get list of landmark connection pairs.
    
    Returns:
        List of (start_index, end_index) tuples
    """
    return [(int(start), int(end)) for start, end in POSE_CONNECTIONS]


def get_joint_angle_triplets() -> dict:
    """
    Get dictionary of joint angle calculation triplets.
    
    Returns:
        Dictionary mapping joint names to (point1, vertex, point3) tuples
    """
    return {name: (int(p1), int(p2), int(p3)) 
            for name, (p1, p2, p3) in JOINT_ANGLES.items()}


def is_left_side(landmark: PoseLandmark) -> bool:
    """
    Check if landmark is on the left side of the body.
    
    Args:
        landmark: Pose landmark
    
    Returns:
        True if left side, False otherwise
    """
    return 'LEFT' in landmark.name


def is_right_side(landmark: PoseLandmark) -> bool:
    """
    Check if landmark is on the right side of the body.
    
    Args:
        landmark: Pose landmark
    
    Returns:
        True if right side, False otherwise
    """
    return 'RIGHT' in landmark.name


def get_symmetry_pair(landmark: PoseLandmark) -> int:
    """
    Get the symmetric landmark on the opposite side.
    
    Args:
        landmark: Pose landmark
    
    Returns:
        Index of symmetric landmark, or same index if no symmetry
    """
    name = landmark.name
    
    if 'LEFT' in name:
        symmetric_name = name.replace('LEFT', 'RIGHT')
    elif 'RIGHT' in name:
        symmetric_name = name.replace('RIGHT', 'LEFT')
    else:
        return int(landmark)
    
    try:
        return int(PoseLandmark[symmetric_name])
    except KeyError:
        return int(landmark)
