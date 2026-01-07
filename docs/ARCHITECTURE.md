# System Architecture

This document describes the architecture and design of the Human Motion Capture System.

## Overview

The system follows a modular pipeline architecture:

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Video     │────▶│    Pose     │────▶│   Motion    │────▶│   Motion    │
│   Input     │     │  Detection  │     │  Analysis   │     │ Retargeting │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
                                                                     │
                                                                     ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Game      │◀────│   3D        │◀────│    Data     │◀────│   Output    │
│   Engine    │     │  Animation  │     │  Streaming  │     │  Generator  │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
```

## Core Components

### 1. Video Input Module
**Location:** `src/pose_estimation/detector.py`

**Responsibilities:**
- Capture video from webcam or file
- Frame preprocessing
- Frame rate control

**Key Classes:**
- `PoseDetector` - Main detector class

**Technologies:**
- OpenCV for video I/O
- MediaPipe for pose estimation

### 2. Pose Detection Module
**Location:** `src/pose_estimation/`

**Responsibilities:**
- Detect human body landmarks (33 points)
- Track pose across frames
- Output 2D/3D coordinates

**Key Classes:**
- `PoseDetector` - Wrapper for MediaPipe Pose
- `PoseLandmark` - Landmark definitions (enum)
- `PoseVisualizer` - Visualization utilities

**Data Flow:**
```
Image (BGR) → RGB Conversion → MediaPipe Model → 33 Landmarks (x,y,z,visibility)
```

### 3. Motion Analysis Module
**Location:** `src/motion_analysis/`

**Responsibilities:**
- Calculate joint angles
- Compute bone rotations
- Apply motion smoothing
- Generate motion data

**Key Classes:**
- `JointCalculator` - Angle and rotation calculation
- `LandmarkSmoother` - Multiple smoothing filters
- `MotionFrame` - Data structure for single frame

**Algorithms:**
- **Angle Calculation:** Vector dot product and cross product
- **Rotation Calculation:** Axis-angle representation
- **Smoothing:** One Euro Filter, Kalman Filter, Moving Average

### 4. Motion Retargeting Module
**Location:** `src/motion_analysis/retargeting.py`

**Responsibilities:**
- Map human skeleton to character rig
- Handle different rig types (Rigify, Mixamo, Generic)
- Apply rotation offsets
- Scale adjustments

**Key Classes:**
- `MotionRetargeting` - Main retargeting engine
- `BoneMapping` - Bone mapping definition
- `RetargetedPose` - Output data structure

**Mapping Process:**
```
Human Landmarks → Bone Detection → Rotation Calculation → Rig Mapping → Character Bones
```

### 5. Communication Module
**Location:** `src/communication/`

**Responsibilities:**
- Stream motion data to external applications
- Support multiple protocols
- File export

**Key Classes:**
- `SocketServer/Client` - TCP/UDP streaming
- `OSCStreamer` - OSC protocol support
- `MotionWriter` - File export (JSON, CSV, BVH)

**Protocols:**
- **TCP Socket:** Reliable, ordered delivery
- **UDP Socket:** Low latency, real-time
- **OSC:** Open Sound Control protocol
- **File Export:** JSON, CSV, BVH formats

### 6. Utilities Module
**Location:** `src/utils/`

**Responsibilities:**
- Mathematical operations
- Configuration management
- Logging and performance tracking

**Key Classes:**
- `Config` - YAML configuration loader
- `MathUtils` - Vector/quaternion math
- `Logger` - Structured logging

## Data Structures

### Landmark Array
```python
landmarks: np.ndarray  # Shape: (33, 4)
# Each landmark: [x, y, z, visibility]
# x, y, z: Normalized coordinates (-1 to 1)
# visibility: Confidence (0 to 1)
```

### Joint Rotation
```python
@dataclass
class JointRotation:
    joint_name: str
    angle_degrees: float
    rotation_axis: Tuple[float, float, float]
    rotation_radians: float
    quaternion: Optional[Tuple[float, float, float, float]]
    euler_angles: Optional[Tuple[float, float, float]]
```

### Motion Frame
```python
@dataclass
class MotionFrame:
    frame_number: int
    timestamp: float
    joint_rotations: Dict[str, JointRotation]
    landmark_positions: np.ndarray
    confidence: float
