"""The suite must leave the repository as it found it, and never damage it.

Two defects are recorded here. The first: tests that need a workspace inside
this repository took one from `tempfile.TemporaryDirectory(dir=REPOSITORY)`,
which cleans up on a normal exit and not on a kill, so every interrupted run
left a `tmpXXXXXXXX/` directory at the top level. Forty-two accumulated before
anyone noticed, because each held only an empty directory and git cannot see
an empty directory.

The second is why the guards in `_clear_workspace_root` exist at all. The
first fix for the leak swept the workspace root with a module-level
`shutil.rmtree(WORKSPACE_ROOT, ignore_errors=True)`. A mutation test then set
`WORKSPACE_ROOT = REPOSITORY` to prove the sweep was load-bearing, and
importing the module deleted the repository — source, history and virtualenv
— recovered only from a filesystem snapshot.
"""

from __future__ import annotations

import multiprocessing
import os
import shutil
import subprocess
import tempfile
import sys
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from tests import (
    REPOSITORY,
    WORKSPACE_ROOT,
    _clear_workspace_root,
    copy_repository,
    workspace_root,
)

PROGRAM = (
    "import os, sys;"
    "from pathlib import Path;"
    "sys.path.insert(0, {repository!r});"
    "import tests;"
    "{body}"
)


def _import_package(index: int) -> str:
    """Import the test package in a pool worker and report that it survived.

    Defined at module scope because a spawned worker has to import this
    module to unpickle it, and that import is the one under test.
    """

    import tests  # noqa: F401

    return str(tests.workspace_root())


