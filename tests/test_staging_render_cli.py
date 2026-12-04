from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout

from pipeline.staging_render_cli import main


class TestStagingRenderCLI(unittest.TestCase):
    def test_processes_only_the_requested_batch(self):
        calls = []
        output = io.StringIO()

        def runner(batch_id):
            calls.append(batch_id)
            return {"job_id": "job-1", "status": "qc_passed"}

        with redirect_stdout(output):
            code = main(["--batch-id", "batch-1"], runner=runner)

        self.assertEqual(code, 0)
        self.assertEqual(calls, ["batch-1"])
        self.assertEqual(json.loads(output.getvalue()), {
            "status": "qc_passed", "job_id": "job-1", "batch_id": "batch-1",
        })

    def test_empty_queue_is_a_successful_noop(self):
        output = io.StringIO()
        with redirect_stdout(output):
            code = main(["--batch-id", "batch-empty"], runner=lambda _batch: None)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output.getvalue())["status"], "idle")

    def test_worker_error_is_nonzero_and_does_not_leak_exception_text(self):
        output = io.StringIO()
        with redirect_stderr(output):
            code = main(
                ["--batch-id", "batch-1"],
                runner=lambda _batch: (_ for _ in ()).throw(RuntimeError("secret=do-not-print")),
            )
        self.assertEqual(code, 1)
        self.assertIn("RuntimeError", output.getvalue())
        self.assertNotIn("do-not-print", output.getvalue())


if __name__ == "__main__":
    unittest.main()
