"""
MediaPipe installation diagnostics and fix script.
"""

import sys
import subprocess

print("=" * 60)
print("MediaPipe Installation Fix")
print("=" * 60)

# Check Python version
print(f"\nPython version: {sys.version}")

# Check if mediapipe is installed
try:
    import mediapipe as mp
    print(f"✓ MediaPipe found: {mp.__file__}")
    print(f"  Version: {mp.__version__}")
    
    # Check for solutions attribute
    if hasattr(mp, 'solutions'):
        print("✓ MediaPipe.solutions is available")
        
        # Check for pose
        if hasattr(mp.solutions, 'pose'):
            print("✓ MediaPipe Pose is available")
            print("\n✓✓✓ MediaPipe is correctly installed!")
        else:
            print("✗ MediaPipe Pose not found")
    else:
        print("✗ MediaPipe.solutions not found")
        print("\n⚠ MediaPipe installation is incomplete or corrupted")
        print("\nThis usually happens when:")
        print("  1. MediaPipe version is too old")
        print("  2. Installation was interrupted")
        print("  3. Conflicting package versions")
        
except ImportError:
    print("✗ MediaPipe not installed")

except Exception as e:
    print(f"✗ Error checking MediaPipe: {e}")

# Provide fix instructions
print("\n" + "=" * 60)
print("FIX INSTRUCTIONS")
print("=" * 60)

print("\nOption 1: Reinstall MediaPipe (Recommended)")
print("-" * 60)
print("Run these commands:")
print("  pip uninstall mediapipe -y")
print("  pip install mediapipe>=0.10.0")

print("\nOption 2: Force reinstall all dependencies")
print("-" * 60)
print("  pip uninstall mediapipe opencv-python -y")
print("  pip install --no-cache-dir mediapipe opencv-python")

print("\nOption 3: Use specific MediaPipe version")
print("-" * 60)
print("  pip uninstall mediapipe -y")
print("  pip install mediapipe==0.10.9")

print("\n" + "=" * 60)
print("AUTOMATIC FIX")
print("=" * 60)

response = input("\nDo you want to automatically fix this now? (y/n): ")

if response.lower() == 'y':
    print("\nUninstalling MediaPipe...")
    try:
        subprocess.run([sys.executable, "-m", "pip", "uninstall", "mediapipe", "-y"], 
                      check=True)
        print("✓ Uninstalled")
    except:
        print("✗ Uninstall failed")
    
    print("\nInstalling MediaPipe 0.10.9...")
    try:
        subprocess.run([sys.executable, "-m", "pip", "install", "mediapipe==0.10.9"], 
                      check=True)
        print("✓ Installed")
        
        print("\n" + "=" * 60)
        print("VERIFICATION")
        print("=" * 60)
        
        # Verify installation
        import mediapipe as mp
        print(f"✓ MediaPipe version: {mp.__version__}")
        
        if hasattr(mp, 'solutions') and hasattr(mp.solutions, 'pose'):
            print("✓✓✓ MediaPipe is now working correctly!")
            print("\nYou can now run:")
            print("  python demo_simple.py")
        else:
            print("✗ Installation verification failed")
            print("Please try manual installation")
            
    except Exception as e:
        print(f"✗ Installation failed: {e}")
        print("\nPlease install manually:")
        print("  pip install mediapipe==0.10.9")

else:
    print("\nPlease run one of the fix commands above manually.")

print("\n" + "=" * 60)
