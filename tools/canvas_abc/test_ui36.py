"""No installed solver, device, service or journal required."""
import threading
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from native_axial import NativeDesk


class ReviewBoundary(unittest.TestCase):
    def test_expired_denied_and_stale(self):
        desk=NativeDesk.__new__(NativeDesk)
        desk.lock=threading.RLock()
        desk.station=SimpleNamespace(devices={'test'})
        desk.matches=lambda j: True
        desk.input_digest=lambda j:'current'
        desk.save=lambda j,**changes:j.update(changes)
        with patch('sol101.time.time',return_value=500),patch('sol101.threading.Thread') as worker:
            for age,yes,owner,reason in [(121,True,'test','expired'),(1,False,'test','denied'),
                                         (1,True,'other','denied'),(1,True,'test','changed')]:
                j=dict(state='approval',created=500-age,owner=owner,digest='stale')
                desk.jobs={'test':j}
                self.assertFalse(desk.approve('test',yes))
                self.assertEqual((j['state'],j['reason']),('failed',reason))
                self.assertFalse(desk.approve('test',True))
            worker.assert_not_called()
