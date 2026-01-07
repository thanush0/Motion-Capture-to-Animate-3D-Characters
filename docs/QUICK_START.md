# Quick Start Guide

Get up and running with the Human Motion Capture System in 5 minutes!

## Prerequisites

- Python 3.8 or higher
- Webcam
- (Optional) Blender 3.0+ for 3D animation

## Installation

### 1. Clone or Download the Project

```bash
# If using git:
git clone <repository-url>
cd motion-capture-system

# Or download and extract the ZIP file
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Verify Installation

```bash
python test_installation.py
```

You should see ✓ marks for all required components.

## Your First Capture

### Option A: Simple Demo (Recommended for First Time)

Run the simple demo to verify everything works:

```bash
python demo_simple.py
```

- You'll see your webcam feed with pose detection
- Green skeleton overlay shows detected body
- Press **Q** to quit
- Press **S** to take a screenshot

### Option B: Full Application

Run the complete motion capture system:

```bash
python main.py --mode live
```

This includes:
- Real-time pose detection
- Joint angle calculation
- Motion smoothing
- Data visualization

## Animating a 3D Character in Blender

### Step 1: Get a Character

**Easiest method - Download from Mixamo:**

1. Go to https://www.mixamo.com (free account required)
2. Click "Characters"
3. Select any character (try "Y Bot" for simplicity)
4. Download with settings:
   - Format: **FBX (.fbx)**
   - Pose: **T-Pose**
   - Skin: **With Skin**
5. Save to the `models/` directory

### Step 2: Set Up Blender

1. Open Blender
2. Delete the default cube (X key)
3. Import your character:
   - File > Import > FBX (.fbx)
   - Select your downloaded character
   - Click "Import FBX"

4. Load the receiver script:
   - Switch to **"Scripting"** workspace (top menu bar)
   - Click **"Open"** in Text Editor
   - Navigate to `blender/blender_receiver.py`
   - Click **"Run Script"** (or Alt+P)

### Step 3: Connect Everything

**Terminal 1 - Start Motion Capture:**
```bash
python main.py --mode live --stream socket
```

**Blender:**
1. Select your character's armature (click the skeleton, not the mesh)
2. Press **N** key to open sidebar
3. Find **"Motion Capture"** tab
4. Click **"Start Receiving"**

**Your character should now copy your movements! 🎉**

## Troubleshooting

### "No module named 'mediapipe'"
```bash
pip install mediapipe opencv-python numpy scipy pyyaml
```

### "No pose detected"
- Ensure your full body is visible in the camera
- Improve lighting
- Move closer to camera

### "Connection failed" in Blender
- Make sure you ran the Python script first
- Check that port 9999 is not blocked
- Try restarting both applications

### Character not moving in Blender
- Verify armature is selected
- Check bone names in console output
- Ensure motion capture is running

## Next Steps

### Record Animation

In Blender:
1. Enable auto-keyframe (record button in timeline)
2. Start receiving motion data
3. Perform your movement
4. Press ESC to stop
5. Your animation is now recorded as keyframes!

### Export Animation

1. File > Export > FBX (.fbx)
2. Check "Baked Animation"
3. Set frame range
4. Export for use in games or other software

### Try Different Demos

```bash
# Visualize joint angles
python demo_angle_visualization.py

# Full pipeline with streaming
python demo_full_pipeline.py

# Process a video file
python main.py --mode video --input your_video.mp4
```

## Configuration

Edit `config.yaml` to customize:

```yaml
# Camera settings
camera:
  resolution:
    width: 1280
    height: 720
  fps: 30

# Smoothing (reduce jitter)
motion_analysis:
  smoothing:
    enabled: true
    type: "one_euro"
    beta: 0.007

# Visualization
visualization:
  enabled: true
  mirror_display: true  # Mirror webcam (helpful!)
```

## Tips for Best Results

### Camera Setup
- Position camera at chest height
- Stand 2-3 meters from camera
- Ensure full body is visible
- Good lighting is essential

### Performance
- Start with simple movements
- Avoid rapid motions initially
- Let the system calibrate (first few seconds)

### Blender
- Use characters in T-pose for best results
- Scale character to ~2 Blender units tall
- Parent mesh to armature with "Automatic Weights"

## Common Use Cases

### 1. Game Animation
- Capture various movements
- Export as FBX
- Import to Unity/Unreal

### 2. Video Production
- Animate 3D characters
- Render in Blender
- Use in video projects

### 3. Motion Analysis
- Study body mechanics
- Analyze joint angles
- Export data for research

### 4. Virtual Production
- Real-time character control
- Live performances
- Virtual YouTuber/VTuber

## Command Reference

```bash
# Live webcam capture
python main.py --mode live

# Process video file
python main.py --mode video --input dance.mp4

# Stream to Blender
python main.py --mode live --stream socket

# Save to file
python main.py --mode live --stream file

# Use custom config
python main.py --mode live --config my_config.yaml
```

## Getting Help

1. Check the full documentation in `docs/`
2. Review troubleshooting guide
3. Test with `test_installation.py`
4. Try the simple demos first

## What's Next?

- Read the [Architecture Guide](ARCHITECTURE.md)
- Explore [Advanced Features](ADVANCED_FEATURES.md)
- Check out [Blender Integration](../blender/README_BLENDER.md)
- Learn about [Custom Bone Mapping](CUSTOM_MAPPING.md)

---

**Congratulations!** You're now capturing motion and animating 3D characters! 🚀

For more advanced usage, continue to the full documentation.
