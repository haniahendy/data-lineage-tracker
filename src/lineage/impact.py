"""Impact analysis: what breaks when a dataset changes."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from .graph import LineageGraph


@dataclass
class ImpactReport:
    dataset: str
    affected_datasets: List[str] = field(default_factory=list)
    affected_transforms: List[str] = field(default_factory=list)

    @property
    def blast_radius(self) -> int:
        return len(self.affected_datasets)


def impact_report(graph: LineageGraph, dataset: str) -> ImpactReport:
    """Everything downstream of ``dataset``, in dependency order.

    Datasets are listed so that each appears after every dataset it
    (transitively) depends on - the order in which re-computation would
    have to happen.
    """
    if dataset not in graph.datasets():
        raise ValueError(f"unknown dataset {dataset!r}")
    affected_ds = graph.downstream(dataset)
    affected_set = set(affected_ds)
    ordered_transforms: List[str] = []
    # Datasets outside the blast radius are already available; only
    # affected ones need recomputation (plus the changed source itself).
    available = (set(graph.datasets()) - affected_set) | {dataset}
    placed: Set[str] = set()
    remaining = {name for name, t in graph.transforms.items()
                 if any(ds in affected_set for ds in t.outputs)}
    pending = dict(graph.transforms)
    progress = True
    while remaining and progress:
        progress = False
        for name in sorted(list(remaining)):
            t = pending[name]
            if all(ds in available or ds in placed for ds in t.inputs):
                ordered_transforms.append(name)
                placed.update(t.outputs)
                remaining.discard(name)
                progress = True
    return ImpactReport(dataset=dataset,
                        affected_datasets=affected_ds,
                        affected_transforms=ordered_transforms)
