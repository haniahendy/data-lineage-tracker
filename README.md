# data-lineage-tracker

Data lineage as a directed acyclic graph: datasets are nodes, named
transformations (code hash, row counts) are edges. Answers where a table
came from, what breaks when a source changes, and in which order to
recompute - with cycles rejected at insert time, not discovered at 2am.

Pure Python 3.10+, zero dependencies.

## Usage

```bash
PYTHONPATH=src python3 -m lineage.cli manifest.json impact raw_orders_api
```

```json
{
  "dataset": "raw_orders_api",
  "blast_radius": 4,
  "affected_datasets": ["daily_revenue", "orders_clean", "orders_enriched", "orders_raw"],
  "recompute_order": ["ingest_orders", "clean_orders", "enrich", "aggregate"]
}
```

Commands: `validate` (DAG check + roots/leaves), `impact <dataset>`,
`upstream <dataset>`, `dot` (Graphviz export). The manifest is plain
JSON (`{"transforms": [{name, inputs, outputs, code_hash, row_counts}]}`)
and round-trips losslessly. Library API: `LineageGraph.add_transform`,
`upstream`/`downstream`, `impact_report`.

## Guarantees

- Cycles, duplicate producers, self-loops, and read-write overlap are
  rejected when the transform is added; a failed insert leaves the graph
  untouched.
- `impact` returns affected transforms in an order where every
  transform's inputs are already recomputed or outside the blast radius.

## Honest limits

- Lineage is only what you declare: the tool cannot discover
  dependencies from SQL or notebook code. A wrong manifest yields a
  confident wrong answer.
- Table-level granularity; no column-level lineage (which column feeds
  which) - that needs SQL parsing this deliberately avoids.
- In-memory, single-file; no concurrent writers, no history of how the
  graph evolved (re-serialize and diff manifests for that).
- Row counts and code hashes are recorded metadata, not verified
  against the actual data or code.

## Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

12 tests: roots/leaves, transitive upstream/downstream, cycle and
duplicate rejection with graph integrity, JSON round-trip, DOT output,
impact blast radius and recompute ordering.
