"""
Socket-based streaming for real-time motion data transmission.
"""

import socket
import json
import struct
import threading
import time
from typing import Optional, Callable, Dict, Any
from queue import Queue

from ..utils.logger import setup_logger


class SocketServer:
    """TCP/UDP server for streaming motion data with robust reconnection."""
    
    def __init__(self, host: str = "localhost", port: int = 9999, 
                 protocol: str = "tcp", buffer_size: int = 4096,
                 max_queue_size: int = 30):
        """
        Initialize socket server.
        
        Args:
            host: Server host
            port: Server port
            protocol: "tcp" or "udp"
            buffer_size: Receive buffer size
            max_queue_size: Maximum frames to buffer (drop old frames if full)
        """
        self.host = host
        self.port = port
        self.protocol = protocol.lower()
        self.buffer_size = buffer_size
        self.max_queue_size = max_queue_size
        
        self.logger = setup_logger("SocketServer")
        self.socket = None
        self.client_socket = None
        self.client_address = None
        self.running = False
        self.client_connected = False
        self.send_queue = Queue(maxsize=max_queue_size)
        self.send_thread = None
        self.accept_thread = None
        self.stats = {
            'sent': 0,
            'dropped': 0,
            'errors': 0,
            'reconnects': 0
        }
        
    def start(self) -> None:
        """Start the server."""
        if self.protocol == "tcp":
            self._start_tcp_server()
        elif self.protocol == "udp":
            self._start_udp_server()
        else:
            raise ValueError(f"Unknown protocol: {self.protocol}")
        
        self.running = True
        self.logger.info(f"{self.protocol.upper()} server started on {self.host}:{self.port}")
    
    def _start_tcp_server(self) -> None:
        """Start TCP server with non-blocking socket."""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        # Set keepalive to detect dead connections faster
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        # Enable TCP keepalive with aggressive timeouts (Windows)
        if hasattr(socket, 'TCP_KEEPIDLE'):
            self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 1)
        if hasattr(socket, 'TCP_KEEPINTVL'):
            self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 1)
        if hasattr(socket, 'TCP_KEEPCNT'):
            self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 3)
        self.socket.settimeout(1.0)  # Non-blocking accept with timeout
        self.socket.bind((self.host, self.port))
        self.socket.listen(5)  # Allow multiple connection attempts
        
        self.logger.info("Waiting for client connection...")
        
        # Accept connections in a separate thread
        self.accept_thread = threading.Thread(target=self._accept_loop, daemon=True)
        self.accept_thread.start()
        
        # Start send thread
        self.send_thread = threading.Thread(target=self._send_loop, daemon=True)
        self.send_thread.start()
    
    def _start_udp_server(self) -> None:
        """Start UDP server."""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.bind((self.host, self.port))
    
    def _accept_loop(self) -> None:
        """Continuously accept TCP client connections (handles reconnects)."""
        while self.running:
            try:
                # Accept new connection
                client_socket, addr = self.socket.accept()
                
                # Close old connection if exists
                if self.client_socket:
                    try:
                        self.client_socket.close()
                    except:
                        pass
                    self.stats['reconnects'] += 1
                    self.logger.info("Client reconnected, closing old connection")
                
                # Configure new client socket for real-time streaming
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                client_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # Disable Nagle's algorithm
                # Reduce send buffer to detect slow clients faster
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 65536)
                # Short timeout for real-time streaming (fail fast if client is slow/dead)
                client_socket.settimeout(1.0)  # 1 second timeout for send operations
                
                self.client_socket = client_socket
                self.client_address = addr
                self.client_connected = True
                
                self.logger.info(f"✓ Client connected from {addr}")
                
            except socket.timeout:
                # Timeout is expected, continue loop
                continue
            except Exception as e:
                if self.running:
                    self.logger.error(f"Accept error: {e}")
                    time.sleep(1)
    
    def _send_loop(self) -> None:
        """Background thread that sends queued data to client."""
        while self.running:
            try:
                # Wait for data with timeout
                try:
                    data = self.send_queue.get(timeout=0.1)
                except:
                    continue
                
                # Try to send if client connected
                if self.client_connected and self.client_socket:
                    if self._send_data_internal(data):
                        self.stats['sent'] += 1
                    else:
                        # Send failed, client disconnected
                        self._handle_disconnect()
                else:
                    # No client, drop frame
                    self.stats['dropped'] += 1
                    
            except Exception as e:
                self.logger.error(f"Send loop error: {e}")
                time.sleep(0.1)
    
    def _send_data_internal(self, data: Dict[str, Any]) -> bool:
        """
        Internal method to send data to connected client.
        
        Returns:
            True if successful, False if connection lost
        """
        try:
            # Serialize data to JSON
            json_data = json.dumps(data)
            message = json_data.encode('utf-8')
            
            # Send message length first, then message
            msg_length = struct.pack('>I', len(message))
            
            # Use sendall with timeout - will raise exception if client is dead/slow
            self.client_socket.sendall(msg_length + message)
            return True
            
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError) as e:
            # Connection lost (WinError 10054, 10053, etc.)
            self.logger.warning(f"Client disconnected: {type(e).__name__} - {e}")
            return False
        except socket.timeout:
            # Client is too slow to receive data (backpressure)
            self.logger.warning("Send timeout - client not responding (may be frozen)")
            return False
        except OSError as e:
            # Catch Windows-specific socket errors (WinError 10054, 10038, etc.)
            self.logger.warning(f"Socket error: {e}")
            return False
        except Exception as e:
            self.logger.error(f"Unexpected send error: {type(e).__name__} - {e}")
            self.stats['errors'] += 1
            return False
    
    def _handle_disconnect(self) -> None:
        """Handle client disconnect."""
        self.client_connected = False
        if self.client_socket:
            try:
                self.client_socket.close()
            except:
                pass
            self.client_socket = None
        self.logger.info("Client disconnected, waiting for reconnection...")
    
    def send_data(self, data: Dict[str, Any]) -> bool:
        """
        Queue data for sending to client (non-blocking).
        
        Args:
            data: Data dictionary to send
        
        Returns:
            True if queued, False if queue full (frame dropped)
        """
        try:
            if self.protocol == "tcp":
                # Try to queue data without blocking
                try:
                    self.send_queue.put_nowait(data)
                    return True
                except:
                    # Queue full, drop oldest frame and try again
                    try:
                        self.send_queue.get_nowait()
                        self.send_queue.put_nowait(data)
                        self.stats['dropped'] += 1
                        return True
                    except:
                        self.stats['dropped'] += 1
                        return False
            
            elif self.protocol == "udp":
                # For UDP, send directly (no buffering needed)
                json_data = json.dumps(data)
                message = json_data.encode('utf-8')
                self.socket.sendto(message, (self.host, self.port))
                return True
        
        except Exception as e:
            self.logger.error(f"Failed to queue data: {e}")
            self.stats['errors'] += 1
            return False
    
    def get_stats(self) -> Dict[str, int]:
        """Get streaming statistics."""
        return self.stats.copy()
    
    def is_client_connected(self) -> bool:
        """Check if client is currently connected."""
        return self.client_connected
    
    def stop(self) -> None:
        """Stop the server."""
        self.running = False
        
        # Wait for threads to finish
        if self.send_thread and self.send_thread.is_alive():
            self.send_thread.join(timeout=2.0)
        
        if self.accept_thread and self.accept_thread.is_alive():
            self.accept_thread.join(timeout=2.0)
        
        if self.client_socket:
            try:
                self.client_socket.close()
            except:
                pass
        
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        
        self.logger.info(f"Server stopped. Stats: {self.stats}")


