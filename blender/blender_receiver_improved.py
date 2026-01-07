"""
IMPROVED Blender script to receive and apply motion data to rigged character.

Key improvements:
- Non-blocking socket operations with timeout
- Automatic reconnection on disconnect
- Proper error handling and cleanup
- Protection against Blender UI freezes
- Handles script reloads gracefully

USAGE:
1. Open this script in Blender's Text Editor
2. Select your rigged armature in the scene
3. Click "Run Script" or press Alt+P
4. The script will listen for incoming motion data and animate the character
5. Press ESC to stop

Note: This script requires the character to have an armature with standard bone names.
"""

import bpy
import socket
import json
import threading
import mathutils
import time
from typing import Dict, Any, Optional

# Configuration
SERVER_HOST = "127.0.0.1"  # Use explicit IPv4 instead of localhost
SERVER_PORT = 9999
UPDATE_RATE = 30  # FPS
SOCKET_TIMEOUT = 0.1  # 100ms for non-blocking receives
RECONNECT_INTERVAL = 2.0  # seconds between reconnect attempts


class MotionReceiver:
    """Receives motion data and applies it to Blender armature with robust error handling."""
    
    def __init__(self, armature_name: Optional[str] = None):
        """
        Initialize motion receiver.
        
        Args:
            armature_name: Name of armature object (uses selected if None)
        """
        # Get armature
        if armature_name:
            self.armature = bpy.data.objects.get(armature_name)
        else:
            # Use selected object
            selected = bpy.context.selected_objects
            self.armature = next((obj for obj in selected if obj.type == 'ARMATURE'), None)
        
        if not self.armature:
            raise ValueError("No armature found. Please select an armature object.")
        
        print(f"✓ Using armature: {self.armature.name}")
        
        # Socket setup
        self.socket = None
        self.running = False
        self.connected = False
        self.receive_thread = None
        
        # Motion data
        self.current_frame = {}
        self.frame_number = 0
        self.frames_received = 0
        self.last_frame_time = 0
        
        # Statistics
        self.stats = {
            'received': 0,
            'applied': 0,
            'errors': 0,
            'reconnects': 0
        }
        
        # Bone mapping (MediaPipe naming -> Blender bone names)
        self.bone_map = self._create_bone_mapping()
    
    def _create_bone_mapping(self) -> Dict[str, str]:
        """Create mapping from motion data bone names to Blender bone names."""
        # Get actual bone names from armature
        bone_names = [bone.name for bone in self.armature.pose.bones]
        
        # Create mapping (flexible to handle different naming conventions)
        mapping = {}
        
        # Common bone name variations
        name_variations = {
            'hips': ['Hips', 'hips', 'pelvis', 'Pelvis', 'root', 'Root'],
            'spine': ['Spine', 'spine', 'spine1', 'Spine1'],
            'chest': ['Chest', 'chest', 'spine2', 'Spine2', 'spine3', 'Spine3'],
            'neck': ['Neck', 'neck'],
            'head': ['Head', 'head'],
            
            'left_shoulder': ['LeftShoulder', 'Left Shoulder', 'shoulder.L', 'Shoulder.L'],
            'left_upper_arm': ['LeftArm', 'Left Arm', 'upper_arm.L', 'UpperArm.L', 'arm.L'],
            'left_forearm': ['LeftForeArm', 'Left ForeArm', 'forearm.L', 'ForeArm.L'],
            'left_hand': ['LeftHand', 'Left Hand', 'hand.L', 'Hand.L'],
            
            'right_shoulder': ['RightShoulder', 'Right Shoulder', 'shoulder.R', 'Shoulder.R'],
            'right_upper_arm': ['RightArm', 'Right Arm', 'upper_arm.R', 'UpperArm.R', 'arm.R'],
            'right_forearm': ['RightForeArm', 'Right ForeArm', 'forearm.R', 'ForeArm.R'],
            'right_hand': ['RightHand', 'Right Hand', 'hand.R', 'Hand.R'],
            
            'left_upper_leg': ['LeftUpLeg', 'Left UpLeg', 'thigh.L', 'Thigh.L', 'upper_leg.L'],
            'left_lower_leg': ['LeftLeg', 'Left Leg', 'shin.L', 'Shin.L', 'lower_leg.L'],
            'left_foot': ['LeftFoot', 'Left Foot', 'foot.L', 'Foot.L'],
            
            'right_upper_leg': ['RightUpLeg', 'Right UpLeg', 'thigh.R', 'Thigh.R', 'upper_leg.R'],
            'right_lower_leg': ['RightLeg', 'Right Leg', 'shin.R', 'Shin.R', 'lower_leg.R'],
            'right_foot': ['RightFoot', 'Right Foot', 'foot.R', 'Foot.R'],
        }
        
        # Match bone names
        for standard_name, variations in name_variations.items():
            for variation in variations:
                if variation in bone_names:
                    mapping[standard_name] = variation
                    break
        
        print(f"✓ Bone mapping created: {len(mapping)} bones mapped")
        return mapping
    
    def connect(self, host: str = SERVER_HOST, port: int = SERVER_PORT, timeout: float = 5.0) -> bool:
        """
        Connect to motion data server with timeout and proper configuration.
        
        Args:
            host: Server host
            port: Server port
            timeout: Connection timeout in seconds
        
        Returns:
            True if successful
        """
        try:
            # Close existing socket if any
            if self.socket:
                try:
                    self.socket.close()
                except:
                    pass
            
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            
            # Configure socket for real-time streaming
            self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # Disable Nagle
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)  # Enable keepalive
            
            # Set receive buffer size (64KB)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
            
            # Set timeout for connect operation
            self.socket.settimeout(timeout)
            
            self.socket.connect((host, port))
            
            # Set socket to non-blocking mode with timeout for receive operations
            self.socket.settimeout(SOCKET_TIMEOUT)
            
            self.connected = True
            print(f"✓ Connected to {host}:{port}")
            return True
        except socket.timeout:
            print(f"✗ Connection timeout: {host}:{port}")
            self.connected = False
            return False
        except Exception as e:
            print(f"✗ Connection failed: {type(e).__name__} - {e}")
            self.connected = False
            return False
    
    def start_receiving(self) -> None:
        """Start receiving motion data in background thread."""
        if self.receive_thread and self.receive_thread.is_alive():
            print("⚠ Receive thread already running")
            return
        
        self.running = True
        self.receive_thread = threading.Thread(target=self._receive_loop, daemon=True)
        self.receive_thread.start()
        print("✓ Started receiving motion data")
    
    def _receive_loop(self) -> None:
        """Receive data loop (runs in background thread) with automatic reconnection."""
        import struct
        
        while self.running:
            # Check if connected, if not try to reconnect
            if not self.connected:
                print("⚠ Not connected, attempting to reconnect...")
                if self._reconnect():
                    continue
                else:
                    time.sleep(RECONNECT_INTERVAL)
                    continue
            
            try:
                # Receive message length (4 bytes)
                raw_msglen = self._recvall(4)
                if not raw_msglen:
                    # Connection lost
                    print("⚠ Connection lost (no data)")
                    self.connected = False
                    continue
                
                msglen = struct.unpack('>I', raw_msglen)[0]
                
                # Sanity check message length (prevent memory issues)
                if msglen > 1024 * 1024:  # 1MB max
                    print(f"⚠ Invalid message length: {msglen} bytes, skipping")
                    continue
                
                # Receive message data
                data = self._recvall(msglen)
                if not data:
                    # Connection lost
                    print("⚠ Connection lost (incomplete message)")
                    self.connected = False
                    continue
                
                # Parse JSON
                try:
                    json_str = data.decode('utf-8')
                    frame_data = json.loads(json_str)
                except (UnicodeDecodeError, json.JSONDecodeError) as e:
                    print(f"⚠ Failed to parse frame data: {e}")
                    self.stats['errors'] += 1
                    continue
                
                # Store frame data (atomic update)
                self.current_frame = frame_data
                self.frames_received += 1
                self.last_frame_time = time.time()
                self.stats['received'] += 1
                
            except socket.timeout:
                # Timeout is expected with non-blocking socket, just continue
                continue
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError) as e:
                if self.running:
                    print(f"⚠ Connection error: {type(e).__name__}")
                    self.connected = False
            except Exception as e:
                if self.running:
                    print(f"⚠ Unexpected receive error: {type(e).__name__} - {e}")
                    self.stats['errors'] += 1
                    time.sleep(0.1)
        
        print("✓ Receive loop ended")
    
    def _recvall(self, n: int) -> Optional[bytes]:
        """
        Receive exactly n bytes with non-blocking socket and timeout handling.
        
        This prevents the receive thread from blocking indefinitely.
        """
        data = bytearray()
        start_time = time.time()
        total_timeout = 5.0  # 5 second total timeout for receiving complete message
        
        while len(data) < n:
            try:
                # Calculate remaining time
                elapsed = time.time() - start_time
                if elapsed > total_timeout:
                    print(f"⚠ Timeout receiving {n} bytes (got {len(data)} bytes)")
                    return None
                
                # Try to receive remaining bytes
                packet = self.socket.recv(n - len(data))
                if not packet:
                    # Connection closed
                    return None
                data.extend(packet)
                
            except socket.timeout:
                # Non-blocking timeout - just continue trying
                continue
            except Exception as e:
                print(f"⚠ Error in _recvall: {type(e).__name__}")
                return None
        
        return bytes(data)
    
    def _reconnect(self) -> bool:
        """
        Attempt to reconnect to the server.
        
        Returns:
            True if reconnection successful, False otherwise
        """
        max_attempts = 3
        
        for attempt in range(max_attempts):
            if not self.running:
                return False
            
            print(f"🔄 Reconnection attempt {attempt + 1}/{max_attempts}...")
            
            # Close old socket
            if self.socket:
                try:
                    self.socket.close()
                except:
                    pass
                self.socket = None
            
            # Wait before reconnecting (shorter delay on first attempt)
            delay = 1.0 if attempt == 0 else RECONNECT_INTERVAL
            time.sleep(delay)
            
            # Try to connect
            if self.connect(SERVER_HOST, SERVER_PORT, timeout=3.0):
                self.stats['reconnects'] += 1
                print("✓ Reconnected successfully!")
                return True
        
        print("✗ Reconnection failed after all attempts")
        return False
    
    def apply_frame(self) -> None:
        """Apply current frame data to armature (called from Blender's main thread)."""
        if not self.current_frame:
            return
        
        try:
            # Get bone rotations
            bone_rotations = self.current_frame.get('bone_rotations', {})
            
            # Apply rotations to bones
            for motion_bone_name, rotation in bone_rotations.items():
                blender_bone_name = self.bone_map.get(motion_bone_name)
                
                if blender_bone_name and blender_bone_name in self.armature.pose.bones:
                    pose_bone = self.armature.pose.bones[blender_bone_name]
                    
                    # Convert rotation (degrees to radians, Euler angles)
                    if isinstance(rotation, (list, tuple)) and len(rotation) >= 3:
                        euler = mathutils.Euler((
                            rotation[0] * 0.0174533,  # Convert to radians
                            rotation[1] * 0.0174533,
                            rotation[2] * 0.0174533
                        ), 'XYZ')
                        
                        # Apply rotation
                        pose_bone.rotation_euler = euler
            
            # Apply root position if available
            root_position = self.current_frame.get('root_position')
            if root_position:
                self.armature.location = mathutils.Vector(root_position)
            
            # Insert keyframe if recording
            if bpy.context.scene.tool_settings.use_keyframe_insert_auto:
                self.armature.keyframe_insert(data_path="location", frame=self.frame_number)
                
                for bone_name in self.bone_map.values():
                    if bone_name in self.armature.pose.bones:
                        pose_bone = self.armature.pose.bones[bone_name]
                        pose_bone.keyframe_insert(data_path="rotation_euler", frame=self.frame_number)
            
            self.frame_number += 1
            self.stats['applied'] += 1
            
        except Exception as e:
            print(f"⚠ Error applying frame: {type(e).__name__} - {e}")
            self.stats['errors'] += 1
    
    def get_stats(self) -> Dict[str, Any]:
        """Get receiver statistics."""
        return {
            **self.stats,
            'connected': self.connected,
            'frames_received': self.frames_received,
            'frame_number': self.frame_number
        }
    
    def stop(self) -> None:
        """Stop receiving and close connection gracefully."""
        print("Stopping motion receiver...")
        self.running = False
        
        # Give the receive thread time to exit gracefully
        if self.receive_thread and self.receive_thread.is_alive():
            self.receive_thread.join(timeout=2.0)
        
        # Close socket
        if self.socket:
            try:
                # Shutdown socket gracefully
                self.socket.shutdown(socket.SHUT_RDWR)
            except:
                pass
            try:
                self.socket.close()
            except:
                pass
            self.socket = None
        
        self.connected = False
        print(f"✓ Stopped receiving motion data. Stats: {self.get_stats()}")


