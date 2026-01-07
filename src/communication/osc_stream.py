"""
OSC (Open Sound Control) protocol for motion data streaming.
"""

from pythonosc import udp_client, dispatcher, osc_server
from pythonosc.osc_message_builder import OscMessageBuilder
import threading
from typing import Dict, Any, Callable, Optional

from ..utils.logger import setup_logger


class OSCStreamer:
    """OSC client for sending motion data."""
    
    def __init__(self, host: str = "localhost", port: int = 8000):
        """
        Initialize OSC streamer.
        
        Args:
            host: Target host
            port: Target port
        """
        self.host = host
        self.port = port
        self.client = udp_client.SimpleUDPClient(host, port)
        self.logger = setup_logger("OSCStreamer")
        
        self.logger.info(f"OSC client initialized: {host}:{port}")
    
    def send_pose_data(self, address: str, data: Dict[str, Any]) -> None:
        """
        Send pose data via OSC.
        
        Args:
            address: OSC address (e.g., "/pose/landmarks")
            data: Data dictionary
        """
        try:
            # Send root address with metadata
            self.client.send_message(f"{address}/metadata", [
                data.get('frame_number', 0),
                data.get('timestamp', 0.0),
                data.get('confidence', 1.0)
            ])
            
            # Send bone rotations
            if 'bone_rotations' in data:
                for bone_name, rotation in data['bone_rotations'].items():
                    self.client.send_message(
                        f"{address}/bone/{bone_name}",
                        list(rotation)
                    )
            
            # Send landmark positions
            if 'landmark_positions' in data:
                positions = data['landmark_positions']
                if hasattr(positions, 'tolist'):
                    positions = positions.tolist()
                
                for i, pos in enumerate(positions):
                    self.client.send_message(
                        f"{address}/landmark/{i}",
                        pos[:3]  # x, y, z
                    )
        
        except Exception as e:
            self.logger.error(f"Failed to send OSC data: {e}")
    
    def send_joint_angles(self, angles: Dict[str, float]) -> None:
        """Send joint angles."""
        for joint_name, angle in angles.items():
            self.client.send_message(f"/joint/{joint_name}", angle)
    
    def send_root_position(self, position: tuple) -> None:
        """Send root position."""
        self.client.send_message("/root/position", list(position))


class OSCReceiver:
    """OSC server for receiving motion data."""
    
    def __init__(self, host: str = "localhost", port: int = 8000):
        """
        Initialize OSC receiver.
        
        Args:
            host: Listen host
            port: Listen port
        """
        self.host = host
        self.port = port
        self.logger = setup_logger("OSCReceiver")
        
        self.dispatcher = dispatcher.Dispatcher()
        self.server = None
        self.server_thread = None
        self.running = False
        
        # Data storage
        self.current_frame = {}
        self.callbacks = {}
    
    def add_handler(self, address: str, callback: Callable) -> None:
        """
        Add OSC message handler.
        
        Args:
            address: OSC address pattern
            callback: Handler function
        """
        self.dispatcher.map(address, callback)
        self.callbacks[address] = callback
        self.logger.info(f"Added handler for {address}")
    
    def start(self) -> None:
        """Start OSC server."""
        self.server = osc_server.ThreadingOSCUDPServer(
            (self.host, self.port), self.dispatcher
        )
        
        self.running = True
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()
        
        self.logger.info(f"OSC server started on {self.host}:{self.port}")
    
    def stop(self) -> None:
        """Stop OSC server."""
        if self.server:
            self.running = False
            self.server.shutdown()
            self.server_thread.join(timeout=2.0)
            self.logger.info("OSC server stopped")
    
    def get_current_frame(self) -> Dict[str, Any]:
        """Get current accumulated frame data."""
        return self.current_frame.copy()
    
    def clear_frame(self) -> None:
        """Clear current frame data."""
        self.current_frame.clear()
