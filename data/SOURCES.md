# Data sources and caveats

The repository ships a frozen snapshot in [`market_data.csv`](market_data.csv) so the reported numbers can be reproduced without hitting a network. A fresh fetch will differ as markets print new bars and providers revise history.

## Snapshot

<!-- snapshot:start -->
| | |
|---|---|
| File | `data/market_data.csv` |
| Rows | 706 (excluding the header) |
| First date | 2024-03-05 |
| Last date | 2026-12-21 |
| Fetched | 2026-12-22 UTC |
| Columns | `date, xauusd, doge, shib, pepe, bonk, floki, wif` |
| Dates | XAUUSD trading days (inner join with all 6 memecoin series) |
| Backtest window | first return 2024-06-14, last 2026-12-21 (635 sessions) |
<!-- snapshot:end -->

The data-driven blocks in this file are regenerated whenever `python3 -m midas_ape report` runs. The fetch date is the UTC date written to `data/fetch_meta.json` by the fetcher.

<!-- warmup:start -->
The first 70 closes are used to warm up the 42-session trend, 21-session volatility and 63-observation froth window, so the first signal is dated 2024-06-13 and the first return is 2024-06-14.
<!-- warmup:end -->

## XAUUSD

<!-- xauusd:start -->
- **Endpoint:** `GET https://xaus.com/api/v1/history` (public, no API key).
- **What it returns:** daily closes for XAUUSD over roughly five years, described by xaus.com as indicative mid-market data.
- **How the fetcher uses it:** keeps completed UTC sessions only (drops the current UTC day), and requires at least 500 closes.
- **Instrument seam:** per xaus.com's history documentation at fetch time, candles before **2026-11-23** are built from COMEX gold futures, and candles from **2026-11-23** onward are built from xaus.com's own 5-minute price archive. This is a source change inside the sample and can affect levels, volatility and the 42-session trend around the seam.
- **Rate limit:** xaus.com lists 20 requests per minute for history. The fetcher makes one request for XAUUSD, so this is not a constraint.
<!-- xauusd:end -->

## Memecoins

<!-- memecoins:start -->
- **Endpoint:** `GET https://data-api.binance.vision/api/v3/klines` (Binance Vision public market data, no API key).
- **Pairs:** `DOGEUSDT`, `SHIBUSDT`, `PEPEUSDT`, `BONKUSDT`, `FLOKIUSDT`, `WIFUSDT`.
- **What it returns:** daily UTC candles. The fetcher uses the close (field 5 of each kline) and pages through results 1,000 candles at a time.
- **Completed sessions only:** the current UTC day is dropped.
- **Basket construction:** the 6 coins are equal-weighted and rebalanced inside the basket daily using each coin's own close-to-close return. The engine then holds the basket with drifting weights between weekly strategy rebalances.
<!-- memecoins:end -->

## Alignment

<!-- alignment:start -->
The snapshot is an **inner join**: a date survives only if XAUUSD and all 6 memecoins have a completed daily close on it. That leaves 706 common dates.
<!-- alignment:end -->

Because XAUUSD trades Monday–Friday while crypto trades every day, a memecoin return between two XAUUSD dates includes any weekend move. The backtest is therefore a gold-session-first view of a 24/7 asset class. In live trading you would have to decide what to do with weekend memecoin exposure and mark-to-market moves.

## Reproduce the snapshot

```bash
python3 scripts/fetch_data.py
```

This overwrites `data/market_data.csv` with the latest completed sessions. It needs internet access and the standard library only. The dashboard timestamp is regenerated whenever you run `python3 -m midas_ape report`.

The fetcher fails with an error instead of writing a broken file when an endpoint returns an unexpected payload, the history is too short, the newest completed session is more than 7 days old, or the result is older or shorter than the snapshot already on disk.

## Automated refresh

The GitHub Action in [`.github/workflows/refresh.yml`](../.github/workflows/refresh.yml) keeps the snapshot and dashboard current:

- **Schedule:** Tuesday to Saturday at 06:17 UTC, after the daily UTC close.
- **Manual run:** Actions tab → **Refresh snapshot** → **Run workflow**.
- **Steps:** run `python3 scripts/fetch_data.py` (this also records the UTC fetch date in `data/fetch_meta.json`), run `python3 -m midas_ape report` (this rebuilds `docs/`, refreshes the "Right now" and scorecard blocks in `README.md`, and regenerates the data-driven sections of `data/SOURCES.md`), then commit `data/market_data.csv`, `data/fetch_meta.json`, `data/SOURCES.md`, `docs/` and `README.md` to `main` if anything changed.
- **Failure:** the job fails and writes a failure summary. Nothing is committed, so the live site keeps the last good snapshot.

## Known limitations

<!-- limits:start -->
- **Survivorship in the basket.** The 6 coins are liquid Binance pairs chosen with hindsight. Memecoins that collapsed, delisted or never reached Binance are absent. The −84.5% basket return is therefore likely optimistic for memecoins, not pessimistic.
- **XAUUSD proxy risk.** xaus.com's indicative mid-market series is not the same as a broker's XAUUSD CFD or spot feed. Spreads, rollover, contract specifications and session boundaries differ. The COMEX-to-first-party seam on 2026-11-23 is a real discontinuity in the source, not a market event.
- **Stablecoin and exchange risk.** Memecoin prices are quoted in USDT on Binance. A USDT depeg, exchange outage, delisting or withdrawal freeze is not modelled.
- **Cost model.** The engine charges fixed costs of 10 bps on gold and 40 bps on each memecoin whenever a weekly rebalance trades. It does not model funding, borrow, spread widening, market impact, taxes, or slippage beyond those fixed rates.
- **Execution timing.** Signals use a completed close and the target applies from the next session. Weekly rebalances happen at the last common trading day of an ISO week.
- **Short history.** 706 rows cover one gold bull run and its recent reversal. Statistical uncertainty is large; see the block-bootstrap interval in the dashboard.
- **No adjustment for papers.** The research notes describe findings; they are not re-estimated here. Check the original papers and each provider's terms before relying on or redistributing the data.
<!-- limits:end -->
