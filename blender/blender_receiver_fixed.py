"""
FIXED Blender script with robust reconnection for WinError 10061.

Key improvements:
- Exponential backoff reconnection (1s → 2s → 4s → 8s → 16s → 30s max)
- Server availability checking before connection attempts
- Infinite retry with increasing delays
- Detailed diagnostic messages
- Non-blocking I/O to prevent UI freezes

USAGE:
1. Start Python server FIRST (python stream_video_to_blender.py)
2. Wait for "Server is READY" message
3. Open this script in Blender's Text Editor
4. Select your rigged armature
5. Run script (Alt+P)
6. Click "Start Receiving" in 3D View sidebar (N key)
7. Press ESC to stop

This script will automatically reconnect if the server restarts.
"""

import bpy
import socket
import json
import struct
import threading
import mathutils
import time
from typing import Dict, Any, Optional

# Configuration
SERVER_HOST = "127.0.0.1"  # MUST match server (use 127.0.0.1, NOT "localhost")
SERVER_PORT = 9999
UPDATE_RATE = 30  # FPS for Blender updates
SOCKET_TIMEOUT = 0.1  # Non-blocking socket timeout
MAX_RECONNECT_DELAY = 30.0  # Maximum delay between reconnection attempts


class SmartMotionReceiver:
    """
    Blender motion receiver with intelligent reconnection strategy.
    
    Features:
    - Exponential backoff for reconnection
    - Server availability checking
    - Detailed connection diagnostics
    - Non-blocking I/O to prevent UI freezes
    """
    
    def __init__(self, armature_name: Optional[str] = None):
        # Get armature
        if armature_name:
            self.armature = bpy.data.objects.get(armature_name)
        else:
            selected = bpy.context.selected_objects
            self.armature = next((obj for obj in selected if obj.type == 'ARMATURE'), None)
        
        if not self.armature:
            raise ValueError("No armature found. Please select an armature object.")
        
        print(f"✓ Using armature: {self.armature.name}")
        
        # Socket
        self.socket = None
        self.running = False
        self.connected = False
        self.receive_thread = None
        
        # Motion data
        self.current_frame = {}
        self.frame_number = 0
        
        # Statistics
        self.stats = {
            'received': 0,
            'applied': 0,
            'errors': 0,
            'reconnects': 0,
            'connection_attempts': 0
        }
        
        # Reconnection strategy
        self.reconnect_delay = 1.0  # Start with 1 second
        self.last_connect_attempt = 0
        
        # Bone mapping
        self.bone_map = self._create_bone_mapping()
    
    def _create_bone_mapping(self) -> Dict[str, str]:
        """Create mapping from motion data bone names to Blender bone names."""
        bone_names = [bone.name for bone in self.armature.pose.bones]
        mapping = {}
        
        name_variations = {
            'hips': ['Hips', 'hips', 'pelvis', 'Pelvis', 'root', 'Root'],
            'spine': ['Spine', 'spine', 'spine1', 'Spine1'],
            'chest': ['Chest', 'chest', 'spine2', 'Spine2'],
            'neck': ['Neck', 'neck'],
            'head': ['Head', 'head'],
            'left_shoulder': ['LeftShoulder', 'Left Shoulder', 'shoulder.L'],
            'left_upper_arm': ['LeftArm', 'Left Arm', 'upper_arm.L', 'arm.L'],
            'left_forearm': ['LeftForeArm', 'Left ForeArm', 'forearm.L'],
            'left_hand': ['LeftHand', 'Left Hand', 'hand.L'],
            'right_shoulder': ['RightShoulder', 'Right Shoulder', 'shoulder.R'],
            'right_upper_arm': ['RightArm', 'Right Arm', 'upper_arm.R', 'arm.R'],
            'right_forearm': ['RightForeArm', 'Right ForeArm', 'forearm.R'],
            'right_hand': ['RightHand', 'Right Hand', 'hand.R'],
            'left_upper_leg': ['LeftUpLeg', 'Left UpLeg', 'thigh.L', 'upper_leg.L'],
            'left_lower_leg': ['LeftLeg', 'Left Leg', 'shin.L', 'lower_leg.L'],
            'left_foot': ['LeftFoot', 'Left Foot', 'foot.L'],
            'right_upper_leg': ['RightUpLeg', 'Right UpLeg', 'thigh.R', 'upper_leg.R'],
            'right_lower_leg': ['RightLeg', 'Right Leg', 'shin.R', 'lower_leg.R'],
            'right_foot': ['RightFoot', 'Right Foot', 'foot.R'],
        }
        
        for standard_name, variations in name_variations.items():
            for variation in variations:
                if variation in bone_names:
                    mapping[standard_name] = variation
                    break
        
        print(f"✓ Bone mapping: {len(mapping)} bones mapped")
        return mapping
    
    def _check_server_available(self, host: str, port: int, timeout: float = 0.5) -> bool:
        """
        Quick check if server is listening on the port.
        
        This is a lightweight test before attempting full connection.
        """
        test_socket = None
        try:
            test_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            test_socket.settimeout(timeout)
            result = test_socket.connect_ex((host, port))
            
            if result == 0:
                # Port is open
                return True
            else:
                # Port closed or refused
                return False
        except Exception:
            return False
        finally:
            if test_socket:
                try:
                    test_socket.close()
                except:
                    pass
    
    def connect(self, host: str = SERVER_HOST, port: int = SERVER_PORT, 
                timeout: float = 5.0) -> bool:
        """
        Connect to motion data server with availability checking.
        
        Returns:
            True if successful, False otherwise
        """
        self.stats['connection_attempts'] += 1
        self.last_connect_attempt = time.time()
        
        try:
            # First, check if server is available (fast check)
            print(f"🔍 Checking if server is available at {host}:{port}...")
            if not self._check_server_available(host, port, timeout=0.5):
                print(f"✗ Server not available (port not listening)")
                print(f"  → Make sure Python server is running!")
                return False
            
            print(f"✓ Server is listening, attempting connection...")
            
            # Close existing socket
            if self.socket:
                try:
                    self.socket.close()
                except:
                    pass
            
            # Create new socket
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            
            # Configure for real-time streaming
            self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
            
            # Set connection timeout
            self.socket.settimeout(timeout)
            
            # Attempt connection
            self.socket.connect((host, port))
            
            # Switch to non-blocking mode for receives
            self.socket.settimeout(SOCKET_TIMEOUT)
            
            self.connected = True
            self.reconnect_delay = 1.0  # Reset delay on successful connection
            
            print(f"✓ Connected to {host}:{port}")
            return True
            
        except socket.timeout:
            print(f"✗ Connection timeout: {host}:{port}")
            self.connected = False
            return False
        
        except ConnectionRefusedError as e:
            print(f"✗ Connection refused: {host}:{port}")
            print(f"  → Error: {e}")
            print(f"  → Server may be starting up or crashed")
            self.connected = False
            return False
        
        except OSError as e:
            print(f"✗ Connection failed: {e}")
            self.connected = False
            return False
        
        except Exception as e:
            print(f"✗ Unexpected connection error: {type(e).__name__} - {e}")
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
        """
        Receive data loop with intelligent reconnection.
        
        Reconnection strategy:
        - Exponential backoff: 1s, 2s, 4s, 8s, 16s, 30s (capped)
        - Check server availability before connecting
        - Detailed logging for diagnostics
        """
        while self.running:
            # Check if connected
            if not self.connected:
                # Calculate time since last attempt
                time_since_attempt = time.time() - self.last_connect_attempt
                
                # Wait before retrying (exponential backoff)
                if time_since_attempt < self.reconnect_delay:
                    time.sleep(0.1)
                    continue
                
                print(f"\n{'='*60}")
                print(f"🔄 Attempting reconnection (delay was {self.reconnect_delay:.1f}s)...")
                print(f"{'='*60}")
                
                # Try to reconnect
                if self._reconnect():
                    print("✓ Reconnection successful!")
                    continue
                else:
                    # Increase delay (exponential backoff with cap)
                    self.reconnect_delay = min(self.reconnect_delay * 2, MAX_RECONNECT_DELAY)
                    print(f"✗ Reconnection failed, next attempt in {self.reconnect_delay:.1f}s")
                    continue
            
            try:
                # Receive message length
                raw_msglen = self._recvall(4)
                if not raw_msglen:
                    print("⚠ Connection lost (no data)")
                    self.connected = False
                    continue
                
                msglen = struct.unpack('>I', raw_msglen)[0]
                
                # Sanity check
                if msglen > 1024 * 1024:  # 1MB max
                    print(f"⚠ Invalid message length: {msglen} bytes")
                    continue
                
                # Receive message data
                data = self._recvall(msglen)
                if not data:
                    print("⚠ Connection lost (incomplete message)")
                    self.connected = False
                    continue
                
                # Parse JSON
                try:
                    json_str = data.decode('utf-8')
                    frame_data = json.loads(json_str)
                    
                    # Update current frame
                    self.current_frame = frame_data
                    self.stats['received'] += 1
                    
                except (UnicodeDecodeError, json.JSONDecodeError) as e:
                    print(f"⚠ Failed to parse frame: {e}")
                    self.stats['errors'] += 1
                    continue
            
            except socket.timeout:
                # Expected with non-blocking socket
                continue
            
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError) as e:
                if self.running:
                    print(f"⚠ Connection error: {type(e).__name__}")
                    self.connected = False
            
            except Exception as e:
                if self.running:
                    print(f"⚠ Unexpected error: {type(e).__name__} - {e}")
                    self.stats['errors'] += 1
                    time.sleep(0.1)
        
        print("✓ Receive loop ended")
    
    def _recvall(self, n: int) -> Optional[bytes]:
        """Receive exactly n bytes with timeout handling."""
        data = bytearray()
        start_time = time.time()
        total_timeout = 5.0
        
        while len(data) < n:
            try:
                elapsed = time.time() - start_time
                if elapsed > total_timeout:
                    print(f"⚠ Timeout receiving {n} bytes (got {len(data)})")
                    return None
                
                packet = self.socket.recv(n - len(data))
                if not packet:
                    return None
                data.extend(packet)
            
            except socket.timeout:
                continue
            except Exception:
                return None
        
        return bytes(data)
    
    def _reconnect(self) -> bool:
        """
        Attempt to reconnect to server.
        
        Returns:
            True if successful, False otherwise
        """
        # Close old socket
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
            self.socket = None
        
        # Try to connect
        if self.connect(SERVER_HOST, SERVER_PORT, timeout=3.0):
            self.stats['reconnects'] += 1
            return True
        
        return False
    
    def apply_frame(self) -> None:
        """Apply current frame to armature (called from Blender main thread)."""
        if not self.current_frame:
            return
        
        try:
            bone_rotations = self.current_frame.get('bone_rotations', {})
            
            for motion_bone, rotation in bone_rotations.items():
                blender_bone = self.bone_map.get(motion_bone)
                
                if blender_bone and blender_bone in self.armature.pose.bones:
                    pose_bone = self.armature.pose.bones[blender_bone]
                    
                    if isinstance(rotation, (list, tuple)) and len(rotation) >= 3:
                        euler = mathutils.Euler((
                            rotation[0] * 0.0174533,
                            rotation[1] * 0.0174533,
                            rotation[2] * 0.0174533
                        ), 'XYZ')
                        pose_bone.rotation_euler = euler
            
            # Apply root position
            root_position = self.current_frame.get('root_position')
            if root_position:
                self.armature.location = mathutils.Vector(root_position)
            
            self.frame_number += 1
            self.stats['applied'] += 1
        
        except Exception as e:
            print(f"⚠ Error applying frame: {e}")
            self.stats['errors'] += 1
    
    def get_stats(self) -> Dict[str, Any]:
        """Get receiver statistics."""
        return {
            **self.stats,
            'connected': self.connected,
            'reconnect_delay': self.reconnect_delay,
            'frame_number': self.frame_number
        }
    
    def stop(self) -> None:
        """Stop receiving and close connection."""
        print("Stopping motion receiver...")
        self.running = False
        
        if self.receive_thread and self.receive_thread.is_alive():
            self.receive_thread.join(timeout=2.0)
        
        if self.socket:
            try:
                self.socket.shutdown(socket.SHUT_RDWR)
            except:
                pass
            try:
                self.socket.close()
            except:
                pass
            self.socket = None
        
        self.connected = False
        print(f"✓ Stopped. Stats: {self.get_stats()}")


