"""Project package initialization."""

# Ensure compatibility shims are applied before other modules import
# third-party packages that rely on them (e.g., networkx<2 using
# fractions.gcd which was removed in Python 3.9).
from . import compat  # noqa: F401
