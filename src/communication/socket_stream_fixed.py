"""
FIXED Socket-based streaming for real-time motion data transmission.

Key fixes:
1. Proper connection lifecycle with handshake
2. Heartbeat mechanism to keep connection alive
3. Wait for client before starting data stream
4. Better error handling and reconnection logic
5. Message framing with type field (DATA, HEARTBEAT, HANDSHAKE)
"""

import socket
import json
import struct
import threading
import time
from typing import Optional, Callable, Dict, Any
from queue import Queue, Empty
from enum import Enum

from ..utils.logger import setup_logger


class MessageType(Enum):
    """Message types for protocol."""
    HANDSHAKE = 0
    DATA = 1
    HEARTBEAT = 2
    ACK = 3


class SocketServer:
    """FIXED TCP server for streaming motion data with robust reconnection."""
    
    def __init__(self, host: str = "localhost", port: int = 9999, 
                 protocol: str = "tcp", buffer_size: int = 4096,
                 max_queue_size: int = 30, heartbeat_interval: float = 1.0):
        """
        Initialize socket server.
        
        Args:
            host: Server host
            port: Server port
            protocol: "tcp" or "udp"
            buffer_size: Receive buffer size
            max_queue_size: Maximum frames to buffer (drop old frames if full)
            heartbeat_interval: Seconds between heartbeat messages
        """
        self.host = host
        self.port = port
        self.protocol = protocol.lower()
        self.buffer_size = buffer_size
        self.max_queue_size = max_queue_size
        self.heartbeat_interval = heartbeat_interval
        
        self.logger = setup_logger("SocketServer")
        self.socket = None
        self.client_socket = None
        self.client_address = None
        self.running = False
        self.client_connected = False
        self.client_ready = False  # NEW: Track if client completed handshake
        self.send_queue = Queue(maxsize=max_queue_size)
        self.send_thread = None
        self.accept_thread = None
        self.heartbeat_thread = None
        self.last_send_time = 0
        
        self.stats = {
            'sent': 0,
            'dropped': 0,
            'errors': 0,
            'reconnects': 0,
            'heartbeats': 0
        }
        
    def start(self) -> None:
        """Start the server."""
        # CRITICAL FIX: Set running = True BEFORE starting threads!
        self.running = True
        
        if self.protocol == "tcp":
            self._start_tcp_server()
        elif self.protocol == "udp":
            self._start_udp_server()
        else:
            raise ValueError(f"Unknown protocol: {self.protocol}")
        
        self.logger.info(f"{self.protocol.upper()} server started on {self.host}:{self.port}")
    
    def _start_tcp_server(self) -> None:
        """Start TCP server with non-blocking socket."""
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        
        # Enable TCP keepalive with aggressive timeouts
        if hasattr(socket, 'TCP_KEEPIDLE'):
            self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 1)
        if hasattr(socket, 'TCP_KEEPINTVL'):
            self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 1)
        if hasattr(socket, 'TCP_KEEPCNT'):
            self.socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 3)
        
        self.socket.settimeout(1.0)  # Non-blocking accept with timeout
        self.socket.bind((self.host, self.port))
        self.socket.listen(5)
        
        self.logger.info("Waiting for client connection...")
        
        # Start threads
        self.accept_thread = threading.Thread(target=self._accept_loop, daemon=True)
        self.accept_thread.start()
        
        self.send_thread = threading.Thread(target=self._send_loop, daemon=True)
        self.send_thread.start()
        
        self.heartbeat_thread = threading.Thread(target=self._heartbeat_loop, daemon=True)
        self.heartbeat_thread.start()
    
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
                
                # CRITICAL FIX: Only accept new connection if no active client
                # or if the existing client is from a different address
                if self.client_socket and self.client_connected:
                    # Check if this is actually a new client or the same one reconnecting
                    if self.client_address and addr[0] == self.client_address[0]:
                        # Same client IP - this is a reconnection
                        # Close the old socket BEFORE accepting new one
                        self.logger.info(f"Client {addr[0]} reconnecting, closing old connection")
                        try:
                            self.client_socket.close()
                        except:
                            pass
                        self.stats['reconnects'] += 1
                    else:
                        # Different client - reject new connection if we already have one
                        self.logger.warning(f"Rejecting connection from {addr} - already connected to {self.client_address}")
                        try:
                            client_socket.close()
                        except:
                            pass
                        continue
                
                # Configure new client socket for real-time streaming
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                client_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)  # Disable Nagle
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 65536)
                client_socket.settimeout(1.0)  # 1 second timeout for send operations
                
                # CRITICAL FIX: Atomically replace socket to prevent race condition
                old_socket = self.client_socket
                self.client_socket = client_socket
                self.client_address = addr
                self.client_connected = True
                self.client_ready = False  # Wait for handshake
                
                # Close old socket AFTER assignment (prevents send loop from using closed socket)
                if old_socket and old_socket != client_socket:
                    try:
                        old_socket.close()
                    except:
                        pass
                
                self.logger.info(f"✓ Client connected from {addr}")
                
                # Send handshake to client
                self._send_handshake()
                
            except socket.timeout:
                continue
            except Exception as e:
                if self.running:
                    self.logger.error(f"Accept error: {e}")
                    time.sleep(1)
    
    def _send_handshake(self) -> None:
        """Send handshake message to newly connected client."""
        try:
            handshake_data = {
                'type': MessageType.HANDSHAKE.value,
                'server_version': '1.0',
                'protocol': 'motion_capture_v1',
                'timestamp': time.time()
            }
            
            if self._send_message_internal(handshake_data):
                self.logger.info("Handshake sent to client")
                # Mark client as ready after handshake
                time.sleep(0.1)  # Small delay for client to process
                self.client_ready = True
            else:
                self.logger.warning("Failed to send handshake")
        except Exception as e:
            self.logger.error(f"Handshake error: {e}")
    
    def _heartbeat_loop(self) -> None:
        """Send periodic heartbeat messages to keep connection alive."""
        while self.running:
            try:
                time.sleep(self.heartbeat_interval)
                
                # Only send heartbeat if client connected and no recent data sent
                if self.client_connected and self.client_ready:
                    current_time = time.time()
                    time_since_last_send = current_time - self.last_send_time
                    
                    # Send heartbeat if no data sent recently
                    if time_since_last_send >= self.heartbeat_interval:
                        heartbeat_data = {
                            'type': MessageType.HEARTBEAT.value,
                            'timestamp': current_time,
                            'stats': self.stats.copy()
                        }
                        
                        if self._send_message_internal(heartbeat_data):
                            self.stats['heartbeats'] += 1
                        else:
                            # Heartbeat failed, client likely disconnected
                            self._handle_disconnect()
                            
            except Exception as e:
                if self.running:
                    self.logger.error(f"Heartbeat loop error: {e}")
                    time.sleep(1)
    
    def _send_loop(self) -> None:
        """Background thread that sends queued data to client."""
        while self.running:
            try:
                # Wait for data with timeout
                try:
                    data = self.send_queue.get(timeout=0.1)
                except Empty:
                    continue
                
                # Only send if client is ready (connected + handshake complete)
                if self.client_ready and self.client_socket:
                    # Wrap data with message type
                    message = {
                        'type': MessageType.DATA.value,
                        'payload': data,
                        'timestamp': time.time()
                    }
                    
                    if self._send_message_internal(message):
                        self.stats['sent'] += 1
                    else:
                        # Send failed, client disconnected
                        self._handle_disconnect()
                        # Put data back in queue for retry after reconnect
                        try:
                            self.send_queue.put_nowait(data)
                        except:
                            self.stats['dropped'] += 1
                else:
                    # Client not ready, put data back and wait
                    try:
                        self.send_queue.put_nowait(data)
                        time.sleep(0.1)  # Wait for client to become ready
                    except:
                        self.stats['dropped'] += 1
                        
            except Exception as e:
                self.logger.error(f"Send loop error: {e}")
                time.sleep(0.1)
    
    def _send_message_internal(self, message: Dict[str, Any]) -> bool:
        """
        Internal method to send message to connected client.
        
        Args:
            message: Message dictionary (includes type field)
        
        Returns:
            True if successful, False if connection lost
        """
        try:
            if not self.client_socket:
                return False
            
            # Serialize message to JSON
            json_data = json.dumps(message)
            encoded_message = json_data.encode('utf-8')
            
            # Send message length first (4 bytes, big-endian), then message
            msg_length = struct.pack('>I', len(encoded_message))
            
            # Use sendall with timeout - will raise exception if client is dead/slow
            self.client_socket.sendall(msg_length + encoded_message)
            
            # Update last send time (for heartbeat logic)
            self.last_send_time = time.time()
            
            return True
            
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError) as e:
            self.logger.warning(f"Client disconnected: {type(e).__name__}")
            return False
        except socket.timeout:
            self.logger.warning("Send timeout - client not responding")
            return False
        except OSError as e:
            self.logger.warning(f"Socket error: {e}")
            return False
        except Exception as e:
            self.logger.error(f"Unexpected send error: {type(e).__name__} - {e}")
            self.stats['errors'] += 1
            return False
    
    def _handle_disconnect(self) -> None:
        """Handle client disconnect."""
        self.client_connected = False
        self.client_ready = False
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
    
    def is_client_ready(self) -> bool:
        """Check if client is ready to receive data (connected + handshake complete)."""
        return self.client_ready
    
    def wait_for_client(self, timeout: float = 30.0) -> bool:
        """
        Wait for client to connect and complete handshake.
        
        Args:
            timeout: Maximum time to wait in seconds
        
        Returns:
            True if client connected and ready, False if timeout
        """
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            if self.client_ready:
                return True
            time.sleep(0.1)
        
        return False
    
    def stop(self) -> None:
        """Stop the server."""
        self.running = False
        
        # Wait for threads to finish
        threads = [self.send_thread, self.accept_thread, self.heartbeat_thread]
        for thread in threads:
            if thread and thread.is_alive():
                thread.join(timeout=2.0)
        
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


class MotionDataStreamer:
    """High-level interface for streaming motion data."""
    
    def __init__(self, mode: str = "server", **kwargs):
        """
        Initialize motion data streamer.
        
        Args:
            mode: "server" or "client"
            **kwargs: Arguments for SocketServer
        """
        self.mode = mode
        
        if mode == "server":
            self.streamer = SocketServer(**kwargs)
        else:
            raise ValueError(f"Unknown mode: {mode}")
    
    def start(self) -> None:
        """Start streaming."""
        if self.mode == "server":
            self.streamer.start()
    
    def send_motion_frame(self, frame_data: Dict[str, Any]) -> bool:
        """Send motion frame data."""
        if self.mode == "server":
            return self.streamer.send_data(frame_data)
        return False
    
    def wait_for_client(self, timeout: float = 30.0) -> bool:
        """Wait for client to connect."""
        if self.mode == "server":
            return self.streamer.wait_for_client(timeout)
        return False
    
    def stop(self) -> None:
        """Stop streaming."""
        self.streamer.stop()