# Blender Modal Operator
class MOTION_OT_receive_fixed(bpy.types.Operator):
    """Receive motion data with robust reconnection"""
    bl_idname = "motion.receive_fixed"
    bl_label = "Receive Motion Data (Fixed)"
    bl_options = {'REGISTER'}
    
    _timer = None
    _receiver = None
    _last_stats_time = 0
    _stats_interval = 5.0
    
    def modal(self, context, event):
        if event.type == 'TIMER':
            if self._receiver:
                self._receiver.apply_frame()
                context.view_layer.update()
                
                # Print stats
                current_time = time.time()
                if current_time - self._last_stats_time > self._stats_interval:
                    stats = self._receiver.get_stats()
                    print(f"\n📊 Stats: Received={stats['received']}, "
                          f"Applied={stats['applied']}, Errors={stats['errors']}, "
                          f"Reconnects={stats['reconnects']}, "
                          f"Connected={stats['connected']}")
                    if not stats['connected']:
                        print(f"  Next retry in {stats['reconnect_delay']:.1f}s")
                    self._last_stats_time = current_time
        
        if event.type == 'ESC':
            return self.cancel(context)
        
        return {'PASS_THROUGH'}
    
    def execute(self, context):
        try:
            self._receiver = SmartMotionReceiver()
        except ValueError as e:
            self.report({'ERROR'}, str(e))
            return {'CANCELLED'}
        
        # Try initial connection (don't fail if it doesn't connect)
        if not self._receiver.connect():
            self.report({'WARNING'}, 
                       "Server not available - will keep trying to connect")
        
        # Start receiving (will auto-reconnect)
        self._receiver.start_receiving()
        
        # Add timer
        wm = context.window_manager
        self._timer = wm.event_timer_add(1.0 / UPDATE_RATE, window=context.window)
        wm.modal_handler_add(self)
        self._last_stats_time = time.time()
        
        self.report({'INFO'}, "Motion receiver started. Press ESC to stop.")
        return {'RUNNING_MODAL'}
    
    def cancel(self, context):
        wm = context.window_manager
        if self._timer:
            wm.event_timer_remove(self._timer)
            self._timer = None
        
        if self._receiver:
            self._receiver.stop()
            self._receiver = None
        
        self.report({'INFO'}, "Stopped receiving")
        return {'CANCELLED'}


