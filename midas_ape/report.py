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
README_PATH = ROOT / "README.md"
SOURCES_PATH = ROOT / "data" / "SOURCES.md"
FETCH_META_PATH = ROOT / "data" / "fetch_meta.json"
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


README_METRIC_LABELS = {
    "midas_ape": "Midas Ape",
    "xauusd": "XAUUSD buy & hold",
    "static_80_20": "Static 80/20 (gold / apes)",
    "ape_basket": "Equal-weight memecoin basket",
    "gold_timer": "Gold timer only (no ape sleeve)",
}


def _percent(value: float, digits: int = 1, signed: bool = False) -> str:
    sign = "+" if signed else ""
    return f"{value * 100:{sign}.{digits}f}%".replace("-", "\u2212")


def _decimal(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}".replace("-", "\u2212")


def _readme_right_now(report_data: dict) -> str:
    meta = report_data["meta"]
    current = report_data["current"]
    params = report_data["params"]
    lookback = params["trend_lookback"]
    coin_count = len(params["coins"])
    breadth_up = int(round(current["breadth"] * coin_count))
    gate = "open" if current["gate_open"] else "shut"
    froth = "on" if current["froth"] else "off"
    froth_z = f"{current['froth_z']:+.2f}".replace("-", "\u2212")
    lines = [
        f"Signals use the bundled snapshot, which ends **{meta['data_end']}**. This is not a live trading feed. "
        "A scheduled GitHub Action refreshes the snapshot, rebuilds the dashboard and regenerates this section, the "
        "scorecard below and the snapshot table in `data/SOURCES.md` every Tuesday to Saturday at 06:17 UTC, after "
        "the daily UTC close. You can also start "
        "it by hand: open the **Actions** tab, pick **Refresh snapshot**, and press **Run workflow**. If the fetch "
        "fails, the job fails and nothing is committed, so the site keeps the last good snapshot.",
        "",
        "| | |",
        "|---|---|",
        f"| **Regime** | **{current['regime_name']}** \u2014 \"{current['headline']}\" |",
        f"| **Midas Meter** | **{current['meter']} / 100 \u2014 {current['meter_label']}** (gold gate: **{gate}**) |",
        f"| **Next target** | {current['target_gold']:.0%} gold \u00b7 {current['target_ape']:.0%} apes \u00b7 {current['target_cash']:.0%} cash |",
        f"| **Gold {lookback}-session trend** | {_percent(current['gold_mom'], signed=True)} |",
        f"| **Ape basket {lookback}-session trend** | {_percent(current['ape_mom'], signed=True)} |",
        f"| **Breadth** | {breadth_up} of {coin_count} coins above their {lookback}-session trend |",
        f"| **Froth gauge** | z = {froth_z}, {froth} |",
    ]
    return "\n".join(lines)