def _run(body: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    root = cwd or REPOSITORY
    return subprocess.run(
        [sys.executable, "-c", PROGRAM.format(repository=str(root), body=body)],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=root,
    )


class SuiteHygieneTests(unittest.TestCase):
    def test_spawn_preserves_workspace_when_the_suite_is_the_main_module(self) -> None:
        done = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "tests.test_suite_hygiene_contract",
                "SuiteHygieneTests.test_a_pool_worker_does_not_sweep_the_workspaces_its_parent_is_using",
                "-v",
            ],
            cwd=REPOSITORY,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(0, done.returncode, done.stdout + done.stderr)

    def test_independent_process_import_and_exit_preserve_this_runs_workspace(
        self,
    ) -> None:
        held = workspace_root() / "independent-run-sentinel"
        held.write_text("owned by parent", encoding="utf-8")
        done = _run("print(tests.workspace_root())")
        self.assertEqual(0, done.returncode, done.stderr)
        self.assertNotEqual(workspace_root(), Path(done.stdout.strip()))
        self.assertTrue(held.exists(), "another run deleted our workspace")

    def test_workspaces_live_under_one_named_directory_inside_the_repository(
        self,
    ) -> None:
        # Inside the repository because confinement requires it, and under a
        # single name so what is left is unambiguously ours.
        root = workspace_root()

        self.assertTrue(root.is_dir())
        self.assertEqual(REPOSITORY, root.parent.parent)
        self.assertEqual(WORKSPACE_ROOT, root.parent)

    def test_the_named_directory_is_ignored_by_git(self) -> None:
        ignored = (REPOSITORY / ".gitignore").read_text(encoding="utf-8")

        self.assertIn(f"/{WORKSPACE_ROOT.name}/", ignored)

    def test_a_killed_run_is_preserved_for_explicit_idle_cleanup(self) -> None:
        # The case the old code could not handle. `os._exit` skips `atexit`,
        # so this leaves a workspace behind exactly as a kill would.
        left = _run(
            "p = tests.workspace_root() / 'killed-run';"
            "p.mkdir();"
            "(p / 'inner').mkdir();"
            "print(p);"
            # os._exit skips the flush as well as atexit, so without this the
            # path never reaches the pipe and the assertion below compares
            # Path(''), which always exists. It passed for the wrong reason
            # until this was added.
            "sys.stdout.flush();"
            "os._exit(0)"
        )
        self.assertEqual(0, left.returncode, left.stderr)
        stranded = Path(left.stdout.strip())
        self.assertTrue(stranded.name, "the child printed no path")
        self.assertTrue(stranded.is_dir(), "the kill did not leave a workspace")

        # Another process cannot safely establish that this workspace is
        # abandoned. It must preserve it on import and on normal exit.
        after = _run(f"print(Path({str(stranded)!r}).exists())")

        self.assertEqual(0, after.returncode, after.stderr)
        self.assertEqual(
            "True",
            after.stdout.strip(),
            "another run swept a workspace it does not own",
        )
        self.assertTrue(stranded.exists())
        shutil.rmtree(stranded.parent)

    def test_the_sweep_refuses_to_delete_the_repository(self) -> None:
        # The exact mutation that destroyed this repository, replayed against
        # a copy. It must raise and leave the tree standing. Nothing about
        # this test may be pointed at the real checkout.
        # TemporaryDirectory with addCleanup rather than enterContext,
        # which is Python 3.11 and this project supports 3.10.
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        root = copy_repository(Path(holder.name) / "repo")
        self.assertNotEqual(REPOSITORY, root)
        init = root / "tests/__init__.py"
        source = init.read_text(encoding="utf-8")
        mutated = source.replace(
            'WORKSPACE_ROOT = REPOSITORY / ".test-workspaces"',
            "WORKSPACE_ROOT = REPOSITORY",
            1,
        )
        self.assertNotEqual(source, mutated, "the mutation did not apply")
        init.write_text(mutated, encoding="utf-8")
        survivor = root / "AGENTS.md"
        self.assertTrue(survivor.is_file())

        done = _run("pass", cwd=root)

        self.assertNotEqual(0, done.returncode, "the sweep did not refuse")
        self.assertIn("refusing to remove the repository itself", done.stderr)
        self.assertTrue(survivor.is_file(), "the repository copy was deleted")

    def test_a_pool_worker_does_not_sweep_the_workspaces_its_parent_is_using(
        self,
    ) -> None:
        # Under the spawn start method every pool worker re-imports the test
        # package, so every worker ran the import-time sweep and eight of
        # them raced inside one `shutil.rmtree`. The loser raised out of its
        # own import and the pool reported only `BrokenProcessPool`, which
        # is how `test_concurrent_appends_lose_no_line_and_interleave_none`
        # failed intermittently on macOS while Linux — where the default is
        # fork, and a forked child re-imports nothing — never saw it.
        #
        # The root is populated first: the race needs a tree large enough
        # that two workers are inside the walk at the same moment. Measured
        # at 11 failures in 12 attempts before the fix and none after, so
        # two attempts is enough to catch a regression without paying for
        # twelve. Both run whatever the platform, because a worker must not
        # sweep its parent's directory on any of them.
        root = workspace_root()
        for name in range(40):
            (root / f"pool-{name}").mkdir(exist_ok=True)
            (root / f"pool-{name}" / "held").write_text("x", encoding="utf-8")
        for attempt in range(2):
            with ProcessPoolExecutor(
                max_workers=8, mp_context=multiprocessing.get_context("spawn")
            ) as pool:
                self.assertEqual(
                    [str(root)] * 8,
                    list(pool.map(_import_package, range(8))),
                    f"a pool worker failed to import on attempt {attempt}",
                )
        self.assertTrue(
            (root / "pool-0" / "held").is_file(),
            "a worker swept the directory its parent was using",
        )

    # Skipped on Windows because the sweep it exercises reads
    # `Path.is_symlink`, whose meaning for a junction differs there and
    # is covered separately. Not, as I first wrote, because symlink
    # creation needs elevation: the last Windows CI run shows four
    # symlink tests reporting ok rather than skipped, which proves
    # creation succeeds on the runner. The reason was wrong even though
    # the skip is harmless, and a wrong reason in a comment is how the
    # next person learns something untrue.
    @unittest.skipIf(os.name == "nt", "POSIX symlink semantics")
    def test_the_sweep_refuses_a_symlinked_workspace_root(self) -> None:
        # Following a link out of the repository would delete whatever it
        # points at — the same failure as deleting the repository, by a
        # different route.
        #
        # Driven against a copy, never the live checkout. The first version
        # of this test replaced the real `.test-workspaces` with a symlink
        # and relied on `addCleanup` to put it back; interrupted in between,
        # every later `import tests` would raise and the suite would be
        # unrunnable until somebody unlinked it by hand. A test for a
        # destructive guard must not itself be able to break the tree.
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        root = copy_repository(Path(holder.name) / "repo")
        outside = Path(holder.name) / "outside"
        outside.mkdir()
        keep = outside / "keep.txt"
        keep.write_text("do not delete me", encoding="utf-8")
        (root / ".test-workspaces").symlink_to(outside, target_is_directory=True)

        done = _run("pass", cwd=root)

        self.assertNotEqual(0, done.returncode, "the sweep did not refuse")
        self.assertIn("workspace root is a symlink", done.stderr)
        self.assertTrue(keep.is_file(), "the sweep followed the link")
        self.assertTrue(outside.is_dir())

    def test_an_empty_leftover_is_invisible_to_git_which_is_why_this_exists(
        self,
    ) -> None:
        # The reason `git status` was never going to catch the leak.
        # Recorded so the next person does not reach for it and trust it.
        stray = workspace_root() / "empty-leftover"
        stray.mkdir()
        self.addCleanup(stray.rmdir)

        status = subprocess.run(
            ["git", "status", "--porcelain", "--untracked-files=all"],
            cwd=REPOSITORY,
            capture_output=True,
            text=True,
        )

        self.assertNotIn("empty-leftover", status.stdout)


if __name__ == "__main__":
    unittest.main()
