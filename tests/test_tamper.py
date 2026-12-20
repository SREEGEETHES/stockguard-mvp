import unittest
import numpy as np
import cv2
import os
from app.tamper import check_tamper

class TestTamper(unittest.TestCase):
    def setUp(self):
        self.camera_id = "cam_test"
        self.ref_path = f"data/ref_{self.camera_id}.jpg"
        if os.path.exists(self.ref_path):
            os.remove(self.ref_path)

    def tearDown(self):
        if os.path.exists(self.ref_path):
            os.remove(self.ref_path)

    def test_lens_blocked(self):
        # Create a completely black frame
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        tampered, reason = check_tamper(frame, self.camera_id)
        self.assertTrue(tampered)
        self.assertEqual(reason, "Lens Blocked")

    def test_focus_blur(self):
        # Create a blurry frame
        frame = np.random.randint(100, 150, (480, 640, 3), dtype=np.uint8)
        frame = cv2.GaussianBlur(frame, (25, 25), 0)
        tampered, reason = check_tamper(frame, self.camera_id)
        self.assertTrue(tampered)
        self.assertEqual(reason, "Focus Blur")

    def test_camera_moved(self):
        # Create a textured frame as reference
        ref_frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        # First call should save reference and return False
        tampered, reason = check_tamper(ref_frame, self.camera_id)
        self.assertFalse(tampered)
        
        # Shift the frame slightly but enough to trigger movement
        moved_frame = np.roll(ref_frame, shift=60, axis=0) # Shift down by 60 pixels
        moved_frame = np.roll(moved_frame, shift=60, axis=1) # Shift right by 60 pixels
        
        # Second call should detect movement
        tampered, reason = check_tamper(moved_frame, self.camera_id)
        self.assertTrue(tampered)
        self.assertIn("Moved", reason)

if __name__ == '__main__':
    unittest.main()