```

## Processing Pipeline

### Real-Time Mode

```
┌──────────────────────────────────────────────────────────┐
│                    Main Loop (30 FPS)                     │
├──────────────────────────────────────────────────────────┤
│                                                            │
│  1. Capture Frame                     ~1-2 ms            │
│     ├─ Read from camera                                  │
│     └─ Decode image                                      │
│                                                            │
│  2. Pose Detection                    ~20-30 ms          │
│     ├─ Preprocess image                                  │
│     ├─ Run MediaPipe model                               │
│     └─ Extract landmarks                                 │
│                                                            │
│  3. Motion Analysis                   ~2-5 ms            │
│     ├─ Smooth landmarks                                  │
│     ├─ Calculate angles                                  │
│     └─ Compute rotations                                 │
│                                                            │
│  4. Retargeting                       ~1-3 ms            │
│     ├─ Map to rig                                        │
│     └─ Apply constraints                                 │
│                                                            │
│  5. Output                            ~1-2 ms            │
│     ├─ Stream data                                       │
│     ├─ Visualize                                         │
│     └─ Write to file (optional)                          │
│                                                            │
│  Total: ~25-42 ms (24-40 FPS)                           │
│                                                            │
└──────────────────────────────────────────────────────────┘
```

### Offline Mode (Video File)

```
For each frame:
  1. Read frame from file
  2. Process (same as real-time)
  3. Accumulate results
  4. Write batch output
```

## Configuration System

### Hierarchical YAML

```yaml
camera:
  resolution: {...}
  
pose_detection:
  model_complexity: 1
  
motion_analysis:
  smoothing:
    type: "one_euro"
  angles:
    use_3d: true
    
communication:
  mode: "socket"
  socket: {...}
```

### Access Pattern

```python
config = Config("config.yaml")
value = config.get('motion_analysis.smoothing.type')
config.set('camera.fps', 60)
```

## Threading Model

### Main Thread
- Video capture
- Pose detection
- Motion analysis
- Visualization

### Background Threads
- Socket server (accept connections)
- Socket client (receive data)
- OSC receiver

### Synchronization
- Queue-based communication
- Thread-safe data structures
- Minimal locking

## Error Handling

### Graceful Degradation
1. Camera fails → Error message, exit
2. No pose detected → Skip frame, continue
3. Streaming fails → Log warning, continue
4. Invalid landmarks → Use previous frame

### Recovery Strategies
- Automatic reconnection for network streams
- Frame skipping under load
- Fallback to default values

## Performance Optimization

### Bottlenecks
1. **Pose Detection:** ~70% of processing time
2. **Video Decode:** ~10-15%
3. **Everything Else:** ~15-20%

### Optimizations
- Use MediaPipe Lite model for lower latency
- Skip frames if behind schedule
- Batch processing for file mode
- GPU acceleration (if available)

### Memory Usage
- Landmark history: Circular buffer (limited size)
- Frame buffer: Single frame (released each iteration)
- Network buffer: Configurable size

## Extension Points

### Adding New Smoothing Filter

```python
# In src/motion_analysis/smoother.py

class MyCustomFilter:
    def __call__(self, value: float) -> float:
        # Your filtering logic
        return filtered_value
    
    def reset(self):
        # Reset internal state
        pass
```

### Adding New Output Format

```python
# In src/communication/file_writer.py

class MotionWriter:
    def _save_my_format(self, output_path: str) -> None:
        # Export logic
        pass
```

### Custom Bone Mapping

```python
# Create custom mapping
custom_mapping = {
    'bone_name': BoneMapping(
        bone_name='custom_bone',
        source_landmarks=[11, 13],
        parent_bone='parent',
        rotation_offset=(0, 0, 90)
    )
}

retargeting = MotionRetargeting(bone_mapping=custom_mapping)
```

## Testing Strategy

### Unit Tests
- Math utilities
- Smoothing filters
- Data structures

### Integration Tests
- Full pipeline
- File I/O
- Network communication

### System Tests
- End-to-end capture
- Performance benchmarks
- Memory profiling

## Dependencies

### Core
- **opencv-python** (4.8+): Video I/O
- **mediapipe** (0.10+): Pose detection
- **numpy** (1.24+): Numerical operations
- **scipy** (1.10+): Scientific computing

### Communication
- **python-osc** (1.8+): OSC protocol
- **pyyaml** (6.0+): Configuration

### Optional
- **matplotlib** (3.7+): Plotting
- **bpy**: Blender Python API

## Security Considerations

### Network Communication
- Localhost only by default
- No authentication (local use)
- Consider encryption for remote use

### File System
- Writes to designated output directory only
- No arbitrary file access
- Validate file paths

## Future Enhancements

### Planned Features
- Hand and finger tracking
- Face expression capture
- Multiple person tracking
- VR/AR integration

### Performance Improvements
- GPU acceleration
- Model quantization
- Parallel processing

### Usability
- GUI application
- Web interface
- Mobile app

## References

- MediaPipe Pose: https://google.github.io/mediapipe/solutions/pose
- One Euro Filter: http://cristal.univ-lille.fr/~casiez/1euro/
- BVH Format: https://research.cs.wisc.edu/graphics/Courses/cs-838-1999/Jeff/BVH.html
- Blender Python API: https://docs.blender.org/api/current/

---

For implementation details, see the source code and inline documentation.
