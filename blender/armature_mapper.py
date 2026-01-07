"""
Utilities for mapping motion data to different armature rigs.
"""

import bpy
from typing import Dict, List, Optional, Tuple


class ArmatureMapper:
    """Map motion data to different armature structures."""
    
    def __init__(self, armature_obj: bpy.types.Object):
        """
        Initialize armature mapper.
        
        Args:
            armature_obj: Blender armature object
        """
        if armature_obj.type != 'ARMATURE':
            raise ValueError("Object is not an armature")
        
        self.armature = armature_obj
        self.bone_names = [bone.name for bone in armature_obj.pose.bones]
        
    def detect_rig_type(self) -> str:
        """
        Detect rig type based on bone naming.
        
        Returns:
            Rig type name
        """
        # Check for common rig types
        if any('.L' in name or '.R' in name for name in self.bone_names):
            return "rigify"
        elif any('mixamorig:' in name for name in self.bone_names):
            return "mixamo"
        elif any(name.startswith('DEF-') for name in self.bone_names):
            return "rigify_generated"
        else:
            return "generic"
    
    def create_mapping(self, rig_type: Optional[str] = None) -> Dict[str, str]:
        """
        Create bone mapping for specific rig type.
        
        Args:
            rig_type: Rig type (auto-detect if None)
        
        Returns:
            Mapping dictionary
        """
        if rig_type is None:
            rig_type = self.detect_rig_type()
        
        print(f"Detected rig type: {rig_type}")
        
        if rig_type == "rigify":
            return self._create_rigify_mapping()
        elif rig_type == "mixamo":
            return self._create_mixamo_mapping()
        else:
            return self._create_generic_mapping()
    
    def _create_rigify_mapping(self) -> Dict[str, str]:
        """Create mapping for Rigify rigs."""
        mapping = {}
        
        # Rigify naming convention
        rig_map = {
            'hips': 'torso',
            'spine': 'spine',
            'chest': 'chest',
            'neck': 'neck',
            'head': 'head',
            
            'left_shoulder': 'shoulder.L',
            'left_upper_arm': 'upper_arm.L',
            'left_forearm': 'forearm.L',
            'left_hand': 'hand.L',
            
            'right_shoulder': 'shoulder.R',
            'right_upper_arm': 'upper_arm.R',
            'right_forearm': 'forearm.R',
            'right_hand': 'hand.R',
            
            'left_upper_leg': 'thigh.L',
            'left_lower_leg': 'shin.L',
            'left_foot': 'foot.L',
            
            'right_upper_leg': 'thigh.R',
            'right_lower_leg': 'shin.R',
            'right_foot': 'foot.R',
        }
        
        # Find matching bones
        for standard, rigify_name in rig_map.items():
            if rigify_name in self.bone_names:
                mapping[standard] = rigify_name
        
        return mapping
    
    def _create_mixamo_mapping(self) -> Dict[str, str]:
        """Create mapping for Mixamo rigs."""
        mapping = {}
        
        # Mixamo naming convention
        mixamo_map = {
            'hips': 'mixamorig:Hips',
            'spine': 'mixamorig:Spine',
            'chest': 'mixamorig:Spine2',
            'neck': 'mixamorig:Neck',
            'head': 'mixamorig:Head',
            
            'left_shoulder': 'mixamorig:LeftShoulder',
            'left_upper_arm': 'mixamorig:LeftArm',
            'left_forearm': 'mixamorig:LeftForeArm',
            'left_hand': 'mixamorig:LeftHand',
            
            'right_shoulder': 'mixamorig:RightShoulder',
            'right_upper_arm': 'mixamorig:RightArm',
            'right_forearm': 'mixamorig:RightForeArm',
            'right_hand': 'mixamorig:RightHand',
            
            'left_upper_leg': 'mixamorig:LeftUpLeg',
            'left_lower_leg': 'mixamorig:LeftLeg',
            'left_foot': 'mixamorig:LeftFoot',
            
            'right_upper_leg': 'mixamorig:RightUpLeg',
            'right_lower_leg': 'mixamorig:RightLeg',
            'right_foot': 'mixamorig:RightFoot',
        }
        
        # Find matching bones
        for standard, mixamo_name in mixamo_map.items():
            if mixamo_name in self.bone_names:
                mapping[standard] = mixamo_name
        
        return mapping
    
    def _create_generic_mapping(self) -> Dict[str, str]:
        """Create generic mapping by fuzzy matching."""
        mapping = {}
        
        # Keywords for each standard bone
        keywords = {
            'hips': ['hip', 'pelvi', 'root'],
            'spine': ['spine', 'back'],
            'chest': ['chest', 'torso', 'upper'],
            'neck': ['neck'],
            'head': ['head'],
            
            'left_shoulder': ['shoulder', 'left', 'l'],
            'left_upper_arm': ['arm', 'upper', 'left', 'l'],
            'left_forearm': ['forearm', 'lower', 'left', 'l'],
            'left_hand': ['hand', 'left', 'l'],
            
            'right_shoulder': ['shoulder', 'right', 'r'],
            'right_upper_arm': ['arm', 'upper', 'right', 'r'],
            'right_forearm': ['forearm', 'lower', 'right', 'r'],
            'right_hand': ['hand', 'right', 'r'],
            
            'left_upper_leg': ['thigh', 'leg', 'upper', 'left', 'l'],
            'left_lower_leg': ['shin', 'leg', 'lower', 'left', 'l'],
            'left_foot': ['foot', 'left', 'l'],
            
            'right_upper_leg': ['thigh', 'leg', 'upper', 'right', 'r'],
            'right_lower_leg': ['shin', 'leg', 'lower', 'right', 'r'],
            'right_foot': ['foot', 'right', 'r'],
        }
        
        # Fuzzy match
        for standard, keys in keywords.items():
            best_match = None
            best_score = 0
            
            for bone_name in self.bone_names:
                bone_lower = bone_name.lower()
                score = sum(1 for key in keys if key in bone_lower)
                
                if score > best_score:
                    best_score = score
                    best_match = bone_name
            
            if best_match and best_score >= 2:
                mapping[standard] = best_match
        
        return mapping
    
    def print_bone_hierarchy(self, parent: Optional[bpy.types.Bone] = None, 
                           indent: int = 0) -> None:
        """Print bone hierarchy for debugging."""
        bones = self.armature.data.bones
        
        if parent is None:
            # Print root bones
            for bone in bones:
                if bone.parent is None:
                    print("  " * indent + bone.name)
                    self._print_children(bone, indent + 1)
        else:
            self._print_children(parent, indent)
    
    def _print_children(self, bone: bpy.types.Bone, indent: int) -> None:
        """Print children bones recursively."""
        for child in bone.children:
            print("  " * indent + child.name)
            self._print_children(child, indent + 1)


