# Blender Integration Guide

This guide explains how to use the motion capture system with Blender to animate 3D characters.

## Quick Start

### 1. Prepare Your Character

You need a rigged 3D character with an armature. You can:

- **Use a pre-rigged character** from:
  - Mixamo (https://www.mixamo.com) - Free rigged characters
  - Blender Cloud - Community assets
  - TurboSquid, Sketchfab, etc.

- **Rig your own character** using:
  - Rigify addon (built into Blender)
  - Auto-rig Pro addon
  - Manual rigging

### 2. Load the Receiver Script

1. Open Blender
2. Switch to the "Scripting" workspace (top menu)
3. Click "Open" in the Text Editor
4. Navigate to `blender/blender_receiver.py` and open it
5. Click "Run Script" (or press Alt+P)

### 3. Start Motion Capture

1. Select your rigged character's armature
2. Press `N` to open the sidebar in 3D View
3. Find the "Motion Capture" tab
4. Click "Start Receiving"

### 4. Run the Motion Capture System

In a terminal, start the motion capture:

```bash
python main.py --mode live --stream socket
```

Your Blender character should now mirror your movements!

## Supported Rig Types

The system automatically detects and maps to these rig types:

### Rigify (Blender Default)
- Bone naming: `upper_arm.L`, `upper_arm.R`, etc.
- Most flexible for customization

### Mixamo
- Bone naming: `mixamorig:LeftArm`, `mixamorig:RightArm`, etc.
- Widely used, compatible with many characters

### Generic
- Automatic fuzzy matching for custom rigs
- Works with most humanoid skeletons

## Bone Mapping

The system maps human joints to character bones:

| Human Joint | Rigify | Mixamo | Generic |
|------------|--------|--------|---------|
| Hips | torso | mixamorig:Hips | *hips* |
| Spine | spine | mixamorig:Spine | *spine* |
| Chest | chest | mixamorig:Spine2 | *chest* |
| Left Shoulder | shoulder.L | mixamorig:LeftShoulder | *LeftShoulder* |
| Left Upper Arm | upper_arm.L | mixamorig:LeftArm | *LeftArm* |
| Left Forearm | forearm.L | mixamorig:LeftForeArm | *LeftForeArm* |

*And so on for all major bones...*

## Recording Animation

To record the animation as keyframes:

1. Enable auto-keyframe: Click the record button in the timeline (or press the button next to the playhead)
2. Start receiving motion data
3. Perform your motion
4. Stop receiving (press ESC)
5. Your animation is now keyframed and can be edited

## Tips for Best Results

### Character Setup
- Use characters in T-pose or A-pose for calibration
- Ensure armature is at scene origin (0,0,0)
- Scale armature appropriately (height ~2 Blender units)

### Motion Capture
- Stand in front of camera, well-lit
- Ensure full body is visible
- Avoid rapid movements initially
- Calibrate by standing in T-pose

### Blender Settings
- Set frame rate to 30 FPS (Scene Properties)
- Use Euler rotation mode for bones
- Parent character mesh to armature with "Automatic Weights"

## Troubleshooting

### Character not moving
1. Check armature is selected
2. Verify bone names match (see console output)
3. Ensure motion capture system is running
4. Check connection (localhost:9999)

### Jittery motion
1. Enable smoothing in `config.yaml`
2. Adjust smoothing parameters
3. Use Blender's graph editor to smooth keyframes

### Wrong bone rotations
1. Check bone roll (Edit Mode > Bone Properties)
2. Verify rest pose is correct
3. Adjust rotation mode (Quaternion vs Euler)

### Connection failed
1. Verify port is not in use
2. Check firewall settings
3. Try different port in config

## Advanced Usage

### Custom Bone Mapping

Edit the bone mapping in `blender_receiver.py`:

```python
# Custom mapping
custom_map = {
    'hips': 'MyHipBone',
    'left_upper_arm': 'MyLeftArmBone',
    # ... etc
}
```

### Multiple Characters

To control multiple characters:

1. Use different ports for each character
2. Modify `SERVER_PORT` in the script
3. Run multiple instances of the receiver

### Export Animation

After recording:

1. File > Export > FBX (.fbx)
2. Enable "Baked Animation"
3. Set frame range
4. Export for use in games/other software

## Getting Pre-Rigged Characters

### Free Resources

**Mixamo**
1. Go to https://www.mixamo.com
2. Download a character (FBX format)
3. File > Import > FBX in Blender
4. Character is ready to use!

**Blender Cloud**
- https://cloud.blender.org/p/characters
- High-quality rigged characters
- Requires subscription

**Free3D, CGTrader**
- Search for "rigged character"
- Many free options available
- Check license terms

### Creating Your Own Rig

Using Rigify (built into Blender):

1. Enable Rigify addon: Edit > Preferences > Add-ons > Search "Rigify"
2. Add > Armature > Basic > Basic Human (Meta-Rig)
3. Scale and position bones to match your character
4. Select armature and click "Generate Rig"
5. Parent your mesh: Select mesh, then armature, Ctrl+P > Automatic Weights

## Example Workflow

### Complete Setup from Scratch

```bash
# 1. Download Mixamo character
# - Visit Mixamo.com
# - Download character in T-pose (FBX)

# 2. Import to Blender
# - File > Import > FBX
# - Import your character

# 3. Set up receiver
# - Open blender_receiver.py in Text Editor
# - Run the script
# - Select character armature
# - Open Motion Capture panel (N key)

# 4. Start motion capture
# Terminal 1:
python main.py --mode live --stream socket

# 5. In Blender
# - Click "Start Receiving" in Motion Capture panel
# - Your character should now follow your movements!

# 6. Record animation
# - Enable auto-keyframe in timeline
# - Perform your motion
# - Press ESC to stop
# - Animation is recorded!
```

## Performance Optimization

For better performance:

```python
# In blender_receiver.py, adjust:
UPDATE_RATE = 30  # Lower for slower computers (e.g., 20)
```

In Blender:
- Use solid shading instead of rendered
- Disable viewport overlays
- Reduce mesh subdivision
- Use simpler materials

## Video Tutorial Outline

1. **Introduction** (0:00-1:00)
   - What is motion capture
   - System overview

2. **Setup** (1:00-3:00)
   - Install dependencies
   - Download character
   - Import to Blender

3. **Configuration** (3:00-5:00)
   - Load receiver script
   - Set up armature
   - Test connection

4. **Recording** (5:00-8:00)
   - Start motion capture
   - Perform motions
   - Record animation

5. **Export** (8:00-10:00)
   - Edit keyframes
   - Export FBX
   - Use in games

## Community & Support

For help and examples:
- Blender Artists Forum
- r/blender on Reddit
- Blender Stack Exchange

## License

This integration is provided under MIT License.
Free to use for personal and commercial projects.
"# Motion-Capture-to-Animate-3D-Characters" 
