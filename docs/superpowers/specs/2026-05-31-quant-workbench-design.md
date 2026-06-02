# Quant Workbench Design

## 1. Goal

Build a local Python quant workbench for learning-validation first, then benchmark outperformance. The first version focuses on A-share daily signals, a full-A filtered universe, AI report factors as the main signal, classic factors as enhancement, hard risk vetoes, and a paper portfolio ledger with 500,000 RMB initial capital.

The system does not connect to a live broker in v1. QMT, EMT, Hong Kong Stock Connect, and broker simulation are reserved for later integration.

## 2. Confirmed Scope

- Mode: C, learning validation first.
- Market: A-share first, reserve Hong Kong Stock Connect interfaces.
- Universe: full A-share universe after filters.
- Frequency: daily signal, next-session execution.
- Benchmark: CSI All Share / 中证全指.
- Portfolio size: 30-50 names, target 40.
- Turnover limit: loose, replace at most 20%-30% of portfolio value per day.
- AI report schedule: after-close main report plus pre-market supplemental update.
- Pre-market update: may replace 1-3 names only.
- Trading integration: paper portfolio ledger only.
- Model design: provider-agnostic LLM adapter, not bound to one model vendor.
- TradingAgents usage: reference architecture and optional future provider, not the core trading engine.

## 3. Success Criteria

Primary success means the workflow is correct, reproducible, and explainable:

- Data can be fetched or loaded through replaceable providers.
- Universe filtering is explicit and auditable.
- Candidate generation is reproducible.
- AI reports are structured, cached, and tied to input evidence.
- Backtest avoids obvious future leakage.
- Costs, slippage, turnover, suspensions, and limit-up/limit-down constraints are modeled.
- Daily reports explain buys, sells, holds, vetoes, and performance.

Secondary success means the strategy can pursue explainable excess return against 中证全指:

- Net return is reported after costs.
- Excess return, drawdown, turnover, and cost drag are visible.
- Attribution distinguishes AI report score, classic factor score, liquidity adjustment, and risk veto effects.

## 4. Architecture

Use a modular local workbench:

```text
quant_workbench/
  data/          data provider adapters and cache
  universe/      full-A filters and tradability checks
  candidates/    mixed candidate pool construction
  factors/       classic factors, heat prescreen, composite scores
  ai/            LLM adapter, AI report schema, report engine
  risk/          hard vetoes and risk penalties
  portfolio/     portfolio construction and paper broker ledger
  backtest/      daily backtest loop, cost model, performance metrics
  reports/       after-close and pre-market reports
  config/        strategy, data, model, and cost parameters
```

The strategy pipeline is:

```text
data providers
  -> full-A filtered universe
  -> mixed candidate pool
  -> cheap prescreen
  -> LLM AI reports for top 30-50 candidates
  -> AI report main score
  -> classic factor enhancement
  -> risk veto
  -> 30-50 name portfolio
  -> paper broker execution
  -> reports and performance records
```

## 5. Data Providers

Define a common `DataProvider` interface so data sources can be replaced:

```text
DataProvider
  - TushareProvider
  - AkShareProvider
  - LocalCsvProvider
  - MockProvider
  - reserved: QMTProvider
  - reserved: HKConnectProvider
```

First-version intended usage:

- Tushare: stock basics, daily bars, adjustment factors, financial indicators, index data.
- AkShare: supplemental market data, concept boards, limit-up reasons, Dragon-Tiger list, market heat data where available.
- LocalCsv: manually imported or cached announcements, news, and heat inputs.
- MockProvider: tests and examples without network credentials.

## 6. Universe Filters

Start from all A shares, then exclude:

- ST, *ST, delisting arrangement names.
- Beijing Stock Exchange names in v1.
- Suspended stocks.
- Stocks listed for fewer than 120 trading days.
- Stocks with very low recent liquidity, based on 20-day average traded value.
- Stocks with abnormal or severely missing data.
- Stocks that cannot be traded because of limit-up or limit-down constraints at execution time.

Science and Technology Innovation Board and ChiNext can be included in backtests, but live execution later must check account permissions.

## 7. Mixed Candidate Pool

Build a candidate pool from three sources:

```text
candidate_pool =
  classic_factor_top_150
  + heat_sentiment_top_150
  + current_holdings
```

After de-duplication, the pool should usually contain about 200-350 names. A cheap prescreen then selects the top 30-50 stocks for LLM-based AI reports.

Candidate pool membership is not a buy signal. It only means the stock deserves deeper evaluation.

## 8. AI Report Factor

AI reports are the strategy's main signal. They must be structured, cached, and reproducible enough for backtesting.

Core interface:

```text
AIReportEngine.generate(stock_context) -> AIReport
```

`stock_context` should include:

- Stock basics.
- Recent price, turnover, traded value, volatility, and volume changes.
- Industry and concept tags.
- Recent announcements or announcement summaries.
- Recent news titles or summaries.
- Board and concept heat.
- Limit-up or abnormal-move reason.
- Dragon-Tiger list or fund-flow summary where available.
- Classic factor summary.
- Current holding status.

AI output JSON:

```json
{
  "ticker": "000001.SZ",
  "as_of_date": "2026-05-31",
  "sentiment_heat_score": 0,
  "fact_confirmation_score": 0,
  "catalyst_score": 0,
  "risk_event_score": 0,
  "bull_bear_balance_score": 0,
  "confidence": 0.0,
  "stage": "watch",
  "decision_hint": "hold",
  "key_reasons": [],
  "risk_flags": [],
  "evidence": []
}
```

Score meanings:

