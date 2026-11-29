"""Data lineage tracking as a directed acyclic graph.

Datasets are nodes; named transformations (with code hashes and row
counts) are edges. Answers the questions data teams actually ask: where
did this table come from, what breaks if this source changes, and is the
pipeline still acyclic.
"""

from .graph import LineageGraph, Transform
from .impact import ImpactReport, impact_report

__all__ = ["ImpactReport", "LineageGraph", "Transform", "impact_report"]

__version__ = "0.1.0"
