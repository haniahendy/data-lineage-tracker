"""Command line entry point over a JSON lineage manifest."""

from __future__ import annotations

import argparse
import json
import sys

from .graph import LineageGraph
from .impact import impact_report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="lineage", description="Data lineage DAG queries.")
    parser.add_argument("manifest", help="JSON file with a transforms list")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate", help="check the DAG and list roots/leaves")
    p_impact = sub.add_parser("impact", help="downstream of a dataset")
    p_impact.add_argument("dataset")
    p_up = sub.add_parser("upstream", help="everything feeding a dataset")
    p_up.add_argument("dataset")
    sub.add_parser("dot", help="Graphviz DOT export")
    args = parser.parse_args(argv)

    with open(args.manifest, encoding="utf-8") as fh:
        graph = LineageGraph.from_json(fh.read())

    if args.command == "validate":
        print(json.dumps({
            "datasets": len(graph.datasets()),
            "transforms": len(graph.transforms),
            "roots": graph.roots(),
            "leaves": graph.leaves(),
        }, indent=2))
    elif args.command == "impact":
        report = impact_report(graph, args.dataset)
        print(json.dumps({
            "dataset": report.dataset,
            "blast_radius": report.blast_radius,
            "affected_datasets": report.affected_datasets,
            "recompute_order": report.affected_transforms,
        }, indent=2))
    elif args.command == "upstream":
        print(json.dumps(graph.upstream(args.dataset), indent=2))
    elif args.command == "dot":
        print(graph.to_dot())
    return 0


if __name__ == "__main__":
    sys.exit(main())