class SocketClient:
    """TCP/UDP client for receiving motion data."""
    
    def __init__(self, host: str = "localhost", port: int = 9999,
                 protocol: str = "tcp", buffer_size: int = 4096):
        """
        Initialize socket client.
        
        Args:
            host: Server host
            port: Server port
            protocol: "tcp" or "udp"
            buffer_size: Receive buffer size
        """
        self.host = host
        self.port = port
        self.protocol = protocol.lower()
        self.buffer_size = buffer_size
        
        self.logger = setup_logger("SocketClient")
        self.socket = None
        self.running = False
        self.callback = None
        self.receive_thread = None
    
    def connect(self) -> bool:
        """
        Connect to server.
        
        Returns:
            True if successful, False otherwise
        """
        try:
            if self.protocol == "tcp":
                self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.socket.connect((self.host, self.port))
            elif self.protocol == "udp":
                self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                self.socket.bind((self.host, self.port))
            else:
                raise ValueError(f"Unknown protocol: {self.protocol}")
            
            self.logger.info(f"Connected to {self.host}:{self.port} ({self.protocol.upper()})")
            return True
        
        except Exception as e:
            self.logger.error(f"Failed to connect: {e}")
            return False
    
    def start_receiving(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        """
        Start receiving data in a separate thread.
        
        Args:
            callback: Function to call with received data
        """
        self.callback = callback
        self.running = True
        
        self.receive_thread = threading.Thread(target=self._receive_loop, daemon=True)
        self.receive_thread.start()
    
    def _receive_loop(self) -> None:
        """Receive data loop."""
        while self.running:
            try:
                if self.protocol == "tcp":
                    data = self._receive_tcp()
                elif self.protocol == "udp":
                    data = self._receive_udp()
                else:
                    break
                
                if data and self.callback:
                    self.callback(data)
            
            except Exception as e:
                if self.running:
                    self.logger.error(f"Error receiving data: {e}")
                    time.sleep(0.1)
    
    def _receive_tcp(self) -> Optional[Dict[str, Any]]:
        """Receive TCP message."""
        # Read message length
        raw_msglen = self._recvall(4)
        if not raw_msglen:
            return None
        
        msglen = struct.unpack('>I', raw_msglen)[0]
        
        # Read message data
        data = self._recvall(msglen)
        if not data:
            return None
        
        # Deserialize JSON
        json_str = data.decode('utf-8')
        return json.loads(json_str)
    
    def _recvall(self, n: int) -> bytes:
        """Receive exactly n bytes from TCP socket."""
        data = bytearray()
        while len(data) < n:
            packet = self.socket.recv(n - len(data))
            if not packet:
                return None
            data.extend(packet)
        return bytes(data)
    
    def _receive_udp(self) -> Optional[Dict[str, Any]]:
        """Receive UDP message."""
        data, addr = self.socket.recvfrom(self.buffer_size)
        
        if not data:
            return None
        
        # Deserialize JSON
        json_str = data.decode('utf-8')
        return json.loads(json_str)
    
    def stop(self) -> None:
        """Stop receiving and close connection."""
        self.running = False
        
        if self.socket:
            self.socket.close()
        
        if self.receive_thread:
            self.receive_thread.join(timeout=2.0)
        
        self.logger.info("Client stopped")


class MotionDataStreamer:
    """High-level interface for streaming motion data."""
    
    def __init__(self, mode: str = "server", **kwargs):
        """
        Initialize motion data streamer.
        
        Args:
            mode: "server" or "client"
            **kwargs: Arguments for SocketServer or SocketClient
        """
        self.mode = mode
        
        if mode == "server":
            self.streamer = SocketServer(**kwargs)
        elif mode == "client":
            self.streamer = SocketClient(**kwargs)
        else:
            raise ValueError(f"Unknown mode: {mode}")
    
    def start(self, callback: Optional[Callable] = None) -> None:
        """Start streaming."""
        if self.mode == "server":
            self.streamer.start()
        elif self.mode == "client":
            if self.streamer.connect():
                if callback:
                    self.streamer.start_receiving(callback)
    
    def send_motion_frame(self, frame_data: Dict[str, Any]) -> bool:
        """Send motion frame data."""
        if self.mode == "server":
            return self.streamer.send_data(frame_data)
        return False
    
    def stop(self) -> None:
        """Stop streaming."""
        self.streamer.stop()
