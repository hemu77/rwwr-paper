"""CPU-only protocol/scorer checks; these do NOT certify the CUDA forward path."""
import ast
import copy
import json
import re
import tempfile
import unittest
from pathlib import Path

import run_feasibility as runner


class ProtocolChecks(unittest.TestCase):
    def setUp(self):
        self.data = runner.manifest(Path(__file__).with_name("manifest.json"))

    def rows(self):
        return [dict(tag=tag, order=order, label=self.data["bank"][tag.split(":")[0]]["gold"],
                     first_token_ms=1, total_ms=2)
                for order in (0, 1) for tag in self.data["ids"]]

    def test_complete_and_partial_denominators(self):
        result = runner.score(self.data, self.rows())
        self.assertEqual(result["recorded"], 272)
        self.assertEqual(result["arms"]["plain"]["robust_core"], 60)
        self.assertEqual(result["arms"]["examples"]["robust_core"], 60)
        partial = runner.score(self.data, self.rows()[:136])
        self.assertEqual(partial["scheduled"], 272)
        self.assertEqual(partial["arms"]["plain"]["robust_core"], 0)
        self.assertEqual(partial["arms"]["plain"]["paired_complete_core"], 0)
        self.assertFalse(partial["complete"])

    def test_source_guard_is_not_a_label_oracle(self):
        self.assertEqual(set(runner.INVENTORY), {v["state"] for v in self.data["bank"].values()})
        missing = "Personal session. No source selected or pinned; multiple windows, no pending approval."
        available = "One selected note containing a handover line; no pins."
        for route in self.data["menu"]:
            self.assertEqual(runner.guard(route, missing), "ask" if route in ("read", "compare", "delta") else route)
            self.assertEqual(runner.guard(route, available), "ask" if route == "compare" else route)
        self.assertIsNone(runner.guard(None, missing))

    def test_one_order_error_is_not_persistent(self):
        rows = self.rows()
        next(row for row in rows if row["tag"] == "n24:plain")["label"] = "control"
        result = runner.score(self.data, rows)
        self.assertEqual(result["arms"]["plain"]["robust_core"], 59)
        self.assertEqual(result["persistent_wrong_eligible_ids"], [])

    def test_all_four_must_agree_and_missing_source_is_excluded(self):
        rows = self.rows()
        for row in rows:
            if row["tag"].startswith(("n24:", "n57:", "p2b:")):
                row["label"] = "control"
        result = runner.score(self.data, rows)
        self.assertEqual(result["persistent_wrong_eligible_ids"], ["n24"])
        rows.append(copy.deepcopy(rows[0]))
        with self.assertRaises(ValueError):
            runner.score(self.data, rows)

    def test_strict_labels_and_eos(self):
        self.assertEqual(runner.label("history", True, self.data["menu"]), "history")
        for text, ended in [("history", False), ("history then control", True), ('{"tool":"history"}', True)]:
            self.assertEqual(runner.label(text, ended, self.data["menu"]), "INVALID")

    def test_completion_mask(self):
        self.assertEqual(runner.masks([10, 20, 30], [40, 50]), ([10, 20, 30, 40, 50], [-100]*3+[40, 50]))
        with self.assertRaises(ValueError):
            runner.masks([10], [])

    def test_refuses_to_overwrite_or_write_inside_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for target in (root, root/"weights.json", root/"child"/"state"):
                with self.assertRaises(ValueError):
                    runner.separate(root, target)
            path = root/"result.json"
            runner.dump(path, {"old": True})
            with self.assertRaises(FileExistsError):
                runner.dump(path, {"new": True})

    def test_identity_change_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"config.json").write_text(json.dumps(
                dict(model_type="qwen3", num_hidden_layers=36, hidden_size=2560)))
            (root/"mock.safetensors").write_bytes(b"not model weights: checksum fixture only")
            identity = dict(repository="Qwen/Qwen3-4B", revision="a"*40, files=runner.files(root))
            runner.verify(root, identity)
            (root/"config.json").write_text("{}")
            with self.assertRaises(ValueError):
                runner.verify(root, identity)

    def test_no_training_or_weight_save_calls(self):
        tree = ast.parse(Path(runner.__file__).read_text(encoding="utf-8"))
        forbidden = {"backward", "step", "save_pretrained", "save", "copy_", "add_", "mul_", "resize_token_embeddings"}
        calls = {node.func.attr for node in ast.walk(tree)
                 if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)}
        self.assertFalse(calls & forbidden, calls & forbidden)
        self.assertIn("inference_mode", calls)
        self.assertNotIn("Trainer", {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)})

    def test_copyable_document_commands(self):
        text = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
        commands = re.findall(r"```bash\n(.*?)```", text, re.S)
        self.assertEqual(len(commands), 6)
        for command in commands:
            self.assertNotIn(" + ", command)
        self.assertIn("timeout --signal=TERM --kill-after=10s 7190s bash run_slot.sh", text)
        self.assertIn("set -o noclobber", text)


if __name__ == "__main__":
    unittest.main()
