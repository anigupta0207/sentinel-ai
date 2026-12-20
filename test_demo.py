import unittest
from demo import can_restart, launch, stop, healthy
from collector import collect_metrics


class TestDemo(unittest.TestCase):
    def test_percentages(self):
        data = collect_metrics()
        for name in ("cpu_pct", "mem_pct", "disk_pct"):
            self.assertTrue(0 <= data[name] <= 100)

    def test_restart(self):
        self.assertTrue(can_restart(3, True, 0))

    def test_transient(self):
        self.assertFalse(can_restart(2, True, 0))

    def test_live_process(self):
        self.assertFalse(can_restart(3, False, 0))

    def test_no_loop(self):
        self.assertFalse(can_restart(3, True, 1))

    def test_service(self):
        child, port = launch(0)
        try:
            self.assertTrue(healthy(port))
        finally:
            stop(child)
        self.assertFalse(healthy(port))
