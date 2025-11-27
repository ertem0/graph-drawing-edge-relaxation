"""Compatibility helpers for third-party libs."""
from __future__ import annotations

import fractions
import math
from functools import lru_cache

# networkx<2 imports fractions.gcd, removed in Python 3.9.
if not hasattr(fractions, "gcd"):
    fractions.gcd = math.gcd  # type: ignore[attr-defined]


@lru_cache(maxsize=1)
def _nx_major_version() -> int:
    import networkx as _nx

    try:
        major = int(_nx.__version__.split(".")[0])
    except (ValueError, AttributeError):
        major = 0
    return major


def set_edge_attributes(G, values, name):
    """Set edge attributes using the appropriate NetworkX signature."""
    import networkx as _nx

    if _nx_major_version() >= 2:
        return _nx.set_edge_attributes(G, values, name)
    return _nx.set_edge_attributes(G, name, values)
