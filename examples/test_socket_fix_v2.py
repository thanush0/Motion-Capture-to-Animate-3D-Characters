"""
FIXED test script for socket streaming with proper connection lifecycle.

This script demonstrates the correct way to:
1. Start server and wait for client
2. Send handshake
3. Stream data only after client is ready
4. Send heartbeats to keep connection alive
"""

import time
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.communication.socket_stream_fixed import MotionDataStreamer, MessageType


def generate_synthetic_motion_data(frame_number: int) -> dict:
    """
    Generate synthetic motion data for testing.
    
    Args:
        frame_number: Current frame number
    
    Returns:
        Motion data dictionary
    """
    import math
    
    # Generate simple sinusoidal motion
    t = frame_number * 0.1
    
    motion_data = {
        'frame': frame_number,
        'timestamp': time.time(),
        'landmarks': {
            'NOSE': {
                'position': {'x': 0.0, 'y': math.sin(t), 'z': 0.0},
                'rotation': {'w': 1.0, 'x': 0.0, 'y': 0.0, 'z': 0.0},
                'visibility': 1.0
            },
            'LEFT_SHOULDER': {
                'position': {'x': -0.3, 'y': 0.0, 'z': 0.0},
                'rotation': {'w': math.cos(t/2), 'x': 0.0, 'y': math.sin(t/2), 'z': 0.0},
                'visibility': 1.0
            },
            'RIGHT_SHOULDER': {
                'position': {'x': 0.3, 'y': 0.0, 'z': 0.0},
                'rotation': {'w': math.cos(t/2), 'x': 0.0, 'y': -math.sin(t/2), 'z': 0.0},
                'visibility': 1.0
            },
            'LEFT_ELBOW': {
                'position': {'x': -0.3, 'y': -0.3, 'z': 0.0},
                'rotation': {'w': 1.0, 'x': 0.0, 'y': 0.0, 'z': 0.0},
                'visibility': 1.0
            },
            'RIGHT_ELBOW': {
                'position': {'x': 0.3, 'y': -0.3, 'z': 0.0},
                'rotation': {'w': 1.0, 'x': 0.0, 'y': 0.0, 'z': 0.0},
                'visibility': 1.0
            },
        }
    }
    
    return motion_data


def main():
    """Main test function."""
    print("=" * 70)
    print("FIXED SOCKET STREAMING TEST v2.0")
    print("=" * 70)
    print()
    print("This test demonstrates proper socket lifecycle management:")
    print("1. Server starts and listens on localhost:9999")
    print("2. Server waits for Blender client to connect")
    print("3. Server performs handshake with client")
    print("4. Server streams motion data continuously")
    print("5. Server sends heartbeats when no data available")
    print()
    print("=" * 70)
    print()
    
    # Create streamer
    streamer = MotionDataStreamer(
        mode="server",
        host="localhost",
        port=9999,
        protocol="tcp",
        max_queue_size=30,
        heartbeat_interval=1.0
    )
    
    try:
        # Start server
        print("🚀 Starting server...")
        streamer.start()
        print()
        
        print("=" * 70)
        print("✅ SERVER READY!")
        print("=" * 70)
        print()
        print("📡 Listening on localhost:9999")
        print()
        print("🎬 NOW START BLENDER:")
        print("   1. Open Blender")
        print("   2. Load script: blender/blender_receiver_fixed_v2.py")
        print("   3. Select your armature")
        print("   4. Run script (Alt+P)")
        print("   5. Press 'N' → Motion Capture tab → Start Receiving")
        print()
        print("⏳ Waiting for Blender to connect... (timeout: 30s)")
        print()
        
        # Wait for client to connect and complete handshake
        if not streamer.wait_for_client(timeout=30.0):
            print()
            print("❌ TIMEOUT: No client connected after 30 seconds")
            print()
            print("Troubleshooting:")
            print("  - Is Blender running?")
            print("  - Did you load the Blender script?")
            print("  - Check Windows Firewall settings")
            print()
            return
        
        print()
        print("=" * 70)
        print("✅ CLIENT CONNECTED AND READY!")
        print("=" * 70)
        print()
        print("📤 Starting to stream motion data...")
        print("💓 Heartbeat will be sent every 1 second if no data")
        print()
        print("Press Ctrl+C to stop")
        print()
        
        # Stream synthetic motion data
        frame_number = 0
        start_time = time.time()
        last_stats_time = start_time
        
        while True:
            # Generate motion data
            motion_data = generate_synthetic_motion_data(frame_number)
            
            # Send to Blender
            streamer.send_motion_frame(motion_data)
            
            frame_number += 1
            
            # Print statistics every 5 seconds
            current_time = time.time()
            if current_time - last_stats_time >= 5.0:
                elapsed = current_time - start_time
                stats = streamer.streamer.get_stats()
                
                print(f"⏱️  {elapsed:6.1f}s | Frame {frame_number:4d} | " +
                      f"Connected: {'✓' if streamer.streamer.is_client_ready() else '✗'} | " +
                      f"Sent: {stats['sent']:4d} | " +
                      f"Dropped: {stats['dropped']:3d} | " +
                      f"HB: {stats['heartbeats']:3d} | " +
                      f"Errors: {stats['errors']:2d}")
                
                last_stats_time = current_time
            
            # Stream at 30 FPS
            time.sleep(1.0 / 30.0)
    
    except KeyboardInterrupt:
        print()
        print()
        print("=" * 70)
        print("🛑 STOPPING SERVER")
        print("=" * 70)
        
        # Print final statistics
        stats = streamer.streamer.get_stats()
        elapsed = time.time() - start_time
        
        print()
        print("📊 Final Statistics:")
        print(f"   Duration: {elapsed:.1f} seconds")
        print(f"   Frames sent: {stats['sent']}")
        print(f"   Frames dropped: {stats['dropped']}")
        print(f"   Heartbeats sent: {stats['heartbeats']}")
        print(f"   Errors: {stats['errors']}")
        print(f"   Reconnections: {stats['reconnects']}")
        
        if stats['sent'] > 0:
            print()
            print(f"✅ SUCCESS! Sent {stats['sent']} frames to Blender")
            print(f"   Average FPS: {stats['sent'] / elapsed:.1f}")
            success_rate = (stats['sent'] / (stats['sent'] + stats['dropped'])) * 100
            print(f"   Success rate: {success_rate:.1f}%")
        else:
            print()
            print("❌ WARNING: No frames were sent!")
            print("   Client may not have connected properly")
        
        print()
    
    finally:
        # Stop server
        streamer.stop()
        print()
        print("✓ Server stopped cleanly")
        print()


if __name__ == "__main__":
    main()
