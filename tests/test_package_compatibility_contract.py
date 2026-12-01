"""The canonical package and the supported legacy imports share identities."""

from __future__ import annotations

import importlib
import subprocess
import sys
import unittest


class PackageCompatibilityTests(unittest.TestCase):
    def test_legacy_package_exports_the_canonical_classes(self) -> None:
        canonical = importlib.import_module("graph_harness")
        legacy = importlib.import_module("agent_harness")
        for name in ("Graph", "GraphStore", "HarnessError"):
            self.assertIs(getattr(canonical, name), getattr(legacy, name))

    def test_legacy_submodules_share_canonical_module_identity(self) -> None:
        for name in (
            "claude_hook",
            "cli",
            "codex_sessions",
            "conformance",
            "effectiveness",
            "errors",
            "evals",
            "graph",
            "journal",
            "paths",
            "session_hooks",
            "storage",
            "worktree",
        ):
            with self.subTest(module=name):
                self.assertIs(
                    importlib.import_module("graph_harness." + name),
                    importlib.import_module("agent_harness." + name),
                )

    def test_both_cli_module_entrypoints_work(self) -> None:
        for package in ("graph_harness", "agent_harness"):
            done = subprocess.run(
                [sys.executable, "-m", package + ".cli", "--help"],
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(0, done.returncode, done.stderr)
            self.assertIn("completion-check", done.stdout)
