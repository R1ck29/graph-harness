"""Compatibility imports; new integrations should use graph_harness."""

from graph_harness import Graph, GraphStore, HarnessError, __version__

__all__ = ["Graph", "GraphStore", "HarnessError", "__version__"]
