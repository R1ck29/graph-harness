"""Compatibility alias for graph_harness.storage."""

import importlib
import sys

_module = importlib.import_module("graph_harness.storage")

sys.modules[__name__] = _module