def _readme_scorecard(report_data: dict) -> str:
    meta = report_data["meta"]
    stats = report_data["stats"]
    metric_rows = []
    for item in report_data["metrics"]:
        label = README_METRIC_LABELS[item["id"]]
        cells = [
            _percent(item["total_return"], signed=True),
            _percent(item["cagr"]),
            _percent(item["volatility"]),
            _decimal(item["sharpe"]),
            _percent(item["max_drawdown"], signed=True),
            _decimal(item["calmar"]),
        ]
        if item["id"] == "midas_ape":
            metric_rows.append(f"| **{label}** | " + " | ".join(f"**{c}**" for c in cells) + " |")
        else:
            metric_rows.append(f"| {label} | " + " | ".join(cells) + " |")

    ablations = {row["id"]: row for row in report_data["ablations"]["rows"]}
    full = ablations["full"]
    gate = ablations["gate_open"]
    no_ape = ablations["no_ape_sleeve"]
    no_froth = ablations["no_froth"]
    no_vol = ablations["no_vol_target"]

    sensitivity = report_data["sensitivity"]
    sens_rows = sensitivity["rows"]
    lookbacks = " / ".join(str(row["lookback"]) for row in sens_rows)
    sharpes = " / ".join(_decimal(row["sharpe"]) for row in sens_rows)
    default_sens = next((row for row in sens_rows if row["is_default"]), sens_rows[0])
    boot = meta["bootstrap"]
    points = len(report_data["series"]["dates"])
    regimes = " \u00b7 ".join(f"{r['name']} {r['days']}" for r in report_data["regimes"])

    lines = [
        f"Default run: **{meta['backtest_start']} \u2192 {meta['backtest_end']}**, {meta['days']} return sessions, "
        "net of costs, long only, no leverage.",
        "",
        "| Portfolio | Total | CAGR | Volatility | Sharpe | Max drawdown | Calmar |",
        "|---|---:|---:|---:|---:|---:|---:|",
        *metric_rows,
        "",
        f"Over the run, average weights were **{_percent(stats['avg_gold'])} gold, {_percent(stats['avg_ape'])} apes "
        f"and {_percent(stats['avg_cash'])} cash**. The strategy rebalanced {stats['n_rebalances']} times, turned over "
        f"about **{stats['turnover_annual']:.1f}\u00d7 per year**, and paid **{stats['total_cost'] * 100:.2f}% of starting "
        f"capital** in costs ({stats['cost_annual'] * 100:.2f}% per year). The Froth Tax was active on "
        f"{stats['froth_days']} of {meta['days']} sessions.",
        "",
        f"Closing sessions spent in each regime: {regimes} (of {points} chart points).",
        "",
        "### What the receipts say",
        "",
        "- **Gold gate.** Letting apes in during Ape Mirage (when gold is falling but apes are rising) gives Sharpe "
        f"**{_decimal(gate['sharpe'])}** vs **{_decimal(full['sharpe'])}** and total return "
        f"**{_percent(gate['total_return'], signed=True)}** vs **{_percent(full['total_return'], signed=True)}** "
        "for the default rule.",
        "- **Ape sleeve.** Removing it completely (gold timer only) gives Sharpe "
        f"**{_decimal(no_ape['sharpe'])}** and CAGR **{_percent(no_ape['cagr'])}**, vs **{_decimal(full['sharpe'])}** "
        f"and **{_percent(full['cagr'])}** for the default rule.",
        "- **Froth Tax.** Turning it off gives Sharpe "
        f"**{_decimal(no_froth['sharpe'])}** vs **{_decimal(full['sharpe'])}** and total return "
        f"**{_percent(no_froth['total_return'], signed=True)}** vs "
        f"**{_percent(full['total_return'], signed=True)}** for the default rule.",
        "- **Volatility targeting.** With it off, CAGR is **"
        f"{_percent(no_vol['cagr'])}** (vs **{_percent(full['cagr'])}**), volatility "
        f"**{_percent(no_vol['volatility'])}** (vs **{_percent(full['volatility'])}**) and max drawdown "
        f"**{_percent(no_vol['max_drawdown'], signed=True)}** (vs "
        f"**{_percent(full['max_drawdown'], signed=True)}**).",
        f"- **Lookback.** On a common window ({sensitivity['start']} \u2192 {sensitivity['end']}), Sharpe for "
        f"{lookbacks} sessions is **{sharpes}**. Gold buy-and-hold on that window has Sharpe "
        f"{_decimal(default_sens['gold_sharpe'])}.",
        "- **Uncertainty.** A stationary block bootstrap "
        f"({boot['n_boot']:,} resamples, block length {boot['block']}, seed {boot['seed']}) gives a 90% Sharpe "
        f"interval of **{_decimal(boot['sharpe_ci90'][0])} to {_decimal(boot['sharpe_ci90'][1])}** and a CAGR interval "
        f"of **{_percent(boot['cagr_ci90'][0])} to {_percent(boot['cagr_ci90'][1])}**. A {meta['years']:.1f}-year "
        "sample cannot settle an argument.",
    ]
    return "\n".join(lines)


