"""Market data loading and simple return/index helpers."""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path

from .config import ASSETS, COINS, GOLD

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA_PATH = ROOT / "data" / "market_data.csv"


@dataclass(frozen=True)
class MarketData:
    dates: list[str]
    prices: dict[str, list[float]]
    returns: dict[str, list[float]]
    asset_index: dict[str, list[float]]
    basket_returns: list[float]
    basket_index: list[float]

    @property
    def n(self) -> int:
        return len(self.dates)


def _validate(dates: list[str], prices: dict[str, list[float]]) -> None:
    if len(dates) < 120:
        raise ValueError(f"Need at least 120 common dates, got {len(dates)}")
    if dates != sorted(set(dates)):
        raise ValueError("Dates must be strictly increasing and unique")
    for asset in ASSETS:
        values = prices[asset]
        if len(values) != len(dates):
            raise ValueError(f"{asset} has {len(values)} prices for {len(dates)} dates")
        if any((not math.isfinite(v)) or v <= 0 for v in values):
            raise ValueError(f"{asset} contains a non-positive or non-finite price")


def load_market_data(path: str | Path | None = None) -> MarketData:
    """Load the aligned market snapshot and build gross return indices."""
    csv_path = Path(path) if path is not None else DEFAULT_DATA_PATH
    with csv_path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError(f"No rows in {csv_path}")
    required = {"date", *ASSETS}
    missing = required.difference(rows[0])
    if missing:
        raise ValueError(f"Missing columns in {csv_path}: {sorted(missing)}")

    dates = [row["date"] for row in rows]
    prices = {asset: [float(row[asset]) for row in rows] for asset in ASSETS}
    _validate(dates, prices)

    asset_returns: dict[str, list[float]] = {}
    asset_index: dict[str, list[float]] = {}
    for asset in ASSETS:
        series = prices[asset]
        rets = [0.0] + [series[i] / series[i - 1] - 1.0 for i in range(1, len(series))]
        index = [1.0]
        for value in rets[1:]:
            index.append(index[-1] * (1.0 + value))
        asset_returns[asset] = rets
        asset_index[asset] = index

    # The signal basket is a frictionless, equal-weight, daily-rebalanced index.
    # Actual portfolio returns are simulated coin by coin in the engine, with costs.
    basket_returns = [0.0] + [
        sum(asset_returns[coin][i] for coin in COINS) / len(COINS)
        for i in range(1, len(dates))
    ]
    basket_index = [1.0]
    for value in basket_returns[1:]:
        basket_index.append(basket_index[-1] * (1.0 + value))

    return MarketData(
        dates=dates,
        prices=prices,
        returns=asset_returns,
        asset_index=asset_index,
        basket_returns=basket_returns,
        basket_index=basket_index,
    )
