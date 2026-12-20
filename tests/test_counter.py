import unittest
from app.counter import check_line_crossing, reset_stale_tracks, _track_history

class TestCounter(unittest.TestCase):
    def setUp(self):
        _track_history.clear()
        self.line = {'x1': 100, 'y1': 100, 'x2': 200, 'y2': 100}
        self.out_side = 'negative' # crossing from y>100 to y<100 (cross prod is positive to negative)
        
    def test_straight_cross(self):
        # Frame 1: below line
        res = check_line_crossing('cam_1', 1, 150, 110, self.line, self.out_side, 1.0)
        self.assertIsNone(res)
        # Frame 2: below line
        res = check_line_crossing('cam_1', 1, 150, 105, self.line, self.out_side, 2.0)
        self.assertIsNone(res)
        # Frame 3: above line
        res = check_line_crossing('cam_1', 1, 150, 95, self.line, self.out_side, 3.0)
        self.assertEqual(res, 'OUT') # went from positive to negative, out_side is negative -> OUT
        
    def test_jitter(self):
        check_line_crossing('cam_1', 2, 150, 110, self.line, self.out_side, 1.0)
        check_line_crossing('cam_1', 2, 150, 105, self.line, self.out_side, 2.0)
        res = check_line_crossing('cam_1', 2, 150, 95, self.line, self.out_side, 3.0)
        self.assertEqual(res, 'OUT')
        
        # Jitter back
        res = check_line_crossing('cam_1', 2, 150, 105, self.line, self.out_side, 4.0)
        # Within 5 seconds, should return None
        self.assertIsNone(res)

if __name__ == '__main__':
    unittest.main()
