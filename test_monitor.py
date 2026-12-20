import unittest
import subprocess
import sys
import time
import socket
from pathlib import Path
from monitor import probe


class TestMonitor(unittest.TestCase):
    def test_modes(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with subprocess.Popen([sys.executable, str(Path(__file__).with_name("server.py")),
                               "--port", str(port)], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as server:
            try:
                self.assertIn("Serving", server.stdout.readline())
                for command, expected in [("normal","UP"),("slow","SLOW"),("error","ERROR")]:
                    print(command, file=server.stdin, flush=True)
                    self.assertIn(command, server.stdout.readline())
                    self.assertEqual(probe(port)[0], expected)
                print("crash", file=server.stdin, flush=True)
                self.assertEqual(server.wait(timeout=4), 42)
                self.assertEqual(probe(port), ("DOWN", None, None))
            finally:
                if server.poll() is None:
                    server.terminate()
