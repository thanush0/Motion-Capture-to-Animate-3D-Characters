# Troubleshooting Guide

This guide covers common issues and their solutions.

## Installation Issues

### "No module named 'mediapipe'"

**Problem:** Missing dependencies

**Solution:**
```bash
pip install -r requirements.txt
```

If that fails, install individually:
```bash
pip install opencv-python mediapipe numpy scipy pyyaml python-osc
```

### "ImportError: DLL load failed" (Windows)

**Problem:** Missing Visual C++ Redistributables

**Solution:**
1. Download Visual C++ Redistributable from Microsoft
2. Install both x86 and x64 versions
3. Restart computer
4. Try installation again

### "Permission denied" (Linux/Mac)

**Problem:** Insufficient permissions

**Solution:**
```bash
pip install --user -r requirements.txt
```

Or use a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## Camera Issues

### "Cannot open camera"

**Problem:** Camera not accessible

**Solutions:**

1. **Check if camera is in use:**
   - Close other applications using camera
   - Check video conferencing apps (Zoom, Teams, etc.)

2. **Try different device ID:**
   ```bash
   # Edit config.yaml
   camera:
     device_id: 1  # Try 0, 1, 2, etc.
   ```

3. **Check permissions (Mac):**
   - System Preferences > Security & Privacy > Camera
   - Allow Terminal/Python to access camera

4. **Test camera with OpenCV:**
   ```python
   import cv2
   cap = cv2.VideoCapture(0)
   print("Camera opened:", cap.isOpened())
   ```

### "Camera lag/stuttering"

**Problem:** Insufficient performance

**Solutions:**

1. **Lower resolution:**
   ```yaml
   camera:
     resolution:
       width: 640
       height: 480
   ```

2. **Use lighter model:**
   ```yaml
   pose_detection:
     model_complexity: 0  # 0=Lite, 1=Full, 2=Heavy
   ```

3. **Close other applications**

4. **Disable visualization:**
   ```yaml
   visualization:
     enabled: false
   ```

## Pose Detection Issues

### "No pose detected"

**Problem:** Camera can't see pose properly

**Solutions:**

1. **Ensure full body visibility:**
   - Stand 2-3 meters from camera
   - Ensure entire body is in frame
   - Check lighting conditions

2. **Improve lighting:**
   - Face light source
   - Avoid backlighting
   - Add additional lights

3. **Lower detection threshold:**
   ```yaml
   pose_detection:
     min_detection_confidence: 0.3
     min_tracking_confidence: 0.3
   ```

4. **Check camera focus:**
   - Clean camera lens
   - Ensure proper focus

### "Jittery/unstable tracking"

**Problem:** Noisy landmark detection

**Solutions:**

1. **Enable smoothing:**
   ```yaml
   motion_analysis:
     smoothing:
       enabled: true
       type: "one_euro"
       beta: 0.007
   ```

2. **Increase smoothing:**
   ```yaml
   motion_analysis:
     smoothing:
       beta: 0.02  # Higher = more smoothing
       min_cutoff: 0.5  # Lower = more smoothing
   ```

3. **Use moving average:**
   ```yaml
   motion_analysis:
     smoothing:
       type: "moving_average"
       window_size: 10
   ```

### "Landmarks disappear intermittently"

**Problem:** Tracking loss

**Solutions:**

1. **Enable landmark smoothing in MediaPipe:**
   ```yaml
   pose_detection:
     smooth_landmarks: true
   ```

2. **Improve lighting and contrast**

3. **Avoid complex backgrounds:**
   - Use plain background
   - Avoid patterns that confuse detection

4. **Wear contrasting clothing**

## Blender Integration Issues

### "Connection failed"

**Problem:** Cannot connect to motion capture server

**Solutions:**

1. **Start motion capture first:**
   ```bash
   # Terminal 1
   python main.py --mode live --stream socket
   
   # Then start Blender receiver
   ```

2. **Check port availability:**
   ```bash
   # Windows
   netstat -an | findstr 9999
   
   # Linux/Mac
   lsof -i :9999
   ```

