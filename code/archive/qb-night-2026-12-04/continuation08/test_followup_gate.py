"""Operational unit controls; no provider/model predictions are synthesized or retained."""
import base64,gzip,hashlib,json,tempfile,unittest
from pathlib import Path
import score08 as mod

class FollowupGate(unittest.TestCase):
    def test_empty_terminal_job_keeps_null_not_zero_and_preserves_primary(self):
        base=mod.C/"closed-final"
        original=(base/"stats.json").read_bytes()
        with tempfile.TemporaryDirectory(dir=mod.P,prefix="unit-control-") as td:
            p=Path(td)
            # Explicitly empty diagnostic fixture, not a model output.
            data={"followup-stage.json":json.dumps({"stage":"closed: test only","blocks":{}})}
            b=gzip.compress(json.dumps(data).encode(),mtime=0)
            transport=p/"unit-empty.transport"
            transport.write_bytes(hashlib.sha256(b).hexdigest().encode()+b"\n"+base64.b64encode(b)+b"\n")
            mod.go(p/"result",transport,base)
            final=mod.rd(p/"result/stats.json")
            extra=final.pop("post_close_followup")
            self.assertEqual(final,json.loads(original))
            self.assertEqual(extra["total_unique_replies"],0)
            self.assertIsNone(extra["best_complete_natural_arm"]["correct"])
            for d in extra["formats"].values():
                self.assertIsNone(d["natural"]["f1p1g1"]["allviews"])
                self.assertIsNone(d["external"]["ConflictBank"]["ground0-grammar0"]["exact"])
                self.assertIsNone(d["exit"]["fresh"]["correct"])
                self.assertIsNone(d["matched_full_vs_stock_same_format"])
        self.assertEqual((base/"stats.json").read_bytes(),original)
    def test_scoring_rejects_checksum_mismatch_before_reading_rows(self):
        with tempfile.TemporaryDirectory(dir=mod.P,prefix="unit-control-") as td:
            p=Path(td)/"bad.transport";p.write_bytes(b"0"*64+b"\n"+base64.b64encode(b"wrong")+b"\n")
            with self.assertRaises(AssertionError):mod.transport(p)
if __name__=="__main__":unittest.main()

