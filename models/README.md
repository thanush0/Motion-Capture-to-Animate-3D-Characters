# 3D Models Guide

This directory is for storing your rigged 3D characters for motion capture.

## Getting Characters

### Option 1: Mixamo (Recommended for Beginners)

**Mixamo** provides free, pre-rigged characters perfect for motion capture.

**Steps:**
1. Visit https://www.mixamo.com (free account required)
2. Browse the "Characters" section
3. Select a character you like
4. Download with these settings:
   - Format: FBX (.fbx)
   - Pose: T-Pose
   - Skin: With Skin
5. Save to this directory

**Popular Mixamo Characters:**
- Mannequin (Simple, great for testing)
- Y Bot (Minimal design)
- X Bot (Alternative mannequin)
- Various realistic characters

### Option 2: Create Your Own

**Using Blender + Rigify:**

1. Create or import your character mesh
2. Enable Rigify addon:
   - Edit > Preferences > Add-ons
   - Search "Rigify"
   - Enable the checkbox

3. Add meta-rig:
   - Add > Armature > Basic > Basic Human (Meta-Rig)
   - Scale and position to match your character
   - Tab to Edit Mode
   - Adjust bone positions to match character proportions

4. Generate rig:
   - Tab to Object Mode
   - Select armature
   - In Armature properties, click "Generate Rig"

5. Skin character:
   - Select mesh, then armature (Shift+Click)
   - Ctrl+P > Armature Deform > With Automatic Weights

**Using Auto-Rig Pro (Commercial Addon):**
- https://blendermarket.com/products/auto-rig-pro
- Provides one-click rigging
- Advanced features for complex characters

### Option 3: Free Resources

**Recommended Sites:**

1. **Sketchfab** (https://sketchfab.com)
   - Filter by: Free, Rigged, Downloadable
   - Huge variety of characters
   - Check license before use

2. **Free3D** (https://free3d.com)
   - Search: "rigged character"
   - Many free options
   - Mixed quality

3. **TurboSquid Free** (https://www.turbosquid.com/Search/3D-Models/free)
   - Professional quality
   - Some free rigged characters
   - Check license terms

4. **Blender Cloud** (https://cloud.blender.org)
   - High-quality characters
   - Rigify-compatible
   - Requires subscription

5. **Character Creator** (Reallusion)
   - Free base characters
   - Export to FBX
   - Professional quality

## Character Requirements

For the motion capture system to work, characters must meet these requirements:

### Essential Requirements

✅ **Humanoid skeleton** - Two arms, two legs, torso, head
✅ **Rigged armature** - Bones controlling the mesh
✅ **Standard proportions** - Approximately human-like
✅ **Clean topology** - No errors in mesh

### Recommended

✅ **T-pose or A-pose** - Standard rest pose
✅ **Symmetric rig** - Left/right sides mirror each other
✅ **Standard bone names** - See naming convention below
✅ **FBX or BLEND format** - Widely supported

### Not Required (But Helpful)

- Facial rig (not used by basic system)
- Finger bones (optional, can be added)
- IK controls (can be baked out)
- Blend shapes/shape keys

## File Formats

### Recommended: FBX (.fbx)
- Universal format
- Preserves rigging
- Works with Blender, Unity, Unreal, etc.
- **Best for: Everything**

### Also Supported:
- **.blend** - Native Blender format
- **.dae** (Collada) - Open format, good compatibility
- **.gltf/.glb** - Modern, web-friendly
- **.obj** - Mesh only (no rigging)

## Bone Naming Conventions

The system supports multiple naming conventions:

### Standard Names (Generic)
```
Hips, Spine, Chest, Neck, Head
LeftShoulder, LeftArm, LeftForeArm, LeftHand
RightShoulder, RightArm, RightForeArm, RightHand
LeftUpLeg, LeftLeg, LeftFoot
RightUpLeg, RightLeg, RightFoot
```

### Rigify (Blender)
```
torso, spine, chest, neck, head
shoulder.L, upper_arm.L, forearm.L, hand.L
shoulder.R, upper_arm.R, forearm.R, hand.R
thigh.L, shin.L, foot.L
thigh.R, shin.R, foot.R
```

### Mixamo
```
mixamorig:Hips, mixamorig:Spine, mixamorig:Spine2, mixamorig:Neck, mixamorig:Head
mixamorig:LeftShoulder, mixamorig:LeftArm, mixamorig:LeftForeArm, mixamorig:LeftHand
mixamorig:RightShoulder, mixamorig:RightArm, mixamorig:RightForeArm, mixamorig:RightHand
mixamorig:LeftUpLeg, mixamorig:LeftLeg, mixamorig:LeftFoot
mixamorig:RightUpLeg, mixamorig:RightLeg, mixamorig:RightFoot
```

The system automatically detects and maps bone names!

## Testing Your Character

### In Blender:

1. Import character: File > Import > FBX
2. Select armature
3. Switch to Pose Mode (Ctrl+Tab)
4. Select bones and rotate (R key)
5. Check if mesh deforms correctly

### Common Issues:

**Mesh doesn't move with bones**
- Solution: Re-parent mesh to armature with automatic weights

**Bones in wrong orientation**
- Solution: Recalculate bone roll in Edit Mode

**Strange deformations**
- Solution: Paint weight maps manually (Weight Paint Mode)

**Character facing wrong direction**
- Solution: Rotate armature in Object Mode

## Directory Structure

Organize your models like this:

```
models/
├── README.md (this file)
├── humanoid/
│   ├── male_01.fbx
│   ├── female_01.fbx
│   └── child_01.fbx
├── stylized/
│   ├── cartoon_character.fbx
│   └── anime_character.blend
├── creatures/
│   ├── robot.fbx
│   └── alien.fbx
└── test/
    └── simple_mannequin.fbx
```

## Example Characters Included

*Note: No characters are included by default due to licensing.*

To get started quickly, download:
- **Mannequin from Mixamo** - Simple, perfect for testing
- Or use the Blender rigging tutorial above

## Character Showcase

Once you have working characters, you can showcase them:

1. Capture motion with your character
2. Render in Blender
3. Export video or images
4. Share your results!

## Advanced: Creating Custom Characters

### Full Pipeline:

1. **Model** - Create mesh in Blender or external tool
2. **UV Unwrap** - Create texture coordinates
3. **Texture** - Paint or apply materials
4. **Rig** - Add armature and bind to mesh
5. **Weight Paint** - Fine-tune deformations
6. **Test** - Verify rig works correctly
7. **Export** - Save in FBX format

### Tools:

- **Blender** - Free, complete solution
- **MakeHuman** - Free character generator
- **Character Creator** - Professional tool
- **Daz3D** - High-quality characters
- **Maya/3ds Max** - Industry standard (paid)

## Licensing Notes

When using downloaded characters:

⚠️ **Always check the license!**

Common licenses:
- **CC0** - Public domain, use freely
- **CC-BY** - Free use, credit required
- **Personal Use** - Non-commercial only
- **Royalty Free** - Commercial use allowed
- **Editorial Use** - Limited use cases

When in doubt, contact the creator or use Mixamo characters (free for all use).

## Resources

### Tutorials
- Blender Guru: Character Modeling
- CG Cookie: Rigging in Blender
- Mixamo: Getting Started

### Communities
- r/blender
- Blender Artists Forum
- CGSociety

### Further Reading
- Blender Manual: Rigging
- Rigify Documentation
- FBX Format Specification

## Support

Need help with characters? Check:
1. Blender documentation
2. Community forums
3. Video tutorials
4. Project issues page

---

Happy character creation! 🎨
