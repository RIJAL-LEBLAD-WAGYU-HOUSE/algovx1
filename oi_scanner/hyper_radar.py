from __future__ import annotations

from dataclasses import asdict, dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

import pandas as pd

from .binance import BinanceFuturesClient, normalize_symbol, utc_ms_to_iso
from .config import ScannerConfig, TIMEFRAMES
from .engine import analyze_timeframes, replay_alerts
from .market_state import REGIMES


@dataclass(frozen=True)
class F1Package:
    symbol: str
    timeframe: str
    timestamp: int
    time: str
    f1_state: str
    f1_confidence: float
    f1_score: float
    rank_score: float
    radar_action: str
    metrics: dict[str, Any]
    narrative: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def filter1_package(
    symbol: str,
    timeframe: str,
    frame: pd.DataFrame,
    config: ScannerConfig,
) -> F1Package:
    cfg = config.normalized()
    data = _f1_enrich(frame, cfg)
    if data.empty or len(data) < 14:
        return F1Package(
            symbol=symbol,
            timeframe=timeframe,
            timestamp=0,
            time="",
            f1_state="No data",
            f1_confidence=0.0,
            f1_score=0.0,
            rank_score=0.0,
            radar_action="discard",
            metrics={},
            narrative="Insufficient F1 data.",
        )

    row = data.iloc[-1]
    metrics = _f1_metrics(data)
    state = _f1_state(metrics)
    score = _f1_score(metrics)
    confidence = round(min(0.98, max(0.0, score / 100)), 2)
    action = "forward" if score >= 42 else "watch" if score >= 28 else "discard"
    narrative = (
        f"{state}: F1 score {score:.1f}. OI z {metrics['oi_z']:.2f}, "
        f"relative volume {metrics['volume_ratio']:.2f}x, liquidity "
        f"{metrics['quote_volume'] / 1_000_000:.2f}M, volatility {metrics['volatility_pct']:.2f}%."
    )
    return F1Package(
        symbol=symbol,
        timeframe=timeframe,
        timestamp=int(row["bucket"]),
        time=utc_ms_to_iso(int(row["bucket"])),
        f1_state=state,
        f1_confidence=confidence,
        f1_score=round(score, 3),
        rank_score=round(score * (1.0 + min(metrics["volume_ratio"], 5.0) / 10), 3),
        radar_action=action,
        metrics=metrics,
        narrative=narrative,
    )


def run_filter1_sweep(
    client: BinanceFuturesClient,
    symbols: list[str],
    timeframe: str,
    config: ScannerConfig,
) -> list[dict[str, Any]]:
    packages = []
    for symbol in symbols:
        try:
            frame = client.market_frame(symbol, timeframe, config.candle_limit)
            package = filter1_package(symbol, timeframe, frame, config).to_dict()
            packages.append(package)
        except Exception as exc:
            packages.append(
                {
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "f1_state": "Error",
                    "f1_confidence": 0.0,
                    "f1_score": 0.0,
                    "rank_score": 0.0,
                    "radar_action": "discard",
                    "metrics": {},
                    "narrative": str(exc),
                }
            )
    packages.sort(key=lambda item: item.get("rank_score", 0.0), reverse=True)
    return packages


def run_filter2(
    client: BinanceFuturesClient,
    symbol: str,
    config: ScannerConfig,
) -> dict[str, Any]:
    frames = {
        timeframe: client.market_frame(symbol, timeframe, config.candle_limit)
        for timeframe in TIMEFRAMES
    }
    return analyze_timeframes(symbol, frames, config)