def _replace_marked_block(text: str, name: str, body: str, filename: str) -> str:
    start_marker = f"<!-- {name}:start -->"
    end_marker = f"<!-- {name}:end -->"
    if text.count(start_marker) != 1 or text.count(end_marker) != 1:
        raise ValueError(f"{filename} must contain one {start_marker} and one {end_marker}")
    head, rest = text.split(start_marker, 1)
    _, tail = rest.split(end_marker, 1)
    return f"{head}{start_marker}\n{body}\n{end_marker}{tail}"


def _fetched_label(report_data: dict, fetch_meta_path: Path | None = None) -> str:
    path = Path(fetch_meta_path) if fetch_meta_path else FETCH_META_PATH
    fetched = None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict) and isinstance(payload.get("fetched_date"), str):
            fetched = payload["fetched_date"]
    except (OSError, ValueError):
        fetched = None
    if not fetched:
        fetched = report_data["meta"]["generated_at"][:10]
    return f"{fetched} UTC"


def _bps(value: float) -> str:
    return f"{value * 10000:.1f}".rstrip("0").rstrip(".")


def _sources_snapshot(report_data: dict, fetch_meta_path: Path | None = None) -> str:
    meta = report_data["meta"]
    params = report_data["params"]
    coin_count = len(params["coins"])
    columns = ", ".join(["date", "xauusd", *params["coins"]])
    lines = [
        "| | |",
        "|---|---|",
        "| File | `data/market_data.csv` |",
        f"| Rows | {meta['data_points']} (excluding the header) |",
        f"| First date | {meta['data_start']} |",
        f"| Last date | {meta['data_end']} |",
        f"| Fetched | {_fetched_label(report_data, fetch_meta_path)} |",
        f"| Columns | `{columns}` |",
        f"| Dates | XAUUSD trading days (inner join with all {coin_count} memecoin series) |",
        f"| Backtest window | first return {meta['backtest_start']}, last {meta['backtest_end']} "
        f"({meta['days']} sessions) |",
    ]
    return "\n".join(lines)


def _sources_warmup(report_data: dict) -> str:
    meta = report_data["meta"]
    params = report_data["params"]
    return (
        f"The first {params['warmup']} closes are used to warm up the {params['trend_lookback']}-session trend, "
        f"{params['vol_lookback']}-session volatility and {params['froth_window']}-observation froth window, so the "
        f"first signal is dated {meta['signal_start']} and the first return is {meta['backtest_start']}."
    )


def _sources_xauusd(report_data: dict) -> str:
    lookback = report_data["params"]["trend_lookback"]
    lines = [
        "- **Endpoint:** `GET https://xaus.com/api/v1/history` (public, no API key).",
        "- **What it returns:** daily closes for XAUUSD over roughly five years, described by xaus.com as indicative "
        "mid-market data.",
        "- **How the fetcher uses it:** keeps completed UTC sessions only (drops the current UTC day), and requires at "
        "least 500 closes.",
        "- **Instrument seam:** per xaus.com's history documentation at fetch time, candles before **2026-11-23** are "
        "built from COMEX gold futures, and candles from **2026-11-23** onward are built from xaus.com's own 5-minute "
        f"price archive. This is a source change inside the sample and can affect levels, volatility and the "
        f"{lookback}-session trend around the seam.",
        "- **Rate limit:** xaus.com lists 20 requests per minute for history. The fetcher makes one request for XAUUSD, "
        "so this is not a constraint.",
    ]
    return "\n".join(lines)


def _sources_memecoins(report_data: dict) -> str:
    coin_count = len(report_data["params"]["coins"])
    lines = [
        "- **Endpoint:** `GET https://data-api.binance.vision/api/v3/klines` (Binance Vision public market data, no "
        "API key).",
        "- **Pairs:** `DOGEUSDT`, `SHIBUSDT`, `PEPEUSDT`, `BONKUSDT`, `FLOKIUSDT`, `WIFUSDT`.",
        "- **What it returns:** daily UTC candles. The fetcher uses the close (field 5 of each kline) and pages through "
        "results 1,000 candles at a time.",
        "- **Completed sessions only:** the current UTC day is dropped.",
        f"- **Basket construction:** the {coin_count} coins are equal-weighted and rebalanced inside the basket daily "
        "using each coin's own close-to-close return. The engine then holds the basket with drifting weights between "
        "weekly strategy rebalances.",
    ]
    return "\n".join(lines)


