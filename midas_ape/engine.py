"""Midas Ape backtest engine.

Design rules:
* Signals use closes through day t and positions earn the return from day t
  to day t+1. Nothing in a signal reads a future price.
* Rebalancing is weekly, at the last common trading day of an ISO week.
* Memecoins are held coin by coin, equal weight inside the ape sleeve.
  Every trade pays a cost; weights drift between rebalances.
* Long only, no leverage: gold weight + ape weight is never above 100%.
"""
from __future__ import annotations

import math
import random
import statistics as st
from dataclasses import dataclass
from datetime import date
from typing import Callable

from .config import ASSETS, COINS, GOLD, TRADING_DAYS, Params
from .data import MarketData, load_market_data

REGIME_ORDER = ("midas_party", "gold_vault", "ape_mirage", "bear_cave")

REGIMES: dict[str, dict] = {
    "midas_party": {
        "id": "midas_party",
        "name": "Midas Party",
        "condition": "Gold \u2191 \u00b7 Apes \u2191",
        "gold_up": True,
        "ape_up": True,
        "color": "#c9f24b",
        "action": "80% gold + 20% ape sleeve, volatility-scaled",
        "description": "Both trends are up. The apes get a small seat at the table. If froth is extreme, the ape sleeve is halved.",
    },
    "gold_vault": {
        "id": "gold_vault",
        "name": "Gold Vault",
        "condition": "Gold \u2191 \u00b7 Apes \u2193",
        "gold_up": True,
        "ape_up": False,
        "color": "#e8b44c",
        "action": "Gold only, up to 100%, volatility-scaled",
        "description": "Gold is working and apes are not. The vault holds gold and ignores the casino.",
    },
    "ape_mirage": {
        "id": "ape_mirage",
        "name": "Ape Mirage",
        "condition": "Gold \u2193 \u00b7 Apes \u2191",
        "gold_up": False,
        "ape_up": True,
        "color": "#ff8a5c",
        "action": "Cash: no gold confirmation, no trade",
        "description": "Apes are bouncing but gold is not confirming. The gold gate stays shut and the strategy waits in cash.",
    },
    "bear_cave": {
        "id": "bear_cave",
        "name": "Bear Cave",
        "condition": "Gold \u2193 \u00b7 Apes \u2193",
        "gold_up": False,
        "ape_up": False,
        "color": "#8b98a7",
        "action": "Cash: both engines are off",
        "description": "Both trends are down. There is nothing to own; wait for gold to turn first.",
    },
}

METER_LABELS = (
    (31, "Vault mode"),
    (50, "Cautious"),
    (75, "Ape warming"),
    (101, "Carnival"),
)


@dataclass
class Metrics:
    id: str
    name: str
    total_return: float
    cagr: float
    volatility: float
    sharpe: float
    max_drawdown: float
    calmar: float
    final_value: float

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "total_return": self.total_return,
            "cagr": self.cagr,
            "volatility": self.volatility,
            "sharpe": self.sharpe,
            "max_drawdown": self.max_drawdown,
            "calmar": self.calmar,
            "final_value": self.final_value,
        }


@dataclass
class BacktestResult:
    params: Params
    chart_dates: list[str]
    start_date: str
    end_date: str
    signal_index: int
    start_index: int
    days: int
    equity: dict[str, list[float]]
    drawdown: dict[str, list[float]]
    weights_gold: list[float]
    weights_ape: list[float]
    weights_cash: list[float]
    meter: list[int]
    regime: list[str]
    states: list[dict | None]
    current_state: dict
    metrics: list[Metrics]
    rebalances: list[dict]
    avg_gold: float
    avg_ape: float
    avg_cash: float
    turnover: float
    turnover_annual: float
    total_cost: float
    cost_annual: float
    n_rebalances: int
    regime_days: dict[str, int]
    strategy_returns: list[float]
    gold_returns: list[float]
    initial_target: list[float]
    monthly: list[dict]


def annualized_vol(returns: list[float]) -> float:
    if len(returns) < 2:
        return 0.0
    return st.stdev(returns) * math.sqrt(TRADING_DAYS)


