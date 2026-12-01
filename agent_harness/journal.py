"""Compatibility alias for graph_harness.journal."""

import importlib
import sys

_module = importlib.import_module("graph_harness.journal")

sys.modules[__name__] = _module
