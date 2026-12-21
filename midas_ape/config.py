"""Default strategy parameters. They are fixed in advance, not optimized."""
from __future__ import annotations

from dataclasses import asdict, dataclass

GOLD = "xauusd"
COINS = ("doge", "shib", "pepe", "bonk", "floki", "wif")
ASSETS = (GOLD, *COINS)
TRADING_DAYS = 252


@dataclass(frozen=True)
class Params:
    """Midas Ape configuration.

    The defaults use simple, round numbers. The sensitivity table in the
    report shows how the result changes when the lookback and risk settings
    move, so nobody has to trust a single magic parameter set.
    """

    trend_lookback: int = 42
    vol_lookback: int = 21
    target_vol: float | None = 0.20
    ape_sleeve: float = 0.20
    froth_lookback: int = 7
    froth_window: int = 63
    froth_z: float = 2.0
    froth_tax: float = 0.50
    cost_gold: float = 0.0010
    cost_ape: float = 0.0040
    use_froth: bool = True
    invest_in_ape_mirage: bool = False
    rebalance: str = "weekly"

    @property
    def warmup(self) -> int:
        """Number of closes needed before the first signal is valid."""
        return max(
            self.trend_lookback,
            self.vol_lookback + 1,
            self.froth_lookback + self.froth_window,
        )

    @property
    def cost_rates(self) -> list[float]:
        return [self.cost_gold] + [self.cost_ape] * len(COINS)

    def to_dict(self) -> dict:
        return asdict(self)
