"""Command line interface for Midas Ape."""
from __future__ import annotations

import argparse
from dataclasses import replace
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .config import Params
from .data import load_market_data
from .engine import REGIMES, run_backtest
from .report import SITE_DIR, build_report, render_readme, render_report, render_sources


def _pct(value: float, digits: int = 1) -> str:
    return f"{value * 100:+.{digits}f}%"


def _backtest(data_path: str | None, lookback: int, no_froth: bool, open_gate: bool) -> None:
    params = Params(trend_lookback=lookback, use_froth=not no_froth, invest_in_ape_mirage=open_gate)
    data = load_market_data(data_path)
    result = run_backtest(data, params)
    print(f"Midas Ape | {result.start_date} -> {result.end_date} | {result.days} sessions")
    print(f"{'Portfolio':<20} {'Total':>8} {'CAGR':>7} {'Vol':>7} {'Sharpe':>7} {'MaxDD':>7} {'Calmar':>7}")
    print("-" * 70)
    for m in result.metrics:
        print(
            f"{m.name:<20} {_pct(m.total_return):>8} {_pct(m.cagr):>7} {_pct(m.volatility, 0):>7} "
            f"{m.sharpe:>7.2f} {_pct(m.max_drawdown):>7} {m.calmar:>7.2f}"
        )
    state = result.current_state
    print()
    print(f"Latest close: {state['date']} | {REGIMES[state['regime']]['name']} ({REGIMES[state['regime']]['condition']})")
    print(
        f"Next target: gold {state['gold_weight']:.0%}, apes {state['ape_weight']:.0%}, "
        f"cash {state['cash_weight']:.0%} | Midas Meter {state['meter']}/100 ({state['meter_label']})"
    )
    print(
        f"Gold gate {'OPEN' if state['gold_up'] else 'SHUT'} | "
        f"gold 42d {_pct(state['gold_mom'])} | apes 42d {_pct(state['ape_mom'])} | "
        f"Froth Tax {'ON' if state['froth'] else 'off'} (z={state['froth_z']:.2f})"
    )
    print(
        f"Avg weights: gold {result.avg_gold:.0%}, apes {result.avg_ape:.0%}, cash {result.avg_cash:.0%} | "
        f"costs {result.total_cost * 100:.1f}% of starting capital"
    )


def _report(data_path: str | None, lookback: int, no_froth: bool, open_gate: bool) -> None:
    params = Params(trend_lookback=lookback, use_froth=not no_froth, invest_in_ape_mirage=open_gate)
    data = load_market_data(data_path)
    report = build_report(data, params)
    paths = render_report(report)
    readme = render_readme(report)
    sources = render_sources(report)
    perf = next(m for m in report["metrics"] if m["id"] == "midas_ape")
    for written in (paths["html"], paths["json"], readme, sources):
        p = Path(written)
        print(f"Wrote {p.relative_to(Path.cwd()) if p.is_relative_to(Path.cwd()) else written}")
    print(
        f"Midas Ape: total {perf['total_return'] * 100:.1f}%, CAGR {perf['cagr'] * 100:.1f}%, "
        f"Sharpe {perf['sharpe']:.2f}, max drawdown {perf['max_drawdown'] * 100:.1f}%"
    )
    print(f"Current call: {report['current']['regime_name']} | target cash {report['current']['target_cash']:.0%}")


class _Handler(SimpleHTTPRequestHandler):
    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt: str, *args) -> None:
        print(f"[serve] {self.address_string()} {fmt % args}")


def _serve(host: str, port: int) -> None:
    if not (SITE_DIR / "index.html").exists():
        print("docs/index.html is missing; building the report first...")
        _report(None, Params().trend_lookback, False, False)
    handler = partial(_Handler, directory=str(SITE_DIR))
    server = ThreadingHTTPServer((host, port), handler)
    print(f"Midas Ape dashboard: http://{host}:{port}/  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m midas_ape",
        description="Midas Ape: a research-linked XAUUSD vs. memecoin regime rotator.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--data", default=None, help="Path to market_data.csv")
        p.add_argument("--lookback", type=int, default=42, help="Trend lookback in sessions (default: 42)")
        p.add_argument("--no-froth", action="store_true", help="Disable the Froth Tax")
        p.add_argument("--open-gate", action="store_true", help="Invest in apes during Ape Mirage")

    bt = sub.add_parser("backtest", help="Print the scorecard and current call")
    add_common(bt)

    rep = sub.add_parser(
        "report", help="Build docs/index.html, docs/report.json, the README numbers and the SOURCES snapshot table"
    )
    add_common(rep)

    srv = sub.add_parser("serve", help="Serve the built dashboard from docs/")
    srv.add_argument("--host", default="127.0.0.1")
    srv.add_argument("--port", type=int, default=8000)

    args = parser.parse_args(argv)
    if args.command == "backtest":
        _backtest(args.data, args.lookback, args.no_froth, args.open_gate)
    elif args.command == "report":
        _report(args.data, args.lookback, args.no_froth, args.open_gate)
    elif args.command == "serve":
        _serve(args.host, args.port)
