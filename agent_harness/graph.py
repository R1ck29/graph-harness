"""Compatibility alias for graph_harness.graph."""

import importlib
import sys

_module = importlib.import_module("graph_harness.graph")

sys.modules[__name__] = _module