def run_hyper_pipeline(
    universe: int = 100,
    final_count: int = 10,
    lookback: int = 72,
    candle_limit: int = 180,
    timeframe: str = "4h",
    target_state: str = "any",
    engine: str = "both",
) -> dict[str, Any]:
    timeframe = timeframe if timeframe in TIMEFRAMES else "4h"
    cfg = ScannerConfig(
        market_limit=universe,
        lookback=lookback,
        candle_limit=max(candle_limit, lookback + 10),
    ).normalized()
    client = BinanceFuturesClient(cfg)
    symbols = client.top_usdt_perpetuals(cfg.market_limit)
    f1 = run_filter1_sweep(client, symbols, timeframe, cfg)
    forwarded = [item for item in f1 if item["radar_action"] in {"forward", "watch"}]
    pool_size = min(len(forwarded), max(final_count * 3, final_count, 1))
    queue = forwarded[:pool_size]

    rows: list[dict[str, Any]] = []
    if engine == "f1":
        rows = [_f1_row(idx, item) for idx, item in enumerate(_filter_target_f1(queue, target_state), 1)]
    else:
        # F1 builds the target queue; F2 locks onto shortlisted targets in parallel.
        with ThreadPoolExecutor(max_workers=min(6, max(1, len(queue)))) as executor:
            futures = {executor.submit(run_filter2, client, package["symbol"], cfg): package for package in queue}
            for future in as_completed(futures):
                package = futures[future]
                try:
                    f2 = future.result()
                    row = _combined_row(len(rows) + 1, package, f2, target_state)
                    if row:
                        rows.append(row)
                except Exception as exc:
                    rows.append(
                        {
                            "rank": len(rows) + 1,
                            "symbol": package["symbol"],
                            "f1": package,
                            "f2": None,
                            "final_state": "error",
                            "final_confidence": 0.0,
                            "final_score": package["rank_score"],
                            "narrative": str(exc),
                        }
                    )

    rows.sort(key=lambda item: item.get("final_score", 0.0), reverse=True)
    rows = rows[:final_count]
    for idx, row in enumerate(rows, 1):
        row["rank"] = idx

    return {
        "ok": True,
        "mode": "ADRA Hyper-Radar",
        "engine": engine,
        "target_state": target_state,
        "timeframe": timeframe,
        "requested_universe": universe,
        "scanned": len(symbols),
        "f1_forwarded": len(forwarded),
        "queue_size": len(queue),
        "returned": len(rows),
        "lookback": cfg.lookback,
        "candle_limit": cfg.candle_limit,
        "rows": rows,
        "leaderboard": rows,
        "f1_packages": f1[: max(final_count, 25)],
        "pipeline": {
            "f1_role": "long-range surveillance radar",
            "f2_role": "precision AHYP orderflow radar",
            "flow": "sweep -> detect -> score -> rank -> forward -> deep interpretation",
        },
    }


def analyze_symbol(
    symbol: str,
    engine: str = "both",
    lookback: int = 72,
    candle_limit: int = 180,
    timeframe: str = "4h",
) -> dict[str, Any]:
    timeframe = timeframe if timeframe in TIMEFRAMES else "4h"
    cfg = ScannerConfig(lookback=lookback, candle_limit=max(candle_limit, lookback + 10)).normalized()
    client = BinanceFuturesClient(cfg)
    normalized = normalize_symbol(symbol)
    frame = client.market_frame(normalized, timeframe, cfg.candle_limit)
    f1 = filter1_package(normalized, timeframe, frame, cfg).to_dict()
    f2 = run_filter2(client, normalized, cfg) if engine in {"f2", "both"} else None
    return {
        "ok": True,
        "symbol": normalized,
        "engine": engine,
        "timeframe": timeframe,
        "f1": f1,
        "f2": f2,
        "combined": _combined_row(1, f1, f2, "any") if f2 else _f1_row(1, f1),
    }


def backtest_symbol(
    symbol: str,
    engine: str = "both",
    timeframe: str = "1h",
    lookback: int = 72,
    candle_limit: int = 400,
) -> dict[str, Any]:
    timeframe = timeframe if timeframe in TIMEFRAMES else "1h"
    cfg = ScannerConfig(lookback=lookback, candle_limit=max(candle_limit, lookback + 10)).normalized()
    client = BinanceFuturesClient(cfg)
    normalized = normalize_symbol(symbol)
    frame = client.market_frame(normalized, timeframe, cfg.candle_limit)
    if frame.empty:
        raise RuntimeError("No aligned market history returned by Binance")
    f1_events = replay_filter1(normalized, timeframe, frame, cfg)
    f2_events = replay_alerts(normalized, timeframe, frame, cfg) if engine in {"f2", "both"} else None
    return {
        "ok": True,
        "symbol": normalized,
        "engine": engine,
        "timeframe": timeframe,
        "f1": f1_events,
        "f2": f2_events,
        "delta": (f2_events or {"stats": {"alert_count": 0}})["stats"]["alert_count"]
        - f1_events["stats"]["alert_count"],
    }


