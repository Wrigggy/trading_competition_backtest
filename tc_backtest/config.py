from __future__ import annotations

import copy
from datetime import datetime
from pathlib import Path
from typing import Sequence

from tc_backtest.bootstrap import bootstrap_trading_competition_root

bootstrap_trading_competition_root()

from main import _apply_strategy_profile, _validate_config, load_config


DEFAULT_CONFIG_PATH = Path(
    "/Users/kevinwu/Coding/trading_competition/config/default.yaml"
)


def parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value)


def build_runtime_config(
    config_path: Path,
    profile: str | None = None,
    symbols: Sequence[str] | None = None,
    initial_capital: float | None = None,
) -> dict:
    config = copy.deepcopy(load_config(str(config_path)))
    config["mode"] = "paper"

    if profile:
        config.setdefault("strategy", {})["profile"] = profile

    _apply_strategy_profile(config, config.get("strategy", {}).get("profile"))

    if symbols:
        config["symbols"] = list(symbols)

    if initial_capital is not None:
        config.setdefault("paper", {})["initial_capital"] = float(initial_capital)

    # Historical backtests should use simulated-time order handling, not wall clock.
    config.setdefault("execution", {})["order_timeout_seconds"] = 0

    _validate_config(config)
    return config
