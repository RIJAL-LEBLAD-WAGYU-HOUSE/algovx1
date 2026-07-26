from __future__ import annotations

import time
import json
from urllib import parse, request
from typing import Any

import pandas as pd
try:
    import requests
except ImportError:  # pragma: no cover - used by the lightweight fallback server.
    requests = None

from .config import (
    BINANCE_FAPI_BASE,
    BINANCE_FUTURES_DATA_BASE,
    BINANCE_SPOT_BASE,
    ScannerConfig,
)


class BinanceFuturesClient:
    def __init__(self, config: ScannerConfig | None = None):
        self.config = (config or ScannerConfig()).normalized()
        self.session = requests.Session() if requests else None

    def top_usdt_perpetuals(self, limit: int | None = None) -> list[str]:
        market_limit = limit or self.config.market_limit
        exchange_info = self._get(f"{BINANCE_FAPI_BASE}/fapi/v1/exchangeInfo")
        perpetuals = {
            item["symbol"]
            for item in exchange_info.get("symbols", [])
            if item.get("contractType") == "PERPETUAL"
            and item.get("quoteAsset") == "USDT"
            and item.get("status") == "TRADING"
        }

        tickers = self._get(f"{BINANCE_FAPI_BASE}/fapi/v1/ticker/24hr")
        ranked: list[tuple[str, float]] = []
        for item in tickers:
            symbol = item.get("symbol", "")
            if symbol not in perpetuals:
                continue
            try:
                quote_volume = float(item.get("quoteVolume", 0.0))
            except (TypeError, ValueError):
                quote_volume = 0.0
            ranked.append((symbol, quote_volume))

        ranked.sort(key=lambda row: row[1], reverse=True)
        return [symbol for symbol, _ in ranked[:market_limit]]

    def market_frame(self, symbol: str, timeframe: str, limit: int | None = None) -> pd.DataFrame:
        candles = self.klines(symbol=symbol, timeframe=timeframe, limit=limit)
        spot = self.spot_klines(symbol=symbol, timeframe=timeframe, limit=limit)
        oi = self.open_interest(symbol=symbol, timeframe=timeframe, limit=limit)
        if candles.empty or oi.empty:
            return pd.DataFrame()

        candles["bucket"] = candles["time"].map(lambda ts: _bucket_ms(ts, timeframe))
        if not spot.empty:
            spot["bucket"] = spot["time"].map(lambda ts: _bucket_ms(ts, timeframe))
        oi["bucket"] = oi["time"].map(lambda ts: _bucket_ms(ts, timeframe))
        frame = candles.merge(oi[["bucket", "oi"]], on="bucket", how="inner")
        if not spot.empty:
            frame = frame.merge(spot[["bucket", "spot_cvd_delta"]], on="bucket", how="left")
        else:
            frame["spot_cvd_delta"] = 0.0
        frame = frame.drop_duplicates("bucket", keep="last")
        frame = frame.sort_values("bucket").reset_index(drop=True)
        frame["spot_cvd_delta"] = frame["spot_cvd_delta"].fillna(0.0)
        return frame[
            [
                "bucket",
                "time",
                "open",
                "high",
                "low",
                "close",
                "quote_volume",
                "futures_cvd_delta",
                "spot_cvd_delta",
                "oi",
            ]
        ]

    def klines(self, symbol: str, timeframe: str, limit: int | None = None) -> pd.DataFrame:
        payload = self._get(
            f"{BINANCE_FAPI_BASE}/fapi/v1/klines",
            params={
                "symbol": normalize_symbol(symbol),
                "interval": timeframe,
                "limit": limit or self.config.candle_limit,
            },
        )
        rows: list[dict[str, float]] = []
        for item in payload:
            try:
                rows.append(
                    {
                        "time": int(item[0]),
                        "open": float(item[1]),
                        "high": float(item[2]),
                        "low": float(item[3]),
                        "close": float(item[4]),
                        "quote_volume": float(item[7]),
                        "futures_cvd_delta": _cvd_delta_from_kline(item),
                    }
                )
            except (TypeError, ValueError, IndexError):
                continue
        return pd.DataFrame(rows)

    def spot_klines(self, symbol: str, timeframe: str, limit: int | None = None) -> pd.DataFrame:
        payload = self._get(
            f"{BINANCE_SPOT_BASE}/api/v3/klines",
            params={
                "symbol": normalize_symbol(symbol),
                "interval": timeframe,
                "limit": limit or self.config.candle_limit,
            },
        )
        rows: list[dict[str, float]] = []
        for item in payload:
            try:
                rows.append(
                    {
                        "time": int(item[0]),
                        "spot_cvd_delta": _cvd_delta_from_kline(item),
                    }
                )
            except (TypeError, ValueError, IndexError):
                continue
        return pd.DataFrame(rows)

    def open_interest(self, symbol: str, timeframe: str, limit: int | None = None) -> pd.DataFrame:
        payload = self._get(
            f"{BINANCE_FUTURES_DATA_BASE}/openInterestHist",
            params={
                "symbol": normalize_symbol(symbol),
                "period": timeframe,
                "limit": min(limit or self.config.candle_limit, 500),
            },
        )
        rows: list[dict[str, float]] = []
        for item in payload:
            try:
                rows.append(
                    {
                        "time": int(item["timestamp"]),
                        "oi": float(item["sumOpenInterest"]),
                    }
                )
            except (TypeError, ValueError, KeyError):
                continue
        return pd.DataFrame(rows)

    def _get(self, url: str, params: dict[str, Any] | None = None) -> Any:
        if self.session:
            response = self.session.get(url, params=params, timeout=self.config.request_timeout)
            response.raise_for_status()
            return response.json()

        query = f"?{parse.urlencode(params)}" if params else ""
        with request.urlopen(f"{url}{query}", timeout=self.config.request_timeout) as response:
            return json.loads(response.read().decode("utf-8"))


def normalize_symbol(symbol: str) -> str:
    clean = symbol.strip().upper().replace("/", "").replace("-", "")
    if not clean.endswith("USDT"):
        clean = f"{clean}USDT"
    return clean


def _bucket_ms(ts: int, timeframe: str) -> int:
    span = {
        "5m": 5 * 60_000,
        "15m": 15 * 60_000,
        "1h": 60 * 60_000,
        "4h": 4 * 60 * 60_000,
    }[timeframe]
    return int(ts // span * span)


def _cvd_delta_from_kline(item: list[Any]) -> float:
    quote_volume = float(item[7])
    taker_buy_quote_volume = float(item[10])
    taker_sell_quote_volume = quote_volume - taker_buy_quote_volume
    return taker_buy_quote_volume - taker_sell_quote_volume


def utc_ms_to_iso(ts: int) -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(ts / 1000))
