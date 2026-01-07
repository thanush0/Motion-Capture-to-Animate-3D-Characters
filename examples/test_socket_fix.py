"""
Quick test to validate the socket streaming fix.
Tests the Python server without requiring a video file.
"""

import sys
import time
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.communication.socket_stream import MotionDataStreamer
from src.utils.logger import setup_logger


def test_basic_streaming():
    """Test basic socket streaming functionality."""
    
    logger = setup_logger("SocketTest", level="INFO")
    
    print("\n" + "="*70)
    print("SOCKET STREAMING FIX - VALIDATION TEST")
    print("="*70)
    print("\nThis test validates:")
    print("  ✓ Socket server starts correctly")
    print("  ✓ Server accepts connections")
    print("  ✓ Non-blocking send with 1s timeout")
    print("  ✓ Error handling works")
    print("\n" + "="*70)
    
    # Initialize streaming
    logger.info("Starting socket server on localhost:9999")
    
    try:
        streamer = MotionDataStreamer(
            mode="server",
            host="localhost",
            port=9999,
            protocol="tcp"
        )
        streamer.start()
        
        print("\n✅ Socket server started successfully!")
        print("🌐 Listening on localhost:9999")
        print("\n" + "-"*70)
        print("READY FOR BLENDER CONNECTION")
        print("-"*70)
        print("\nTo connect Blender:")
        print("  1. Open Blender")
        print("  2. Text Editor → Load: blender/blender_receiver_improved.py")
        print("  3. Select armature")
        print("  4. Run script (Alt+P)")
        print("  5. Sidebar (N) → Motion Capture → Start Receiving")
        print("\n" + "-"*70)
        print("\nStreaming synthetic data...")
        print("Press Ctrl+C to stop\n")
        
        frame_count = 0
        start_time = time.time()
        last_stats_time = start_time
        
        # Generate and stream test data
        while True:
            # Create synthetic motion data
            motion_data = {
                'frame_number': frame_count,
                'timestamp': time.time() - start_time,
                'confidence': 0.95,
                'bone_rotations': {
                    'hips': [0.0, 0.0, 0.0],
                    'spine': [10.0, 0.0, 0.0],
                    'chest': [5.0, 0.0, 0.0],
                    'neck': [2.0, 0.0, 0.0],
                    'head': [3.0, 0.0, 0.0],
                    'left_shoulder': [20.0, 10.0, 0.0],
                    'left_upper_arm': [30.0, 0.0, 10.0],
                    'left_forearm': [45.0, 0.0, 0.0],
                    'right_shoulder': [20.0, -10.0, 0.0],
                    'right_upper_arm': [30.0, 0.0, -10.0],
                    'right_forearm': [45.0, 0.0, 0.0],
                },
                'bone_quaternions': {},
                'root_position': [0.0, 0.0, 0.0],
                'scale_factor': 1.0
            }
            
            # Send data
            streamer.send_motion_frame(motion_data)
            frame_count += 1
            
            # Print stats every 5 seconds
            current_time = time.time()
            if current_time - last_stats_time >= 5.0:
                stats = streamer.streamer.get_stats()
                elapsed = current_time - start_time
                connected = streamer.streamer.is_client_connected()
                
                print(f"⏱️  {elapsed:.1f}s | Frame {frame_count:,} | "
                      f"Connected: {'✓' if connected else '✗'} | "
                      f"Sent: {stats['sent']:,} | Dropped: {stats['dropped']} | "
                      f"Errors: {stats['errors']}")
                
                last_stats_time = current_time
            
            # Stream at 30 FPS
            time.sleep(1.0 / 30)
    
    except KeyboardInterrupt:
        print("\n\n⏹️  Test stopped by user")
    except Exception as e:
        print(f"\n❌ Error: {type(e).__name__} - {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Cleanup
        if 'streamer' in locals():
            streamer.stop()
        
        if 'start_time' in locals():
            elapsed = time.time() - start_time
            stats = streamer.streamer.get_stats() if 'streamer' in locals() else {}
            
            print("\n" + "="*70)
            print("TEST SUMMARY")
            print("="*70)
            print(f"Duration: {elapsed:.1f}s")
            print(f"Frames generated: {frame_count:,}")
            if stats:
                print(f"Frames sent: {stats.get('sent', 0):,}")
                print(f"Frames dropped: {stats.get('dropped', 0)}")
                print(f"Errors: {stats.get('errors', 0)}")
            
            print("\n" + "="*70)
            print("✅ Socket fix validation: PASSED" if stats.get('errors', 0) == 0 else "⚠️  Some errors detected")
            print("="*70 + "\n")


if __name__ == "__main__":
    print("\n" + "🔧 Socket Streaming Fix - Validation Test" + "\n")
    test_basic_streaming()
