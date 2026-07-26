from dataclasses import dataclass
from typing import Final


TIMEFRAMES: Final[tuple[str, ...]] = ("5m", "15m", "1h", "4h")
BINANCE_FAPI_BASE: Final[str] = "https://fapi.binance.com"
BINANCE_FUTURES_DATA_BASE: Final[str] = "https://fapi.binance.com/futures/data"
BINANCE_SPOT_BASE: Final[str] = "https://api.binance.com"


@dataclass(frozen=True)
class ScannerConfig:
    lookback: int = 72
    market_limit: int = 40
    candle_limit: int = 160
    oi_z_threshold: float = 2.0
    volume_ratio_threshold: float = 2.0
    liquidation_volume_ratio: float = 3.0
    absorption_candles: int = 3
    request_timeout: float = 12.0

    def normalized(self) -> "ScannerConfig":
        lookback = max(12, min(int(self.lookback), 120))
        candle_limit = max(lookback + 10, min(int(self.candle_limit), 500))
        market_limit = max(1, min(int(self.market_limit), 1500))
        absorption_candles = max(3, min(int(self.absorption_candles), 8))
        return ScannerConfig(
            lookback=lookback,
            market_limit=market_limit,
            candle_limit=candle_limit,
            oi_z_threshold=float(self.oi_z_threshold),
            volume_ratio_threshold=float(self.volume_ratio_threshold),
            liquidation_volume_ratio=float(self.liquidation_volume_ratio),
            absorption_candles=absorption_candles,
            request_timeout=float(self.request_timeout),
        )