def drawdowns(equity: list[float]) -> list[float]:
    peak = equity[0]
    out: list[float] = []
    for value in equity:
        peak = max(peak, value)
        out.append(value / peak - 1.0 if peak else 0.0)
    return out


def performance(equity: list[float]) -> dict:
    if len(equity) < 2:
        raise ValueError("Equity curve needs at least two points")
    returns = [equity[i] / equity[i - 1] - 1.0 for i in range(1, len(equity))]
    years = len(returns) / TRADING_DAYS
    final_value = equity[-1] / equity[0]
    cagr = final_value ** (1.0 / years) - 1.0 if years > 0 and final_value > 0 else -1.0
    vol = annualized_vol(returns)
    sharpe = (st.mean(returns) * TRADING_DAYS) / vol if vol > 0 else 0.0
    dds = drawdowns(equity)
    max_dd = min(dds)
    calmar = cagr / abs(max_dd) if max_dd < 0 else 0.0
    return {
        "total_return": final_value - 1.0,
        "cagr": cagr,
        "volatility": vol,
        "sharpe": sharpe,
        "max_drawdown": max_dd,
        "calmar": calmar,
        "final_value": final_value,
    }


def meter_label(score: int) -> str:
    for upper, label in METER_LABELS:
        if score < upper:
            return label
    return METER_LABELS[-1][1]


def _iso_week(day: str) -> tuple[int, int]:
    iso = date.fromisoformat(day).isocalendar()
    return iso[0], iso[1]


def weekly_boundaries(dates: list[str], mode: str = "weekly") -> set[int]:
    """Indices t whose close is the last rebalance point before t+1."""
    if mode == "daily":
        return set(range(len(dates) - 1))
    if mode != "weekly":
        raise ValueError(f"Unknown rebalance mode: {mode}")
    return {
        t
        for t in range(len(dates) - 1)
        if _iso_week(dates[t]) != _iso_week(dates[t + 1])
    }


