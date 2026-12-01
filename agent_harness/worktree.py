"""Compatibility alias for graph_harness.worktree."""

import importlib
import sys

_module = importlib.import_module("graph_harness.worktree")

sys.modules[__name__] = _module
