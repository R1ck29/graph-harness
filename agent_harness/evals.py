"""Compatibility alias for graph_harness.evals."""

import importlib
import sys

_module = importlib.import_module("graph_harness.evals")

sys.modules[__name__] = _module
