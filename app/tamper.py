import cv2
import numpy as np
import os

def check_tamper(frame, camera_id):
    # returns (tampered: bool, reason: str)
    
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    
    # 1. Lens Blocked / Covered
    mean_val = np.mean(gray)
    std_val = np.std(gray)
    if mean_val < 10 and std_val < 10:
        return True, "Lens Blocked"
        
    # 2. Focus Blur
    lap_var = cv2.Laplacian(gray, cv2.CV_64F).var()
    if lap_var < 50: # Threshold for blur
        return True, "Focus Blur"
        
    # 3. Camera Moved
    ref_path = f"data/ref_{camera_id}.jpg"
    if not os.path.exists(ref_path):
        cv2.imwrite(ref_path, frame)
        return False, ""
        
    ref_frame = cv2.imread(ref_path, cv2.IMREAD_GRAYSCALE)
    if ref_frame is None:
        return False, ""
        
    orb = cv2.ORB_create()
    kp1, des1 = orb.detectAndCompute(ref_frame, None)
    kp2, des2 = orb.detectAndCompute(gray, None)
    
    if des1 is None or des2 is None or len(des1) < 10 or len(des2) < 10:
        return True, "Lens Covered or Moved"
        
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
    matches = bf.match(des1, des2)
    matches = sorted(matches, key=lambda x: x.distance)
    
    # If not enough good matches
    good_matches = [m for m in matches if m.distance < 50]
    if len(good_matches) < 10:
        return True, "Camera Moved"
        
    # Check shift
    src_pts = np.float32([kp1[m.queryIdx].pt for m in good_matches]).reshape(-1, 1, 2)
    dst_pts = np.float32([kp2[m.trainIdx].pt for m in good_matches]).reshape(-1, 1, 2)
    
    M, mask = cv2.findHomography(src_pts, dst_pts, cv2.RANSAC, 5.0)
    if M is not None:
        # Check translation magnitude
        tx = M[0, 2]
        ty = M[1, 2]
        shift = np.sqrt(tx**2 + ty**2)
        if shift > 50: # threshold for shift
            return True, "Camera Moved"
            
    return False, ""
