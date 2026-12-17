"""Automated unit tests verifying all runnable examples in 092_Senior_Data_Engineering."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path
from types import ModuleType


EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def load_example_module(filename: str) -> ModuleType:
    """Load an example Python script dynamically by filename."""
    module_path = EXAMPLES_DIR / filename
    module_name = f"example_{module_path.stem}"
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


class SeniorDataEngineeringExamplesTests(unittest.TestCase):
    """Verify correctness and invariants of all seven zero-dependency examples."""

    def test_001_etl_pipeline_reconciles_and_quarantines(self) -> None:
        mod = load_example_module("001_etl_pipeline_and_data_quality.py")
        data_file = EXAMPLES_DIR / "data" / "sample_telemetry_events.jsonl"
        report = mod.run_pipeline(data_file)

        self.assertEqual(report.total_lines_read, 14)
        self.assertEqual(report.valid_records, 10)
        self.assertEqual(report.duplicate_records, 1)
        self.assertEqual(report.quarantined_records, 3)
        self.assertTrue(report.is_reconciled())
        self.assertIn("checkout-api", report.service_stats)
        self.assertEqual(report.service_stats["checkout-api"]["errors_5xx"], 1)

    def test_002_analytical_sql_lab(self) -> None:
        mod = load_example_module("002_analytical_sql_sqlite_lab.py")
        conn = mod.create_seeded_connection()
        try:
            results = mod.run_analytical_queries(conn)
        finally:
            conn.close()

        self.assertEqual(len(results["dedup"]), 3)
        self.assertEqual(results["dedup"][0]["amount_usd"], 120.0)
        self.assertEqual(len(results["moving_avg"]), 5)
        self.assertEqual(results["moving_avg"][-1]["cumulative_usd"], 2380.0)
        self.assertEqual(len(results["sessions"]), 3)
        self.assertEqual(results["scd2_as_of_2026_05_01"][0]["plan_tier"], "starter")
        self.assertTrue(
            any("idx_click_user_ts" in row["detail"] for row in results["query_plan"])
        )

    def test_003_partitioned_event_stream_sim(self) -> None:
        mod = load_example_module("003_partitioned_event_stream_sim.py")
        result = mod.run_simulation()

        skewed_max = max(result["skewed_distribution"].values())
        salted_max = max(result["salted_distribution"].values())
        self.assertGreater(skewed_max, 70)
        self.assertLess(salted_max, skewed_max)
        self.assertEqual(result["final_lag"], 0)
        self.assertEqual(result["sink_applied_count"], 100)
        self.assertEqual(result["duplicate_skipped_count"], 100)

    def test_004_flink_style_stream_processor(self) -> None:
        mod = load_example_module("004_flink_style_stream_processor.py")
        windows, late_events, checkpoint_valid = mod.run_stream_demo()

        self.assertTrue(checkpoint_valid)
        self.assertEqual(len(late_events), 1)
        self.assertEqual(late_events[0].value, 999.0)
        self.assertEqual(len(windows), 4)
        first_checkout = [
            w for w in windows if w.key == "checkout-api" and w.window_start == 0
        ][0]
        self.assertEqual(first_checkout.count, 3)
        self.assertEqual(first_checkout.avg_value, 120.0)

    def test_005_columnar_olap_benchmark(self) -> None:
        mod = load_example_module("005_columnar_olap_vs_row_oltp.py")
        result = mod.run_benchmark(num_rows=25_000)

        self.assertGreater(result["compression_ratio"], 5.0)
        stats = result["query_stats"]
        self.assertLess(stats["granules_scanned"], stats["total_granules"])
        self.assertGreater(stats["matched_rows"], 0)

    def test_006_schema_evolution_and_binary_encoding(self) -> None:
        mod = load_example_module("006_schema_evolution_and_binary_encoding.py")
        res = mod.run_demo()

        self.assertTrue(res["v1_to_v2_backward"])
        self.assertTrue(res["v1_to_v2_forward"])
        self.assertFalse(res["v2_to_v3_backward"])
        self.assertGreaterEqual(len(res["v2_to_v3_errors"]), 2)
        self.assertGreater(res["savings_percent"], 75.0)

    def test_007_prometheus_metrics_and_alerts(self) -> None:
        mod = load_example_module("007_prometheus_metrics_and_lag_monitor.py")
        res = mod.run_monitor_demo()

        self.assertIn("# TYPE pipeline_records_ingested_total counter", res["exposition"])
        self.assertIn("# TYPE pipeline_batch_latency_ms histogram", res["exposition"])
        alert_names = {a.name for a in res["alerts"]}
        self.assertEqual(
            alert_names,
            {
                "KafkaConsumerLagHigh",
                "FlinkBackpressureSustained",
                "DataQualityDLQSpike",
            },
        )


if __name__ == "__main__":
    unittest.main()
