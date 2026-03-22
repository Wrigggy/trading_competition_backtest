from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import pytest

from tc_backtest.data_loader import SymbolDataset
from tc_backtest.window_sweep import (
    StrategySpec,
    WindowResultRow,
    build_rolling_windows,
    _resolve_strategy_specs,
    resolve_common_range,
    slice_datasets,
    summarize_window_results,
)


def _dataset(symbol: str, start: datetime, values: list[int]) -> SymbolDataset:
    frame = pd.DataFrame(
        {
            "timestamp": [start + timedelta(minutes=value) for value in values],
            "open": [100.0] * len(values),
            "high": [101.0] * len(values),
            "low": [99.0] * len(values),
            "close": [100.0] * len(values),
            "volume": [10.0] * len(values),
        }
    )
    return SymbolDataset(symbol=symbol, path=Path(f"/tmp/{symbol}.parquet"), frame=frame)


def test_resolve_common_range_uses_latest_start_and_earliest_end():
    base = datetime(2026, 1, 1, 0, 0)
    datasets = {
        "BTC/USDT": _dataset("BTC/USDT", base, [0, 1, 2, 3]),
        "ETH/USDT": _dataset("ETH/USDT", base + timedelta(minutes=1), [0, 1, 2]),
    }

    common_start, common_end = resolve_common_range(datasets)

    assert common_start == datetime(2026, 1, 1, 0, 1)
    assert common_end == datetime(2026, 1, 1, 0, 3)


def test_build_rolling_windows_are_non_overlapping_and_complete():
    common_start = datetime(2026, 1, 1, 0, 0)
    common_end = datetime(2026, 4, 1, 0, 0)
    windows = build_rolling_windows(
        common_start,
        common_end,
        timedelta(minutes=1),
        lookback_days=90,
        window_days=10,
    )

    assert len(windows) == 9
    assert windows[0].index == 1
    assert windows[-1].index == 9
    assert windows[0].end_exclusive == windows[1].start
    assert windows[-1].end_exclusive - windows[0].start == timedelta(days=90)


def test_slice_datasets_respects_end_exclusive_boundary():
    base = datetime(2026, 1, 1, 0, 0)
    datasets = {
        "BTC/USDT": _dataset("BTC/USDT", base, [0, 1, 2, 3]),
    }

    sliced = slice_datasets(
        datasets,
        start=datetime(2026, 1, 1, 0, 1),
        end_exclusive=datetime(2026, 1, 1, 0, 3),
    )

    timestamps = list(sliced["BTC/USDT"].frame["timestamp"])
    assert timestamps == [datetime(2026, 1, 1, 0, 1), datetime(2026, 1, 1, 0, 2)]


def test_summarize_window_results_counts_target_hits():
    rows = [
        WindowResultRow(
            strategy_name="conservative",
            strategy_profile="capital_preservation_v1",
            run_id="a",
            window_index=1,
            window_start=datetime(2026, 1, 1),
            window_end=datetime(2026, 1, 10),
            total_return_pct=3.2,
            max_drawdown_pct=1.0,
            sharpe_ratio=1.0,
            sortino_ratio=1.1,
            calmar_ratio=1.2,
            trade_count=10,
            win_rate=0.5,
            avg_trade_return_pct=0.2,
            profit_factor=1.1,
        ),
        WindowResultRow(
            strategy_name="conservative",
            strategy_profile="capital_preservation_v1",
            run_id="b",
            window_index=2,
            window_start=datetime(2026, 1, 11),
            window_end=datetime(2026, 1, 20),
            total_return_pct=-0.5,
            max_drawdown_pct=1.5,
            sharpe_ratio=-0.2,
            sortino_ratio=-0.3,
            calmar_ratio=-0.4,
            trade_count=8,
            win_rate=0.4,
            avg_trade_return_pct=-0.1,
            profit_factor=0.9,
        ),
        WindowResultRow(
            strategy_name="normal",
            strategy_profile="regime_trend_v1",
            run_id="c",
            window_index=1,
            window_start=datetime(2026, 1, 1),
            window_end=datetime(2026, 1, 10),
            total_return_pct=5.4,
            max_drawdown_pct=3.0,
            sharpe_ratio=1.4,
            sortino_ratio=1.5,
            calmar_ratio=1.6,
            trade_count=25,
            win_rate=0.52,
            avg_trade_return_pct=0.3,
            profit_factor=1.2,
        ),
    ]

    summaries = summarize_window_results(rows)
    conservative = next(row for row in summaries if row.strategy_name == "conservative")
    normal = next(row for row in summaries if row.strategy_name == "normal")

    assert conservative.window_count == 2
    assert conservative.target_hit_ge_3pct == 1
    assert conservative.target_hit_ge_5pct == 0
    assert conservative.target_hit_band_3_to_5_pct == 1
    assert normal.target_hit_ge_5pct == 1


def test_default_strategy_specs_include_new_t_profile():
    strategies = _resolve_strategy_specs(include_lstm=False, lstm_model_path=None)
    names = {strategy.name for strategy in strategies}
    profiles = {strategy.profile for strategy in strategies}

    assert "trend_pullback_t" in names
    assert "trend_pullback_t_v1" in profiles
