# Research map

Midas Ape borrows mechanisms from six papers. None of them proves that a gold-gated memecoin sleeve earns a risk premium. The point is to make every rule traceable: each card in the dashboard says what the paper finds, how the project uses it, and where the stretch is.

| # | Paper | Rule it touches |
|---|---|---|
| 01 | Moskowitz, Ooi & Pedersen (2012) | 42-session trend on gold and the ape basket |
| 02 | Liu & Tsyvinski (2021) | Crypto momentum, attention and the Froth Tax |
| 03 | Jais & White (2026) | Why apes are a separate, tail-heavy regime |
| 04 | Baur & McDermott (2010) | Gold as the defensive leg and the gatekeeper |
| 05 | Harvey et al. (2018) | 20% volatility target, capped at 100% exposure |
| 06 | Bali, Cakici & Whitelaw (2011) | Froth Tax on lottery-like recent gains |

---

## 01 · Time series momentum

**Moskowitz, T. J., Ooi, Y. H., & Pedersen, L. H. (2012).** Time series momentum. *Journal of Financial Economics, 104*(2), 228–250.  
DOI: [10.1016/j.jfineco.2011.11.003](https://doi.org/10.1016/j.jfineco.2011.11.003)

**What it does.** Documents time-series momentum across 58 liquid futures markets: past 1–12 month returns predict future returns, with trend-following returns doing better in extreme market moves.

**How Midas Ape uses it.** The 42-session return on XAUUSD and on the equal-weight ape basket decides each regime. A positive trend is an "up" vote. We borrow the mechanism and a horizon from the one-to-twelve-month range; we do not import the paper's diversified 58-market portfolio or its risk-parity sizing.

**Where we stretch it.** The evidence is from traditional futures, not memecoins. Memecoin trends can reverse faster and are far more sensitive to attention shocks.

---

## 02 · Risks and returns of cryptocurrency

**Liu, Y., & Tsyvinski, A. (2021).** Risks and returns of cryptocurrency. *The Review of Financial Studies, 34*(6), 2689–2727.  
DOI: [10.1093/rfs/hhaa113](https://doi.org/10.1093/rfs/hhaa113)

**What it does.** Studies the return and risk structure of cryptocurrencies and finds that crypto returns are predicted by market, size and momentum factors, and are linked to investor attention.

**How Midas Ape uses it.** It motivates treating crypto with a trend rule and an attention-style heat proxy instead of a pure buy-and-hold allocation. The ape basket's 42-session trend, the breadth of coins above that trend, and the Froth Tax are deliberately simple versions of those ideas.

**Where we stretch it.** The paper looks at crypto broadly, mostly major coins. Memecoins are a small, extreme corner of that market; the paper does not validate a six-coin basket or a gold cross-asset gate.

---

## 03 · Community, attention, and feedback trading in cryptocurrency markets

**Jais, T., & White, R. (2026).** Community, attention, and feedback trading in cryptocurrency markets: Evidence from memecoins. *Research in International Business and Finance, 91*, 103619.  
DOI: [10.1016/j.ribaf.2026.103619](https://doi.org/10.1016/j.ribaf.2026.103619)

**What it does.** Examines memecoins as an attention-driven, community-driven and feedback-trading segment of crypto, with high downside tail risk.

**How Midas Ape uses it.** This is the main reason apes do not get the same treatment as gold. If memecoins are a separate attention-and-feedback regime rather than a small version of gold, then they deserve a separate regime switch, a small sleeve and a froth rule. The regime table does exactly that: apes only get a seat at the table when both trends are up, and never more than a minority of the risk sleeve.

**Where we stretch it.** It is a very recent paper and our sample overlaps its 2021–2026 window. It supports caution; it does not prescribe this specific 20% sleeve, 2σ froth threshold or weekly cadence.

---

## 04 · Is gold a safe haven?

**Baur, D. G., & McDermott, T. K. (2010).** Is gold a safe haven? International evidence. *Journal of Banking & Finance, 34*(8), 1886–1898.  
DOI: [10.1016/j.jbankfin.2009.12.008](https://doi.org/10.1016/j.jbankfin.2009.12.008)

**What it does.** Tests whether gold acts as a hedge or safe haven against equity market declines across countries and finds that its safe-haven property is regime-dependent and strongest in extreme downturns.

**How Midas Ape uses it.** It motivates gold as the defensive leg and the senior asset in the pair. Midas Ape goes one step further: gold's 42-session trend is used as the gate for memecoin risk. When gold is not confirming, the apes stay in cash. That gate is our hypothesis, not a result from this paper.

**Where we stretch it.** The safe-haven test is against equities, not memecoins, and gold has its own long drawdowns. In the bundled window, gold's buy-and-hold max drawdown was −33.9%.

---

## 05 · The impact of volatility targeting

**Harvey, C. R., Hoyle, E., Korgaonkar, R., Rattray, S., Sargaison, M., & Van Hemert, O. (2018).** The impact of volatility targeting. *The Journal of Portfolio Management, 45*(1), 14–33.  
DOI: [10.3905/jpm.2018.45.1.014](https://doi.org/10.3905/jpm.2018.45.1.014)

**What it does.** Evaluates volatility targeting across asset classes, documenting how scaling exposure toward a target volatility affects risk, drawdowns and returns, and cautions that the approach is not a free lunch.

**How Midas Ape uses it.** Each week, the base risk sleeve is scaled so that its estimated portfolio volatility, from 21-session realized volatilities and covariance, is 20% annualized. Scaling is capped at 1.0, so exposure never exceeds 100% and never uses leverage. Any fall in leverage is left in cash.

**Where we stretch it.** This is a simple long-only implementation with a 21-session window and one target, not the paper's full set of controls. In our ablation, turning the target off raised CAGR but also raised volatility and max drawdown.

---

## 06 · Maxing out: Stocks as lotteries

**Bali, T. G., Cakici, N., & Whitelaw, R. F. (2011).** Maxing out: Stocks as lotteries and the cross-section of expected returns. *Journal of Financial Economics, 99*(2), 427–446.  
DOI: [10.1016/j.jfineco.2010.08.014](https://doi.org/10.1016/j.jfineco.2010.08.014)

**What it does.** Shows that stocks with high recent maximum daily returns behave like lottery tickets and tend to have lower future expected returns, which is consistent with investors overpaying for skewness.

**How Midas Ape uses it.** The Froth Tax applies the logic to the ape basket: when the basket's 7-session return is more than 2 standard deviations above its previous 63-observation norm, the ape sleeve is halved. The idea is that a sudden vertical move may mark crowded, lottery-seeking demand rather than a better outlook.

**Where we stretch it.** The original result is about equities, not memecoins, and our signal uses a 7-session basket return z-score rather than maximum daily returns. In this sample the tax has only a small effect (Sharpe 1.38 with it, 1.36 without), so do not treat it as a proven edge.

---

## Reading the evidence

- The backtest is **in-sample in spirit**: the rules are simple and fixed for the report, but a human chose them after looking at the same data. The lookback sensitivity and ablation tables in the dashboard are there to make that visible.
- The 2024–2026 window contains one big gold uptrend and a sharp reversal, so regime-specific results are thin.
- These summaries are the project's reading of each paper. Read the papers themselves before treating any finding as settled.
- Nothing here is investment advice.