# Modal operator for continuous updates
class MOTION_OT_receive(bpy.types.Operator):
    """Receive motion capture data and animate armature"""
    bl_idname = "motion.receive"
    bl_label = "Receive Motion Data"
    bl_options = {'REGISTER'}
    
    _timer = None
    _receiver = None
    _last_stats_time = 0
    _stats_interval = 5.0  # Print stats every 5 seconds
    
    def modal(self, context, event):
        if event.type == 'TIMER':
            # Apply current frame
            if self._receiver:
                self._receiver.apply_frame()
                
                # Update viewport
                context.view_layer.update()
                
                # Print stats periodically
                current_time = time.time()
                if current_time - self._last_stats_time > self._stats_interval:
                    stats = self._receiver.get_stats()
                    print(f"📊 Stats: Received={stats['received']}, Applied={stats['applied']}, "
                          f"Errors={stats['errors']}, Reconnects={stats['reconnects']}, "
                          f"Connected={stats['connected']}")
                    self._last_stats_time = current_time
        
        if event.type == 'ESC':
            return self.cancel(context)
        
        return {'PASS_THROUGH'}
    
    def execute(self, context):
        # Create receiver
        try:
            self._receiver = MotionReceiver()
        except ValueError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}
        
        # Connect to server
        if not self._receiver.connect():
            self.report({'WARNING'}, "Initial connection failed, will retry automatically")
        
        # Start receiving (will auto-reconnect if not connected)
        self._receiver.start_receiving()
        
        # Add timer
        wm = context.window_manager
        self._timer = wm.event_timer_add(1.0 / UPDATE_RATE, window=context.window)
        wm.modal_handler_add(self)
        self._last_stats_time = time.time()
        
        self.report({'INFO'}, "Receiving motion data. Press ESC to stop.")
        return {'RUNNING_MODAL'}
    
    def cancel(self, context):
        wm = context.window_manager
        if self._timer:
            wm.event_timer_remove(self._timer)
            self._timer = None
        
        if self._receiver:
            self._receiver.stop()
            self._receiver = None
        
        self.report({'INFO'}, "Stopped receiving motion data")
        return {'CANCELLED'}


