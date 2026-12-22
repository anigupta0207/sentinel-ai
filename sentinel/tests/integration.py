import tempfile
import time
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from agent.sampling import SamplingClient
from backend.api import snapshot, HTTPException


class Integration(unittest.TestCase):
    def test_slow_model(self):
        readings=[]
        client=SamplingClient(SimpleNamespace(chat=lambda:time.sleep(.2)),lambda:readings.append(1),.02)
        client.chat()
        self.assertGreater(len(readings),0)

    def test_run_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.assertEqual(snapshot(root)["runs"],[])
            for step,r in [("step14_3","123456abcdef"),("step14_4","123456abcdee")]:
                d=root/"reports"/step/r
                d.mkdir(parents=True)
                events=[dict(time="2026-12-22T20:00:00Z",event="simulated_crash",number=1),
                        dict(time="2026-12-22T20:00:08Z",event="incident_outcome",number=1,outcome="recovered")]
                (d/"audit.jsonl").write_text("".join(json.dumps(e)+"\n" for e in events))
                (d/"metrics.csv").write_text("run_id,sample_id,timestamp,status,cpu_pct,mem_pct,disk_pct,latency_ms\n"+r+",abc,2026-12-22T20:00:08Z,UP,5,6,7,1\n")
                (d/"scores.csv").write_text("run_id,sample_id,score\n"+r+",old,0.9\n")
            data=snapshot(root,"123456abcdef")
            self.assertEqual(data["source"],"step14_3")
            self.assertEqual(data["samples"][0]["run_id"],"123456abcdef")
            self.assertEqual(data["audits"][0]["incidents"][0]["seconds"],8)
            self.assertIsNone(data["ml"])
            with self.assertRaises(HTTPException):
                snapshot(root,"../")
