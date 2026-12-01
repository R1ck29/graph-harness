"""Compatibility alias for graph_harness.paths."""

import importlib
import sys

_module = importlib.import_module("graph_harness.paths")

sys.modules[__name__] = _module
