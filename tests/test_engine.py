import csv
import json
import math
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from midas_ape.config import Params
from midas_ape.data import DEFAULT_DATA_PATH, load_market_data
from midas_ape.engine import (
    REGIMES,
    block_bootstrap,
    drawdowns,
    performance,
    run_backtest,
)
from midas_ape.report import build_report, render_report


class TestMidasApe(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = load_market_data()
        cls.params = Params()
        cls.result = run_backtest(cls.data, cls.params)

    def test_data_is_sorted_and_positive(self) -> None:
        self.assertEqual(self.data.dates[0], "2024-03-05")
        self.assertGreaterEqual(self.data.n, 600)
        self.assertEqual(self.data.dates, sorted(set(self.data.dates)))
        for asset in ("xauusd", "doge", "shib", "pepe", "bonk", "floki", "wif"):
            self.assertTrue(all(v > 0 for v in self.data.prices[asset]))
            self.assertEqual(len(self.data.asset_index[asset]), self.data.n)
        self.assertEqual(len(self.data.basket_index), self.data.n)

    def test_performance_and_drawdown_math(self) -> None:
        equity = [1.0, 1.1, 0.99, 1.2]
        perf = performance(equity)
        self.assertAlmostEqual(perf["total_return"], 0.2)
        self.assertAlmostEqual(perf["max_drawdown"], 0.99 / 1.1 - 1.0)
        self.assertEqual(drawdowns(equity)[0], 0.0)
        self.assertAlmostEqual(drawdowns(equity)[2], -0.1)
        self.assertAlmostEqual(perf["calmar"], perf["cagr"] / abs(perf["max_drawdown"]))

    def test_weights_are_always_long_only_and_cash_is_residual(self) -> None:
        for t in range(self.result.signal_index, self.data.n):
            state = self.result.states[t]
            self.assertIsNotNone(state)
            g, a, c = state["gold_weight"], state["ape_weight"], state["cash_weight"]
            self.assertGreaterEqual(g, 0.0)
            self.assertGreaterEqual(a, 0.0)
            self.assertGreaterEqual(c, 0.0)
            self.assertAlmostEqual(g + a + c, 1.0, places=9)
            self.assertLessEqual(g + a, 1.0 + 1e-9)
            self.assertGreaterEqual(state["meter"], 0)
            self.assertLessEqual(state["meter"], 100)
            if not state["gold_up"]:
                self.assertLessEqual(state["meter"], 35)
            if state["regime"] in ("ape_mirage", "bear_cave"):
                self.assertEqual(g, 0.0)
                self.assertEqual(a, 0.0)
                self.assertEqual(c, 1.0)
            elif state["regime"] == "gold_vault":
                self.assertEqual(a, 0.0)
            else:
                self.assertEqual(state["regime"], "midas_party")
                self.assertGreater(a, 0.0)
                self.assertGreater(g, 0.0)

    def test_regime_mapping_matches_trends(self) -> None:
        for t in range(self.result.signal_index, self.data.n):
            state = self.result.states[t]
            expected = {
                (True, True): "midas_party",
                (True, False): "gold_vault",
                (False, True): "ape_mirage",
                (False, False): "bear_cave",
            }[(state["gold_up"], state["ape_up"])]
            self.assertEqual(state["regime"], expected)

    def test_first_rebalance_pays_costs_on_target_weights(self) -> None:
        first = self.result.rebalances[0]
        expected = first["gold"] * self.params.cost_gold + first["ape"] * self.params.cost_ape
        self.assertAlmostEqual(first["cost"], expected, places=12)
        self.assertGreater(self.result.total_cost, 0.0)
        self.assertGreater(self.result.n_rebalances, 50)

    def test_froth_tax_halves_ape_sleeve_when_active(self) -> None:
        state = self.result.current_state
        self.assertEqual(state["froth"], bool(state["froth_detected"] and self.params.use_froth))
        # Find any active-froth Midas Party pivot to check the sizing directly.
        pivot = None
        for t in range(self.result.signal_index, self.data.n):
            s = self.result.states[t]
            if s["regime"] == "midas_party" and s["froth"]:
                pivot = s
                break
        self.assertIsNotNone(pivot)
        self.assertAlmostEqual(pivot["base_ape"], self.params.ape_sleeve * self.params.froth_tax, places=12)

    def test_disabling_froth_has_no_effect_on_current_when_not_frothy(self) -> None:
        alt = run_backtest(self.data, replace(self.params, use_froth=False))
        if not self.result.current_state["froth_detected"]:
            self.assertEqual(alt.current_state["regime"], self.result.current_state["regime"])
            self.assertAlmostEqual(
                alt.current_state["ape_weight"], self.result.current_state["ape_weight"], places=12
            )
        self.assertLessEqual(
            abs(alt.metrics[0].total_return - self.result.metrics[0].total_return), 0.15
        )

    def test_no_lookahead(self) -> None:
        cutoff = 300
        with DEFAULT_DATA_PATH.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            fieldnames = list(reader.fieldnames or [])
            rows = list(reader)
        for i, row in enumerate(rows):
            if i > cutoff:
                row["xauusd"] = f"{float(row['xauusd']) * 1.7:.6f}"
                for coin in ("doge", "shib", "pepe", "bonk", "floki", "wif"):
                    row[coin] = f"{float(row[coin]) * 0.4:.12g}"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "shocked.csv"
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(rows)
            shocked_data = load_market_data(path)
            shocked = run_backtest(shocked_data, self.params)

        for t in (250, 299, cutoff):
            before = self.result.states[t]
            after = shocked.states[t]
            for key in ("gold_up", "ape_up", "regime", "froth", "gold_weight", "ape_weight", "meter"):
                self.assertEqual(before[key], after[key], msg=f"{key} changed at t={t}")
        last_common_chart_index = cutoff - self.result.start_index + 1
        self.assertEqual(
            self.result.equity["strategy"][: last_common_chart_index + 1],
            shocked.equity["strategy"][: last_common_chart_index + 1],
        )

    def test_bootstrap_is_deterministic_and_sane(self) -> None:
        first = block_bootstrap(self.result.strategy_returns, n_boot=150)
        second = block_bootstrap(self.result.strategy_returns, n_boot=150)
        self.assertEqual(first, second)
        self.assertLessEqual(first["sharpe_ci90"][0], first["sharpe_ci90"][1])
        self.assertLessEqual(first["cagr_ci90"][0], first["cagr_ci90"][1])

    def test_report_payload_and_rendering(self) -> None:
        report = build_report(self.data, self.params, generated_at="2026-01-01T00:00:00Z")
        json.dumps(report, allow_nan=False)  # raises if NaN/inf slipped in
        series = report["series"]
        n = len(series["dates"])
        for key in ("strategy", "gold", "ape", "static", "dd_strategy", "dd_gold", "w_gold", "w_ape", "w_cash", "meter"):
            self.assertEqual(len(series[key]), n, msg=key)
        self.assertEqual(report["current"]["date"], self.data.dates[-1])
        self.assertIn(report["current"]["regime"], REGIMES)
        self.assertEqual(len(report["metrics"]), 5)
        self.assertEqual(len(report["papers"]), 6)
        self.assertEqual(len(report["sensitivity"]["rows"]), 5)
        self.assertEqual(len(report["ablations"]["rows"]), 5)
        self.assertEqual(len(report["rebalances"]), 8)
        self.assertTrue(math.isfinite(report["current"]["meter"]))
        for m in report["metrics"]:
            self.assertTrue(math.isfinite(m["sharpe"]))
            self.assertLessEqual(m["max_drawdown"], 0.0)
            self.assertGreaterEqual(m["final_value"], 0.0)

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            paths = render_report(report, out_dir=out)
            html = Path(paths["html"]).read_text(encoding="utf-8")
            self.assertIn("Midas Ape", html)
            self.assertNotIn("/*__REPORT_DATA__*/", html)
            self.assertNotIn("/*__APP_JS__*/", html)
            self.assertNotIn("/*__STYLES__*/", html)
            parsed = json.loads(Path(paths["json"]).read_text(encoding="utf-8"))
            self.assertEqual(parsed["meta"]["generated_at"], "2026-01-01T00:00:00Z")


if __name__ == "__main__":
    unittest.main()
