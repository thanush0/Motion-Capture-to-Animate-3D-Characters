"""
FIXED Blender motion capture receiver with robust socket handling.

Key fixes:
1. Proper handshake protocol matching server
2. Heartbeat handling to distinguish "no data" from "dead connection"
3. Smart timeout logic (don't fail on first empty recv)
4. Exponential backoff for reconnection
5. Message type handling (HANDSHAKE, DATA, HEARTBEAT)
6. Better error recovery and logging
"""

import bpy
import socket
import json
import struct
import time
import mathutils
from typing import Optional, Dict, Any, Tuple
from enum import Enum


class MessageType(Enum):
    """Message types matching server protocol."""
    HANDSHAKE = 0
    DATA = 1
    HEARTBEAT = 2
    ACK = 3


class MotionCaptureReceiver:
    """FIXED TCP client for receiving motion data from Python server."""
    
    def __init__(self, host: str = "127.0.0.1", port: int = 9999):
        """
        Initialize motion capture receiver.
        
        Args:
            host: Server host
            port: Server port
        """
        self.host = host
        self.port = port
        self.socket: Optional[socket.socket] = None
        self.connected = False
        self.handshake_complete = False
        self.running = False
        
        # Statistics
        self.stats = {
            'received': 0,
            'applied': 0,
            'errors': 0,
            'reconnects': 0,
            'heartbeats': 0,
            'timeouts': 0
        }
        
        # Reconnection parameters
        self.reconnect_delay = 1.0  # Start with 1 second
        self.max_reconnect_delay = 30.0
        self.last_data_time = 0
        self.connection_timeout = 10.0  # Consider connection dead after 10s no data
        
        # Bone mapping
        self.armature = None
        self.bone_mapping = {}
        
        print("=" * 60)
        print("FIXED Motion Capture Receiver v2.0")
        print("=" * 60)
    
    def connect(self) -> bool:
        """
        Connect to motion capture server with proper handshake.
        
        Returns:
            True if connected and handshake complete, False otherwise
        """
        try:
            # Close existing socket if any
            if self.socket:
                try:
                    self.socket.close()
                except:
                    pass
                self.socket = None
            
            # Create new socket with proper configuration
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            
            # Set reasonable timeout for initial connection
            self.socket.settimeout(5.0)
            
            print(f"🔌 Connecting to {self.host}:{self.port}...")
            self.socket.connect((self.host, self.port))
            print(f"✓ TCP connection established")
            
            # Wait for server handshake
            if not self._wait_for_handshake():
                print("✗ Handshake failed")
                self.socket.close()
                self.socket = None
                return False
            
            # After handshake, use shorter timeout for recv operations
            self.socket.settimeout(0.5)  # 500ms timeout for normal operations
            
            self.connected = True
            self.handshake_complete = True
            self.last_data_time = time.time()
            
            print(f"✓ Connected and ready to receive motion data")
            print(f"✓ Server: {self.host}:{self.port}")
            
            return True
            
        except ConnectionRefusedError:
            print(f"✗ Connection refused - is server running on {self.host}:{self.port}?")
            return False
        except socket.timeout:
            print(f"✗ Connection timeout - server not responding")
            return False
        except Exception as e:
            print(f"✗ Connection failed: {type(e).__name__} - {e}")
            return False
    
    def _wait_for_handshake(self, timeout: float = 5.0) -> bool:
        """
        Wait for handshake message from server.
        
        Args:
            timeout: Maximum time to wait for handshake
        
        Returns:
            True if handshake received, False otherwise
        """
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            try:
                # Receive message
                message = self._receive_message()
                
                if message is None:
                    time.sleep(0.1)
                    continue
                
                # Check if it's a handshake message
                if message.get('type') == MessageType.HANDSHAKE.value:
                    print(f"✓ Handshake received from server")
                    print(f"  - Protocol: {message.get('protocol', 'unknown')}")
                    print(f"  - Version: {message.get('server_version', 'unknown')}")
                    return True
                else:
                    print(f"⚠ Unexpected message type during handshake: {message.get('type')}")
                    
            except socket.timeout:
                continue
            except Exception as e:
                print(f"✗ Handshake error: {type(e).__name__} - {e}")
                return False
        
        print(f"✗ Handshake timeout after {timeout}s")
        return False
    
    def _receive_message(self) -> Optional[Dict[str, Any]]:
        """
        Receive a single message from server (with length-prefix framing).
        
        Returns:
            Message dictionary or None if no data/error
        """
        try:
            # Receive 4-byte length prefix
            length_bytes = self._recvall(4)
            
            if length_bytes is None:
                return None
            
            # Unpack length (big-endian unsigned int)
            msg_length = struct.unpack('>I', length_bytes)[0]
            
            # Sanity check: reject unreasonably large messages (> 10MB)
            if msg_length > 10 * 1024 * 1024:
                print(f"✗ Invalid message length: {msg_length} bytes")
                self.stats['errors'] += 1
                return None
            
            # Receive message body
            message_bytes = self._recvall(msg_length)
            
            if message_bytes is None:
                return None
            
            # Decode JSON
            message = json.loads(message_bytes.decode('utf-8'))
            
            return message
            
        except json.JSONDecodeError as e:
            print(f"✗ JSON decode error: {e}")
            self.stats['errors'] += 1
            return None
        except Exception as e:
            # Don't log timeout exceptions (they're expected)
            if not isinstance(e, socket.timeout):
                print(f"✗ Receive error: {type(e).__name__} - {e}")
                self.stats['errors'] += 1
            return None
    
    def _recvall(self, n: int) -> Optional[bytes]:
        """
        FIXED: Receive exactly n bytes from socket with robust timeout handling.
        
        This is the KEY FIX for zero-byte reads.
        
        Args:
            n: Number of bytes to receive
        
        Returns:
            n bytes or None if connection lost
        """
        data = bytearray()
        start_time = time.time()
        total_timeout = 5.0  # Total time to receive all bytes
        consecutive_timeouts = 0
        max_consecutive_timeouts = 10  # Allow multiple timeouts before giving up
        
        while len(data) < n:
            try:
                # Calculate remaining bytes
                remaining = n - len(data)
                
                # Try to receive remaining bytes
                packet = self.socket.recv(remaining)
                
                # CRITICAL FIX: Check what we received
                if len(packet) == 0:
                    # Empty recv() means:
                    # 1. Connection closed gracefully by server, OR
                    # 2. No data available (shouldn't happen with blocking socket)
                    
                    # Check if we've received ANY data yet
                    if len(data) == 0:
                        # No data at all - might be legitimate "no data yet"
                        # Don't fail immediately, let timeout logic handle it
                        consecutive_timeouts += 1
                        
                        # CRITICAL FIX: Be MORE patient before giving up
                        # Increase max_consecutive_timeouts from 10 to 50
                        # This prevents premature disconnection during slow periods
                        if consecutive_timeouts > 50:  # Increased from 10 to 50
                            print(f"✗ Connection closed: received 0 bytes after {consecutive_timeouts} attempts")
                            return None
                        time.sleep(0.01)  # Brief pause before retry
                        continue
                    else:
                        # Partial data received then connection closed - this is an error
                        print(f"✗ Connection closed mid-message (expected {n}, got {len(data)})")
                        return None
                
                # Got some data - reset timeout counter
                consecutive_timeouts = 0
                data.extend(packet)
                
            except socket.timeout:
                # Timeout is EXPECTED with our 500ms socket timeout
                # Don't fail immediately - check if total timeout exceeded
                consecutive_timeouts += 1
                self.stats['timeouts'] += 1
                
                elapsed = time.time() - start_time
                if elapsed > total_timeout:
                    print(f"✗ Timeout receiving data (expected {n} bytes, got {len(data)} in {elapsed:.1f}s)")
                    return None
                
                if consecutive_timeouts > max_consecutive_timeouts:
                    print(f"✗ Too many consecutive timeouts ({consecutive_timeouts})")
                    return None
                
                # Otherwise, keep trying
                continue
                
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError) as e:
                print(f"✗ Connection lost: {type(e).__name__}")
                return None
            except OSError as e:
                print(f"✗ Socket error: {e}")
                return None
        
        return bytes(data)
    
    def receive_frame(self) -> Optional[Dict[str, Any]]:
        """
        Receive and process one frame from server.
        
        Returns:
            Motion data dictionary or None if no data/error
        """
        if not self.connected:
            return None
        
        try:
            # Receive message
            message = self._receive_message()
            
            if message is None:
                # Check if connection is dead (no data for too long)
                if time.time() - self.last_data_time > self.connection_timeout:
                    print(f"⚠ No data received for {self.connection_timeout}s - connection may be dead")
                    self._handle_disconnect()
                return None
            
            # Update last data time
            self.last_data_time = time.time()
            
            # Handle different message types
            msg_type = message.get('type')
            
            if msg_type == MessageType.DATA.value:
                # Motion data frame
                self.stats['received'] += 1
                return message.get('payload')
            
            elif msg_type == MessageType.HEARTBEAT.value:
                # Heartbeat - connection is alive
                self.stats['heartbeats'] += 1
                # Could log server stats from heartbeat
                # print(f"💓 Heartbeat (server stats: {message.get('stats')})")
                return None
            
            elif msg_type == MessageType.HANDSHAKE.value:
                # Unexpected handshake after initial connection
                print(f"⚠ Unexpected handshake message during streaming")
                return None
            
            else:
                print(f"⚠ Unknown message type: {msg_type}")
                return None
                
        except Exception as e:
            print(f"✗ Frame receive error: {type(e).__name__} - {e}")
            self.stats['errors'] += 1
            self._handle_disconnect()
            return None
    
    def _handle_disconnect(self) -> None:
        """Handle disconnection."""
        self.connected = False
        self.handshake_complete = False
        
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
            self.socket = None
    
    def _reconnect(self) -> bool:
        """
        Attempt to reconnect with exponential backoff.
        
        Returns:
            True if reconnected, False otherwise
        """
        print(f"🔄 Attempting to reconnect...")
        
        # Close old socket
        self._handle_disconnect()
        
        # Exponential backoff
        time.sleep(self.reconnect_delay)
        
        # Try to connect
        if self.connect():
            print(f"✓ Reconnected successfully")
            self.stats['reconnects'] += 1
            # Reset delay on successful reconnection
            self.reconnect_delay = 1.0
            return True
        else:
            # Increase delay for next attempt (exponential backoff)
            self.reconnect_delay = min(self.reconnect_delay * 2, self.max_reconnect_delay)
            print(f"✗ Reconnection failed, will retry in {self.reconnect_delay}s")
            return False
    
    def setup_bone_mapping(self, armature_obj: bpy.types.Object) -> None:
        """
        Create bone mapping for the armature.
        
        Args:
            armature_obj: Blender armature object
        """
        self.armature = armature_obj
        self.bone_mapping = {}
        
        if not armature_obj or armature_obj.type != 'ARMATURE':
            print(f"✗ Invalid armature object")
            return
        
        # Map MediaPipe landmarks to Blender bones
        # This is a basic mapping - adjust based on your rig
        mediapipe_to_blender = {
            # Upper body
            'NOSE': 'head',
            'LEFT_SHOULDER': 'upper_arm.L',
            'RIGHT_SHOULDER': 'upper_arm.R',
            'LEFT_ELBOW': 'forearm.L',
            'RIGHT_ELBOW': 'forearm.R',
            'LEFT_WRIST': 'hand.L',
            'RIGHT_WRIST': 'hand.R',
            'LEFT_HIP': 'thigh.L',
            'RIGHT_HIP': 'thigh.R',
            
            # Lower body
            'LEFT_KNEE': 'shin.L',
            'RIGHT_KNEE': 'shin.R',
            'LEFT_ANKLE': 'foot.L',
            'RIGHT_ANKLE': 'foot.R',
        }
        
        pose_bones = armature_obj.pose.bones
        
        for mp_name, bone_name in mediapipe_to_blender.items():
            # Try to find bone (case-insensitive, flexible matching)
            for bone in pose_bones:
                if bone_name.lower() in bone.name.lower():
                    self.bone_mapping[mp_name] = bone
                    break
        
        print(f"✓ Bone mapping created: {len(self.bone_mapping)} bones mapped")
        
        if len(self.bone_mapping) == 0:
            print(f"⚠ Warning: No bones mapped! Check your armature bone names.")
            print(f"   Available bones: {[b.name for b in pose_bones[:10]]}")
    
    def apply_motion_data(self, motion_data: Dict[str, Any]) -> bool:
        """
        Apply motion data to armature.
        
        Args:
            motion_data: Motion data dictionary from server
        
        Returns:
            True if applied successfully, False otherwise
        """
        if not self.armature or not self.bone_mapping:
            return False
        
        try:
            landmarks = motion_data.get('landmarks', {})
            
            if not landmarks:
                return False
            
            # Apply rotations to mapped bones
            for landmark_name, bone in self.bone_mapping.items():
                if landmark_name in landmarks:
                    landmark_data = landmarks[landmark_name]
                    
                    # Apply rotation if available
                    if 'rotation' in landmark_data:
                        rot = landmark_data['rotation']
                        bone.rotation_quaternion = mathutils.Quaternion((
                            rot['w'], rot['x'], rot['y'], rot['z']
                        ))
                    
                    # Apply position if available (for root bone)
                    if 'position' in landmark_data and bone.name == 'root':
                        pos = landmark_data['position']
                        bone.location = mathutils.Vector((pos['x'], pos['y'], pos['z']))
            
            self.stats['applied'] += 1
            return True
            
        except Exception as e:
            print(f"✗ Failed to apply motion data: {e}")
            self.stats['errors'] += 1
            return False
    
    def start_receiving(self, armature_obj: bpy.types.Object) -> None:
        """
        Start receiving motion data and applying to armature.
        
        Args:
            armature_obj: Blender armature object
        """
        self.setup_bone_mapping(armature_obj)
        
        if not self.connected:
            if not self.connect():
                print(f"✗ Failed to connect to server")
                return
        
        self.running = True
        print(f"✓ Started receiving motion data")
        print(f"✓ Press ESC to stop")
    
    def stop_receiving(self) -> None:
        """Stop receiving motion data."""
        self.running = False
        self._handle_disconnect()
        print(f"✓ Stopped receiving motion data")
        print(f"📊 Final stats: {self.stats}")
    
    def update(self) -> str:
        """
        Update function to be called every frame in Blender.
        
        Returns:
            Status message
        """
        if not self.running:
            return "IDLE"
        
        # Try to reconnect if disconnected
        if not self.connected:
            if not self._reconnect():
                return f"RECONNECTING (delay: {self.reconnect_delay:.1f}s)"
        
        # Receive and apply frame
        motion_data = self.receive_frame()
        
        if motion_data:
            self.apply_motion_data(motion_data)
            return f"RECEIVING | Frames: {self.stats['received']} | Applied: {self.stats['applied']}"
        
        return f"CONNECTED | Waiting for data... | HB: {self.stats['heartbeats']}"


