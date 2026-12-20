import unittest
from app.counter import check_line_crossing, reset_stale_tracks, _track_zone_history

class TestTwoZone(unittest.TestCase):
    def setUp(self):
        _track_zone_history.clear()
        self.zone_warehouse = [[0, 0], [100, 0], [100, 100], [0, 100]]
        self.zone_truck = [[200, 0], [300, 0], [300, 100], [200, 100]]
        self.line = {'x1': 150, 'y1': 0, 'x2': 150, 'y2': 100}
        
    def test_valid_out(self):
        # In warehouse
        res = check_line_crossing('cam_1', 1, 50, 50, self.line, 'positive', 1.0, self.zone_warehouse, self.zone_truck)
        self.assertIsNone(res)
        # In between
        res = check_line_crossing('cam_1', 1, 150, 50, self.line, 'positive', 2.0, self.zone_warehouse, self.zone_truck)
        self.assertIsNone(res)
        # In truck
        res = check_line_crossing('cam_1', 1, 250, 50, self.line, 'positive', 3.0, self.zone_warehouse, self.zone_truck)
        self.assertEqual(res, 'OUT')

    def test_valid_in(self):
        # In truck
        res = check_line_crossing('cam_1', 2, 250, 50, self.line, 'positive', 1.0, self.zone_warehouse, self.zone_truck)
        self.assertIsNone(res)
        # In between
        res = check_line_crossing('cam_1', 2, 150, 50, self.line, 'positive', 2.0, self.zone_warehouse, self.zone_truck)
        self.assertIsNone(res)
        # In warehouse
        res = check_line_crossing('cam_1', 2, 50, 50, self.line, 'positive', 3.0, self.zone_warehouse, self.zone_truck)
        self.assertEqual(res, 'IN')

    def test_loitering_oscillation(self):
        # In warehouse
        check_line_crossing('cam_1', 3, 50, 50, self.line, 'positive', 1.0, self.zone_warehouse, self.zone_truck)
        # In between
        check_line_crossing('cam_1', 3, 150, 50, self.line, 'positive', 2.0, self.zone_warehouse, self.zone_truck)
        # Back to warehouse
        res = check_line_crossing('cam_1', 3, 50, 50, self.line, 'positive', 3.0, self.zone_warehouse, self.zone_truck)
        self.assertIsNone(res) # No double count
        
        # To truck
        res = check_line_crossing('cam_1', 3, 250, 50, self.line, 'positive', 4.0, self.zone_warehouse, self.zone_truck)
        self.assertEqual(res, 'OUT')
        
        # Oscillate in truck
        res = check_line_crossing('cam_1', 3, 150, 50, self.line, 'positive', 5.0, self.zone_warehouse, self.zone_truck)
        self.assertIsNone(res)
        res = check_line_crossing('cam_1', 3, 250, 50, self.line, 'positive', 6.0, self.zone_warehouse, self.zone_truck)
        self.assertIsNone(res)

if __name__ == '__main__':
    unittest.main()
