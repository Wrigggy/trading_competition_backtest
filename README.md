# Trading Competition Backtest

This directory contains a historical backtest harness for the live strategy in
[`/Users/kevinwu/Coding/trading_competition`](/Users/kevinwu/Coding/trading_competition).

The design goal is simple:

- keep the strategy source of truth inside `trading_competition`
- keep historical data loading, batch orchestration, and reporting here
- avoid copying factor, sizing, and risk logic into a second codebase

## Data Source

The default loader reads OHLCV parquet files from:

`/Users/kevinwu/Coding/data_pipeline/output/data`

Expected schema per file:

- `timestamp`
- `open`
- `high`
- `low`
- `close`
- `volume`
- optional `symbol`

File naming convention:

- `BTC_USDT.parquet` -> `BTC/USDT`
- `ETH_USDT.parquet` -> `ETH/USDT`

## How It Works

The backtest app bootstraps the sibling `trading_competition` repository onto
`sys.path`, then imports and reuses:

- feature extraction
- factor engine
- strategy logic
- risk shield
- resamplers
- simulated execution assumptions

This keeps live and backtest behavior aligned.

## Quick Start

Run with the existing `trading_competition` virtual environment:

```bash
cd /Users/kevinwu/Coding/trading_competition_backtest
../trading_competition/.venv/bin/python3 run_backtest.py \
  --profile capital_preservation_v1 \
  --start 2026-02-01 \
  --end 2026-03-17 \
  --symbols BTC/USDT ETH/USDT SOL/USDT XRP/USDT DOGE/USDT BNB/USDT LINK/USDT ADA/USDT AVAX/USDT LTC/USDT DOT/USDT UNI/USDT
```

Results are written under:

`/Users/kevinwu/Coding/trading_competition_backtest/artifacts/runs`

Each run emits:

- `summary.json`
- `equity_curve.csv`
- `closed_trades.csv`

## Rolling 90-Day Comparison

To compare strategies over the last 90 days in non-overlapping 10-day windows:

```bash
cd /Users/kevinwu/Coding/trading_competition_backtest
../trading_competition/.venv/bin/python3 run_window_sweep.py \
  --lookback-days 90 \
  --window-days 10 \
  --symbols BTC/USDT ETH/USDT SOL/USDT XRP/USDT DOGE/USDT BNB/USDT LINK/USDT ADA/USDT AVAX/USDT LTC/USDT DOT/USDT UNI/USDT \
  --name liquid_core_90d
```

This produces:

- `manifest.json`
- `window_results.csv`
- `strategy_summary.csv`
- per-window run directories under `artifacts/window_sweeps/<sweep_id>/runs`

`--include-lstm` is supported, but it requires a real trained artifact via
`--lstm-model-path`. If no checkpoint exists, the LSTM strategy should be
treated as unavailable instead of letting the runtime fall back to rule-based.

## Notes

- The first version uses OHLCV-only historical data. Missing supplementary
  microstructure inputs are left neutral.
- Daily resets are based on simulated candle timestamps, not wall clock time.
- Order fills and limit-order timeouts also use simulated time, so backtest
  timing is closer to the paper/live execution model than a naive replay loop.
