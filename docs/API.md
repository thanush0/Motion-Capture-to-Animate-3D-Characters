# API Documentation

Complete API reference for the Human Motion Capture System.

## Core Modules

### Pose Detection

#### `PoseDetector`

Main class for pose detection using MediaPipe.

```python
from src.pose_estimation.detector import PoseDetector
from src.utils.config import Config

config = Config()
detector = PoseDetector(config)
```

**Methods:**

##### `detect(image: np.ndarray) -> Any`

Detect pose in a single image.

```python
import cv2

image = cv2.imread("person.jpg")
results = detector.detect(image)
```

**Parameters:**
- `image`: Input image in BGR format

**Returns:**
- MediaPipe results object containing pose landmarks

##### `get_landmarks_array(results: Any, use_world: bool = True) -> Optional[np.ndarray]`

Extract landmarks as numpy array.

```python
landmarks = detector.get_landmarks_array(results, use_world=True)
# Shape: (33, 4) - [x, y, z, visibility]
```

**Parameters:**
- `results`: MediaPipe results object
- `use_world`: Use world (3D) coordinates if True

**Returns:**
- Numpy array of shape (33, 4) or None if no pose detected

##### `process_webcam(callback=None) -> None`

Process webcam feed continuously.

```python
def my_callback(image, results):
    print("Frame processed!")

detector.process_webcam(callback=my_callback)
```

**Parameters:**
- `callback`: Optional function called for each frame

##### `process_video(video_path: str, callback=None) -> None`

Process video file.

```python
detector.process_video("dance.mp4", callback=my_callback)
```

**Parameters:**
- `video_path`: Path to video file
- `callback`: Optional function called for each frame

---

### Joint Calculation

#### `JointCalculator`

Calculate joint angles and rotations.

```python
from src.motion_analysis.joint_calculator import JointCalculator

calculator = JointCalculator(use_3d=True)
```

**Methods:**

##### `calculate_all_angles(landmarks: np.ndarray) -> Dict[str, float]`

Calculate all joint angles.

```python
angles = calculator.calculate_all_angles(landmarks)
# Returns: {'left_elbow': 45.2, 'right_knee': 78.3, ...}
```

**Parameters:**
- `landmarks`: Landmark array (33, 3 or 4)

**Returns:**
- Dictionary mapping joint names to angles in degrees

##### `calculate_bone_rotations(landmarks: np.ndarray) -> Dict[str, JointRotation]`

Calculate bone rotations.

```python
rotations = calculator.calculate_bone_rotations(landmarks)
```

**Parameters:**
- `landmarks`: Landmark array

**Returns:**
- Dictionary of JointRotation objects

##### `create_motion_frame(landmarks, frame_number, timestamp, confidence=1.0) -> MotionFrame`

Create complete motion frame.

```python
frame = calculator.create_motion_frame(
    landmarks, 
    frame_number=0, 
    timestamp=0.0
)
```

**Parameters:**
- `landmarks`: Landmark array
- `frame_number`: Frame index
- `timestamp`: Time in seconds
- `confidence`: Detection confidence (0-1)

**Returns:**
- MotionFrame object

---

### Motion Smoothing

#### `LandmarkSmoother`

Smooth landmark data to reduce jitter.

```python
from src.motion_analysis.smoother import LandmarkSmoother

smoother = LandmarkSmoother(
    filter_type="one_euro",
    min_cutoff=1.0,
    beta=0.007
)
```

**Filter Types:**
- `"one_euro"`: One Euro Filter (recommended)
- `"moving_average"`: Simple moving average
- `"ema"`: Exponential moving average
- `"kalman"`: Kalman filter

**Methods:**

##### `smooth(landmarks: np.ndarray, timestamp: float = 0.0) -> np.ndarray`

Smooth landmark array.

```python
smoothed = smoother.smooth(landmarks, timestamp=1.0)
```

**Parameters:**
- `landmarks`: Input landmarks
- `timestamp`: Current timestamp

**Returns:**
- Smoothed landmarks

##### `reset() -> None`

Reset filter state.

```python
smoother.reset()
```

---

### Motion Retargeting

#### `MotionRetargeting`

Retarget human motion to 3D character.

```python
from src.motion_analysis.retargeting import MotionRetargeting

retargeting = MotionRetargeting()
```

**Methods:**

##### `calibrate(landmarks: np.ndarray) -> None`

Calibrate using reference pose.

```python
# Calibrate with T-pose
retargeting.calibrate(t_pose_landmarks)
```

**Parameters:**
- `landmarks`: Reference pose landmarks

##### `retarget(landmarks: np.ndarray) -> RetargetedPose`

Retarget pose to character.

```python
pose = retargeting.retarget(landmarks)
print(pose.bone_rotations)  # Dict of Euler angles
print(pose.root_position)   # (x, y, z)
```

**Parameters:**
- `landmarks`: Current pose landmarks

**Returns:**
- RetargetedPose object

##### `export_to_dict(pose: RetargetedPose) -> Dict[str, Any]`

Export pose to dictionary.

```python
data = retargeting.export_to_dict(pose)
```

**Parameters:**
- `pose`: RetargetedPose object

**Returns:**
- Dictionary representation

---

### Communication

#### `MotionDataStreamer`

Stream motion data via socket.

```python
from src.communication.socket_stream import MotionDataStreamer

# Server mode
streamer = MotionDataStreamer(
    mode="server",
    host="localhost",
    port=9999,
    protocol="tcp"
)
streamer.start()

# Send data
streamer.send_motion_frame(motion_data)

# Client mode
streamer = MotionDataStreamer(mode="client", host="localhost", port=9999)
streamer.start(callback=lambda data: print(data))
```

**Modes:**
- `"server"`: Send data to clients
- `"client"`: Receive data from server

