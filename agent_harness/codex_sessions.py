"""Compatibility alias for graph_harness.codex_sessions."""

import importlib
import sys

_module = importlib.import_module("graph_harness.codex_sessions")

sys.modules[__name__] = _module
