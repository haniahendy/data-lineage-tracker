import json
import unittest

from lineage import LineageGraph, Transform, impact_report


def t(name, inputs, outputs, **kw):
    return Transform(name=name, inputs=tuple(inputs), outputs=tuple(outputs),
                     code_hash=kw.get("code_hash", ""),
                     row_counts=tuple(kw.get("row_counts", {}).items()))


def sample_graph():
    g = LineageGraph()
    g.add_transform(t("ingest_orders", ["raw_orders_api"], ["orders_raw"],
                      code_hash="a1", row_counts={"orders_raw": 1000}))
    g.add_transform(t("clean_orders", ["orders_raw"], ["orders_clean"]))
    g.add_transform(t("ingest_users", ["raw_users_csv"], ["users_raw"]))
    g.add_transform(t("enrich", ["orders_clean", "users_raw"], ["orders_enriched"]))
    g.add_transform(t("aggregate", ["orders_enriched"], ["daily_revenue"]))
    return g


class TestGraph(unittest.TestCase):
    def test_roots_and_leaves(self):
        g = sample_graph()
        self.assertEqual(g.roots(), ["raw_orders_api", "raw_users_csv"])
        self.assertEqual(g.leaves(), ["daily_revenue"])

    def test_upstream_transitive(self):
        g = sample_graph()
        self.assertEqual(g.upstream("daily_revenue"),
                         ["orders_clean", "orders_enriched", "orders_raw",
                          "raw_orders_api", "raw_users_csv", "users_raw"])
        self.assertEqual(g.upstream("raw_orders_api"), [])

    def test_downstream_transitive(self):
        g = sample_graph()
        self.assertEqual(g.downstream("orders_raw"),
                         ["daily_revenue", "orders_clean", "orders_enriched"])

    def test_cycle_rejected(self):
        g = LineageGraph()
        g.add_transform(t("a", ["src"], ["x"]))
        g.add_transform(t("b", ["x"], ["y"]))
        with self.assertRaises(ValueError):
            g.add_transform(t("c", ["y"], ["src"]))
        # Failed insert leaves the graph intact.
        self.assertNotIn("c", g.transforms)
        self.assertEqual(g.roots(), ["src"])

    def test_duplicate_output_rejected(self):
        g = LineageGraph()
        g.add_transform(t("a", ["src"], ["x"]))
        with self.assertRaises(ValueError):
            g.add_transform(t("b", ["src"], ["x"]))

    def test_self_loop_rejected(self):
        g = LineageGraph()
        with self.assertRaises(ValueError):
            g.add_transform(t("a", ["x"], ["x"]))

    def test_validation_of_shape(self):
        g = LineageGraph()
        with self.assertRaises(ValueError):
            g.add_transform(t("", ["a"], ["b"]))
        with self.assertRaises(ValueError):
            g.add_transform(t("empty", [], ["b"]))


class TestSerialization(unittest.TestCase):
    def test_json_round_trip(self):
        g = sample_graph()
        g2 = LineageGraph.from_json(g.to_json())
        self.assertEqual(g2.to_dict(), g.to_dict())
        ingest = g2.transforms["ingest_orders"]
        self.assertEqual(ingest.code_hash, "a1")
        self.assertEqual(dict(ingest.row_counts), {"orders_raw": 1000})

    def test_dot_contains_edges(self):
        dot = sample_graph().to_dot()
        self.assertIn('"orders_raw" -> "clean_orders"', dot)
        self.assertIn('"clean_orders" -> "orders_clean"', dot)


class TestImpact(unittest.TestCase):
    def test_impact_source_change(self):
        report = impact_report(sample_graph(), "raw_orders_api")
        self.assertEqual(report.affected_datasets,
                         ["daily_revenue", "orders_clean",
                          "orders_enriched", "orders_raw"])
        self.assertEqual(report.blast_radius, 4)
        # Recompute order respects dependencies.
        order = report.affected_transforms
        self.assertLess(order.index("ingest_orders"), order.index("clean_orders"))
        self.assertLess(order.index("clean_orders"), order.index("enrich"))
        self.assertLess(order.index("enrich"), order.index("aggregate"))

    def test_impact_leaf_is_zero(self):
        report = impact_report(sample_graph(), "daily_revenue")
        self.assertEqual(report.blast_radius, 0)
        self.assertEqual(report.affected_transforms, [])

    def test_impact_unknown_dataset(self):
        with self.assertRaises(ValueError):
            impact_report(sample_graph(), "nope")


if __name__ == "__main__":
    unittest.main()