# ============================================================================
# BLENDER OPERATOR AND PANEL
# ============================================================================

class MOCAP_OT_start_receiving(bpy.types.Operator):
    """Start receiving motion capture data"""
    bl_idname = "mocap.start_receiving"
    bl_label = "Start Receiving"
    
    _timer = None
    _receiver = None
    
    def modal(self, context, event):
        if event.type == 'TIMER':
            # Update receiver
            status = self._receiver.update()
            context.area.tag_redraw()
            
            # Check if stopped
            if not self._receiver.running:
                self.cancel(context)
                return {'CANCELLED'}
        
        if event.type == 'ESC':
            self.cancel(context)
            return {'CANCELLED'}
        
        return {'PASS_THROUGH'}
    
    def execute(self, context):
        # Get armature
        armature = context.active_object
        
        if not armature or armature.type != 'ARMATURE':
            self.report({'ERROR'}, "Please select an armature")
            return {'CANCELLED'}
        
        # Create receiver
        self._receiver = MotionCaptureReceiver()
        self._receiver.start_receiving(armature)
        
        # Setup timer
        wm = context.window_manager
        self._timer = wm.event_timer_add(0.033, window=context.window)  # ~30 FPS
        wm.modal_handler_add(self)
        
        return {'RUNNING_MODAL'}
    
    def cancel(self, context):
        if self._timer:
            wm = context.window_manager
            wm.event_timer_remove(self._timer)
        
        if self._receiver:
            self._receiver.stop_receiving()


class MOCAP_PT_receiver_panel(bpy.types.Panel):
    """Motion Capture Receiver Panel"""
    bl_label = "Motion Capture Receiver"
    bl_idname = "MOCAP_PT_receiver_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Motion Capture'
    
    def draw(self, context):
        layout = self.layout
        
        layout.label(text="Real-Time Motion Capture")
        layout.operator("mocap.start_receiving")


# ============================================================================
# REGISTRATION
# ============================================================================

classes = (
    MOCAP_OT_start_receiving,
    MOCAP_PT_receiver_panel,
)

def register():
    for cls in classes:
        bpy.utils.register_class(cls)

def unregister():
    for cls in classes:
        bpy.utils.unregister_class(cls)

if __name__ == "__main__":
    register()
    print("✓ Motion Capture Receiver registered")