def _state_at(data: MarketData, t: int, params: Params) -> dict | None:
    """Compute the signal and target weights using closes through index t."""
    if t < params.warmup:
        return None

    look = params.trend_lookback
    vol_lookback = params.vol_lookback

    gold_series = data.asset_index[GOLD]
    basket = data.basket_index
    gold_mom = gold_series[t] / gold_series[t - look] - 1.0
    ape_mom = basket[t] / basket[t - look] - 1.0
    gold_up = gold_mom > 0.0
    ape_up = ape_mom > 0.0

    rg = data.returns[GOLD][t - vol_lookback + 1 : t + 1]
    ra = data.basket_returns[t - vol_lookback + 1 : t + 1]
    gold_vol = annualized_vol(rg)
    ape_vol = annualized_vol(ra)

    coin_moms = [
        data.asset_index[coin][t] / data.asset_index[coin][t - look] - 1.0
        for coin in COINS
    ]
    breadth = sum(1 for value in coin_moms if value > 0.0) / len(COINS)

    # Froth: the 7-day basket return versus its own recent 63-observation norm.
    k = params.froth_lookback
    w = params.froth_window
    current_ret = basket[t] / basket[t - k] - 1.0
    hist = [basket[j] / basket[j - k] - 1.0 for j in range(t - w, t)]
    hist_sd = st.stdev(hist) if len(hist) > 1 else 0.0
    froth_z = (current_ret - st.mean(hist)) / hist_sd if hist_sd > 0 else 0.0
    froth_detected = froth_z > params.froth_z
    froth = bool(froth_detected and params.use_froth)

    if gold_up and ape_up:
        regime = "midas_party"
    elif gold_up:
        regime = "gold_vault"
    elif ape_up:
        regime = "ape_mirage"
    else:
        regime = "bear_cave"

    # Midas Meter: how much permission do the apes have?
    trend_pts = 35.0 if ape_up else 0.0
    breadth_pts = 25.0 * breadth
    calm_ratio = max(0.0, 1.0 - ape_vol / 1.20)
    calm_pts = 20.0 * calm_ratio
    sober_pts = 0.0 if froth else 20.0
    ape_heat = trend_pts + breadth_pts + calm_pts + sober_pts
    gate_open = gold_up
    meter = int(round(ape_heat if gate_open else min(ape_heat, 35.0)))
    meter = max(0, min(100, meter))

    # Base risk sleeve, before the Froth Tax and before volatility scaling.
    if regime == "midas_party":
        base_gold, base_ape = 1.0 - params.ape_sleeve, params.ape_sleeve
    elif regime == "gold_vault":
        base_gold, base_ape = 1.0, 0.0
    elif regime == "ape_mirage":
        base_gold, base_ape = (0.0, 1.0) if params.invest_in_ape_mirage else (0.0, 0.0)
    else:
        base_gold, base_ape = 0.0, 0.0

    if froth and base_ape > 0.0:
        base_ape *= params.froth_tax

    portfolio_vol = 0.0
    if base_gold > 0.0 and base_ape > 0.0:
        mean_g = st.mean(rg)
        mean_a = st.mean(ra)
        cov = sum((rg[i] - mean_g) * (ra[i] - mean_a) for i in range(len(rg))) / (len(rg) - 1)
        portfolio_vol = math.sqrt(
            (base_gold * gold_vol) ** 2
            + (base_ape * ape_vol) ** 2
            + 2.0 * base_gold * base_ape * cov * TRADING_DAYS
        )
    elif base_gold > 0.0:
        portfolio_vol = base_gold * gold_vol
    elif base_ape > 0.0:
        portfolio_vol = base_ape * ape_vol

    if params.target_vol is None:
        scale = 1.0 if (base_gold + base_ape) > 0.0 else 0.0
    elif portfolio_vol > 0.0:
        scale = min(1.0, params.target_vol / portfolio_vol)
    else:
        scale = 0.0

    gold_weight = base_gold * scale
    ape_weight = base_ape * scale
    gross = gold_weight + ape_weight
    if gross > 1.0:
        gold_weight /= gross
        ape_weight /= gross
    cash_weight = max(0.0, 1.0 - gold_weight - ape_weight)

    return {
        "index": t,
        "date": data.dates[t],
        "regime": regime,
        "regime_name": REGIMES[regime]["name"],
        "gold_up": gold_up,
        "ape_up": ape_up,
        "gate_open": gate_open,
        "gold_mom": gold_mom,
        "ape_mom": ape_mom,
        "gold_vol": gold_vol,
        "ape_vol": ape_vol,
        "coin_moms": coin_moms,
        "breadth": breadth,
        "ret7": current_ret,
        "froth_z": froth_z,
        "froth_detected": bool(froth_detected),
        "froth": froth,
        "ape_heat": ape_heat,
        "meter": meter,
        "meter_label": meter_label(meter),
        "meter_components": {
            "trend": trend_pts,
            "breadth": breadth_pts,
            "calm": calm_pts,
            "sobriety": sober_pts,
        },
        "base_gold": base_gold,
        "base_ape": base_ape,
        "portfolio_vol": portfolio_vol,
        "vol_scale": scale,
        "gold_weight": gold_weight,
        "ape_weight": ape_weight,
        "cash_weight": cash_weight,
    }


def gold_timer_target(state: dict, params: Params) -> list[float]:
    """Ablation: same gold trend and volatility target, but no ape sleeve."""
    gold_weight = 0.0
    if state["gold_up"] and state["gold_vol"] > 0.0:
        if params.target_vol is None:
            gold_weight = 1.0
        else:
            gold_weight = min(1.0, params.target_vol / state["gold_vol"])
    return [gold_weight] + [0.0] * len(COINS)


