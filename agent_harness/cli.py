"""Compatibility alias for graph_harness.cli."""

import importlib
import sys

_module = importlib.import_module("graph_harness.cli")

if __name__ == "__main__":
    raise SystemExit(_module.main())

sys.modules[__name__] = _module