def replay_filter1(
    symbol: str,
    timeframe: str,
    frame: pd.DataFrame,
    config: ScannerConfig,
) -> dict[str, Any]:
    data = _f1_enrich(frame, config)
    alerts = []
    states: dict[str, int] = {}
    start = max(14, config.normalized().lookback)
    for idx in range(start, len(data)):
        pkg = filter1_package(symbol, timeframe, data.iloc[: idx + 1].copy(), config).to_dict()
        states[pkg["f1_state"]] = states.get(pkg["f1_state"], 0) + 1
        if pkg["radar_action"] in {"forward", "watch"}:
            alerts.append(
                {
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "time": pkg["time"],
                    "state": pkg["f1_state"],
                    "reason": pkg["narrative"],
                    "confidence_level": pkg["f1_confidence"],
                }
            )
    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "candles": int(len(data)),
        "alerts": alerts,
        "stats": {"alert_count": len(alerts), "state_counts": states, "lookback": config.normalized().lookback},
    }


def _combined_row(
    rank: int,
    f1: dict[str, Any],
    f2: dict[str, Any] | None,
    target_state: str,
) -> dict[str, Any] | None:
    if not f2:
        return _f1_row(rank, f1)
    state = f2.get("market_state_label", "unknown")
    if target_state not in {"any", "", None} and state != target_state:
        return None
    confidence = float(f2.get("confidence_level") or 0.0)
    f1_score = float(f1.get("rank_score") or 0.0)
    final_score = f1_score * 0.45 + confidence * 100 * 0.55
    return {
        "rank": rank,
        "symbol": f1["symbol"],
        "timeframe": f1["timeframe"],
        "f1_state": f1["f1_state"],
        "f1_confidence": f1["f1_confidence"],
        "f1_score": f1["f1_score"],
        "f2_state": state,
        "f2_confidence": confidence,
        "final_state": state,
        "final_confidence": confidence,
        "final_score": round(final_score, 3),
        "last_flash": _latest_time(f2) or f1.get("time", ""),
        "narrative": f2.get("short_narrative", f1.get("narrative", "")),
        "f1": f1,
        "f2": f2,
        "f1_f2_agree": _agreement(f1, f2),
    }


def _f1_row(rank: int, f1: dict[str, Any]) -> dict[str, Any]:
    return {
        "rank": rank,
        "symbol": f1["symbol"],
        "timeframe": f1["timeframe"],
        "f1_state": f1["f1_state"],
        "f1_confidence": f1["f1_confidence"],
        "f1_score": f1["f1_score"],
        "f2_state": "not run",
        "f2_confidence": 0.0,
        "final_state": f1["f1_state"],
        "final_confidence": f1["f1_confidence"],
        "final_score": f1["rank_score"],
        "last_flash": f1.get("time", ""),
        "narrative": f1.get("narrative", ""),
        "f1": f1,
        "f2": None,
        "f1_f2_agree": False,
    }


def _filter_target_f1(rows: list[dict[str, Any]], target_state: str) -> list[dict[str, Any]]:
    if target_state in {"any", "", None}:
        return rows
    return [row for row in rows if row["f1_state"].lower() == str(target_state).lower()]


def _latest_time(f2: dict[str, Any]) -> str:
    alerts = f2.get("alerts") or []
    if alerts:
        return alerts[0].get("time", "")
    signals = f2.get("signals") or {}
    primary = signals.get("1h") or next(iter(signals.values()), {})
    return primary.get("time", "")


def _agreement(f1: dict[str, Any], f2: dict[str, Any]) -> bool:
    bullish_f1 = f1.get("f1_state") in {"Build-up", "Expansion", "High participation"}
    bullish_f2 = f2.get("market_state_label") in {"continuation", "accumulation", "trap reversal"}
    fragile_f1 = f1.get("f1_state") in {"Compression", "Liquidity event", "Drainage"}
    fragile_f2 = f2.get("market_state_label") in {"distribution", "capitulation", "trap pump", "leveraged blow-off", "chop / drainage"}
    return (bullish_f1 and bullish_f2) or (fragile_f1 and fragile_f2)


