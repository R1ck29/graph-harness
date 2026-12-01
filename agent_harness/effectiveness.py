"""Compatibility alias for graph_harness.effectiveness."""

import importlib
import sys

_module = importlib.import_module("graph_harness.effectiveness")

sys.modules[__name__] = _module
