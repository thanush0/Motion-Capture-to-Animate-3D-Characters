"""
File-based motion data export (JSON, CSV, BVH).
"""

import json
import csv
import os
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

from ..utils.logger import setup_logger


class MotionWriter:
    """Write motion data to files."""
    
    def __init__(self, output_dir: str = "output", format: str = "json"):
        """
        Initialize motion writer.
        
        Args:
            output_dir: Output directory
            format: Output format ("json", "csv", "bvh")
        """
        self.output_dir = output_dir
        self.format = format.lower()
        self.logger = setup_logger("MotionWriter")
        
        # Create output directory
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        
        # Initialize data storage
        self.frames = []
        self.metadata = {}
        
        self.logger.info(f"Motion writer initialized: {output_dir} ({format})")
    
    def add_metadata(self, key: str, value: Any) -> None:
        """Add metadata."""
        self.metadata[key] = value
    
    def write_frame(self, frame_data: Dict[str, Any]) -> None:
        """
        Write a single frame.
        
        Args:
            frame_data: Frame data dictionary
        """
        self.frames.append(frame_data)
    
    def save(self, filename: Optional[str] = None) -> str:
        """
        Save all frames to file.
        
        Args:
            filename: Output filename (auto-generated if None)
        
        Returns:
            Path to saved file
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"motion_capture_{timestamp}.{self.format}"
        
        output_path = os.path.join(self.output_dir, filename)
        
        if self.format == "json":
            self._save_json(output_path)
        elif self.format == "csv":
            self._save_csv(output_path)
        elif self.format == "bvh":
            self._save_bvh(output_path)
        else:
            raise ValueError(f"Unknown format: {self.format}")
        
        self.logger.info(f"Saved {len(self.frames)} frames to {output_path}")
        return output_path
    
    def _save_json(self, output_path: str) -> None:
        """Save as JSON."""
        data = {
            'metadata': self.metadata,
            'frame_count': len(self.frames),
            'frames': self.frames
        }
        
        with open(output_path, 'w') as f:
            json.dump(data, f, indent=2)
    
    def _save_csv(self, output_path: str) -> None:
        """Save as CSV."""
        if not self.frames:
            return
        
        # Flatten frame data for CSV
        with open(output_path, 'w', newline='') as f:
            writer = csv.writer(f)
            
            # Write header
            header = ['frame_number', 'timestamp', 'confidence']
            
            # Add bone rotation columns
            if 'bone_rotations' in self.frames[0]:
                bone_names = list(self.frames[0]['bone_rotations'].keys())
                for bone in bone_names:
                    header.extend([f'{bone}_x', f'{bone}_y', f'{bone}_z'])
            
            writer.writerow(header)
            
            # Write data
            for frame in self.frames:
                row = [
                    frame.get('frame_number', 0),
                    frame.get('timestamp', 0.0),
                    frame.get('confidence', 1.0)
                ]
                
                # Add bone rotations
                if 'bone_rotations' in frame:
                    for bone in bone_names:
                        rotation = frame['bone_rotations'].get(bone, [0, 0, 0])
                        row.extend(rotation)
                
                writer.writerow(row)
    
    def _save_bvh(self, output_path: str) -> None:
        """Save as BVH (Biovision Hierarchy) format."""
        if not self.frames:
            return
        
        with open(output_path, 'w') as f:
            # Write BVH header
            f.write("HIERARCHY\n")
            self._write_bvh_hierarchy(f)
            
            # Write motion data
            f.write("MOTION\n")
            f.write(f"Frames: {len(self.frames)}\n")
            
            # Calculate frame time (assuming 30 FPS if not specified)
            fps = self.metadata.get('fps', 30)
            frame_time = 1.0 / fps
            f.write(f"Frame Time: {frame_time}\n")
            
            # Write frame data
            for frame in self.frames:
                self._write_bvh_frame(f, frame)
    
    def _write_bvh_hierarchy(self, f) -> None:
        """Write BVH hierarchy section."""
        # Simplified hierarchy for humanoid rig
        f.write("ROOT Hips\n")
        f.write("{\n")
        f.write("  OFFSET 0.0 0.0 0.0\n")
        f.write("  CHANNELS 6 Xposition Yposition Zposition Zrotation Xrotation Yrotation\n")
        
        # Spine
        f.write("  JOINT Spine\n")
        f.write("  {\n")
        f.write("    OFFSET 0.0 0.1 0.0\n")
        f.write("    CHANNELS 3 Zrotation Xrotation Yrotation\n")
        
        # Chest
        f.write("    JOINT Chest\n")
        f.write("    {\n")
        f.write("      OFFSET 0.0 0.1 0.0\n")
        f.write("      CHANNELS 3 Zrotation Xrotation Yrotation\n")
        
        # Left arm
        f.write("      JOINT LeftShoulder\n")
        f.write("      {\n")
        f.write("        OFFSET 0.15 0.05 0.0\n")
        f.write("        CHANNELS 3 Zrotation Xrotation Yrotation\n")
        f.write("        JOINT LeftArm\n")
        f.write("        {\n")
        f.write("          OFFSET 0.25 0.0 0.0\n")
        f.write("          CHANNELS 3 Zrotation Xrotation Yrotation\n")
        f.write("          End Site\n")
        f.write("          {\n")
        f.write("            OFFSET 0.25 0.0 0.0\n")
        f.write("          }\n")
        f.write("        }\n")
        f.write("      }\n")
        
        # Right arm (symmetric)
        f.write("      JOINT RightShoulder\n")
        f.write("      {\n")
        f.write("        OFFSET -0.15 0.05 0.0\n")
        f.write("        CHANNELS 3 Zrotation Xrotation Yrotation\n")
        f.write("        JOINT RightArm\n")
        f.write("        {\n")
        f.write("          OFFSET -0.25 0.0 0.0\n")
        f.write("          CHANNELS 3 Zrotation Xrotation Yrotation\n")
        f.write("          End Site\n")
        f.write("          {\n")
        f.write("            OFFSET -0.25 0.0 0.0\n")
        f.write("          }\n")
        f.write("        }\n")
        f.write("      }\n")
        
        f.write("    }\n")  # Close Chest
        f.write("  }\n")  # Close Spine
        
        # Left leg
        f.write("  JOINT LeftUpLeg\n")
        f.write("  {\n")
        f.write("    OFFSET 0.1 0.0 0.0\n")
        f.write("    CHANNELS 3 Zrotation Xrotation Yrotation\n")
        f.write("    JOINT LeftLeg\n")
        f.write("    {\n")
        f.write("      OFFSET 0.0 -0.4 0.0\n")
        f.write("      CHANNELS 3 Zrotation Xrotation Yrotation\n")
        f.write("      End Site\n")
        f.write("      {\n")
        f.write("        OFFSET 0.0 -0.4 0.0\n")
        f.write("      }\n")
        f.write("    }\n")
        f.write("  }\n")
        
        # Right leg
        f.write("  JOINT RightUpLeg\n")
        f.write("  {\n")
        f.write("    OFFSET -0.1 0.0 0.0\n")
        f.write("    CHANNELS 3 Zrotation Xrotation Yrotation\n")
        f.write("    JOINT RightLeg\n")
        f.write("    {\n")
        f.write("      OFFSET 0.0 -0.4 0.0\n")
        f.write("      CHANNELS 3 Zrotation Xrotation Yrotation\n")
        f.write("      End Site\n")
        f.write("      {\n")
        f.write("        OFFSET 0.0 -0.4 0.0\n")
        f.write("      }\n")
        f.write("    }\n")
        f.write("  }\n")
        
        f.write("}\n")  # Close ROOT
    
    def _write_bvh_frame(self, f, frame: Dict[str, Any]) -> None:
        """Write a single BVH frame."""
        values = []
        
        # Root position
        root_pos = frame.get('root_position', [0, 0, 0])
        values.extend(root_pos)
        
        # Root rotation (hips)
        hips_rot = frame.get('bone_rotations', {}).get('hips', [0, 0, 0])
        values.extend(hips_rot)
        
        # Other joint rotations (in hierarchy order)
        joint_order = [
            'spine', 'chest',
            'left_shoulder', 'left_upper_arm',
            'right_shoulder', 'right_upper_arm',
            'left_upper_leg', 'left_lower_leg',
            'right_upper_leg', 'right_lower_leg'
        ]
        
        for joint in joint_order:
            rotation = frame.get('bone_rotations', {}).get(joint, [0, 0, 0])
            values.extend(rotation)
        
        # Write frame line
        f.write(" ".join(f"{v:.6f}" for v in values) + "\n")
    
    def clear(self) -> None:
        """Clear all stored frames."""
        self.frames.clear()
        self.metadata.clear()


class MotionReader:
    """Read motion data from files."""
    
    def __init__(self, file_path: str):
        """
        Initialize motion reader.
        
        Args:
            file_path: Input file path
        """
        self.file_path = file_path
        self.logger = setup_logger("MotionReader")
        
        # Detect format from extension
        self.format = Path(file_path).suffix[1:].lower()
    
    def load(self) -> Dict[str, Any]:
        """
        Load motion data from file.
        
        Returns:
            Dictionary with metadata and frames
        """
        if self.format == "json":
            return self._load_json()
        elif self.format == "csv":
            return self._load_csv()
        elif self.format == "bvh":
            return self._load_bvh()
        else:
            raise ValueError(f"Unknown format: {self.format}")
    
    def _load_json(self) -> Dict[str, Any]:
        """Load JSON file."""
        with open(self.file_path, 'r') as f:
            data = json.load(f)
        
        self.logger.info(f"Loaded {len(data.get('frames', []))} frames from JSON")
        return data
    
    def _load_csv(self) -> Dict[str, Any]:
        """Load CSV file."""
        frames = []
        
        with open(self.file_path, 'r') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                frame = {
                    'frame_number': int(row['frame_number']),
                    'timestamp': float(row['timestamp']),
                    'confidence': float(row['confidence']),
                    'bone_rotations': {}
                }
                
                # Parse bone rotations
                for key in row.keys():
                    if key.endswith('_x'):
                        bone_name = key[:-2]
                        rotation = [
                            float(row[f'{bone_name}_x']),
                            float(row[f'{bone_name}_y']),
                            float(row[f'{bone_name}_z'])
                        ]
                        frame['bone_rotations'][bone_name] = rotation
                
                frames.append(frame)
        
        self.logger.info(f"Loaded {len(frames)} frames from CSV")
        return {'metadata': {}, 'frames': frames}
    
    def _load_bvh(self) -> Dict[str, Any]:
        """Load BVH file (simplified parser)."""
        # BVH parsing is complex, this is a basic implementation
        # For production use, consider using a dedicated BVH library
        
        self.logger.warning("BVH loading is simplified and may not support all features")
        
        with open(self.file_path, 'r') as f:
            lines = f.readlines()
        
        # Find MOTION section
        motion_idx = None
        for i, line in enumerate(lines):
            if line.strip() == "MOTION":
                motion_idx = i
                break
        
        if motion_idx is None:
            raise ValueError("Invalid BVH file: MOTION section not found")
        
        # Parse metadata
        frame_count = int(lines[motion_idx + 1].split(':')[1].strip())
        frame_time = float(lines[motion_idx + 2].split(':')[1].strip())
        
        # Parse frames
        frames = []
        for i in range(motion_idx + 3, motion_idx + 3 + frame_count):
            if i >= len(lines):
                break
            
            values = [float(v) for v in lines[i].split()]
            
            # Extract data (simplified)
            frame = {
                'frame_number': i - (motion_idx + 3),
                'timestamp': (i - (motion_idx + 3)) * frame_time,
                'root_position': values[:3] if len(values) >= 3 else [0, 0, 0],
                'bone_rotations': {}
            }
            
            frames.append(frame)
        
        self.logger.info(f"Loaded {len(frames)} frames from BVH")
        return {
            'metadata': {'fps': 1.0 / frame_time, 'frame_count': frame_count},
            'frames': frames
        }