def _f1_enrich(frame: pd.DataFrame, config: ScannerConfig) -> pd.DataFrame:
    cfg = config.normalized()
    if frame.empty:
        return frame
    data = frame.sort_values("bucket").copy()
    data["oi_mean"] = data["oi"].shift(1).rolling(cfg.lookback, min_periods=12).mean()
    data["oi_std"] = data["oi"].shift(1).rolling(cfg.lookback, min_periods=12).std(ddof=0)
    data["oi_z"] = (data["oi"] - data["oi_mean"]) / data["oi_std"].replace(0, pd.NA)
    data["volume_avg"] = data["quote_volume"].shift(1).rolling(cfg.lookback, min_periods=12).mean()
    data["volume_ratio"] = data["quote_volume"] / data["volume_avg"].replace(0, pd.NA)
    data["oi_delta"] = data["oi"].diff().fillna(0.0)
    data["volume_delta"] = data["quote_volume"].diff().fillna(0.0)
    data["range_pct"] = ((data["high"] - data["low"]) / data["close"].replace(0, pd.NA) * 100).fillna(0.0)
    data["range_avg"] = data["range_pct"].shift(1).rolling(cfg.lookback, min_periods=12).mean()
    data["range_ratio"] = data["range_pct"] / data["range_avg"].replace(0, pd.NA)
    return data


def _f1_metrics(data: pd.DataFrame) -> dict[str, Any]:
    row = data.iloc[-1]
    recent = data.tail(min(6, len(data)))
    quote_volume = float(row["quote_volume"])
    cvd_abs = abs(float(recent["futures_cvd_delta"].sum())) + abs(float(recent["spot_cvd_delta"].sum()))
    participation = cvd_abs / max(float(recent["quote_volume"].sum()), 1.0)
    price_change = _pct(float(recent["close"].iloc[0]), float(row["close"]))
    oi_change = _pct(float(recent["oi"].iloc[0]), float(row["oi"]))
    return {
        "quote_volume": quote_volume,
        "volume_ratio": _num(row.get("volume_ratio"), 1.0),
        "volume_delta": float(row["volume_delta"]),
        "oi_delta": float(row["oi_delta"]),
        "oi_delta_pct": _pct(float(data["oi"].iloc[-2]), float(row["oi"])),
        "oi_trend_pct": oi_change,
        "oi_z": _num(row.get("oi_z"), 0.0),
        "volatility_pct": float(recent["range_pct"].mean()),
        "range_ratio": _num(row.get("range_ratio"), 1.0),
        "participation": participation,
        "price_trend_pct": price_change,
        "liquidity_score": min(1.0, quote_volume / 25_000_000),
    }


def _f1_score(metrics: dict[str, Any]) -> float:
    score = 0.0
    score += min(abs(metrics["oi_z"]) / 3, 1) * 20
    score += min(metrics["volume_ratio"] / 3, 1) * 22
    score += metrics["liquidity_score"] * 18
    score += min(metrics["range_ratio"] / 2.5, 1) * 14
    score += min(metrics["participation"] * 5, 1) * 16
    score += min(abs(metrics["oi_trend_pct"]) / 4, 1) * 10
    return score


def _f1_state(metrics: dict[str, Any]) -> str:
    if metrics["volume_ratio"] >= 2.5 and metrics["oi_delta"] < 0:
        return "Liquidity event"
    if metrics["oi_delta"] > 0 and metrics["volume_ratio"] >= 1.25 and metrics["range_ratio"] >= 1.0:
        return "Build-up"
    if metrics["volume_ratio"] <= 0.75 and abs(metrics["oi_trend_pct"]) < 0.2:
        return "Drainage"
    if metrics["range_ratio"] <= 0.75 and metrics["volume_ratio"] <= 1.0:
        return "Compression"
    if metrics["participation"] >= 0.22:
        return "High participation"
    return "Watch"


def _pct(start: float, end: float) -> float:
    if start == 0:
        return 0.0
    return (end - start) / abs(start) * 100


def _num(value: Any, default: float = 0.0) -> float:
    try:
        if pd.isna(value):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def regimes() -> tuple[str, ...]:
    return ("any",) + REGIMES
