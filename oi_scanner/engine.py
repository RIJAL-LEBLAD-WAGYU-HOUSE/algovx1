"""Compatibility layer for the scanner pipeline.

The UI and API still call the historical engine functions. They now delegate to
the multi-layer market-state interpreter instead of the old OI/volume detector.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from .config import ScannerConfig
from .market_state import interpret_timeframes, replay_market_states


def analyze_timeframes(
    symbol: str,
    frames: dict[str, pd.DataFrame],
    config: ScannerConfig,
) -> dict[str, Any]:
    return interpret_timeframes(symbol, frames, config)


def replay_alerts(
    symbol: str,
    timeframe: str,
    frame: pd.DataFrame,
    config: ScannerConfig,
) -> dict[str, Any]:
    return replay_market_states(symbol, timeframe, frame, config)

