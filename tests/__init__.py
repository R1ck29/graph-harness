"""Contract tests for the vendor-neutral task-graph core.

Importing this package points harness state at a throwaway directory for the
whole run. The library records observations under the user's home, so without
this a test that runs ``graphctl`` or a hook would append to the developer's
own journal, and a CI run would append to the runner's. Individual tests still
set the variable themselves when they need to read back what they wrote.
"""

from __future__ import annotations

import atexit
import multiprocessing
import os
import shutil
import tempfile
import uuid
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[1]

# Every independent run owns one child directory. Spawn workers share their
# parent's token; an ordinary subprocess import starts an independent run.
# The process name is assigned before spawn imports __main__; parent_process()
# is still None during that import and cannot identify the child yet.
# Never sweep another run: even an apparently abandoned directory may belong
# to a process whose liveness cannot be checked portably and safely.
WORKSPACE_ROOT = REPOSITORY / ".test-workspaces"
if multiprocessing.current_process().name == "MainProcess":
    os.environ["GRAPH_HARNESS_TEST_RUN"] = uuid.uuid4().hex
_RUN_TOKEN = os.environ["GRAPH_HARNESS_TEST_RUN"]
if len(_RUN_TOKEN) != 32 or any(c not in "0123456789abcdef" for c in _RUN_TOKEN):
    raise RuntimeError("invalid test run token")
RUN_WORKSPACE = WORKSPACE_ROOT / _RUN_TOKEN


def _clear_workspace_root() -> None:
    """Remove only this run's workspace, after guarding the deletion boundary."""

    if multiprocessing.current_process().name != "MainProcess":
        return
    root = WORKSPACE_ROOT
    repository = REPOSITORY.resolve()
    if root.is_symlink():
        raise RuntimeError(f"workspace root is a symlink: {root}")
    resolved = root.resolve()
    if resolved == repository:
        raise RuntimeError("refusing to remove the repository itself")
    if resolved.parent != repository:
        raise RuntimeError(f"workspace root is not inside the repository: {resolved}")
    if resolved.name != ".test-workspaces":
        raise RuntimeError(f"unexpected workspace root name: {resolved.name}")
    target = RUN_WORKSPACE
    if target.is_symlink() or target.resolve().parent != resolved:
        raise RuntimeError("run workspace is outside its guarded root")
    if target.name != _RUN_TOKEN:
        raise RuntimeError("run workspace is not owned by this run")
    if target.exists():
        shutil.rmtree(target)


# What a copy of the checkout must not carry: `.git` would make the copy a
# repository of its own, `.venv` is large and machine-specific, and
# `.test-workspaces` is the sweep target the tests that copy the tree are
# testing. Named once, because a test that drives a destructive guard against
# a copy must not be able to get this list wrong.
COPY_EXCLUSIONS = (".git", ".venv", "__pycache__", ".mypy_cache", ".test-workspaces")


def copy_repository(into: Path) -> Path:
    """Copy the checkout to *into* and return it."""

    shutil.copytree(REPOSITORY, into, ignore=shutil.ignore_patterns(*COPY_EXCLUSIONS))
    return into


def workspace_root() -> Path:
    """Return the directory that holds test workspaces, ready for use."""

    RUN_WORKSPACE.mkdir(parents=True, exist_ok=True)
    return RUN_WORKSPACE


# Validate the deletion boundary on import; remove only our own run on exit.
# Killed runs stay under the ignored container for explicit cleanup while idle.
_clear_workspace_root()
atexit.register(_clear_workspace_root)

# Set unconditionally rather than deferring to an exported value. No test
# needs the deference — the ones that care set the variable themselves in a
# subprocess environment — while deferring would let a developer or a CI job
# that happens to export it write records into real harness state, which is
# the very thing this exists to prevent.
_isolated_home = tempfile.mkdtemp(prefix="graph-harness-tests.")
os.environ["GRAPH_HARNESS_HOME"] = _isolated_home
# Codex's SQLite state is separate from the harness journal. Isolate that
# reader too, so reporting tests never inspect the developer's real sessions.
os.environ["CODEX_HOME"] = str(Path(_isolated_home) / ".codex")
atexit.register(shutil.rmtree, _isolated_home, True)
