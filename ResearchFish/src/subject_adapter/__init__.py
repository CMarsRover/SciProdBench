"""Adapt subject_collector output into the inputs `run_pipeline.py` expects."""


from .citations import build_citation_graph, harvest_contexts
from .crossref import CrossrefCache, fetch_many, fetch_references
from .dataset import Paper, SubjectDataset
from .numbering import from_bibliography, from_crossref, join_to_references, resolve
from .pipeline import StageResult, build_citations, build_sections
from .sections import extract_sections

__all__ = [
    "SubjectDataset",
    "Paper",
    "StageResult",
    "build_sections",
    "build_citations",
    "extract_sections",
    "build_citation_graph",
    "harvest_contexts",
    "CrossrefCache",
    "fetch_references",
    "fetch_many",
    "resolve",
    "from_crossref",
    "from_bibliography",
    "join_to_references",
]
