from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
import pytest

from tc_backtest.config import DEFAULT_CONFIG_PATH, build_runtime_config
from tc_backtest.data_loader import load_datasets, parquet_name_for_symbol
from tc_backtest.runner import BacktestRunner
from tc_backtest.simulated_risk import BacktestRiskShield

from tc_backtest.bootstrap import bootstrap_trading_competition_root

bootstrap_trading_competition_root()

from core.models import Order, OrderType, Side
from risk.tracker import PortfolioTracker


def _write_trend_parquet(
    tmp_path,
    symbol: str,
    *,
    start_price: float,
    drift: float,
    n: int = 120,
) -> None:
    base = datetime(2026, 1, 1, 0, 0)
    closes = [start_price + drift * i for i in range(n)]
    frame = pd.DataFrame(
        {
            "timestamp": [base + timedelta(minutes=i) for i in range(n)],
            "open": closes,
            "high": [value + 0.6 for value in closes],
            "low": [value - 0.4 for value in closes],
            "close": closes,
            "volume": [50.0 + i for i in range(n)],
        }
    )
    frame.to_parquet(tmp_path / parquet_name_for_symbol(symbol), index=False)


@pytest.mark.asyncio
async def test_backtest_runner_writes_artifacts(tmp_path):
    _write_trend_parquet(tmp_path, "BTC/USDT", start_price=100.0, drift=0.4)
    _write_trend_parquet(tmp_path, "ETH/USDT", start_price=200.0, drift=0.7)

    config = build_runtime_config(
        DEFAULT_CONFIG_PATH,
        symbols=["BTC/USDT", "ETH/USDT"],
        initial_capital=100_000.0,
    )
    config["regime"]["enabled"] = False
    config["alpha"]["resample_minutes"] = 1
    config["alpha"]["multi_timeframes"] = []
    config["strategy"].update(
        {
            "profile": "test_profile",
            "confirmation_bars": 1,
            "min_entry_score": 0.05,
            "max_blocker_score": 1.0,
            "min_exit_score": 0.95,
            "min_supporting_factors": 1,
            "min_supporting_categories": 1,
            "require_trend_alignment": False,
            "base_size_pct": 0.05,
            "max_size_pct": 0.05,
            "kelly_fraction": 0.0,
        }
    )
    config["risk"]["max_orders_per_minute"] = 1000

    datasets = load_datasets(tmp_path, ["BTC/USDT", "ETH/USDT"])
    runner = BacktestRunner(config, tmp_path / "reports")
    result = await runner.run(datasets, run_id="smoke")

    assert result.run_id == "smoke"
    assert result.final_nav > 0
    assert len(result.symbols) == 2
    assert (tmp_path / "reports" / "smoke" / "summary.json").exists()
    assert (tmp_path / "reports" / "smoke" / "equity_curve.csv").exists()
    assert (tmp_path / "reports" / "smoke" / "closed_trades.csv").exists()


def test_simulated_risk_shield_uses_backtest_minute_window():
    shield = BacktestRiskShield(
        {
            "risk": {
                "max_portfolio_exposure": 1.0,
                "max_single_exposure": 1.0,
                "daily_drawdown_limit": 0.5,
                "max_orders_per_minute": 2,
            }
        }
    )
    tracker = PortfolioTracker(initial_capital=100_000.0, fee_bps=10.0)

    t0 = datetime(2026, 1, 1, 0, 0)
    order = lambda: Order(
        symbol="BTC/USDT",
        side=Side.BUY,
        order_type=OrderType.MARKET,
        quantity=1.0,
        price=100.0,
    )

    assert shield.validate_at(order(), tracker, t0, market_price=100.0) is not None
    assert shield.validate_at(order(), tracker, t0 + timedelta(seconds=20), market_price=100.0) is not None
    assert shield.validate_at(order(), tracker, t0 + timedelta(seconds=40), market_price=100.0) is None
    assert shield.validate_at(order(), tracker, t0 + timedelta(seconds=61), market_price=100.0) is not None