def _simulate(
    data: MarketData,
    start_index: int,
    target_fn: Callable[[int], list[float]],
    cost_rates: list[float],
    rebalance_at: set[int],
    track_weights: bool = False,
) -> dict:
    """Run one long-only portfolio with drifting weights and trading costs."""
    n_assets = len(ASSETS)
    weights = [0.0] * n_assets
    equity = [1.0]
    daily_weights: list[list[float]] = []
    turnover = 0.0
    total_cost = 0.0
    rebalances: list[dict] = []

    for i in range(start_index, data.n):
        t = i - 1
        is_rebalance = (i == start_index) or (t in rebalance_at)
        cost = 0.0
        if is_rebalance:
            target = [float(x) for x in target_fn(t)]
            if len(target) != n_assets:
                raise ValueError("Target weights have the wrong length")
            if any(x < -1e-12 for x in target):
                raise ValueError("Negative target weight")
            if sum(target) > 1.0 + 1e-9:
                raise ValueError("Target weights sum above 100%")
            trade = [abs(target[k] - weights[k]) for k in range(n_assets)]
            turnover += sum(trade)
            cost = sum(trade[k] * cost_rates[k] for k in range(n_assets))
            total_cost += cost
            weights = target
            rebalances.append({"t": t, "cost": cost, "turnover": sum(trade), "target": target[:]})

        asset_rets = [data.returns[asset][i] for asset in ASSETS]
        portfolio_return = sum(weights[k] * asset_rets[k] for k in range(n_assets))
        equity.append(equity[-1] * (1.0 - cost) * (1.0 + portfolio_return))

        denom = 1.0 + portfolio_return
        if denom != 0.0:
            weights = [weights[k] * (1.0 + asset_rets[k]) / denom for k in range(n_assets)]
        gross = sum(weights)
        if gross > 1.0 + 1e-12:
            weights = [w / gross for w in weights]
        if track_weights:
            daily_weights.append(weights[:])

    return {
        "equity": equity,
        "daily_weights": daily_weights,
        "turnover": turnover,
        "total_cost": total_cost,
        "rebalances": rebalances,
    }