# Panel
class MOTION_PT_receiver_fixed(bpy.types.Panel):
    """Motion Receiver Panel (Fixed)"""
    bl_label = "Motion Receiver (Fixed)"
    bl_idname = "MOTION_PT_receiver_fixed"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Motion Capture"
    
    def draw(self, context):
        layout = self.layout
        layout.operator("motion.receive_fixed", text="Start Receiving", icon='PLAY')
        
        box = layout.box()
        box.label(text="Features:", icon='INFO')
        box.label(text="• Exponential backoff")
        box.label(text="• Server availability check")
        box.label(text="• Detailed diagnostics")


# Registration
def register():
    bpy.utils.register_class(MOTION_OT_receive_fixed)
    bpy.utils.register_class(MOTION_PT_receiver_fixed)


def unregister():
    bpy.utils.unregister_class(MOTION_OT_receive_fixed)
    bpy.utils.unregister_class(MOTION_PT_receiver_fixed)


if __name__ == "__main__":
    try:
        unregister()
    except:
        pass
    register()
    print("\n" + "="*70)
    print("✓ Fixed Motion Receiver registered!")
    print("  Look for 'Motion Receiver (Fixed)' in 3D View sidebar (N key)")
    print("="*70)
    print("\nREMEMBER: Start Python server FIRST before using this script!")
    print("="*70)