def auto_rig_character(mesh_obj: bpy.types.Object) -> bpy.types.Object:
    """
    Automatically rig a humanoid character mesh.
    
    Args:
        mesh_obj: Mesh object to rig
    
    Returns:
        Created armature object
    """
    # This is a simplified auto-rigging function
    # For production use, consider using Rigify or external tools
    
    if mesh_obj.type != 'MESH':
        raise ValueError("Object is not a mesh")
    
    # Create armature
    bpy.ops.object.armature_add(location=mesh_obj.location)
    armature = bpy.context.active_object
    armature.name = f"{mesh_obj.name}_Armature"
    
    # Enter edit mode to add bones
    bpy.ops.object.mode_set(mode='EDIT')
    
    # This would require complex logic to automatically place bones
    # For now, return the basic armature
    print("Auto-rigging requires manual bone placement")
    print("Consider using Rigify or importing a pre-rigged character")
    
    bpy.ops.object.mode_set(mode='OBJECT')
    
    return armature


# Utility functions
def get_selected_armature() -> Optional[bpy.types.Object]:
    """Get currently selected armature."""
    for obj in bpy.context.selected_objects:
        if obj.type == 'ARMATURE':
            return obj
    return None


def list_all_armatures() -> List[bpy.types.Object]:
    """List all armatures in scene."""
    return [obj for obj in bpy.data.objects if obj.type == 'ARMATURE']
