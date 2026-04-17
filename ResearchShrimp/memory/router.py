"""
memory/router.py — REMOVED.

Paper routing has moved to library/router.py.
Please update imports:

    # Old
    from memory.router import route_paper, RouterResult, PaperLevel

    # New
    from library import route_paper, RouterResult, PaperLevel
    # or
    from library.router import route_paper
    from library.types import RouterResult, PaperLevel
"""

raise ImportError(
    "memory.router has been removed.  "
    "Use 'from library import route_paper, RouterResult, PaperLevel' instead."
)
