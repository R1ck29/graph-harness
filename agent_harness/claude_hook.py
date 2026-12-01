"""Compatibility alias for graph_harness.claude_hook."""

import importlib
import sys

_module = importlib.import_module("graph_harness.claude_hook")

sys.modules[__name__] = _module
