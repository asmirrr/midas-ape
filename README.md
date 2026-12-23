# Midas Ape

**Gold is the vault. Memes are the casino. Gold decides who gets in.**

[![Live dashboard](https://img.shields.io/badge/live-dashboard-c9f24b?style=flat-square)](https://asmirrr.github.io/midas-ape/)
[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)](midas_ape/)
[![Dependencies](https://img.shields.io/badge/dependencies-none-e8b44c?style=flat-square)](midas_ape/)
[![License](https://img.shields.io/badge/license-MIT-8b98a7?style=flat-square)](LICENSE)

**Midas Ape** is a small, slightly unhinged quant experiment for people who trade **XAUUSD** and **memecoins**. It rotates a long-only portfolio between spot gold and an equal-weight basket of <!-- coin-basket:start -->six memecoins (`DOGE`, `SHIB`, `PEPE`, `BONK`, `FLOKI`, `WIF`)<!-- coin-basket:end -->, one week at a time.

The house rule is the whole point: **memecoins only get capital when gold's <!-- house-lookback:start -->42-session<!-- house-lookback:end --> trend is also positive.** No gold confirmation, no ape risk.

It is built with the Python standard library only. It ships with a self-contained dashboard, a reproducible data snapshot, ten tests, and <!-- papers-count:start -->six research papers<!-- papers-count:end --> wired into the rules.

![Midas Ape dashboard hero](docs/screenshot-hero.webp)

## The idea in one table

<!-- regime-intro:start -->Midas Ape reads two 42-session trends at each close and sorts the week into one of four regimes:<!-- regime-intro:end -->

<!-- regimes:start -->
| Regime | Gold trend | Ape trend | What the portfolio does |
|---|---|---|---|
| **Midas Party** | Up | Up | 80% gold + 20% ape sleeve, volatility-scaled to a 20% annualized target |
| **Gold Vault** | Up | Down | Gold only, up to 100%, volatility-scaled |
| **Ape Mirage** | Down | Up | 100% cash. The apes are bouncing, but the gold gate is shut |
| **Bear Cave** | Down | Down | 100% cash. Nothing is invited |
<!-- regimes:end -->

Three refinements make it more than a crossover:

<!-- refinements:start -->
- **The Midas Filter.** The ape sleeve is never allowed on its own, even if the basket is ripping. Gold's trend is the bouncer.
- **The Froth Tax.** If the basket's 7-session return is more than 2 standard deviations above its prior 63-observation norm, the ape sleeve is halved. It is a crude, mechanical way to fade lottery-ticket behaviour.
- **Volatility targeting, not leverage.** The risk sleeve is scaled so its estimated 21-session portfolio volatility is 20% annualized. Scaling is capped at 100% exposure; anything left over sits in cash. Weights drift between weekly rebalances.
<!-- refinements:end -->

<!-- costs:start -->Costs are charged on every trade: **10 bps** on gold and **40 bps** on each memecoin.<!-- costs:end --> There are no shorts, no leverage, no derivatives and no magnifying glass on the survivorship problem (more on that below).

## Right now

<!-- right-now:start -->
Signals use the bundled snapshot, which ends **2026-12-22**. This is not a live trading feed. A scheduled GitHub Action refreshes the snapshot, rebuilds the dashboard and regenerates this section, the scorecard below and the snapshot table in `data/SOURCES.md` every Tuesday to Saturday at 06:17 UTC, after the daily UTC close. You can also start it by hand: open the **Actions** tab, pick **Refresh snapshot**, and press **Run workflow**. If the fetch fails, the job fails and nothing is committed, so the site keeps the last good snapshot.

| | |
|---|---|
| **Regime** | **Bear Cave** — "Nothing is invited." |
| **Midas Meter** | **27 / 100 — Vault mode** (gold gate: **shut**) |
| **Next target** | 0% gold · 0% apes · 100% cash |
| **Gold 42-session trend** | −10.2% |
| **Ape basket 42-session trend** | −32.2% |
| **Breadth** | 0 of 6 coins above their 42-session trend |
| **Froth gauge** | z = +1.02, off |
<!-- right-now:end -->

<!-- meter:start -->
The **Midas Meter** is a 0–100 permission gauge for ape risk: trend (35 points), breadth (25), calm (20) and sobriety (20 for not being frothy). When gold's gate is shut, the score is capped at 35. It is a dashboard toy, not a second trading signal.
<!-- meter:end -->

![Midas Ape current call and Midas Meter](docs/screenshot-call.webp)

## Scorecard

<!-- scorecard:start -->
Default run: **2024-06-14 → 2026-12-22**, 636 return sessions, net of costs, long only, no leverage.

| Portfolio | Total | CAGR | Volatility | Sharpe | Max drawdown | Calmar |
|---|---:|---:|---:|---:|---:|---:|
| **Midas Ape** | **+78.0%** | **25.7%** | **17.8%** | **1.37** | **−18.1%** | **1.42** |
| XAUUSD buy & hold | +55.1% | 19.0% | 23.7% | 0.85 | −33.9% | 0.56 |
| Static 80/20 (gold / apes) | +20.3% | 7.6% | 27.5% | 0.40 | −37.9% | 0.20 |
| Equal-weight memecoin basket | −84.0% | −51.6% | 94.3% | −0.31 | −92.2% | −0.56 |
| Gold timer only (no ape sleeve) | +61.7% | 21.0% | 16.3% | 1.25 | −19.5% | 1.07 |

Over the run, average weights were **54.0% gold, 4.3% apes and 41.6% cash**. The strategy rebalanced 133 times, turned over about **9.5× per year**, and paid **3.59% of starting capital** in costs (1.42% per year). The Froth Tax was active on 36 of 636 sessions.

Closing sessions spent in each regime: Midas Party 157 · Gold Vault 272 · Ape Mirage 90 · Bear Cave 118 (of 637 chart points).

### What the receipts say

- **Gold gate.** Letting apes in during Ape Mirage (when gold is falling but apes are rising) gives Sharpe **0.95** vs **1.37** and total return **+50.8%** vs **+78.0%** for the default rule.
- **Ape sleeve.** Removing it completely (gold timer only) gives Sharpe **1.25** and CAGR **21.0%**, vs **1.37** and **25.7%** for the default rule.
- **Froth Tax.** Turning it off gives Sharpe **1.36** vs **1.37** and total return **+76.7%** vs **+78.0%** for the default rule.
- **Volatility targeting.** With it off, CAGR is **28.0%** (vs **25.7%**), volatility **21.7%** (vs **17.8%**) and max drawdown **−20.6%** (vs **−18.1%**).
- **Lookback.** On a common window (2024-09-04 → 2026-12-22), Sharpe for 21 / 42 / 63 / 84 / 126 sessions is **1.32 / 1.33 / 1.01 / 1.26 / 0.83**. Gold buy-and-hold on that window has Sharpe 0.75.
- **Uncertainty.** A stationary block bootstrap (1,000 resamples, block length 10, seed 11) gives a 90% Sharpe interval of **0.51 to 2.34** and a CAGR interval of **7.7% to 48.7%**. A 2.5-year sample cannot settle an argument.
<!-- scorecard:end -->

## Research map

<!-- papers-heading:start -->Six papers shape the rules.<!-- papers-heading:end --> Each card in the dashboard and each entry in [research/papers.md](research/papers.md) says what the paper finds, how Midas Ape uses it, and where the stretch is.

| Paper | What it contributes to Midas Ape |
|---|---|
| **Moskowitz, Ooi & Pedersen (2012)**, *Time series momentum*, JFE | Time-series trend persistence across futures — the <!-- research-lookback:start -->42-session<!-- research-lookback:end --> trend on both legs. |
| **Liu & Tsyvinski (2021)**, *Risks and returns of cryptocurrency*, RFS | Crypto momentum and attention-linked predictors — the ape trend, breadth and Froth Tax. |
| **Jais & White (2026)**, *Community, attention, and feedback trading in cryptocurrency markets*, RIBAF | Memecoins as an attention-driven, feedback-trading segment with fat downside tails — why apes are not gold. |
| **Baur & McDermott (2010)**, *Is gold a safe haven?*, JBF | Gold as the defensive leg — and the motivation for using gold's trend as the gate. The gate itself is our hypothesis. |
| **Harvey et al. (2018)**, *The impact of volatility targeting*, JPM | Scaling risk toward a <!-- target-vol:start -->20% annualized volatility target<!-- target-vol:end --> with a leverage cap. |
| **Bali, Cakici & Whitelaw (2011)**, *Maxing out*, JFE | Lottery-like gains can mark crowded demand — the logic behind the Froth Tax. |

Full citations, DOIs and caveats: [research/papers.md](research/papers.md).

## Run it

Requirements: **Python 3.9+**, no third-party packages.

```bash
git clone https://github.com/asmirrr/midas-ape.git
cd midas-ape

# 1. Print the scorecard and the current call
python3 -m midas_ape backtest

# 2. Rebuild the dashboard (docs/index.html + docs/report.json)
python3 -m midas_ape report

# 3. Serve it locally at http://127.0.0.1:8000
python3 -m midas_ape serve

# 4. Refresh the market snapshot from the public endpoints
python3 scripts/fetch_data.py

# 5. Run the tests
python3 -m unittest discover -s tests -v
```

`docs/index.html` is a single self-contained file: CSS, JavaScript and the report JSON are inlined, and the only external asset is the hero image. You can open it directly without a server.

Useful flags on `backtest` and `report`: `--lookback 63`, `--no-froth`, `--open-gate` (lets apes trade in Ape Mirage), `--data path/to/your.csv`.

## Repo map

```text
midas_ape/            # engine, data loader, paper map, report builder, CLI
web/                  # dashboard template, styles and renderer source
scripts/fetch_data.py # rebuilds data/market_data.csv from public endpoints
.github/workflows/refresh.yml # scheduled and manual snapshot refresh
data/                 # bundled snapshot + source notes
research/papers.md    # annotated bibliography
tests/                # 10 unit tests, including a no-lookahead shock test
docs/                 # generated dashboard (also the GitHub Pages site)
README.md             # overview; "Right now" and scorecard are refreshed with the data
```

## Limits and honest caveats

This is a **research demo, not investment advice**. Past performance is not a forecast. The backtest has real weaknesses:

<!-- limits:start -->
- **Short sample.** One gold bull run and one sharp gold/ape drawdown. The bootstrap says the Sharpe estimate is very noisy.
- **Survivorship-only basket.** The six coins are liquid Binance pairs chosen with hindsight. Dead or delisted memecoins are not in the data, so the basket result is probably kind to memecoins, not harsh.
- **XAUUSD data seam.** Per xaus.com's documentation, daily history before 2026-11-23 comes from COMEX gold futures and from 2026-11-23 from its own 5-minute quotes. It is indicative mid-market data, not your broker's XAUUSD feed. See [data/SOURCES.md](data/SOURCES.md).
- **Alignment.** Dates are XAUUSD trading days. Memecoin closes are daily UTC candles, so a return between two gold sessions includes any weekend move.
- **Friction is simplified.** Fixed 10/40 bps costs, no funding, borrow, slippage beyond those costs, taxes or stablecoin depegs. Weekly close-to-close execution is assumed.
- **Researcher degrees of freedom.** Parameters were fixed in advance of the final report, but they were chosen by a human looking at the same data. The sensitivity and ablation tables exist so you can see how fragile each choice is. This is not a clean out-of-sample test.
- **Papers are borrowed mechanisms, not proofs.** Moskowitz et al. never traded memecoins; Baur & McDermott tested gold against equities; Bali et al. studied lottery stocks. The research map marks each stretch.
<!-- limits:end -->

## License

MIT © 2026 Muhammad Asmir Khan. See [LICENSE](LICENSE).