3. **Try different port:**
   ```python
   # In blender_receiver.py
   SERVER_PORT = 9998  # Use different port
   ```

4. **Check firewall:**
   - Allow Python through firewall
   - Allow port 9999

### "Character not moving"

**Problem:** Data streaming but no animation

**Solutions:**

1. **Verify armature selection:**
   - Select armature object (not mesh)
   - Check object type in Properties

2. **Check bone names:**
   - View console for bone mapping output
   - Verify bones exist in armature

3. **Check bone mapping:**
   ```python
   # In blender_receiver.py, print mapping
   print(self.bone_map)
   ```

4. **Verify rig type:**
   - Try different rig (Rigify, Mixamo, Generic)
   - Check bone naming convention

### "Character moves but incorrectly"

**Problem:** Wrong bone mappings or rotations

**Solutions:**

1. **Check rest pose:**
   - Character should be in T-pose or A-pose
   - Verify in Edit Mode

2. **Recalculate bone roll:**
   ```
   Edit Mode > Select All > Ctrl+N > Recalculate Roll
   ```

3. **Check rotation mode:**
   - In Pose Mode, select bones
   - Properties > Bone > Rotation Mode: XYZ Euler

4. **Adjust rotation offsets:**
   ```python
   # In retargeting.py
   BoneMapping(
       rotation_offset=(90, 0, 0)  # Adjust as needed
   )
   ```

### "Character movement is too fast/slow"

**Problem:** Scale mismatch

**Solutions:**

1. **Calibrate scale:**
   ```python
   # Stand in T-pose when starting
   # System auto-calibrates on first frame
   ```

2. **Adjust armature scale:**
   - Object Mode > Scale armature to ~2 Blender units

3. **Manual scale adjustment:**
   ```python
   retargeting.scale_factor = 1.5  # Adjust multiplier
   ```

## Network/Streaming Issues

### "Socket connection refused"

**Problem:** Server not running or port blocked

**Solutions:**

1. **Verify server is running:**
   ```bash
   python main.py --mode live --stream socket
   # Should say "Socket server started"
   ```

2. **Check localhost connectivity:**
   ```python
   import socket
   s = socket.socket()
   s.connect(('localhost', 9999))  # Should not raise error
   ```

3. **Use IP address instead:**
   ```python
   # In blender_receiver.py
   SERVER_HOST = "127.0.0.1"
   ```

### "High latency/lag"

**Problem:** Network or processing delays

**Solutions:**

1. **Use UDP instead of TCP:**
   ```yaml
   communication:
     socket:
       protocol: "udp"
   ```

2. **Reduce data frequency:**
   ```python
   # Send every Nth frame
   if frame_count % 2 == 0:
       send_data()
   ```

3. **Optimize processing:**
   - Disable visualization
   - Lower model complexity
   - Reduce smoothing window

### "Data not saving to file"

**Problem:** File export issues

**Solutions:**

1. **Check output directory:**
   ```bash
   ls -la output/  # Should exist and be writable
   ```

2. **Specify output path:**
   ```bash
   python main.py --mode live --stream file --output my_output/
   ```

3. **Check disk space:**
   ```bash
   df -h  # Linux/Mac
   ```

4. **Verify write permissions:**
   ```bash
   chmod 755 output/  # Linux/Mac
   ```

## Performance Issues

### "Low FPS (< 20)"

**Problem:** System cannot keep up

**Solutions:**

1. **Use Lite model:**
   ```yaml
   pose_detection:
     model_complexity: 0
   ```

2. **Lower resolution:**
   ```yaml
   camera:
     resolution:
       width: 640
       height: 480
   ```

3. **Disable features:**
   ```yaml
   visualization:
     enabled: false
   motion_analysis:
     smoothing:
       enabled: false
   ```

4. **Close other applications**

5. **Use dedicated GPU:**
   ```yaml
   performance:
     use_gpu: true
   ```

