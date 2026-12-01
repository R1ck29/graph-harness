"""Compatibility alias for graph_harness.conformance."""

import importlib
import sys

_module = importlib.import_module("graph_harness.conformance")

sys.modules[__name__] = _module
