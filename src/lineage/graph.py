"""The lineage DAG: datasets, transforms, traversal, serialization."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple


@dataclass(frozen=True)
class Transform:
    """A named step that reads input datasets and writes output datasets."""

    name: str
    inputs: Tuple[str, ...]
    outputs: Tuple[str, ...]
    code_hash: str = ""
    row_counts: Tuple[Tuple[str, int], ...] = ()  # (dataset, rows) produced

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "inputs": list(self.inputs),
            "outputs": list(self.outputs),
            "code_hash": self.code_hash,
            "row_counts": dict(self.row_counts),
        }

    @classmethod
    def from_dict(cls, payload: dict) -> "Transform":
        return cls(
            name=str(payload["name"]),
            inputs=tuple(payload.get("inputs", [])),
            outputs=tuple(payload.get("outputs", [])),
            code_hash=str(payload.get("code_hash", "")),
            row_counts=tuple(sorted(payload.get("row_counts", {}).items())),
        )


class LineageGraph:
    """Datasets connected by transforms; cycles are rejected on insert."""

    def __init__(self) -> None:
        self.transforms: Dict[str, Transform] = {}
        self._producers: Dict[str, str] = {}   # dataset -> transform name
        self._consumers: Dict[str, Set[str]] = {}  # dataset -> transform names

    def add_transform(self, transform: Transform) -> None:
        if not transform.name:
            raise ValueError("transform name must not be empty")
        if transform.name in self.transforms:
            raise ValueError(f"duplicate transform {transform.name!r}")
        if not transform.inputs or not transform.outputs:
            raise ValueError("transforms need at least one input and output")
        overlap = set(transform.inputs) & set(transform.outputs)
        if overlap:
            raise ValueError(f"transform reads and writes {sorted(overlap)}")
        for ds in transform.outputs:
            if ds in self._producers:
                raise ValueError(
                    f"dataset {ds!r} already produced by "
                    f"{self._producers[ds]!r}")
        # Tentatively insert, then reject if it closes a cycle.
        self.transforms[transform.name] = transform
        for ds in transform.outputs:
            self._producers[ds] = transform.name
        for ds in transform.inputs:
            self._consumers.setdefault(ds, set()).add(transform.name)
        if self._has_cycle():
            self._remove(transform)
            raise ValueError(
                f"adding {transform.name!r} would create a cycle")
        for ds in set(transform.inputs) | set(transform.outputs):
            self._consumers.setdefault(ds, set())

    def _remove(self, transform: Transform) -> None:
        del self.transforms[transform.name]
        for ds in transform.outputs:
            del self._producers[ds]
        for ds in transform.inputs:
            self._consumers[ds].discard(transform.name)

    def _has_cycle(self) -> bool:
        WHITE, GRAY, BLACK = 0, 1, 2
        color = {name: WHITE for name in self.transforms}

        def visit(name: str) -> bool:
            color[name] = GRAY
            for downstream in self._downstream_transforms(name):
                if color.get(downstream, BLACK) == GRAY:
                    return True
                if color.get(downstream) == WHITE and visit(downstream):
                    return True
            color[name] = BLACK
            return False

        return any(color[n] == WHITE and visit(n) for n in list(color))

    def _downstream_transforms(self, transform_name: str) -> List[str]:
        out: List[str] = []
        for ds in self.transforms[transform_name].outputs:
            out.extend(sorted(self._consumers.get(ds, ())))
        return out

    def datasets(self) -> List[str]:
        names = set(self._producers) | set(self._consumers)
        return sorted(names)

    def roots(self) -> List[str]:
        """Datasets with no producing transform (external sources)."""
        return sorted(ds for ds in self.datasets() if ds not in self._producers)

    def leaves(self) -> List[str]:
        """Datasets no transform consumes (final outputs)."""
        return sorted(ds for ds in self.datasets()
                      if not self._consumers.get(ds))

    def upstream(self, dataset: str) -> List[str]:
        """All datasets that feed ``dataset``, transitively, sorted."""
        seen: Set[str] = set()
        stack = [dataset]
        while stack:
            current = stack.pop()
            producer = self._producers.get(current)
            if producer is None:
                continue
            for ds in self.transforms[producer].inputs:
                if ds not in seen:
                    seen.add(ds)
                    stack.append(ds)
        return sorted(seen)

    def downstream(self, dataset: str) -> List[str]:
        """All datasets ``dataset`` feeds, transitively, sorted."""
        seen: Set[str] = set()
        stack = [dataset]
        while stack:
            current = stack.pop()
            for consumer in sorted(self._consumers.get(current, ())):
                for ds in self.transforms[consumer].outputs:
                    if ds not in seen:
                        seen.add(ds)
                        stack.append(ds)
        return sorted(seen)

    def to_dict(self) -> dict:
        return {"transforms": [t.to_dict() for t in
                               sorted(self.transforms.values(),
                                      key=lambda t: t.name)]}

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    @classmethod
    def from_dict(cls, payload: dict) -> "LineageGraph":
        graph = cls()
        for item in payload.get("transforms", []):
            graph.add_transform(Transform.from_dict(item))
        return graph

    @classmethod
    def from_json(cls, text: str) -> "LineageGraph":
        return cls.from_dict(json.loads(text))

    def to_dot(self) -> str:
        """Graphviz DOT: boxes for datasets, ellipses for transforms."""
        lines = ["digraph lineage {", "  rankdir=LR;",
                 '  node [shape=box, style=rounded];']
        for ds in self.datasets():
            lines.append(f'  "{ds}";')
        lines.append('  node [shape=ellipse, style=solid];')
        for t in sorted(self.transforms.values(), key=lambda t: t.name):
            lines.append(f'  "{t.name}";')
            for ds in t.inputs:
                lines.append(f'  "{ds}" -> "{t.name}";')
            for ds in t.outputs:
                lines.append(f'  "{t.name}" -> "{ds}";')
        lines.append("}")
        return "\n".join(lines)
