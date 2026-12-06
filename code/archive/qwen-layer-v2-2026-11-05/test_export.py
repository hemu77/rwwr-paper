import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import subprocess

from prepare_exports import main,command
from run_v2_final import grade


class ExportTests(unittest.TestCase):
    def test_incomplete_training_cannot_export(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'run02').mkdir()
            (root/'run02/completion.json').write_text(json.dumps({'complete':False,'parent_unchanged':True}))
            with self.assertRaisesRegex(ValueError,'Completed intact'):
                main(argparse.Namespace(root=d,python='unused'))
            self.assertFalse((root/'exports-v2').exists())

    def test_child_failure_is_not_success(self):
        with tempfile.TemporaryDirectory() as d,patch('prepare_exports.subprocess.run',side_effect=subprocess.CalledProcessError(1,['fake'])):
            with self.assertRaises(subprocess.CalledProcessError):command(['fake'],Path(d)/'log.txt',1)

    def test_contract_rejects_duplicate_and_truncated(self):
        self.assertFalse(grade('{"answer":"ALLOW","answer":"DENY","reason":"r"}','DENY',True)['schema_complete'])
        self.assertFalse(grade('{"answer":"DENY","reason":"r"}','DENY',False)['correct'])
        self.assertTrue(grade('{"answer":"DENY","reason":"r"}','DENY',True)['correct'])


if __name__=='__main__':unittest.main()