**Protocols:**
- `"tcp"`: Reliable, ordered
- `"udp"`: Low latency

#### `OSCStreamer`

Stream via OSC protocol.

```python
from src.communication.osc_stream import OSCStreamer

streamer = OSCStreamer(host="localhost", port=8000)
streamer.send_pose_data("/pose", motion_data)
```

**Methods:**

##### `send_pose_data(address: str, data: Dict[str, Any]) -> None`

Send pose data via OSC.

**Parameters:**
- `address`: OSC address pattern
- `data`: Motion data dictionary

#### `MotionWriter`

Write motion data to file.

```python
from src.communication.file_writer import MotionWriter

writer = MotionWriter(output_dir="output", format="json")
writer.add_metadata("fps", 30)
writer.write_frame(motion_data)
output_path = writer.save()
```

**Formats:**
- `"json"`: JSON format
- `"csv"`: CSV format
- `"bvh"`: BVH format

**Methods:**

##### `write_frame(frame_data: Dict[str, Any]) -> None`

Write a single frame.

##### `save(filename: Optional[str] = None) -> str`

Save all frames to file.

**Returns:**
- Path to saved file

---

### Utilities

#### `Config`

Configuration management.

```python
from src.utils.config import Config

config = Config("config.yaml")

# Get value
fps = config.get('camera.fps', default=30)

# Set value
config.set('camera.fps', 60)

# Save
config.save("new_config.yaml")
```

**Methods:**

##### `get(key: str, default: Any = None) -> Any`

Get configuration value using dot notation.

##### `set(key: str, value: Any) -> None`

Set configuration value.

##### `save(output_path: Optional[str] = None) -> None`

Save configuration to file.

#### Math Utilities

```python
from src.utils.math_utils import *

# Calculate angle
angle = calculate_angle_3d(point1, point2, point3)

# Calculate rotation
axis, angle = calculate_bone_rotation(parent_pos, child_pos)

# Quaternion operations
quat = calculate_quaternion(axis, angle)
euler = quaternion_to_euler(quat)

# Vector operations
normalized = normalize_vector(vec)
distance = calculate_distance(p1, p2)
```

---

## Data Structures

### `JointRotation`

```python
@dataclass
class JointRotation:
    joint_name: str
    angle_degrees: float
    rotation_axis: Tuple[float, float, float]
    rotation_radians: float
    quaternion: Optional[Tuple[float, float, float, float]] = None
    euler_angles: Optional[Tuple[float, float, float]] = None
```

### `MotionFrame`

```python
@dataclass
class MotionFrame:
    frame_number: int
    timestamp: float
    joint_rotations: Dict[str, JointRotation]
    landmark_positions: np.ndarray
    confidence: float
```

### `RetargetedPose`

```python
@dataclass
class RetargetedPose:
    bone_rotations: Dict[str, Tuple[float, float, float]]
    bone_quaternions: Dict[str, Tuple[float, float, float, float]]
    root_position: Tuple[float, float, float]
    scale_factor: float
```

### `BoneMapping`

```python
@dataclass
class BoneMapping:
    bone_name: str
    source_landmarks: List[int]
    parent_bone: Optional[str] = None
    rotation_offset: Tuple[float, float, float] = (0, 0, 0)
    scale: float = 1.0
```

---

## Complete Example

```python
from src.pose_estimation.detector import PoseDetector
from src.motion_analysis.joint_calculator import JointCalculator
from src.motion_analysis.smoother import LandmarkSmoother
from src.motion_analysis.retargeting import MotionRetargeting
from src.communication.socket_stream import MotionDataStreamer
from src.utils.config import Config
import cv2
import time

# Initialize
config = Config()
detector = PoseDetector(config)
calculator = JointCalculator()
smoother = LandmarkSmoother(filter_type="one_euro")
retargeting = MotionRetargeting()
streamer = MotionDataStreamer(mode="server", port=9999)
streamer.start()

# Open camera
cap = cv2.VideoCapture(0)
frame_count = 0
start_time = time.time()
calibrated = False

while cap.isOpened():
    ret, image = cap.read()
    if not ret:
        break
    
    # Detect pose
    results = detector.detect(image)
    landmarks = detector.get_landmarks_array(results, use_world=True)
    
    if landmarks is not None:
        # Smooth
        timestamp = time.time() - start_time
        landmarks = smoother.smooth(landmarks, timestamp)
        
        # Calibrate
        if not calibrated:
            retargeting.calibrate(landmarks)
            calibrated = True
        
        # Calculate angles
        angles = calculator.calculate_all_angles(landmarks)
        
        # Retarget
        pose = retargeting.retarget(landmarks)
        
        # Prepare data
        motion_data = {
            'frame_number': frame_count,
            'timestamp': timestamp,
            'angles': angles,
            'bone_rotations': {k: list(v) for k, v in pose.bone_rotations.items()},
            'root_position': list(pose.root_position)
        }
        
        # Stream
        streamer.send_motion_frame(motion_data)
    
    # Visualize
    annotated = detector.draw_landmarks(image, results)
    cv2.imshow('Capture', annotated)
    
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break
    
    frame_count += 1

cap.release()
cv2.destroyAllWindows()
streamer.stop()
```

---

## Constants

### Landmarks

```python
from src.pose_estimation.landmarks import PoseLandmark

# Access landmarks
nose = PoseLandmark.NOSE
left_shoulder = PoseLandmark.LEFT_SHOULDER
right_elbow = PoseLandmark.RIGHT_ELBOW
```

### Connections

```python
from src.pose_estimation.landmarks import POSE_CONNECTIONS

# List of (start, end) tuples
for start, end in POSE_CONNECTIONS:
    print(f"{start} -> {end}")
```

---

For more examples, see the demo scripts and source code documentation.
