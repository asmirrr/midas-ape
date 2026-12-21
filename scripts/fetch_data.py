#!/usr/bin/env python3
"""Fetch the Midas Ape market snapshot (no API key required).

Sources
-------
XAUUSD : xaus.com public daily history (indicative mid-market data).
Memes  : Binance public market-data endpoint (Binance Vision), daily UTC candles.

Only the Python standard library is used. Run from the repository root:

    python3 scripts/fetch_data.py

The output is data/market_data.csv. Dates are the XAUUSD trading days. Each
memecoin return between two XAUUSD dates therefore includes any weekend move.
"""
from __future__ import annotations

import csv
import json
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "market_data.csv"
META = ROOT / "data" / "fetch_meta.json"
MAX_STALE_DAYS = 7  # covers weekends and short market holidays

XAU_URL = "https://xaus.com/api/v1/history"
BINANCE_URL = "https://data-api.binance.vision/api/v3/klines"
START_MS = int(datetime(2024, 3, 1, tzinfo=timezone.utc).timestamp() * 1000)
COINS = {
    "doge": "DOGEUSDT",
    "shib": "SHIBUSDT",
    "pepe": "PEPEUSDT",
    "bonk": "BONKUSDT",
    "floki": "FLOKIUSDT",
    "wif": "WIFUSDT",
}
UA = {"User-Agent": "midas-ape/1.0 (research demo)"}


def get_json(url: str, params: dict | None = None) -> object:
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=45) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_xau(today: str) -> dict[str, float]:
    payload = get_json(XAU_URL)
    if not isinstance(payload, dict) or payload.get("symbol") != "XAUUSD":
        raise RuntimeError(f"Unexpected XAUUSD response: {str(payload)[:200]}")
    closes: dict[str, float] = {}
    for point in payload["points"]:
        day, close = point.get("d"), point.get("c")
        # Drop the live, incomplete UTC day so every bar is a completed session.
        if day and close is not None and day < today:
            closes[day] = float(close)
    if len(closes) < 500:
        raise RuntimeError(f"XAUUSD history is too short ({len(closes)} rows)")
    return closes


def fetch_coin(symbol: str, today: str) -> dict[str, float]:
    end_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    start_ms = START_MS
    closes: dict[str, float] = {}
    while start_ms < end_ms:
        batch = get_json(
            BINANCE_URL,
            {
                "symbol": symbol,
                "interval": "1d",
                "startTime": start_ms,
                "endTime": end_ms,
                "limit": 1000,
            },
        )
        if not isinstance(batch, list):
            raise RuntimeError(f"Unexpected {symbol} response: {str(batch)[:200]}")
        if not batch:
            break
        for row in batch:
            day = datetime.fromtimestamp(row[0] / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
            if day < today:
                closes[day] = float(row[4])
        last_open = batch[-1][0]
        next_start = last_open + 86_400_000
        if next_start <= start_ms:
            break
        start_ms = next_start
        if len(batch) < 1000:
            break
        time.sleep(0.12)  # stay well inside the public rate limit
    if not closes:
        raise RuntimeError(f"No candles returned for {symbol}")
    return closes


def _existing_dates() -> list[str]:
    if not OUT.exists():
        return []
    with OUT.open(newline="", encoding="utf-8") as handle:
        return [row["date"] for row in csv.DictReader(handle) if row.get("date")]


def check_freshness(dates: list[str], today: str) -> None:
    """Fail loudly when upstream data is stale or worse than the file on disk."""
    age = (date.fromisoformat(today) - date.fromisoformat(dates[-1])).days
    if age > MAX_STALE_DAYS:
        raise RuntimeError(
            f"Latest completed session is {dates[-1]} ({age} days before {today}); upstream data looks stale"
        )
    old = _existing_dates()
    if old and dates[-1] < max(old):
        raise RuntimeError(f"Fetched data ends {dates[-1]}, older than the existing snapshot ({max(old)})")
    if old and len(dates) < len(old):
        raise RuntimeError(f"Fetched {len(dates)} rows, fewer than the existing snapshot ({len(old)} rows)")


def main() -> None:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    print(f"Fetching XAUUSD daily history (completed sessions before {today})...")
    xau = fetch_xau(today)
    coins: dict[str, dict[str, float]] = {}
    for name, symbol in COINS.items():
        print(f"Fetching {name.upper()} ({symbol})...")
        coins[name] = fetch_coin(symbol, today)
        time.sleep(0.12)

    dates = sorted(set(xau).intersection(*(set(series) for series in coins.values())))
    if len(dates) < 300:
        raise RuntimeError(f"Only {len(dates)} common dates after alignment")
    check_freshness(dates, today)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = OUT.with_suffix(".csv.tmp")
    with tmp.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["date", "xauusd", *COINS])
        for day in dates:
            writer.writerow([day, f"{xau[day]:.2f}", *(f"{coins[n][day]:.12g}" for n in COINS)])
    meta_tmp = META.with_suffix(".json.tmp")
    meta_tmp.write_text(json.dumps({"fetched_date": today}, indent=2) + "\n", encoding="utf-8")
    tmp.replace(OUT)
    meta_tmp.replace(META)

    print(f"Wrote {OUT.relative_to(ROOT)}: {len(dates)} rows, {dates[0]} to {dates[-1]}")


if __name__ == "__main__":
    main()