def _sources_alignment(report_data: dict) -> str:
    meta = report_data["meta"]
    coin_count = len(report_data["params"]["coins"])
    return (
        "The snapshot is an **inner join**: a date survives only if XAUUSD and all "
        f"{coin_count} memecoins have a completed daily close on it. That leaves {meta['data_points']} common dates."
    )


def _sources_limits(report_data: dict) -> str:
    meta = report_data["meta"]
    params = report_data["params"]
    metrics = {item["id"]: item for item in report_data["metrics"]}
    coin_count = len(params["coins"])
    basket_return = _percent(metrics["ape_basket"]["total_return"], signed=True)
    lines = [
        f"- **Survivorship in the basket.** The {coin_count} coins are liquid Binance pairs chosen with hindsight. "
        "Memecoins that collapsed, delisted or never reached Binance are absent. "
        f"The {basket_return} basket return is therefore likely optimistic for memecoins, not pessimistic.",
        "- **XAUUSD proxy risk.** xaus.com's indicative mid-market series is not the same as a broker's XAUUSD CFD or "
        "spot feed. Spreads, rollover, contract specifications and session boundaries differ. The COMEX-to-first-party "
        "seam on 2026-11-23 is a real discontinuity in the source, not a market event.",
        "- **Stablecoin and exchange risk.** Memecoin prices are quoted in USDT on Binance. A USDT depeg, exchange "
        "outage, delisting or withdrawal freeze is not modelled.",
        f"- **Cost model.** The engine charges fixed costs of {_bps(params['cost_gold'])} bps on gold and "
        f"{_bps(params['cost_ape'])} bps on each memecoin whenever a weekly rebalance trades. It does not model "
        "funding, borrow, spread widening, market impact, taxes, or slippage beyond those fixed rates.",
        "- **Execution timing.** Signals use a completed close and the target applies from the next session. Weekly "
        "rebalances happen at the last common trading day of an ISO week.",
        f"- **Short history.** {meta['data_points']} rows cover one gold bull run and its recent reversal. Statistical "
        "uncertainty is large; see the block-bootstrap interval in the dashboard.",
        "- **No adjustment for papers.** The research notes describe findings; they are not re-estimated here. Check "
        "the original papers and each provider's terms before relying on or redistributing the data.",
    ]
    return "\n".join(lines)


def render_readme(report_data: dict, readme_path: Path | None = None) -> str:
    """Regenerate the 'Right now' and 'Scorecard' blocks in README.md."""
    path = Path(readme_path) if readme_path else README_PATH
    text = path.read_text(encoding="utf-8")
    for name, builder in (("right-now", _readme_right_now), ("scorecard", _readme_scorecard)):
        text = _replace_marked_block(text, name, builder(report_data), "README.md")
    path.write_text(text, encoding="utf-8")
    return str(path)


def render_sources(
    report_data: dict,
    sources_path: Path | None = None,
    fetch_meta_path: Path | None = None,
) -> str:
    """Regenerate the data-driven sections of data/SOURCES.md."""
    path = Path(sources_path) if sources_path else SOURCES_PATH
    text = path.read_text(encoding="utf-8")
    blocks = (
        ("snapshot", _sources_snapshot(report_data, fetch_meta_path)),
        ("warmup", _sources_warmup(report_data)),
        ("xauusd", _sources_xauusd(report_data)),
        ("memecoins", _sources_memecoins(report_data)),
        ("alignment", _sources_alignment(report_data)),
        ("limits", _sources_limits(report_data)),
    )
    for name, body in blocks:
        text = _replace_marked_block(text, name, body, "data/SOURCES.md")
    path.write_text(text, encoding="utf-8")
    return str(path)
