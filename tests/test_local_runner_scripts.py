"""Regression checks for the Windows local-production runner scripts.

The first production dry-run (2026-12-16) completed successfully in
main.py but run-local.ps1 still exited 1: in Windows PowerShell 5.1,
Start-Process -PassThru leaves ExitCode as $null unless the process
handle is cached before waiting, and $null -ne 0 reads as failure.
These checks pin the handle-caching pattern so it cannot regress.
"""

import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RUN_LOCAL = REPO_ROOT / "scripts" / "run-local.ps1"
REGISTER_TASK = REPO_ROOT / "scripts" / "register-local-task.ps1"


class LocalRunnerScriptTests(unittest.TestCase):
    def test_run_local_caches_process_handle_before_waiting(self):
        script = RUN_LOCAL.read_text(encoding="utf-8")
        handle_at = script.index("$ProcessHandle = $Process.Handle")
        wait_at = script.index("$Process.WaitForExit($RunTimeoutMinutes")
        self.assertLess(handle_at, wait_at)

    def test_run_local_reads_exit_code_into_named_variable(self):
        script = RUN_LOCAL.read_text(encoding="utf-8")
        self.assertIn("$ExitCode = $Process.ExitCode", script)
        self.assertIn("if ($null -eq $ExitCode)", script)
        self.assertNotIn("if ($Process.ExitCode -ne 0)", script)

    def test_register_task_script_exists(self):
        self.assertTrue(REGISTER_TASK.is_file())


if __name__ == "__main__":
    unittest.main()
