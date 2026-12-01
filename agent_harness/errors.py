"""Compatibility alias for graph_harness.errors."""

import importlib
import sys

_module = importlib.import_module("graph_harness.errors")

sys.modules[__name__] = _module