### "High CPU usage"

**Problem:** Excessive processing

**Solutions:**

1. **Limit frame rate:**
   ```yaml
   camera:
     fps: 20  # Lower from 30
   ```

2. **Skip frames:**
   ```yaml
   performance:
     skip_frames: 1  # Process every other frame
   ```

3. **Profile the code:**
   ```bash
   python -m cProfile -o profile.stats main.py --mode live
   ```

### "Memory leak"

**Problem:** Memory usage grows over time

**Solutions:**

1. **Clear frame history:**
   ```python
   # Limit history size in smoother
   smoother.window_size = 5  # Smaller window
   ```

2. **Disable debug output:**
   ```yaml
   debug:
     save_debug_frames: false
   ```

3. **Restart periodically for long sessions**

## Data Quality Issues

### "Incorrect joint angles"

**Problem:** Wrong calculations

**Solutions:**

1. **Verify 3D mode:**
   ```yaml
   motion_analysis:
     angles:
       use_3d: true
   ```

2. **Check landmark quality:**
   - View visibility scores
   - Ensure all landmarks are detected

3. **Calibrate properly:**
   - Stand in T-pose for first frame
   - Restart capture if needed

### "Inconsistent rotation values"

**Problem:** Rotation calculation errors

**Solutions:**

1. **Check coordinate system:**
   ```yaml
   export:
     coordinate_system: "blender"  # or "unity", "unreal"
   ```

2. **Verify bone directions:**
   - Check parent-child relationships
   - Ensure bones point correctly

3. **Add rotation constraints:**
   ```yaml
   motion_analysis:
     constraints:
       max_joint_velocity: 500
   ```

## Operating System Specific

### Windows Issues

**"Windows Defender blocks execution"**
- Add Python to exclusions
- Run as administrator (if needed)

**"MSVCP140.dll missing"**
- Install Visual C++ Redistributable 2015-2019

### Mac Issues

**"Application is not verified"**
```bash
xattr -d com.apple.quarantine /path/to/file
```

**"Camera permission denied"**
- System Preferences > Security & Privacy > Camera
- Check Terminal and Python

### Linux Issues

**"libGL error: failed to load driver"**
```bash
sudo apt-get install libgl1-mesa-glx
```

**"Camera device not found"**
```bash
ls /dev/video*  # Check available devices
v4l2-ctl --list-devices  # List cameras
```

## Getting Additional Help

### Check Logs

```bash
# View log file
cat logs/motion_capture_*.log

# Enable debug logging
# Edit config.yaml
debug:
  log_level: "DEBUG"
```

### Run Tests

```bash
# Test installation
python test_installation.py

# Test simple capture
python demo_simple.py
```

### Collect Diagnostic Info

```python
# Create diagnostic script
import sys
import cv2
import mediapipe as mp

print("Python:", sys.version)
print("OpenCV:", cv2.__version__)
print("MediaPipe:", mp.__version__)

# Test camera
cap = cv2.VideoCapture(0)
print("Camera:", cap.isOpened())
cap.release()
```

### Common Error Messages

| Error | Likely Cause | Solution |
|-------|--------------|----------|
| `ModuleNotFoundError` | Missing dependency | Install requirements |
| `cv2.error: (-215:Assertion failed)` | Camera issue | Check camera connection |
| `ConnectionRefusedError` | Server not running | Start server first |
| `MemoryError` | Out of RAM | Lower resolution, close apps |
| `TimeoutError` | Network issue | Check connection |

## Still Having Issues?

1. **Update dependencies:**
   ```bash
   pip install --upgrade -r requirements.txt
   ```

2. **Try different Python version:**
   - Recommended: Python 3.8, 3.9, or 3.10

3. **Check system requirements:**
   - Minimum: 4GB RAM, dual-core CPU
   - Recommended: 8GB RAM, quad-core CPU, GPU

4. **Report bug:**
   - Include error messages
   - Provide system info
   - Describe steps to reproduce

---

For additional help, consult the documentation or community forums.