# Panel for UI
class MOTION_PT_receiver(bpy.types.Panel):
    """Motion Capture Receiver Panel"""
    bl_label = "Motion Capture Receiver"
    bl_idname = "MOTION_PT_receiver"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Motion Capture"
    
    def draw(self, context):
        layout = self.layout
        
        layout.label(text="Motion Capture Control:")
        layout.operator("motion.receive", text="Start Receiving", icon='PLAY')
        
        layout.separator()
        layout.label(text="Instructions:")
        box = layout.box()
        box.label(text="1. Select rigged armature")
        box.label(text="2. Click 'Start Receiving'")
        box.label(text="3. Press ESC to stop")
        
        layout.separator()
        layout.label(text="Features:")
        box = layout.box()
        box.label(text="• Automatic reconnection")
        box.label(text="• Non-blocking socket I/O")
        box.label(text="• Real-time error handling")


# Registration
def register():
    bpy.utils.register_class(MOTION_OT_receive)
    bpy.utils.register_class(MOTION_PT_receiver)


def unregister():
    bpy.utils.unregister_class(MOTION_OT_receive)
    bpy.utils.unregister_class(MOTION_PT_receiver)


# Main execution (for Text Editor)
if __name__ == "__main__":
    # Register classes
    try:
        unregister()
    except:
        pass
    
    register()
    
    print("=" * 70)
    print("✓ Motion Capture Receiver registered!")
    print("=" * 70)
    print("Look for 'Motion Capture' tab in the 3D View sidebar (N key)")
    print("=" * 70)
