from __future__ import annotations

import os
import sys
from pathlib import Path


def bootstrap_trading_competition_root() -> Path:
    """Ensure the sibling trading_competition source tree is importable."""
    configured = os.environ.get("TRADING_COMPETITION_ROOT")
    if configured:
        root = Path(configured).expanduser().resolve()
    else:
        root = (
            Path(__file__).resolve().parents[2] / "trading_competition"
        ).resolve()

    if not root.exists():
        raise FileNotFoundError(
            f"trading_competition root not found: {root}. "
            "Set TRADING_COMPETITION_ROOT if the repository lives elsewhere."
        )

    root_str = str(root)
    if root_str not in sys.path:
        sys.path.insert(0, root_str)
    return root