def run_backtest(
    data: MarketData | None = None,
    params: Params | None = None,
    start_index: int | None = None,
) -> BacktestResult:
    """Run Midas Ape, its benchmarks, and all reporting series."""
    data = data or load_market_data()
    params = params or Params()
    if params.ape_sleeve < 0.0 or params.ape_sleeve > 1.0:
        raise ValueError("ape_sleeve must be between 0 and 1")

    first_valid = params.warmup + 1
    start = first_valid if start_index is None else start_index
    if start < first_valid:
        raise ValueError(f"start_index must be at least {first_valid}")
    if start >= data.n:
        raise ValueError("Not enough data for this warmup")

    states: list[dict | None] = [_state_at(data, t, params) for t in range(data.n)]
    rebalance_at = weekly_boundaries(data.dates, params.rebalance)
    cost_rates = params.cost_rates

    def strategy_target(t: int) -> list[float]:
        state = states[t]
        if state is None:
            raise ValueError("Signal requested before warmup")
        ape_each = state["ape_weight"] / len(COINS)
        return [state["gold_weight"]] + [ape_each] * len(COINS)

    strategy = _simulate(data, start, strategy_target, cost_rates, rebalance_at, track_weights=True)
    gold_only = _simulate(
        data, start, lambda t: [1.0] + [0.0] * len(COINS), cost_rates, rebalance_at
    )
    ape_only = _simulate(
        data,
        start,
        lambda t: [0.0] + [1.0 / len(COINS)] * len(COINS),
        cost_rates,
        rebalance_at,
    )
    static_80_20 = _simulate(
        data,
        start,
        lambda t: [0.8] + [0.2 / len(COINS)] * len(COINS),
        cost_rates,
        rebalance_at,
    )
    gold_timer = _simulate(
        data,
        start,
        lambda t: gold_timer_target(states[t], params),
        cost_rates,
        rebalance_at,
    )

    signal_index = start - 1
    chart_dates = [data.dates[signal_index]] + data.dates[start:]
    points = len(chart_dates)
    for name, series in (
        ("strategy", strategy),
        ("gold_only", gold_only),
        ("ape_only", ape_only),
        ("static_80_20", static_80_20),
        ("gold_timer", gold_timer),
    ):
        if len(series["equity"]) != points:
            raise AssertionError(f"{name} equity length mismatch: {len(series['equity'])} != {points}")

    initial_target = strategy["rebalances"][0]["target"][:]
    daily_weights = strategy["daily_weights"]
    weights_gold = [initial_target[0]] + [w[0] for w in daily_weights]
    weights_ape = [sum(initial_target[1:])] + [sum(w[1:]) for w in daily_weights]
    weights_cash = [max(0.0, 1.0 - weights_gold[i] - weights_ape[i]) for i in range(points)]

    meter_series = [int(states[t]["meter"]) for t in range(signal_index, data.n)]
    regime_series = [states[t]["regime"] for t in range(signal_index, data.n)]
    if not (len(meter_series) == len(regime_series) == points):
        raise AssertionError("State series length mismatch")

    regime_days = {rid: 0 for rid in REGIME_ORDER}
    for rid in regime_series:
        regime_days[rid] += 1

    equity = {
        "strategy": strategy["equity"],
        "gold": gold_only["equity"],
        "ape": ape_only["equity"],
        "static": static_80_20["equity"],
        "gold_timer": gold_timer["equity"],
    }
    dd = {key: drawdowns(value) for key, value in equity.items()}

    metrics: list[Metrics] = []
    for pid, name, key in (
        ("midas_ape", "Midas Ape", "strategy"),
        ("xauusd", "XAUUSD buy & hold", "gold"),
        ("static_80_20", "Static 80/20", "static"),
        ("ape_basket", "Memecoin basket", "ape"),
        ("gold_timer", "Gold timer only", "gold_timer"),
    ):
        perf = performance(equity[key])
        metrics.append(Metrics(id=pid, name=name, **perf))

    # Rebalance log for the strategy, including regime metadata.
    rebalances: list[dict] = []
    for entry in strategy["rebalances"]:
        t = entry["t"]
        state = states[t]
        if state is None:
            continue
        target = entry["target"]
        rebalances.append(
            {
                "signal_date": data.dates[t],
                "trade_date": data.dates[t + 1],
                "regime": state["regime"],
                "regime_name": state["regime_name"],
                "froth": state["froth"],
                "meter": state["meter"],
                "gold": target[0],
                "ape": sum(target[1:]),
                "cash": max(0.0, 1.0 - sum(target)),
                "cost": entry["cost"],
                "turnover": entry["turnover"],
            }
        )

    days = data.n - start
    years = days / TRADING_DAYS
    strategy_returns = [
        equity["strategy"][i] / equity["strategy"][i - 1] - 1.0 for i in range(1, points)
    ]
    gold_returns = [equity["gold"][i] / equity["gold"][i - 1] - 1.0 for i in range(1, points)]

    # Monthly compounded returns for the return dates.
    monthly: list[dict] = []
    buckets: dict[str, dict[str, float]] = {}
    for j, dt in enumerate(data.dates[start:]):
        month = dt[:7]
        bucket = buckets.setdefault(month, {"strategy": 1.0, "gold": 1.0})
        bucket["strategy"] *= 1.0 + strategy_returns[j]
        bucket["gold"] *= 1.0 + gold_returns[j]
    for month in sorted(buckets):
        monthly.append(
            {
                "month": month,
                "strategy": buckets[month]["strategy"] - 1.0,
                "gold": buckets[month]["gold"] - 1.0,
            }
        )

    current_state = states[-1]
    if current_state is None:
        raise AssertionError("Current state is missing")

    return BacktestResult(
        params=params,
        chart_dates=chart_dates,
        start_date=chart_dates[0],
        end_date=chart_dates[-1],
        signal_index=signal_index,
        start_index=start,
        days=days,
        equity=equity,
        drawdown=dd,
        weights_gold=weights_gold,
        weights_ape=weights_ape,
        weights_cash=weights_cash,
        meter=meter_series,
        regime=regime_series,
        states=states,
        current_state=current_state,
        metrics=metrics,
        rebalances=rebalances,
        avg_gold=sum(w[0] for w in daily_weights) / len(daily_weights),
        avg_ape=sum(sum(w[1:]) for w in daily_weights) / len(daily_weights),
        avg_cash=sum(max(0.0, 1.0 - sum(w)) for w in daily_weights) / len(daily_weights),
        turnover=strategy["turnover"],
        turnover_annual=strategy["turnover"] / years if years > 0 else 0.0,
        total_cost=strategy["total_cost"],
        cost_annual=strategy["total_cost"] / years if years > 0 else 0.0,
        n_rebalances=len(rebalances),
        regime_days=regime_days,
        strategy_returns=strategy_returns,
        gold_returns=gold_returns,
        initial_target=initial_target,
        monthly=monthly,
    )


