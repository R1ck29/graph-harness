"""Compatibility alias for graph_harness.session_hooks."""

import importlib
import sys

_module = importlib.import_module("graph_harness.session_hooks")

sys.modules[__name__] = _module