- `sentiment_heat_score`: market attention, theme strength, abnormal turnover, discussion heat.
- `fact_confirmation_score`: whether announcements, news, orders, earnings, or policies confirm the theme.
- `catalyst_score`: strength and freshness of clear catalysts.
- `risk_event_score`: negative-event strength; higher is worse.
- `bull_bear_balance_score`: relative strength of bullish versus bearish arguments.
- `confidence`: input quality and model confidence.
- `stage`: one of `watch`, `start`, `accelerate`, `divergence`, or `fade`.
- `decision_hint`: one of `buy`, `hold`, `reduce`, or `avoid`.

AI report score:

```text
ai_report_score =
  0.40 * sentiment_heat_score
  + 0.25 * fact_confirmation_score
  + 0.20 * catalyst_score
  + 0.15 * bull_bear_balance_score
  - 0.50 * risk_event_score
```

Cache every model call with:

```text
ticker + as_of_date + input_hash + provider + model + report_json
```

If model output is invalid, retry once. If it still fails, use a low-confidence fallback result rather than crashing the run.

## 9. LLM Adapter

Use a provider-agnostic adapter:

```text
LLMProvider
  - OpenAIProvider
  - DeepSeekProvider
  - QwenProvider
  - LocalProvider
  - MockProvider
```

The strategy layer should only call:

```text
generate_ai_report(stock_context) -> structured_report
```

The strategy layer must not depend on a specific model vendor, endpoint, or model name.

## 10. Classic Factor Enhancement

Classic factors are not the main signal in v1. They enhance and sanity-check AI-driven ranking.

Initial factor groups:

- Momentum and reversal.
- Valuation.
- Quality.
- Growth.
- Volatility.
- Liquidity and turnover.

Classic factors are used to:

- Build part of the mixed candidate pool.
- Improve final ranking.
- Detect AI recommendations that conflict with poor liquidity or weak market behavior.

## 11. Final Score

Use AI reports as the main score, with classic factors and tradability as enhancements:

```text
final_score =
  0.65 * ai_report_score
  + 0.25 * classic_factor_score
  + 0.10 * liquidity_tradeability_score
```

Risk vetoes are applied before buy decisions. A vetoed stock cannot enter new buy orders regardless of final score.

## 12. Risk Vetoes

Hard veto conditions:

- ST, *ST, or delisting arrangement.
- Suspended.
- Listed for fewer than 120 trading days.
- Severe negative announcement.
- Regulatory investigation, penalty, fraud risk, or major exchange inquiry risk.
- Very low 20-day average traded value.
- Limit-up prevents buy execution.
- Severe missing or inconsistent data.

Sell or reduce conditions:

- AI score falls below holding threshold.
- `risk_event_score` rises sharply.
- `stage` changes from `accelerate` to `divergence` or `fade`.
- Risk stop is triggered.
- A higher-score replacement exists and turnover limit allows replacement.

## 13. Portfolio Construction

Default portfolio rules:

- Initial capital: 500,000 RMB.
- Target holding count: 40 names.
- Allowed holding range: 30-50 names.
- Default weighting: equal weight.
- Single-stock weight: about 2%-3.5%.
- Daily turnover limit: at most 20%-30% of portfolio value.
- Industry and concept concentration: warn in v1; hard optimization can be added later.
- Pre-market supplement: can replace 1-3 names, with explicit reasons.

## 14. Paper Broker

Use a paper ledger instead of live trading:

```text
PaperBroker
  - cash
  - positions
  - orders
  - trades
  - daily_nav
  - realized_pnl
  - unrealized_pnl
  - turnover
  - cost_breakdown
```

Execution assumptions:

- Signals are generated after close.
- Orders are executed on the next trading session.
- Buy price: next open plus slippage.
- Sell price: next open minus slippage.
- Limit-up stocks cannot be bought.
- Limit-down stocks cannot be sold.
- Suspended stocks cannot be traded.
- Costs include commission, stamp duty, transfer fee, and slippage.

## 15. Reports

After-close main report:

- Market overview versus 中证全指.
- Universe and candidate pool changes.
- AI score leaders and laggards.
- Buy, sell, hold, and veto lists.
- Key evidence for AI-selected stocks.
- Gross return, net return, cost drag, turnover, and drawdown.
- Strategy NAV versus 中证全指.
- Risks and next-session watch points.

Pre-market supplement:

- Overnight announcements, policy, global market, and major news changes.
- Risk events affecting current holdings or planned buys.
- Allowed replacement list, maximum 1-3 names.
- Reasons for each replacement.

## 16. TradingAgents Positioning

TradingAgents is useful as a reference for multi-role AI analysis and may be wrapped later as `TradingAgentsProvider`.

It should not be the v1 trading engine because:

- Its default examples and assumptions are more US-market oriented.
- A-share strategy needs announcements, exchange inquiries, limit-up reasons, Dragon-Tiger list, concept heat, and policy-event handling.
- LLM decisions must be converted into fixed JSON scores before they can be backtested.

The v1 workbench implements a lighter and more controlled AI report engine first.

## 17. Out of Scope for V1

- Live broker trading.
- QMT or EMT order execution.
- Hong Kong Stock Connect execution.
- Intraday, minute, tick, or high-frequency trading.
- Full-market LLM analysis for all A-share stocks.
- Complex portfolio optimization.
- Fully automated web scraping of every news and social platform.

## 18. Open Implementation Notes

The implementation should start with mock and local data paths so tests can run without real credentials. Real Tushare, AkShare, and LLM integrations should be added behind adapters after the core pipeline, scoring, paper broker, and reports are testable.

The first implementation plan should prioritize:

1. Config and data models.
2. Mock data provider.
3. Universe filters.
4. Candidate pool generation.
5. AI report schema and mock LLM provider.
6. Classic factor implementations with real formulas for daily bars.
7. Risk veto engine.
8. Portfolio construction.
9. Paper broker.
10. Backtest loop.
11. Reports.
12. Real provider adapters.
