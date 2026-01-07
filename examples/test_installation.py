"""
Test script to verify installation and dependencies.

Run this script to check if all components are properly installed.
"""

import sys
import importlib


def check_import(module_name, package_name=None):
    """Check if a module can be imported."""
    if package_name is None:
        package_name = module_name
    
    try:
        importlib.import_module(module_name)
        print(f"✓ {package_name:20s} - OK")
        return True
    except ImportError as e:
        print(f"✗ {package_name:20s} - MISSING ({e})")
        return False


def main():
    """Run installation tests."""
    print("=" * 60)
    print("Motion Capture System - Installation Test")
    print("=" * 60)
    print(f"\nPython Version: {sys.version}")
    print("\nChecking dependencies...\n")
    
    # Required dependencies
    required = [
        ("cv2", "opencv-python"),
        ("mediapipe", "mediapipe"),
        ("numpy", "numpy"),
        ("scipy", "scipy"),
        ("yaml", "pyyaml"),
    ]
    
    # Optional dependencies
    optional = [
        ("pythonosc", "python-osc"),
        ("matplotlib", "matplotlib"),
        ("PIL", "pillow"),
    ]
    
    print("REQUIRED DEPENDENCIES:")
    print("-" * 60)
    required_ok = all(check_import(mod, pkg) for mod, pkg in required)
    
    print("\nOPTIONAL DEPENDENCIES:")
    print("-" * 60)
    optional_ok = all(check_import(mod, pkg) for mod, pkg in optional)
    
    # Test project modules
    print("\nPROJECT MODULES:")
    print("-" * 60)
    
    project_modules = [
        "src.utils.config",
        "src.utils.math_utils",
        "src.pose_estimation.detector",
        "src.motion_analysis.joint_calculator",
        "src.communication.socket_stream",
    ]
    
    project_ok = True
    for module in project_modules:
        try:
            importlib.import_module(module)
            print(f"✓ {module:40s} - OK")
        except Exception as e:
            print(f"✗ {module:40s} - ERROR ({e})")
            project_ok = False
    
    # Test webcam access
    print("\nHARDWARE CHECK:")
    print("-" * 60)
    
    webcam_ok = False
    try:
        import cv2
        cap = cv2.VideoCapture(0)
        if cap.isOpened():
            ret, frame = cap.read()
            if ret:
                print(f"✓ Webcam               - OK (Resolution: {frame.shape[1]}x{frame.shape[0]})")
                webcam_ok = True
            else:
                print(f"✗ Webcam               - Cannot read frames")
            cap.release()
        else:
            print(f"✗ Webcam               - Cannot open device")
    except Exception as e:
        print(f"✗ Webcam               - ERROR ({e})")
    
    # Test image/video file processing
    print("\nFILE PROCESSING TEST:")
    print("-" * 60)
    
    test_image = None
    test_video = None
    
    # Check if user wants to test with a file
    try:
        import cv2
        print("\nWould you like to test with an image or video file?")
        print("1. Test with image file")
        print("2. Test with video file")
        print("3. Skip file test")
        
        try:
            choice = input("\nEnter choice (1/2/3): ").strip()
            
            if choice == "1":
                image_path = input("Enter path to image file: ").strip().strip('"')
                if image_path:
                    img = cv2.imread(image_path)
                    if img is not None:
                        print(f"✓ Image loaded         - OK ({img.shape[1]}x{img.shape[0]})")
                        test_image = image_path
                        
                        # Try pose detection on image
                        try:
                            import mediapipe as mp
                            mp_pose = mp.solutions.pose
                            pose = mp_pose.Pose()
                            
                            img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
                            results = pose.process(img_rgb)
                            
                            if results.pose_landmarks:
                                print(f"✓ Pose detected        - OK ({len(results.pose_landmarks.landmark)} landmarks)")
                            else:
                                print(f"⚠ Pose detected        - No pose found in image")
                            
                            pose.close()
                        except Exception as e:
                            print(f"✗ Pose detection       - ERROR ({e})")
                    else:
                        print(f"✗ Image loaded         - Cannot read image")
                        
            elif choice == "2":
                video_path = input("Enter path to video file: ").strip().strip('"')
                if video_path:
                    cap = cv2.VideoCapture(video_path)
                    if cap.isOpened():
                        ret, frame = cap.read()
                        if ret:
                            fps = cap.get(cv2.CAP_PROP_FPS)
                            frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                            print(f"✓ Video loaded         - OK ({frame.shape[1]}x{frame.shape[0]}, {fps:.1f} FPS, {frames} frames)")
                            test_video = video_path
                            
                            # Try pose detection on first frame
                            try:
                                import mediapipe as mp
                                mp_pose = mp.solutions.pose
                                pose = mp_pose.Pose()
                                
                                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                                results = pose.process(frame_rgb)
                                
                                if results.pose_landmarks:
                                    print(f"✓ Pose detected        - OK ({len(results.pose_landmarks.landmark)} landmarks)")
                                else:
                                    print(f"⚠ Pose detected        - No pose found in first frame")
                                
                                pose.close()
                            except Exception as e:
                                print(f"✗ Pose detection       - ERROR ({e})")
                        else:
                            print(f"✗ Video loaded         - Cannot read frames")
                        cap.release()
                    else:
                        print(f"✗ Video loaded         - Cannot open video")
            else:
                print("Skipping file test...")
                
        except KeyboardInterrupt:
            print("\nSkipping file test...")
        except Exception as e:
            print(f"File test skipped: {e}")
            
    except Exception as e:
        print(f"File processing test unavailable: {e}")
    
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY:")
    print("=" * 60)
    
    if required_ok and project_ok:
        print("✓ All required components are installed!")
        print("\nYou can now run:")
        print("  python demo_simple.py          - Simple demo")
        print("  python main.py --mode live     - Full application")
        
        if test_image:
            print(f"\nTest with your image:")
            print(f"  python main.py --mode video --input \"{test_image}\"")
        
        if test_video:
            print(f"\nTest with your video:")
            print(f"  python main.py --mode video --input \"{test_video}\"")
            
        if not webcam_ok and (test_image or test_video):
            print("\n⚠ Note: Webcam not available, but you can use image/video files")
            
    else:
        print("✗ Some components are missing!")
        print("\nPlease install missing dependencies:")
        print("  pip install -r requirements.txt")
    
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
