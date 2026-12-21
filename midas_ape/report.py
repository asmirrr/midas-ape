"""Build the JSON payload and the self-contained HTML dashboard."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .config import Params
from .data import MarketData, load_market_data
from .engine import (
    REGIMES,
    REGIME_ORDER,
    ablation_rows,
    block_bootstrap,
    run_backtest,
    sensitivity_rows,
)
from .papers import PAPERS

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web"
SITE_DIR = ROOT / "docs"
GITHUB_URL = "https://github.com/asmirrr/midas-ape"


def _round_list(values: list[float], digits: int) -> list[float]:
    return [round(float(v), digits) for v in values]


def _dispatch(state: dict, params: Params) -> str:
    rid = state["regime"]
    base = REGIMES[rid]["description"]
    gold_w, ape_w, cash_w = state["gold_weight"], state["ape_weight"], state["cash_weight"]
    target = f"Target from this close: {gold_w:.0%} gold, {ape_w:.0%} apes, {cash_w:.0%} cash."
    if rid == "midas_party" and state["froth"]:
        target += " Froth Tax is on, so the ape sleeve is halved."
    if rid == "ape_mirage":
        target += " This is the Midas Filter in action."
    if state["gate_open"] is False:
        target += " The gold gate is shut."
    return f"{base} {target}"


def _headline(state: dict) -> str:
    return {
        "midas_party": "The apes are invited.",
        "gold_vault": "The vault is open.",
        "ape_mirage": "Gold says no.",
        "bear_cave": "Nothing is invited.",
    }[state["regime"]]


def build_report(
    data: MarketData | None = None,
    params: Params | None = None,
    generated_at: str | None = None,
) -> dict:
    data = data or load_market_data()
    params = params or Params()
    result = run_backtest(data, params)
    state = result.current_state

    bootstrap = block_bootstrap(result.strategy_returns)
    sensitivity = sensitivity_rows(data, params)
    ablations = ablation_rows(data, params)

    points = len(result.chart_dates)
    froth_days = sum(1 for t in range(result.signal_index, data.n) if result.states[t]["froth"])
    years = result.days / 252.0
    generated = generated_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    metrics = []
    for item in result.metrics:
        row = item.to_dict()
        row["is_strategy"] = item.id == "midas_ape"
        metrics.append(row)

    regimes = []
    for rid in REGIME_ORDER:
        info = dict(REGIMES[rid])
        days = result.regime_days.get(rid, 0)
        info.update(
            {
                "days": days,
                "share": days / points if points else 0.0,
                "is_current": rid == state["regime"],
            }
        )
        regimes.append(info)

    current = {
        "date": state["date"],
        "regime": state["regime"],
        "regime_name": state["regime_name"],
        "headline": _headline(state),
        "dispatch": _dispatch(state, params),
        "gold_up": state["gold_up"],
        "ape_up": state["ape_up"],
        "gate_open": state["gate_open"],
        "gold_mom": state["gold_mom"],
        "ape_mom": state["ape_mom"],
        "gold_vol": state["gold_vol"],
        "ape_vol": state["ape_vol"],
        "breadth": state["breadth"],
        "coin_moms": state["coin_moms"],
        "ret7": state["ret7"],
        "froth_z": state["froth_z"],
        "froth_detected": state["froth_detected"],
        "froth": state["froth"],
        "ape_heat": state["ape_heat"],
        "meter": state["meter"],
        "meter_label": state["meter_label"],
        "meter_components": state["meter_components"],
        "target_gold": state["gold_weight"],
        "target_ape": state["ape_weight"],
        "target_cash": state["cash_weight"],
    }

    tape = {
        "gold_price": data.prices["xauusd"][-1],
        "ape_index": data.basket_index[-1],
        "ape_index_start": data.basket_index[0],
        "gold_mom": state["gold_mom"],
        "ape_mom": state["ape_mom"],
        "gold_vol": state["gold_vol"],
        "ape_vol": state["ape_vol"],
        "froth_z": state["froth_z"],
        "froth": state["froth"],
    }

    series = {
        "dates": result.chart_dates,
        "strategy": _round_list(result.equity["strategy"], 6),
        "gold": _round_list(result.equity["gold"], 6),
        "ape": _round_list(result.equity["ape"], 6),
        "static": _round_list(result.equity["static"], 6),
        "gold_timer": _round_list(result.equity["gold_timer"], 6),
        "dd_strategy": _round_list(result.drawdown["strategy"], 6),
        "dd_gold": _round_list(result.drawdown["gold"], 6),
        "w_gold": _round_list(result.weights_gold, 5),
        "w_ape": _round_list(result.weights_ape, 5),
        "w_cash": _round_list(result.weights_cash, 5),
        "meter": result.meter,
    }

    monthly = [
        {
            "month": row["month"],
            "strategy": round(row["strategy"], 6),
            "gold": round(row["gold"], 6),
        }
        for row in result.monthly
    ]

    # Show the last eight rebalances that actually changed a holding. Consecutive
    # weeks of 100% cash, for example, would add rows without adding information.
    target_changes = []
    previous_key = None
    for row in result.rebalances:
        key = (round(row["gold"], 6), round(row["ape"], 6), round(row["cash"], 6))
        if key != previous_key:
            target_changes.append(row)
        previous_key = key
    recent = []
    for row in target_changes[-8:]:
        recent.append(
            {
                "signal_date": row["signal_date"],
                "regime": row["regime"],
                "regime_name": row["regime_name"],
                "froth": row["froth"],
                "meter": row["meter"],
                "gold": round(row["gold"], 5),
                "ape": round(row["ape"], 5),
                "cash": round(row["cash"], 5),
                "cost": round(row["cost"], 6),
            }
        )

    return {
        "meta": {
            "title": "Midas Ape",
            "tagline": "Gold is the vault. Memes are the casino. Gold decides who gets in.",
            "version": __version__,
            "generated_at": generated,
            "github": GITHUB_URL,
            "license": "MIT",
            "data_start": data.dates[0],
            "data_end": data.dates[-1],
            "data_points": data.n,
            "signal_start": result.chart_dates[0],
            "backtest_start": data.dates[result.start_index],
            "backtest_end": result.end_date,
            "chart_start": result.chart_dates[0],
            "days": result.days,
            "years": years,
            "bootstrap": bootstrap,
            "disclaimer": "Research demo only. Not investment advice. Past performance is not a forecast.",
        },
        "params": {**params.to_dict(), "warmup": params.warmup, "coins": ["doge", "shib", "pepe", "bonk", "floki", "wif"]},
        "current": current,
        "tape": tape,
        "series": series,
        "metrics": metrics,
        "regimes": regimes,
        "monthly": monthly,
        "rebalances": recent,
        "stats": {
            "avg_gold": result.avg_gold,
            "avg_ape": result.avg_ape,
            "avg_cash": result.avg_cash,
            "turnover": result.turnover,
            "turnover_annual": result.turnover_annual,
            "total_cost": result.total_cost,
            "cost_annual": result.cost_annual,
            "n_rebalances": result.n_rebalances,
            "froth_days": froth_days,
            "regime_days": result.regime_days,
        },
        "sensitivity": {
            "start": sensitivity[0]["start"] if sensitivity else None,
            "end": sensitivity[0]["end"] if sensitivity else None,
            "rows": sensitivity,
        },
        "ablations": {
            "start": data.dates[result.start_index],
            "end": result.end_date,
            "rows": ablations,
        },
        "papers": PAPERS,
    }


def render_report(
    report_data: dict,
    template_dir: Path | None = None,
    out_dir: Path | None = None,
) -> dict[str, str]:
    """Inline CSS, JS and JSON into docs/index.html and write docs/report.json."""
    template_dir = Path(template_dir) if template_dir else WEB_DIR
    out_dir = Path(out_dir) if out_dir else SITE_DIR

    template = (template_dir / "index.template.html").read_text(encoding="utf-8")
    styles = (template_dir / "styles.css").read_text(encoding="utf-8")
    app_js = (template_dir / "app.js").read_text(encoding="utf-8")

    payload = json.dumps(report_data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    payload = payload.replace("</", "<\\/")

    html = template
    for marker, value in (
        ("/*__STYLES__*/", styles),
        ("/*__REPORT_DATA__*/", payload),
        ("/*__APP_JS__*/", app_js),
    ):
        if marker not in html:
            raise ValueError(f"Template is missing marker {marker}")
        html = html.replace(marker, value, 1)

    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / "index.html"
    json_path = out_dir / "report.json"
    html_path.write_text(html, encoding="utf-8")
    json_path.write_text(
        json.dumps(report_data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return {"html": str(html_path), "json": str(json_path)}