def _percentile(sorted_values: list[float], q: float) -> float:
    if not sorted_values:
        return 0.0
    pos = (len(sorted_values) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_values[lo]
    weight = pos - lo
    return sorted_values[lo] * (1.0 - weight) + sorted_values[hi] * weight


def block_bootstrap(
    returns: list[float], n_boot: int = 1000, block: int = 10, seed: int = 11
) -> dict:
    """Circular block bootstrap for Sharpe and CAGR. Deterministic given the seed."""
    n = len(returns)
    if n < 30:
        raise ValueError("Need at least 30 returns for a bootstrap")
    rng = random.Random(seed)
    sharpes: list[float] = []
    cagrs: list[float] = []
    for _ in range(n_boot):
        sample: list[float] = []
        while len(sample) < n:
            start = rng.randrange(n)
            for j in range(block):
                sample.append(returns[(start + j) % n])
                if len(sample) >= n:
                    break
        final = 1.0
        for value in sample:
            final *= 1.0 + value
        cagrs.append(final ** (TRADING_DAYS / n) - 1.0 if final > 0 else -1.0)
        vol = annualized_vol(sample)
        sharpes.append((st.mean(sample) * TRADING_DAYS) / vol if vol > 0 else 0.0)
    sharpes.sort()
    cagrs.sort()
    return {
        "n_boot": n_boot,
        "block": block,
        "seed": seed,
        "sharpe_ci90": [_percentile(sharpes, 0.05), _percentile(sharpes, 0.95)],
        "cagr_ci90": [_percentile(cagrs, 0.05), _percentile(cagrs, 0.95)],
    }


def sensitivity_rows(
    data: MarketData,
    base_params: Params,
    lookbacks: tuple[int, ...] = (21, 42, 63, 84, 126),
) -> list[dict]:
    """Lookback sensitivity on one common window, so periods are comparable."""
    longest = max(lookbacks)
    common_start = longest + 1
    if common_start > data.n:
        raise ValueError("Not enough data for the sensitivity grid")
    rows: list[dict] = []
    for look in lookbacks:
        params = Params(**{**base_params.to_dict(), "trend_lookback": look})
        result = run_backtest(data, params, start_index=common_start)
        perf = next(m for m in result.metrics if m.id == "midas_ape")
        gold = next(m for m in result.metrics if m.id == "xauusd")
        rows.append(
            {
                "lookback": look,
                "is_default": look == base_params.trend_lookback,
                "start": result.start_date,
                "end": result.end_date,
                "total_return": perf.total_return,
                "cagr": perf.cagr,
                "volatility": perf.volatility,
                "sharpe": perf.sharpe,
                "max_drawdown": perf.max_drawdown,
                "gold_sharpe": gold.sharpe,
                "gold_max_drawdown": gold.max_drawdown,
            }
        )
    return rows


def ablation_rows(data: MarketData, base_params: Params) -> list[dict]:
    """One-change-at-a-time ablations on the default window."""
    cases = [
        ("full", "Midas Ape (default)", {}),
        ("no_froth", "Froth Tax off", {"use_froth": False}),
        ("no_vol_target", "Volatility target off", {"target_vol": None}),
        ("gate_open", "Gold gate open in Ape Mirage", {"invest_in_ape_mirage": True}),
        ("no_ape_sleeve", "No ape sleeve (gold timer only)", {"ape_sleeve": 0.0}),
    ]
    rows: list[dict] = []
    for cid, label, changes in cases:
        params = Params(**{**base_params.to_dict(), **changes})
        result = run_backtest(data, params)
        perf = next(m for m in result.metrics if m.id == "midas_ape")
        rows.append(
            {
                "id": cid,
                "label": label,
                "total_return": perf.total_return,
                "cagr": perf.cagr,
                "volatility": perf.volatility,
                "sharpe": perf.sharpe,
                "max_drawdown": perf.max_drawdown,
                "is_default": cid == "full",
            }
        )
    return rows
