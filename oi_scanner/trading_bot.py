from __future__ import annotations

import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from .binance import BinanceFuturesClient, normalize_symbol, utc_ms_to_iso
from .config import ScannerConfig, TIMEFRAMES
from .hyper_radar import filter1_package, run_filter2


QUALITY_WATCHLIST: dict[str, dict[str, Any]] = {}
QUALITY_STATE_FILE = Path(__file__).resolve().parent.parent / "quality_watchlist_state.json"


def _load_quality_watchlist() -> None:
    if QUALITY_WATCHLIST or not QUALITY_STATE_FILE.exists():
        return
    try:
        raw = json.loads(QUALITY_STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return
    if isinstance(raw, dict):
        QUALITY_WATCHLIST.update({str(k): v for k, v in raw.items() if isinstance(v, dict)})


def _save_quality_watchlist() -> None:
    try:
        QUALITY_STATE_FILE.write_text(json.dumps(_json_safe(QUALITY_WATCHLIST), indent=2), encoding="utf-8")
    except (OSError, TypeError):
        pass


def _json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if hasattr(value, "item"):
        try:
            return value.item()
        except (TypeError, ValueError):
            return str(value)
    return value


_load_quality_watchlist()


@dataclass(frozen=True)
class TradeSignal:
    symbol: str
    timeframe: str
    orientation: str
    status: str
    confidence: float
    entry_mode: str
    entry_zone: tuple[float, float] | None
    entry_mid: float | None
    hard_stop: float | None
    soft_stop: float | None
    targets: list[float]
    rr: float | None
    position_units: float | None
    notional: float | None
    setup_type: str
    first_pool: str
    raid_status: str
    mss_status: str
    breaker_zone: tuple[float, float] | None
    fvg_zone: tuple[float, float] | None
    unicorn_zone: tuple[float, float] | None
    contradictions: list[str]
    narrative: str
    context: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build_trade_signal(
    symbol: str,
    timeframe: str = "15m",
    lookback: int = 72,
    candle_limit: int = 220,
    entry_mode: str = "standard",
    indicator_profile: str = "execution",
    risk_equity: float = 10_000.0,
    risk_fraction: float = 0.005,
    min_rr: float = 1.5,
    soft_stop: bool = True,
) -> dict[str, Any]:
    timeframe = timeframe if timeframe in TIMEFRAMES else "15m"
    cfg = ScannerConfig(lookback=lookback, candle_limit=max(candle_limit, lookback + 10)).normalized()
    client = BinanceFuturesClient(cfg)
    normalized = normalize_symbol(symbol)
    frame = client.market_frame(normalized, timeframe, cfg.candle_limit)
    if frame.empty:
        raise RuntimeError("No aligned market data returned by Binance")
    f1 = filter1_package(normalized, timeframe, frame, cfg).to_dict()
    f2 = run_filter2(client, normalized, cfg)
    signal = signal_from_frame(
        normalized,
        timeframe,
        frame,
        f1,
        f2,
        entry_mode=entry_mode,
        indicator_profile=indicator_profile,
        risk_equity=risk_equity,
        risk_fraction=risk_fraction,
        min_rr=min_rr,
        soft_stop_enabled=soft_stop,
    )
    return {"ok": True, "symbol": normalized, "timeframe": timeframe, "signal": signal.to_dict()}


def build_pdf_indicator_report(
    symbol: str,
    timeframe: str = "15m",
    lookback: int = 72,
    candle_limit: int = 220,
) -> dict[str, Any]:
    timeframe = timeframe if timeframe in TIMEFRAMES else "15m"
    cfg = ScannerConfig(lookback=lookback, candle_limit=max(candle_limit, lookback + 10)).normalized()
    client = BinanceFuturesClient(cfg)
    normalized = normalize_symbol(symbol)
    frame = client.market_frame(normalized, timeframe, cfg.candle_limit)
    if frame.empty:
        raise RuntimeError("No aligned market data returned by Binance")
    f1 = filter1_package(normalized, timeframe, frame, cfg).to_dict()
    f2 = run_filter2(client, normalized, cfg)
    signal = signal_from_frame(
        normalized,
        timeframe,
        frame,
        f1,
        f2,
        indicator_profile="pdf_math",
    ).to_dict()
    pdf = signal.get("context", {}).get("pdf_indicators")
    if not pdf:
        raise RuntimeError("PDF indicator stack could not be computed for this market")
    return {
        "ok": True,
        "symbol": normalized,
        "timeframe": timeframe,
        "lookback": cfg.lookback,
        "candles": len(frame),
        "summary": {
            "state": f2.get("market_state_label", "unknown"),
            "confidence": f2.get("confidence_level", 0.0),
            "orientation": signal.get("orientation"),
            "status": signal.get("status"),
            "confluence_score": pdf.get("confluence_score"),
            "data_quality": pdf.get("data_quality", {}),
            "narrative": signal.get("narrative"),
        },
        "indicator_groups": _pdf_indicator_groups(pdf),
        "signal_context": {
            "first_pool": signal.get("first_pool"),
            "raid_status": signal.get("raid_status"),
            "mss_status": signal.get("mss_status"),
            "rr": signal.get("rr"),
            "contradictions": signal.get("contradictions", []),
        },
        "raw": pdf,
    }


def build_quality_trade_scan(
    universe: int = 80,
    top_candidates: int = 12,
    timeframe: str = "15m",
    market_type: str = "any",
    lookback: int = 72,
    candle_limit: int = 220,
    min_quality: float = 0.58,
    min_rr: float = 1.5,
    accuracy: str = "balanced",
) -> dict[str, Any]:
    timeframe = timeframe if timeframe in TIMEFRAMES else "15m"
    accuracy = accuracy if accuracy in {"fast", "balanced", "deep"} else "balanced"
    if accuracy == "fast":
        universe = min(universe, 60)
        top_candidates = min(top_candidates, 8)
        candle_limit = min(candle_limit, 180)
    elif accuracy == "deep":
        universe = max(universe, 120)
        top_candidates = max(top_candidates, 18)
        candle_limit = max(candle_limit, 260)

    cfg = ScannerConfig(
        market_limit=universe,
        lookback=lookback,
        candle_limit=max(candle_limit, lookback + 10),
    ).normalized()
    client = BinanceFuturesClient(cfg)
    symbols = client.top_usdt_perpetuals(cfg.market_limit)
    f1_packages = []
    for symbol in symbols:
        try:
            frame = client.market_frame(symbol, timeframe, cfg.candle_limit)
            if frame.empty:
                continue
            package = filter1_package(symbol, timeframe, frame, cfg).to_dict()
            if package.get("radar_action") in {"forward", "watch"}:
                package["_frame"] = frame
                f1_packages.append(package)
        except Exception:
            continue

    f1_packages.sort(key=lambda item: item.get("rank_score", 0.0), reverse=True)
    queue = f1_packages[: max(1, top_candidates)]
    watched_symbols = _watchlist_symbols(timeframe, market_type)
    for symbol in watched_symbols:
        if symbol in {item["symbol"] for item in queue}:
            continue
        try:
            frame = client.market_frame(symbol, timeframe, cfg.candle_limit)
            if frame.empty:
                continue
            package = filter1_package(symbol, timeframe, frame, cfg).to_dict()
            package["_frame"] = frame
            package["_tracked"] = True
            queue.append(package)
        except Exception:
            continue
    rows: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    with ThreadPoolExecutor(max_workers=min(6, max(1, len(queue)))) as executor:
        futures = {executor.submit(_quality_trade_candidate, client, package, cfg, timeframe, market_type, min_rr): package for package in queue}
        for future in as_completed(futures):
            package = futures[future]
            try:
                row = future.result()
                if row:
                    _mark_quality_notification(row, timeframe, market_type)
                    _update_quality_watchlist(row, timeframe, market_type)
                if row and (row["quality_score"] >= min_quality or row.get("tracked")):
                    rows.append(row)
            except Exception as exc:
                errors.append({"symbol": package.get("symbol", "unknown"), "error": str(exc)})

    rows.sort(key=lambda item: item["quality_score"], reverse=True)
    for idx, row in enumerate(rows, 1):
        row["rank"] = idx
    memory = _watchlist_snapshot(timeframe, market_type)
    processed_trades = _dedupe_rows([row for row in rows if row.get("show_trade_plan")] + memory["processed_trades"])
    watch_rows = _dedupe_rows([row for row in rows if not row.get("show_trade_plan") and row.get("execution_action") in {"watch", "arm"}] + memory["watch_rows"])
    invalidated_rows = _dedupe_rows(memory["invalidated_rows"] + [row for row in rows if row.get("execution_action") == "invalidate"])
    notify_rows = [row for row in rows if row.get("notify")]
    return {
        "ok": True,
        "mode": "Continuous Quality Trade Scan",
        "accuracy": accuracy,
        "market_type": market_type,
        "timeframe": timeframe,
        "universe": universe,
        "scanned": len(symbols),
        "f1_forwarded": len(f1_packages),
        "tested": len(queue),
        "matches": len(rows),
        "processed_trades": processed_trades,
        "watch_rows": watch_rows,
        "invalidated_rows": invalidated_rows,
        "notify_rows": notify_rows,
        "watchlist_size": len(_watchlist_symbols(timeframe, market_type)),
        "min_quality": min_quality,
        "rows": rows,
        "errors": errors,
        "pipeline": "Arthur Conan Doge F1 queue -> AHYP market type -> PDF math confluence -> TDT liquidity geometry -> Entry Model Framework setup.",
    }


def backtest_quality_scanner(
    symbols: str = "BTCUSDT,ETHUSDT",
    timeframe: str = "15m",
    market_type: str = "any",
    accuracy: str = "balanced",
    lookback: int = 72,
    candle_limit: int = 400,
    min_quality: float = 0.58,
    min_rr: float = 1.5,
    hold_candles: int = 12,
    start_time: str = "",
    end_time: str = "",
    csv_path: str = "",
) -> dict[str, Any]:
    timeframe = timeframe if timeframe in TIMEFRAMES else "15m"
    accuracy = accuracy if accuracy in {"fast", "balanced", "deep"} else "balanced"
    requested_candles = max(int(candle_limit), lookback + hold_candles + 20)
    if accuracy == "fast":
        requested_candles = min(requested_candles, 5_000 if csv_path else 260)
        hold_candles = min(hold_candles, 10)
    elif accuracy == "deep":
        requested_candles = max(requested_candles, 50_000 if csv_path else 500)
        hold_candles = max(hold_candles, 18)
    cfg = ScannerConfig(lookback=lookback, candle_limit=min(max(requested_candles, lookback + hold_candles + 20), 500)).normalized()
    client = BinanceFuturesClient(cfg)
    targets = [normalize_symbol(item) for item in symbols.replace("\n", ",").split(",") if item.strip()][:1]
    events: list[dict[str, Any]] = []
    decision_log: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    totals = _empty_quality_backtest_counters()
    actual_candles = 0
    actual_window_start = None
    actual_window_end = None
    data_source = "csv" if csv_path else "binance_live_recent"
    oi_source = "binance_open_interest"
    for symbol in targets:
        try:
            if csv_path:
                frame = _load_quality_backtest_csv(csv_path, timeframe, requested_candles)
                oi_source = "proxy_from_csv_volume"
            else:
                frame = client.market_frame(symbol, timeframe, cfg.candle_limit)
            if frame.empty:
                errors.append({"symbol": symbol, "error": "No aligned market data returned"})
                continue
            frame = _filter_backtest_window(frame, start_time, end_time)
            if len(frame) < cfg.lookback + hold_candles + 20:
                errors.append({"symbol": symbol, "error": "Not enough candles inside selected time window"})
                continue
            actual_candles = len(frame)
            actual_window_start = utc_ms_to_iso(int(frame["bucket"].iloc[0]))
            actual_window_end = utc_ms_to_iso(int(frame["bucket"].iloc[-1]))
            result = _backtest_quality_symbol(
                symbol=symbol,
                timeframe=timeframe,
                frame=frame,
                cfg=cfg,
                market_type=market_type,
                min_quality=min_quality,
                min_rr=min_rr,
                hold_candles=hold_candles,
            )
            events.extend(result["events"])
            decision_log.extend(result["decision_log"])
            _merge_quality_backtest_counters(totals, result["counters"])
        except Exception as exc:
            errors.append({"symbol": symbol, "error": str(exc)})
    events.sort(key=lambda item: item.get("time", ""))
    closed = [item for item in events if item["outcome"] in {"target", "stop"}]
    wins = sum(1 for item in closed if item["outcome"] == "target")
    losses = sum(1 for item in closed if item["outcome"] == "stop")
    opens = sum(1 for item in events if item["outcome"] == "open")
    rr_total = round(sum(float(item.get("rr_result") or 0.0) for item in events), 2)
    return {
        "ok": True,
        "mode": "Quality Scanner Backtest",
        "symbols": targets,
        "timeframe": timeframe,
        "market_type": market_type,
        "accuracy": accuracy,
        "data_source": data_source,
        "oi_source": oi_source,
        "lookback": cfg.lookback,
        "candles": requested_candles if csv_path else cfg.candle_limit,
        "candles_loaded": actual_candles,
        "hold_candles": hold_candles,
        "window_start": actual_window_start,
        "window_end": actual_window_end,
        "min_quality": min_quality,
        "min_rr": min_rr,
        "events": events[-200:],
        "decision_log": decision_log[-250:],
        "stats": {
            "signals": len(events),
            "wins": wins,
            "losses": losses,
            "open": opens,
            "closed": len(closed),
            "accuracy": None if not closed else round(wins / len(closed), 3),
            "rr_total": rr_total,
            "avg_rr": None if not events else round(rr_total / len(events), 2),
            **totals,
        },
        "errors": errors,
    }


def _backtest_quality_symbol(
    symbol: str,
    timeframe: str,
    frame: pd.DataFrame,
    cfg: ScannerConfig,
    market_type: str,
    min_quality: float,
    min_rr: float,
    hold_candles: int,
) -> dict[str, Any]:
    events: list[dict[str, Any]] = []
    decision_log: list[dict[str, Any]] = []
    counters = _empty_quality_backtest_counters()
    start = max(90, cfg.lookback + 18)
    last_entry_idx = -hold_candles
    for idx in range(start, len(frame) - hold_candles):
        counters["candles_evaluated"] += 1
        if idx - last_entry_idx < max(3, hold_candles // 2):
            counters["cooldown_skipped"] += 1
            continue
        sub = frame.iloc[: idx + 1].copy()
        event_time = utc_ms_to_iso(int(frame["bucket"].iloc[idx]))
        f1 = filter1_package(symbol, timeframe, sub, cfg).to_dict()
        if f1.get("radar_action") not in {"forward", "watch"}:
            counters["f1_rejected"] += 1
            continue
        counters["f1_passed"] += 1
        f2 = {"market_state_label": "any", "confidence_level": 0.0, "short_narrative": "Historical scanner replay proxy."}
        signal = signal_from_frame(symbol, timeframe, sub, f1, f2, indicator_profile="pdf_math", min_rr=min_rr).to_dict()
        pdf = signal.get("context", {}).get("pdf_indicators") or {}
        if not pdf:
            counters["indicator_rejected"] += 1
            _append_decision(decision_log, event_time, symbol, "indicator_rejected", "PDF/math indicator stack missing", f1, None, None, signal, None)
            continue
        model = _entry_model_classification(signal, pdf)
        replay_state = _replay_market_state(signal, model)
        f2["market_state_label"] = replay_state
        f2["confidence_level"] = min(max(float(signal.get("confidence") or 0.0), 0.0), 1.0)
        equation = _quality_equation(signal, pdf, f2, model, min_rr)
        plan = signal.get("context", {}).get("execution_plan", {})
        if market_type != "any" and replay_state.lower() != market_type.lower():
            counters["state_rejected"] += 1
            _append_decision(decision_log, event_time, symbol, "state_rejected", f"{replay_state} did not match selected state {market_type}", f1, model, equation, signal, plan)
            continue
        if equation["score"] < min_quality:
            counters["quality_rejected"] += 1
            _append_decision(decision_log, event_time, symbol, "quality_rejected", f"quality {equation['score']:.2f} below {min_quality:.2f}", f1, model, equation, signal, plan)
            continue
        if plan.get("execution_action") != "enter":
            counters["entry_rejected"] += 1
            _append_decision(decision_log, event_time, symbol, "entry_rejected", f"execution action was {plan.get('execution_action', 'ignore')}", f1, model, equation, signal, plan)
            continue
        outcome = _simulate_quality_outcome(frame.iloc[idx + 1 : idx + 1 + hold_candles], _dict_to_trade_signal(signal))
        rr_value = float(signal.get("rr") or 0.0)
        rr_result = rr_value if outcome["outcome"] == "target" else (-1.0 if outcome["outcome"] == "stop" else 0.0)
        counters["entries"] += 1
        if outcome["outcome"] == "target":
            counters["targets_hit"] += 1
        elif outcome["outcome"] == "stop":
            counters["stops_hit"] += 1
        else:
            counters["left_open"] += 1
        decision_path = _quality_decision_path(f1, replay_state, model, equation, signal, plan, outcome, min_quality, min_rr)
        events.append(
            {
                "time": event_time,
                "symbol": symbol,
                "timeframe": timeframe,
                "market_state": replay_state,
                "setup_model": model["name"],
                "orientation": signal.get("orientation"),
                "quality_score": equation["score"],
                "entry": signal.get("entry_mid"),
                "entry_zone": signal.get("entry_zone"),
                "level_to_hit": plan.get("level_to_hit"),
                "level_source": plan.get("level_source"),
                "hard_stop": signal.get("hard_stop"),
                "soft_stop": signal.get("soft_stop"),
                "targets": signal.get("targets", []),
                "tp_ladder": plan.get("tp_ladder", []),
                "rr_planned": signal.get("rr"),
                "rr_result": round(rr_result, 2),
                "outcome": outcome["outcome"],
                "exit_time": outcome.get("exit_time"),
                "exit_price": outcome.get("exit_price"),
                "decision_path": decision_path,
                "narrative": _quality_narrative(symbol, replay_state, signal, model, equation),
            }
        )
        _append_decision(decision_log, event_time, symbol, outcome["outcome"], f"entry processed, RR result {round(rr_result, 2)}", f1, model, equation, signal, plan)
        last_entry_idx = idx
    return {"events": events, "decision_log": decision_log, "counters": counters}


def _replay_market_state(signal: dict[str, Any], model: dict[str, Any]) -> str:
    name = str(model.get("name", "")).lower()
    orientation = str(signal.get("orientation", "")).lower()
    status = str(signal.get("status", "")).lower()
    raid = str(signal.get("raid_status", "")).lower()
    if "absorption" in name:
        return "absorption"
    if "fvg" in name or "imbalance" in name:
        return "continuation"
    if orientation == "long":
        return "trap reversal" if "swept" in raid and "reclaimed" in raid else "accumulation"
    if orientation == "short":
        return "trap pump" if "swept" in raid and "reclaimed" in raid else "distribution"
    if "pending" in status or "watch" in status:
        return "chop / drainage"
    return "continuation"


def _empty_quality_backtest_counters() -> dict[str, int]:
    return {
        "candles_evaluated": 0,
        "cooldown_skipped": 0,
        "f1_passed": 0,
        "f1_rejected": 0,
        "indicator_rejected": 0,
        "state_rejected": 0,
        "quality_rejected": 0,
        "entry_rejected": 0,
        "entries": 0,
        "targets_hit": 0,
        "stops_hit": 0,
        "left_open": 0,
    }


def _merge_quality_backtest_counters(total: dict[str, int], item: dict[str, int]) -> None:
    for key, value in item.items():
        total[key] = int(total.get(key, 0)) + int(value or 0)


def _append_decision(
    decision_log: list[dict[str, Any]],
    event_time: str,
    symbol: str,
    stage: str,
    reason: str,
    f1: dict[str, Any] | None,
    model: dict[str, Any] | None,
    equation: dict[str, Any] | None,
    signal: dict[str, Any] | None,
    plan: dict[str, Any] | None,
) -> None:
    decision_log.append(
        {
            "time": event_time,
            "symbol": symbol,
            "stage": stage,
            "reason": reason,
            "f1_action": (f1 or {}).get("radar_action"),
            "f1_score": (f1 or {}).get("rank_score"),
            "state": _replay_market_state(signal or {}, model or {}) if model else None,
            "setup_model": (model or {}).get("name"),
            "quality_score": (equation or {}).get("score"),
            "quality_label": (equation or {}).get("label"),
            "execution_action": (plan or {}).get("execution_action"),
            "activation_status": (plan or {}).get("activation_status"),
            "level_to_hit": (plan or {}).get("level_to_hit"),
            "entry": (signal or {}).get("entry_mid"),
            "hard_stop": (signal or {}).get("hard_stop"),
            "targets": (signal or {}).get("targets", []),
            "rr": (signal or {}).get("rr"),
        }
    )


def _quality_decision_path(
    f1: dict[str, Any],
    replay_state: str,
    model: dict[str, Any],
    equation: dict[str, Any],
    signal: dict[str, Any],
    plan: dict[str, Any],
    outcome: dict[str, Any],
    min_quality: float,
    min_rr: float,
) -> list[str]:
    return [
        f"F1 {f1.get('radar_action')} score {round(float(f1.get('rank_score') or 0.0), 2)}",
        f"state {replay_state}",
        f"setup {model.get('name')}",
        f"quality {round(float(equation.get('score') or 0.0), 2)} >= {min_quality}",
        f"action {plan.get('execution_action')} / {plan.get('activation_status')}",
        f"entry {signal.get('entry_mid')} | hard SL {signal.get('hard_stop')} | targets {signal.get('targets', [])}",
        f"planned RR {signal.get('rr')} >= {min_rr}",
        f"outcome {outcome.get('outcome')} at {outcome.get('exit_price')} on {outcome.get('exit_time')}",
    ]


def _simulate_quality_outcome(future: pd.DataFrame, sig: TradeSignal) -> dict[str, Any]:
    if sig.entry_mid is None or sig.hard_stop is None or not sig.targets:
        return {"outcome": "open", "exit_time": None, "exit_price": None}
    target = float(sig.targets[-1])
    stop = float(sig.hard_stop)
    for _, row in future.iterrows():
        ts = utc_ms_to_iso(int(row["bucket"]))
        if sig.orientation == "long":
            stop_hit = float(row["low"]) <= stop
            target_hit = float(row["high"]) >= target
            if stop_hit and target_hit:
                return {"outcome": "stop", "exit_time": ts, "exit_price": _round(stop), "same_candle_conflict": True}
            if stop_hit:
                return {"outcome": "stop", "exit_time": ts, "exit_price": _round(stop)}
            if target_hit:
                return {"outcome": "target", "exit_time": ts, "exit_price": _round(target)}
        elif sig.orientation == "short":
            stop_hit = float(row["high"]) >= stop
            target_hit = float(row["low"]) <= target
            if stop_hit and target_hit:
                return {"outcome": "stop", "exit_time": ts, "exit_price": _round(stop), "same_candle_conflict": True}
            if stop_hit:
                return {"outcome": "stop", "exit_time": ts, "exit_price": _round(stop)}
            if target_hit:
                return {"outcome": "target", "exit_time": ts, "exit_price": _round(target)}
    return {"outcome": "open", "exit_time": None, "exit_price": None}


def _load_quality_backtest_csv(csv_path: str, timeframe: str, limit: int) -> pd.DataFrame:
    path = Path(csv_path.strip().strip('"'))
    if not path.exists():
        raise RuntimeError(f"CSV file not found: {path}")
    raw = pd.read_csv(path)
    if raw.empty:
        return pd.DataFrame()
    columns = {_clean_csv_column(col): col for col in raw.columns}

    def col(*names: str) -> str | None:
        for name in names:
            key = _clean_csv_column(name)
            if key in columns:
                return columns[key]
        return None

    time_col = col("open_time", "open time", "timestamp", "time", "date")
    open_col = col("open", "open_price", "open price")
    high_col = col("high", "high_price", "high price")
    low_col = col("low", "low_price", "low price")
    close_col = col("close", "close_price", "close price")
    volume_col = col("quote_asset_volume", "quote asset volume", "quote_volume", "volume")
    taker_quote_col = col("taker_buy_quote_asset_volume", "taker buy quote asset volume", "taker_buy_quote_volume")
    oi_col = col("oi", "open_interest", "open interest", "sum_open_interest")
    required = [time_col, open_col, high_col, low_col, close_col, volume_col]
    if any(item is None for item in required):
        raise RuntimeError("CSV must include Binance kline columns: open time, open, high, low, close, and volume/quote volume")

    data = pd.DataFrame(
        {
            "time": _csv_time_to_ms(raw[time_col]),
            "open": pd.to_numeric(raw[open_col], errors="coerce"),
            "high": pd.to_numeric(raw[high_col], errors="coerce"),
            "low": pd.to_numeric(raw[low_col], errors="coerce"),
            "close": pd.to_numeric(raw[close_col], errors="coerce"),
            "quote_volume": pd.to_numeric(raw[volume_col], errors="coerce"),
        }
    )
    taker_quote = pd.to_numeric(raw[taker_quote_col], errors="coerce") if taker_quote_col else data["quote_volume"] * 0.5
    data["futures_cvd_delta"] = (taker_quote * 2.0) - data["quote_volume"]
    data["spot_cvd_delta"] = data["futures_cvd_delta"]
    if oi_col:
        data["oi"] = pd.to_numeric(raw[oi_col], errors="coerce")
    else:
        imbalance = data["futures_cvd_delta"].fillna(0.0).rolling(48, min_periods=1).sum()
        volume_base = data["quote_volume"].fillna(0.0).rolling(96, min_periods=3).mean().bfill()
        data["oi"] = (volume_base + imbalance.abs() * 0.08).clip(lower=1.0)
    data = data.dropna(subset=["time", "open", "high", "low", "close", "quote_volume", "oi"])
    data["time"] = data["time"].astype("int64")
    data["bucket"] = data["time"].map(lambda ts: _bucket_ms_local(int(ts), timeframe))
    data = data.drop_duplicates("bucket", keep="last").sort_values("bucket").reset_index(drop=True)
    return data.tail(max(int(limit), 1))[
        ["bucket", "time", "open", "high", "low", "close", "quote_volume", "futures_cvd_delta", "spot_cvd_delta", "oi"]
    ]


def _clean_csv_column(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def _csv_time_to_ms(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        values = pd.to_numeric(series, errors="coerce")
        return values.where(values > 10_000_000_000, values * 1000)
    parsed = pd.to_datetime(series, utc=True, errors="coerce")
    return (parsed.astype("int64") // 1_000_000).where(parsed.notna())


def _bucket_ms_local(ts: int, timeframe: str) -> int:
    span = {
        "5m": 5 * 60_000,
        "15m": 15 * 60_000,
        "1h": 60 * 60_000,
        "4h": 4 * 60 * 60_000,
    }[timeframe]
    return int(ts // span * span)


def _filter_backtest_window(frame: pd.DataFrame, start_time: str, end_time: str) -> pd.DataFrame:
    start_ms = _parse_backtest_time(start_time)
    end_ms = _parse_backtest_time(end_time)
    filtered = frame
    if start_ms is not None:
        filtered = filtered[filtered["bucket"] >= start_ms]
    if end_ms is not None:
        filtered = filtered[filtered["bucket"] <= end_ms]
    return filtered.reset_index(drop=True)


def _parse_backtest_time(value: str) -> int | None:
    if not value:
        return None
    ts = pd.to_datetime(value, utc=True, errors="coerce")
    if pd.isna(ts):
        return None
    return int(ts.timestamp() * 1000)


def _dict_to_trade_signal(signal: dict[str, Any]) -> TradeSignal:
    fields = TradeSignal.__dataclass_fields__.keys()
    return TradeSignal(**{name: signal.get(name) for name in fields})


def signal_from_frame(
    symbol: str,
    timeframe: str,
    frame: pd.DataFrame,
    f1: dict[str, Any],
    f2: dict[str, Any],
    entry_mode: str = "standard",
    indicator_profile: str = "execution",
    risk_equity: float = 10_000.0,
    risk_fraction: float = 0.005,
    min_rr: float = 1.5,
    soft_stop_enabled: bool = True,
) -> TradeSignal:
    data = _prepare(frame)
    if len(data) < 40:
        return _empty(symbol, timeframe, "Need at least 40 candles for AHYP-TDT signal logic.")

    bsl = _wick_cluster(data, "upper")
    ssl = _wick_cluster(data, "lower")
    if not bsl or not ssl:
        return _empty(symbol, timeframe, "No valid three-wick equal high/equal low liquidity pair.")

    atr = float(data["atr"].iloc[-1])
    close = float(data["close"].iloc[-1])
    nearest = _nearest_pool(close, atr, bsl["level"], ssl["level"])
    raid = _find_raid(data, nearest, bsl, ssl)
    if not raid:
        pool_level = float(bsl["level"] if nearest == "BSL" else ssl["level"])
        watch_raid = {"pool": nearest, "index": len(data) - 1, "level": pool_level, "extreme": pool_level, "status": "not swept", "reclaimed": False}
        watch_mss = {"status": "not confirmed", "level": None, "index": None}
        pdf_indicators = _pdf_indicators(
            data,
            f1,
            f2,
            bsl,
            ssl,
            nearest,
            watch_raid,
            watch_mss,
            None,
            "watch",
        )
        execution_plan = _execution_plan(data, "watch", nearest, watch_raid, None, None, None, [], None, watch_mss, f2)
        return _watch(
            symbol,
            timeframe,
            "watch",
            nearest,
            bsl,
            ssl,
            f1,
            f2,
            f"Waiting for first raid of nearest {nearest} pool.",
            pdf_indicators,
            execution_plan,
        )

    orientation = "short" if raid["pool"] == "BSL" else "long"
    mss = _market_structure_shift(data, raid, orientation)
    breaker = _breaker_zone(data, raid, orientation)
    fvg = _latest_fvg(data, raid["index"], orientation)
    unicorn = _overlap(breaker, fvg)
    entry_zone = _entry_zone(entry_mode, data, raid, mss, breaker, fvg, unicorn, orientation)
    opposing = ssl["level"] if orientation == "short" else bsl["level"]
    hard_stop = raid["extreme"] + 0.15 * atr if orientation == "short" else raid["extreme"] - 0.15 * atr
    soft = _soft_stop(data, raid, orientation) if soft_stop_enabled else hard_stop
    entry_mid = _mid(entry_zone)
    targets = _targets(data, orientation, opposing, f2)
    rr = _reward_risk(entry_mid, hard_stop, targets[-1], orientation) if entry_mid else None
    execution_plan = _execution_plan(data, orientation, nearest, raid, entry_zone, hard_stop, soft, targets, rr, mss, f2)
    units, notional = _position_size(risk_equity, risk_fraction, entry_mid, hard_stop)
    contradictions = _contradictions(f1, f2, orientation, rr, min_rr, raid, mss, unicorn)
    pdf_indicators = _pdf_indicators(data, f1, f2, bsl, ssl, nearest, raid, mss, rr, orientation)
    if indicator_profile == "pdf_math" and pdf_indicators["data_quality"]["score"] < 0.55:
        contradictions.append("PDF data quality gate below 0.55")
    confidence = _signal_confidence(f1, f2, raid, mss, unicorn, rr, min_rr, contradictions)
    if indicator_profile == "pdf_math":
        confidence = round((confidence * 0.65) + (pdf_indicators["confluence_score"] * 0.35), 2)
    status = _status(raid, mss, entry_zone, rr, min_rr, contradictions)
    if status == "armed" and execution_plan["activation_status"] != "entry trigger confirmed":
        status = execution_plan["activation_status"]
    narrative = _narrative(
        symbol,
        orientation,
        status,
        nearest,
        raid,
        mss,
        unicorn,
        rr,
        contradictions,
    )
    return TradeSignal(
        symbol=symbol,
        timeframe=timeframe,
        orientation=orientation,
        status=status,
        confidence=confidence,
        entry_mode=entry_mode,
        entry_zone=_round_zone(entry_zone),
        entry_mid=_round(entry_mid),
        hard_stop=_round(hard_stop),
        soft_stop=_round(soft),
        targets=[_round(t) for t in targets],
        rr=None if rr is None else round(rr, 2),
        position_units=None if units is None else round(units, 6),
        notional=None if notional is None else round(notional, 2),
        setup_type="AHYP-TDT breaker/FVG raid-reclaim",
        first_pool=nearest,
        raid_status=raid["status"],
        mss_status=mss["status"],
        breaker_zone=_round_zone(breaker),
        fvg_zone=_round_zone(fvg),
        unicorn_zone=_round_zone(unicorn),
        contradictions=contradictions,
        narrative=narrative,
        context={
            "f1": f1,
            "f2_state": f2.get("market_state_label"),
            "f2_confidence": f2.get("confidence_level"),
            "bsl": bsl,
            "ssl": ssl,
            "data_quality": "research",
            "indicator_profile": indicator_profile,
            "pdf_indicators": pdf_indicators,
            "execution_plan": execution_plan,
        },
    )


def _quality_trade_candidate(
    client: BinanceFuturesClient,
    package: dict[str, Any],
    cfg: ScannerConfig,
    timeframe: str,
    market_type: str,
    min_rr: float,
) -> dict[str, Any] | None:
    symbol = package["symbol"]
    tracked = bool(package.get("_tracked"))
    frame = package["_frame"]
    f2 = run_filter2(client, symbol, cfg)
    state = str(f2.get("market_state_label", "unknown"))
    signal = signal_from_frame(
        symbol,
        timeframe,
        frame,
        package,
        f2,
        indicator_profile="pdf_math",
        min_rr=min_rr,
    ).to_dict()
    pdf = signal.get("context", {}).get("pdf_indicators") or {}
    model = _entry_model_classification(signal, pdf)
    equation = _quality_equation(signal, pdf, f2, model, min_rr)
    execution_plan = signal.get("context", {}).get("execution_plan", {})
    status = signal.get("status", "watch")
    if market_type != "any" and state.lower() != market_type.lower():
        if not tracked:
            return None
        status = "no_signal"
        execution_plan = {
            "execution_action": "invalidate",
            "activation_status": f"invalidated: state changed to {state}",
            "level_to_hit": execution_plan.get("level_to_hit"),
            "level_source": execution_plan.get("level_source"),
        }
    if status == "no_signal" and tracked:
        execution_plan = {
            "execution_action": "invalidate",
            "activation_status": execution_plan.get("activation_status") or "invalidated",
            "level_to_hit": execution_plan.get("level_to_hit"),
            "level_source": execution_plan.get("level_source"),
        }
    if status == "no_signal" and equation["score"] < 0.70 and not tracked:
        return None
    show_trade_plan = execution_plan.get("execution_action") == "enter"
    return {
        "rank": 0,
        "symbol": symbol,
        "timeframe": timeframe,
        "tracked": tracked,
        "market_type": state,
        "status": status,
        "orientation": signal.get("orientation"),
        "setup_model": model["name"],
        "setup_read": model["read"],
        "quality_score": equation["score"],
        "quality_label": equation["label"],
        "entry_zone": signal.get("entry_zone"),
        "level_to_hit": execution_plan.get("level_to_hit"),
        "level_source": execution_plan.get("level_source"),
        "activation_status": execution_plan.get("activation_status"),
        "execution_action": execution_plan.get("execution_action"),
        "show_trade_plan": show_trade_plan,
        "hard_stop": signal.get("hard_stop"),
        "soft_stop": signal.get("soft_stop"),
        "hard_stop_rule": execution_plan.get("hard_stop_rule"),
        "soft_stop_rule": execution_plan.get("soft_stop_rule"),
        "targets": signal.get("targets", []),
        "tp_ladder": execution_plan.get("tp_ladder", []),
        "rr": signal.get("rr"),
        "confidence": signal.get("confidence"),
        "confluence_score": pdf.get("confluence_score", 0.0),
        "data_quality": pdf.get("data_quality", {}),
        "first_pool": signal.get("first_pool"),
        "raid_status": signal.get("raid_status"),
        "mss_status": signal.get("mss_status"),
        "equation": equation,
        "checks": model["checks"],
        "narrative": _quality_narrative(symbol, state, signal, model, equation),
    }


def _watchlist_key(symbol: str, timeframe: str, market_type: str) -> str:
    return f"{symbol}:{timeframe}:{market_type.lower()}"


def _watchlist_symbols(timeframe: str, market_type: str) -> list[str]:
    symbols = []
    for item in QUALITY_WATCHLIST.values():
        if item.get("state") == "invalidated":
            continue
        if item.get("timeframe") != timeframe:
            continue
        if market_type != "any" and item.get("market_type") not in {market_type, "any"}:
            continue
        symbols.append(str(item.get("symbol")))
    return sorted(set(symbols))


def _watchlist_snapshot(timeframe: str, market_type: str) -> dict[str, list[dict[str, Any]]]:
    out = {"processed_trades": [], "watch_rows": [], "invalidated_rows": []}
    for item in QUALITY_WATCHLIST.values():
        if item.get("timeframe") != timeframe:
            continue
        if market_type != "any" and item.get("market_type") not in {market_type, "any"}:
            continue
        row = dict(item.get("last_row") or {})
        if not row:
            continue
        row["tracked"] = True
        row["memory_state"] = item.get("state")
        if item.get("state") == "trade_ready":
            out["processed_trades"].append(row)
        elif item.get("state") == "invalidated":
            out["invalidated_rows"].append(row)
        elif item.get("state") == "watching":
            out["watch_rows"].append(row)
    return out


def _dedupe_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    deduped: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = str(row.get("symbol", "")) + ":" + str(row.get("timeframe", ""))
        deduped[key] = row
    return sorted(deduped.values(), key=lambda item: item.get("quality_score", 0.0), reverse=True)


def _mark_quality_notification(row: dict[str, Any], timeframe: str, market_type: str) -> None:
    key = _watchlist_key(str(row.get("symbol")), timeframe, market_type)
    previous = QUALITY_WATCHLIST.get(key, {}).get("last_row") or {}
    action = row.get("execution_action")
    if action not in {"enter", "invalidate"}:
        row["notify"] = False
        return
    if action == previous.get("execution_action"):
        row["notify"] = False
        return
    row["notify"] = True


def _update_quality_watchlist(row: dict[str, Any], timeframe: str, market_type: str) -> None:
    symbol = str(row.get("symbol"))
    key = _watchlist_key(symbol, timeframe, market_type)
    action = str(row.get("execution_action") or "watch")
    status = str(row.get("activation_status") or row.get("status") or "")
    should_track = action in {"watch", "arm"} or "awaiting" in status or status.startswith("level hit")
    existing = QUALITY_WATCHLIST.get(key, {})
    history = list(existing.get("history", []))[-20:]
    history.append(
        {
            "status": row.get("status"),
            "activation_status": row.get("activation_status"),
            "execution_action": action,
            "quality_score": row.get("quality_score"),
            "level_to_hit": row.get("level_to_hit"),
        }
    )
    if existing.get("state") == "trade_ready" and action != "enter":
        existing["history"] = history
        QUALITY_WATCHLIST[key] = existing
        _save_quality_watchlist()
        row["tracked"] = True
        row["memory_state"] = "trade_ready"
        return
    if action == "invalidate" or row.get("status") in {"no_signal", "blocked"}:
        row["tracked"] = True
        row["memory_state"] = "invalidated"
        QUALITY_WATCHLIST[key] = {
            "symbol": symbol,
            "timeframe": timeframe,
            "market_type": market_type,
            "state": "invalidated",
            "last_row": row,
            "history": history,
        }
        _save_quality_watchlist()
        return
    if action == "enter":
        row["tracked"] = True
        row["memory_state"] = "trade_ready"
        QUALITY_WATCHLIST[key] = {
            "symbol": symbol,
            "timeframe": timeframe,
            "market_type": market_type,
            "state": "trade_ready",
            "last_row": row,
            "history": history,
        }
        _save_quality_watchlist()
        return
    if should_track:
        row["tracked"] = True
        row["memory_state"] = "watching"
        QUALITY_WATCHLIST[key] = {
            "symbol": symbol,
            "timeframe": timeframe,
            "market_type": market_type,
            "state": "watching",
            "last_row": row,
            "history": history,
        }
        _save_quality_watchlist()
        return


def _entry_model_classification(signal: dict[str, Any], pdf: dict[str, Any]) -> dict[str, Any]:
    n = pdf.get("normalization", {})
    div = pdf.get("divergences", {})
    structure = pdf.get("structure", {})
    risk = pdf.get("risk", {})
    orientation = signal.get("orientation")
    first_pool = signal.get("first_pool")
    spot = float(n.get("spot_cvd_volume_ratio_6") or 0.0)
    futures = float(n.get("futures_cvd_volume_ratio_6") or 0.0)
    oi = float(n.get("oi_return_6") or 0.0)
    price_spot_div = float(div.get("price_vs_spot_cvd") or 0.0)
    reclaimed = bool(structure.get("raid_reclaimed"))
    mss = bool(structure.get("mss_confirmed"))
    rr = float(risk.get("rr_at_mid") or 0.0)
    checks = []
    if first_pool == "BSL" and oi > 0 and spot < 0:
        checks.append("equal highs plus OI expansion while spot CVD falls")
        name = "Equal High Absorption Short"
        read = "Short model: buy-side liquidity is visible while spot flow fails to support the push."
    elif first_pool == "SSL" and futures < 0 and oi > 0 and spot > 0:
        checks.append("equal lows plus futures selling while OI and spot CVD rise")
        name = "Equal Low Absorption Long"
        read = "Long model: sell-side liquidity is visible while spot absorption appears under futures pressure."
    elif signal.get("fvg_zone") or signal.get("unicorn_zone"):
        checks.append("imbalance or breaker/FVG overlap exists")
        checks.append("spot participation supportive" if spot * (1 if orientation == "long" else -1) > 0 else "spot participation not confirmed")
        name = "FVG / Imbalance Entry"
        read = "Retest model: use imbalance or breaker/FVG overlap as the refined execution zone."
    elif reclaimed:
        checks.append("nearest liquidity pool swept and reclaimed")
        checks.append("OI drop is noticeable" if oi < -0.001 else "OI drop not yet noticeable")
        name = "Deviation / Liquidity Sweep"
        read = "Sweep model: wait for failed raid confirmation, then target opposing external liquidity."
    else:
        checks.append("TDT pools visible but trigger incomplete")
        name = "TDT Watch"
        read = "Structure exists, but entry-model confirmation is still forming."

    if mss:
        checks.append("MSS/CHoCH confirmed")
    if rr >= 1.5:
        checks.append("RR passes minimum")
    if abs(price_spot_div) >= 0.25:
        checks.append("price/spot divergence is active")
    return {"name": name, "read": read, "checks": checks}


def _quality_equation(
    signal: dict[str, Any],
    pdf: dict[str, Any],
    f2: dict[str, Any],
    model: dict[str, Any],
    min_rr: float,
) -> dict[str, Any]:
    structure = pdf.get("structure", {})
    risk = pdf.get("risk", {})
    eff = pdf.get("efficiency", {})
    dq = pdf.get("data_quality", {})
    div = pdf.get("divergences", {})
    rr = float(signal.get("rr") or 0.0)
    cluster = float(structure.get("cluster_quality") or 0.0)
    reclaim = 1.0 if structure.get("raid_reclaimed") else 0.0
    mss = 1.0 if structure.get("mss_confirmed") else 0.0
    divergence = min(abs(float(div.get("price_vs_spot_cvd") or 0.0)) + abs(float(div.get("price_vs_futures_cvd") or 0.0)), 1.0)
    oi_evidence = min(abs(float((pdf.get("normalization") or {}).get("oi_return_6") or 0.0)) * 80, 1.0)
    htf = min(float(f2.get("confidence_level") or 0.0), 1.0)
    rr_quality = min(rr / max(min_rr * 2, 1e-9), 1.0)
    trigger = float(risk.get("trigger_score") or 0.0)
    data_quality = float(dq.get("score") or 0.0)
    participation = float(eff.get("participation_score") or 0.0)
    model_bonus = 0.08 if model["name"] != "TDT Watch" else 0.0
    penalties = 0.0
    if data_quality < 0.55:
        penalties += 0.18
    if rr and rr < min_rr:
        penalties += 0.14
    if signal.get("status") in {"blocked", "rejected_rr", "no_entry_zone"}:
        penalties += 0.18
    score = (
        cluster * 0.14
        + reclaim * 0.14
        + mss * 0.15
        + divergence * 0.12
        + oi_evidence * 0.09
        + htf * 0.12
        + rr_quality * 0.10
        + trigger * 0.08
        + data_quality * 0.04
        + participation * 0.02
        + model_bonus
        - penalties
    )
    score = round(max(0.0, min(0.98, score)), 2)
    label = "armed quality" if score >= 0.72 and signal.get("status") in {"armed", "entry trigger confirmed"} else "forming quality" if score >= 0.58 else "watch"
    return {
        "score": score,
        "label": label,
        "components": {
            "cluster": round(cluster, 3),
            "reclaim": reclaim,
            "mss": mss,
            "divergence": round(divergence, 3),
            "oi_evidence": round(oi_evidence, 3),
            "ahyp_context": round(htf, 3),
            "rr_quality": round(rr_quality, 3),
            "trigger": round(trigger, 3),
            "data_quality": round(data_quality, 3),
            "participation": round(participation, 3),
            "entry_model_bonus": model_bonus,
            "penalties": round(penalties, 3),
        },
    }


def _quality_narrative(symbol: str, state: str, signal: dict[str, Any], model: dict[str, Any], equation: dict[str, Any]) -> str:
    plan = signal.get("context", {}).get("execution_plan", {})
    level = plan.get("level_to_hit", "n/a")
    action = plan.get("execution_action", "watch")
    return (
        f"{symbol}: {model['name']} in {state} context, {equation['label']} "
        f"({int(equation['score'] * 100)}%). Action {action}; level to hit {level}. "
        f"{signal.get('raid_status')} raid, MSS {signal.get('mss_status')}, RR {signal.get('rr') or 'n/a'}. {model['read']}"
    )


def backtest_trade_signals(
    symbol: str,
    timeframe: str = "15m",
    lookback: int = 72,
    candle_limit: int = 300,
    min_rr: float = 1.5,
) -> dict[str, Any]:
    cfg = ScannerConfig(lookback=lookback, candle_limit=max(candle_limit, lookback + 10)).normalized()
    client = BinanceFuturesClient(cfg)
    normalized = normalize_symbol(symbol)
    frame = client.market_frame(normalized, timeframe, cfg.candle_limit)
    if frame.empty:
        raise RuntimeError("No aligned market data returned by Binance")
    events = []
    wins = losses = open_count = 0
    start = max(80, cfg.lookback + 10)
    for idx in range(start, len(frame) - 8):
        sub = frame.iloc[: idx + 1].copy()
        f1 = filter1_package(normalized, timeframe, sub, cfg).to_dict()
        # Use current timeframe as a lightweight F2 proxy during replay to avoid expensive 4x fetches.
        f2 = {"market_state_label": "unknown", "confidence_level": 0.0, "short_narrative": "Replay proxy."}
        sig = signal_from_frame(normalized, timeframe, sub, f1, f2, min_rr=min_rr)
        if sig.status != "armed":
            continue
        outcome = _simulate_outcome(frame.iloc[idx + 1 : idx + 9], sig)
        if outcome == "target":
            wins += 1
        elif outcome == "stop":
            losses += 1
        else:
            open_count += 1
        event = sig.to_dict()
        event["outcome"] = outcome
        event["time"] = utc_ms_to_iso(int(frame["bucket"].iloc[idx]))
        events.append(event)
    total = wins + losses
    return {
        "ok": True,
        "symbol": normalized,
        "timeframe": timeframe,
        "events": events[-50:],
        "stats": {
            "signals": len(events),
            "wins": wins,
            "losses": losses,
            "open": open_count,
            "win_rate": None if total == 0 else round(wins / total, 3),
        },
    }


def _prepare(frame: pd.DataFrame) -> pd.DataFrame:
    data = frame.sort_values("bucket").copy().reset_index(drop=True)
    prev_close = data["close"].shift(1)
    tr = pd.concat(
        [
            data["high"] - data["low"],
            (data["high"] - prev_close).abs(),
            (data["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    data["atr"] = tr.rolling(14, min_periods=5).mean().bfill()
    data["body"] = (data["close"] - data["open"]).abs()
    data["upper_wick"] = data["high"] - data[["open", "close"]].max(axis=1)
    data["lower_wick"] = data[["open", "close"]].min(axis=1) - data["low"]
    return data


def _wick_cluster(data: pd.DataFrame, side: str, max_age: int = 90) -> dict[str, Any] | None:
    recent = data.tail(max_age)
    pivots = []
    for idx, row in recent.iterrows():
        atr = max(float(row["atr"]), 1e-9)
        body = max(float(row["body"]), 1e-9)
        if side == "upper":
            wick = float(row["upper_wick"])
            level = float(row["high"])
        else:
            wick = float(row["lower_wick"])
            level = float(row["low"])
        if wick / body >= 1.2 and wick / atr >= 0.18:
            pivots.append((idx, level))
    if len(pivots) < 3:
        return None
    best = None
    for i in range(len(pivots) - 2):
        triad = pivots[i : i + 3]
        levels = [x[1] for x in triad]
        atr = float(data["atr"].iloc[triad[-1][0]])
        dispersion = max(levels) - min(levels)
        if dispersion / max(atr, 1e-9) <= 0.45:
            quality = max(0.0, 1.0 - dispersion / max(atr, 1e-9))
            candidate = {"level": sorted(levels)[1], "quality": round(quality, 3), "pivots": triad}
            if not best or candidate["quality"] > best["quality"]:
                best = candidate
    return best


def _nearest_pool(close: float, atr: float, bsl: float, ssl: float) -> str:
    d_b = abs((bsl - close) / max(atr, 1e-9))
    d_s = abs((close - ssl) / max(atr, 1e-9))
    return "BSL" if d_b <= d_s else "SSL"


def _find_raid(data: pd.DataFrame, nearest: str, bsl: dict[str, Any], ssl: dict[str, Any]) -> dict[str, Any] | None:
    recent = data.tail(14)
    for idx in reversed(recent.index):
        row = data.loc[idx]
        atr = float(row["atr"])
        if nearest == "BSL":
            level = float(bsl["level"])
            swept = float(row["high"]) > level + 0.15 * atr
            reclaimed = float(row["close"]) < level - 0.08 * atr
            if swept:
                return {
                    "pool": "BSL",
                    "index": idx,
                    "level": level,
                    "extreme": float(row["high"]),
                    "status": "swept and reclaimed" if reclaimed else "swept, waiting reclaim",
                    "reclaimed": reclaimed,
                }
        else:
            level = float(ssl["level"])
            swept = float(row["low"]) < level - 0.15 * atr
            reclaimed = float(row["close"]) > level + 0.08 * atr
            if swept:
                return {
                    "pool": "SSL",
                    "index": idx,
                    "level": level,
                    "extreme": float(row["low"]),
                    "status": "swept and reclaimed" if reclaimed else "swept, waiting reclaim",
                    "reclaimed": reclaimed,
                }
    return None


def _market_structure_shift(data: pd.DataFrame, raid: dict[str, Any], orientation: str) -> dict[str, Any]:
    pre = data.iloc[max(0, raid["index"] - 18) : raid["index"]]
    post = data.iloc[raid["index"] :]
    if pre.empty or post.empty:
        return {"status": "not confirmed", "level": None, "index": None}
    if orientation == "short":
        protected = float(pre["low"].tail(8).min())
        hits = post[(post["close"] < protected - 0.12 * post["atr"]) & (post["body"] / post["atr"] >= 0.35)]
    else:
        protected = float(pre["high"].tail(8).max())
        hits = post[(post["close"] > protected + 0.12 * post["atr"]) & (post["body"] / post["atr"] >= 0.35)]
    if hits.empty:
        return {"status": "not confirmed", "level": protected, "index": None}
    return {"status": "confirmed", "level": protected, "index": int(hits.index[0])}


def _latest_fvg(data: pd.DataFrame, start: int, orientation: str) -> tuple[float, float] | None:
    search = data.iloc[max(2, start) :]
    zones = []
    for idx in search.index:
        if idx < 2:
            continue
        a = data.loc[idx - 2]
        c = data.loc[idx]
        if orientation == "long" and float(a["high"]) < float(c["low"]):
            zones.append((float(a["high"]), float(c["low"])))
        elif orientation == "short" and float(a["low"]) > float(c["high"]):
            zones.append((float(c["high"]), float(a["low"])))
    return zones[-1] if zones else None


def _breaker_zone(data: pd.DataFrame, raid: dict[str, Any], orientation: str) -> tuple[float, float] | None:
    pre = data.iloc[max(0, raid["index"] - 10) : raid["index"] + 1]
    if pre.empty:
        return None
    if orientation == "long":
        candles = pre[pre["close"] < pre["open"]]
    else:
        candles = pre[pre["close"] > pre["open"]]
    if candles.empty:
        row = pre.iloc[-1]
    else:
        row = candles.iloc[-1]
    return (float(row["low"]), float(row["high"]))


def _overlap(a: tuple[float, float] | None, b: tuple[float, float] | None) -> tuple[float, float] | None:
    if not a or not b:
        return None
    lo = max(min(a), min(b))
    hi = min(max(a), max(b))
    return (lo, hi) if lo < hi else None


def _entry_zone(
    mode: str,
    data: pd.DataFrame,
    raid: dict[str, Any],
    mss: dict[str, Any],
    breaker: tuple[float, float] | None,
    fvg: tuple[float, float] | None,
    unicorn: tuple[float, float] | None,
    orientation: str,
) -> tuple[float, float] | None:
    if mode == "aggressive" and raid["reclaimed"]:
        close = float(data["close"].iloc[raid["index"]])
        atr = float(data["atr"].iloc[raid["index"]])
        return (close - 0.05 * atr, close + 0.05 * atr)
    if mode == "standard" and mss["status"] == "confirmed":
        idx = mss["index"]
        close = float(data["close"].loc[idx])
        atr = float(data["atr"].loc[idx])
        return (close - 0.08 * atr, close + 0.08 * atr)
    return unicorn or fvg or breaker


def _soft_stop(data: pd.DataFrame, raid: dict[str, Any], orientation: str) -> float:
    row = data.iloc[-1]
    atr = float(row["atr"])
    if orientation == "short":
        return float(raid["level"] + 0.35 * atr)
    return float(raid["level"] - 0.35 * atr)


def _execution_plan(
    data: pd.DataFrame,
    orientation: str,
    nearest: str,
    raid: dict[str, Any],
    entry_zone: tuple[float, float] | None,
    hard_stop: float | None,
    soft_stop: float | None,
    targets: list[float],
    rr: float | None,
    mss: dict[str, Any],
    f2: dict[str, Any],
) -> dict[str, Any]:
    close = float(data["close"].iloc[-1])
    atr = max(float(data["atr"].iloc[-1]), 1e-9)
    level = _level_to_hit(orientation, nearest, raid, entry_zone, f2)
    hit = _level_hit(data, orientation, level, atr)
    reaction = _reaction_visible(data, orientation, level, atr)
    activation_status = _activation_status(hit, reaction, raid, mss, entry_zone)
    action = _execution_action(activation_status, rr)
    hard_reason = "Structural failure: stop is beyond the failed raid/sweep boundary."
    if orientation == "long":
        soft_reason = "Participation failure: reclaim fades, price loses the entry level, or rotates back into value."
        trigger = "Trade long only after price hits the level, rejects lower prices, reclaims, and keeps AHYP/flow support."
    elif orientation == "short":
        soft_reason = "Participation failure: rejection fades, price accepts back above the entry level, or rotates back into value."
        trigger = "Trade short only after price hits the level, rejects higher prices, reclaims lower, and keeps AHYP/flow support."
    else:
        soft_reason = "Participation failure after level touch."
        trigger = "Wait for level hit and visible reaction before trading."
    tp = _target_ladder(close, orientation, targets)
    return {
        "activation_status": activation_status,
        "execution_action": action,
        "level_to_hit": _round(level),
        "level_source": _level_source(orientation, nearest, entry_zone),
        "current_price": _round(close),
        "distance_to_level": _round(abs(close - level)),
        "distance_to_level_atr": round(abs(close - level) / atr, 3),
        "level_hit": hit,
        "reaction_visible": reaction,
        "entry_trigger": trigger,
        "entry_zone": _round_zone(entry_zone),
        "entry_mid": _round(_mid(entry_zone)),
        "soft_stop": _round(soft_stop),
        "soft_stop_rule": soft_reason,
        "hard_stop": _round(hard_stop),
        "hard_stop_rule": hard_reason,
        "tp_ladder": tp,
        "rr_at_entry": None if rr is None else round(rr, 2),
        "invalidation": "Acceptance beyond hard stop or reclaimed structure against the trade invalidates the thesis.",
    }


def _level_to_hit(
    orientation: str,
    nearest: str,
    raid: dict[str, Any],
    entry_zone: tuple[float, float] | None,
    f2: dict[str, Any],
) -> float:
    if entry_zone:
        return max(entry_zone) if orientation == "short" else min(entry_zone)
    profile = ((f2.get("signals") or {}).get("1h", {}) or {}).get("key_metrics_used", {}).get("volume_profile", {})
    if orientation == "long":
        for key in ("val", "poc"):
            if isinstance(profile.get(key), (int, float)):
                return float(profile[key])
    if orientation == "short":
        for key in ("vah", "poc"):
            if isinstance(profile.get(key), (int, float)):
                return float(profile[key])
    return float(raid.get("level", raid.get("extreme", 0.0)))


def _level_source(orientation: str, nearest: str, entry_zone: tuple[float, float] | None) -> str:
    if entry_zone:
        if orientation == "long":
            return "entry-zone lower edge / FVG-breaker retest / equal-low reaction"
        if orientation == "short":
            return "entry-zone upper edge / FVG-breaker retest / equal-high reaction"
    if nearest == "SSL":
        return "sell-side liquidity / equal-low sweep level"
    if nearest == "BSL":
        return "buy-side liquidity / equal-high sweep level"
    return "nearest AHYP/TDT execution level"


def _level_hit(data: pd.DataFrame, orientation: str, level: float, atr: float) -> bool:
    recent = data.tail(3)
    pad = 0.03 * atr
    if orientation == "long":
        return bool((recent["low"] <= level + pad).any())
    if orientation == "short":
        return bool((recent["high"] >= level - pad).any())
    return False


def _reaction_visible(data: pd.DataFrame, orientation: str, level: float, atr: float) -> bool:
    row = data.iloc[-1]
    body = abs(float(row["close"]) - float(row["open"]))
    if orientation == "long":
        reclaim = float(row["close"]) > level + 0.05 * atr
        wick_reject = float(row["low"]) <= level and float(row["close"]) > float(row["open"])
        displacement = body / atr >= 0.25 and float(row["close"]) > float(row["open"])
        return reclaim and (wick_reject or displacement)
    if orientation == "short":
        reclaim = float(row["close"]) < level - 0.05 * atr
        wick_reject = float(row["high"]) >= level and float(row["close"]) < float(row["open"])
        displacement = body / atr >= 0.25 and float(row["close"]) < float(row["open"])
        return reclaim and (wick_reject or displacement)
    return False


def _activation_status(
    level_hit: bool,
    reaction_visible: bool,
    raid: dict[str, Any],
    mss: dict[str, Any],
    entry_zone: tuple[float, float] | None,
) -> str:
    if not entry_zone:
        return "awaiting valid entry level"
    if not level_hit:
        return "awaiting level to hit trade"
    if not reaction_visible:
        return "level hit - awaiting reaction"
    if not raid.get("reclaimed"):
        return "level hit - awaiting reclaim"
    if mss.get("status") != "confirmed":
        return "level hit - awaiting MSS"
    return "entry trigger confirmed"


def _execution_action(activation_status: str, rr: float | None) -> str:
    if activation_status == "entry trigger confirmed" and (rr or 0.0) >= 1.5:
        return "enter"
    if activation_status.startswith("level hit"):
        return "arm"
    if activation_status.startswith("awaiting"):
        return "watch"
    return "ignore"


def _target_ladder(close: float, orientation: str, targets: list[float]) -> list[dict[str, Any]]:
    ladder = []
    labels = ["TP1", "TP2", "TP3", "Final TP"]
    clean_targets = [float(t) for t in targets if t is not None]
    if orientation == "long":
        clean_targets = [t for t in clean_targets if t > close]
        clean_targets = sorted(set(clean_targets))
    elif orientation == "short":
        clean_targets = [t for t in clean_targets if t < close]
        clean_targets = sorted(set(clean_targets), reverse=True)
    for idx, target in enumerate(clean_targets):
        label = labels[min(idx, len(labels) - 1)]
        if idx == len(clean_targets) - 1:
            reason = "opposing external liquidity / doctrinal TDT objective"
        elif idx == 0:
            reason = "nearest profile/internal liquidity objective"
        else:
            reason = "intermediate profile or liquidity objective"
        ladder.append({"label": label, "price": _round(target), "reason": reason})
    return ladder


def _targets(data: pd.DataFrame, orientation: str, opposing: float, f2: dict[str, Any]) -> list[float]:
    metrics = (f2.get("signals") or {}).get("1h", {}).get("key_metrics_used", {})
    profile = metrics.get("volume_profile") or {}
    close = float(data["close"].iloc[-1])
    candidates = []
    for key in ("poc", "vah", "val"):
        val = profile.get(key)
        if isinstance(val, (int, float)):
            if orientation == "long" and val > close:
                candidates.append(float(val))
            if orientation == "short" and val < close:
                candidates.append(float(val))
    candidates.append(float(opposing))
    if orientation == "long":
        return sorted(set(candidates))
    return sorted(set(candidates), reverse=True)


def _reward_risk(entry: float, stop: float, target: float, orientation: str) -> float:
    risk = abs(entry - stop)
    if risk <= 0:
        return 0.0
    reward = target - entry if orientation == "long" else entry - target
    return max(0.0, reward / risk)


def _position_size(equity: float, risk_fraction: float, entry: float | None, stop: float | None) -> tuple[float | None, float | None]:
    if not entry or not stop:
        return None, None
    risk = abs(entry - stop)
    if risk <= 0:
        return None, None
    units = equity * risk_fraction / risk
    return units, units * entry


def _pdf_indicators(
    data: pd.DataFrame,
    f1: dict[str, Any],
    f2: dict[str, Any],
    bsl: dict[str, Any],
    ssl: dict[str, Any],
    nearest: str,
    raid: dict[str, Any],
    mss: dict[str, Any],
    rr: float | None,
    orientation: str,
) -> dict[str, Any]:
    k = min(6, max(1, len(data) - 1))
    n = min(24, len(data))
    recent = data.tail(n).copy()
    recent["spot_cvd"] = recent["spot_cvd_delta"].cumsum()
    recent["futures_cvd"] = recent["futures_cvd_delta"].cumsum()
    atr = max(float(data["atr"].iloc[-1]), 1e-9)
    close = float(data["close"].iloc[-1])
    prev_close = float(data["close"].iloc[-1 - k])
    prev_oi = max(float(data["oi"].iloc[-1 - k]), 1e-9)
    volume_sum = max(float(data["quote_volume"].tail(k).sum()), 1.0)
    price_norm = (close - prev_close) / atr
    spot_norm = float(data["spot_cvd_delta"].tail(k).sum()) / volume_sum
    futures_norm = float(data["futures_cvd_delta"].tail(k).sum()) / volume_sum
    oi_norm = (float(data["oi"].iloc[-1]) - prev_oi) / prev_oi
    price_slope = _ols_slope(_zscore(recent["close"] / recent["atr"].replace(0, pd.NA)))
    spot_slope = _ols_slope(_zscore(recent["spot_cvd"]))
    futures_slope = _ols_slope(_zscore(recent["futures_cvd"]))
    oi_slope = _ols_slope(_zscore(recent["oi"]))
    price_path = float(recent["close"].diff().abs().sum())
    price_efficiency = abs(close - float(recent["close"].iloc[0])) / max(price_path, 1e-9)
    pool_level = float(bsl["level"] if nearest == "BSL" else ssl["level"])
    pool_distance_atr = abs(close - pool_level) / atr
    data_quality = _data_quality(data)
    cluster_quality = round(min(float(bsl["quality"]), float(ssl["quality"])), 3)
    trigger_score = 0.0
    trigger_score += 0.35 if raid.get("reclaimed") else 0.0
    trigger_score += 0.35 if mss.get("status") == "confirmed" else 0.0
    trigger_score += min((rr or 0.0) / 3.0, 1.0) * 0.30
    participation_score = min(
        1.0,
        (
            abs(price_slope)
            + abs(spot_slope)
            + abs(futures_slope)
            + min(abs(oi_slope), 1.0)
        )
        / 4.0,
    )
    confluence = (
        min(float(f1.get("f1_confidence") or 0), 1.0) * 0.22
        + min(float(f2.get("confidence_level") or 0), 1.0) * 0.22
        + cluster_quality * 0.16
        + trigger_score * 0.20
        + data_quality["score"] * 0.12
        + participation_score * 0.08
    )
    return {
        "profile": "AHYP x TDT PDF math",
        "normalization": {
            "price_atr_return_6": round(price_norm, 4),
            "spot_cvd_volume_ratio_6": round(spot_norm, 6),
            "futures_cvd_volume_ratio_6": round(futures_norm, 6),
            "oi_return_6": round(oi_norm, 6),
        },
        "slopes": {
            "price": round(price_slope, 4),
            "spot_cvd": round(spot_slope, 4),
            "futures_cvd": round(futures_slope, 4),
            "open_interest": round(oi_slope, 4),
        },
        "divergences": {
            "price_vs_spot_cvd": round(price_slope - spot_slope, 4),
            "price_vs_futures_cvd": round(price_slope - futures_slope, 4),
            "spot_vs_futures_cvd": round(spot_slope - futures_slope, 4),
        },
        "structure": {
            "bsl_quality": bsl["quality"],
            "ssl_quality": ssl["quality"],
            "cluster_quality": cluster_quality,
            "nearest_pool": nearest,
            "pool_distance_atr": round(pool_distance_atr, 3),
            "raid_reclaimed": bool(raid.get("reclaimed")),
            "mss_confirmed": mss.get("status") == "confirmed",
        },
        "efficiency": {
            "price_path_efficiency": round(price_efficiency, 4),
            "participation_score": round(participation_score, 4),
        },
        "risk": {
            "rr_at_mid": None if rr is None else round(rr, 2),
            "trigger_score": round(trigger_score, 4),
            "orientation": orientation,
        },
        "data_quality": data_quality,
        "confluence_score": round(max(0.0, min(0.96, confluence)), 2),
    }


def _pdf_indicator_groups(pdf: dict[str, Any]) -> list[dict[str, Any]]:
    n = pdf.get("normalization", {})
    slopes = pdf.get("slopes", {})
    div = pdf.get("divergences", {})
    structure = pdf.get("structure", {})
    efficiency = pdf.get("efficiency", {})
    risk = pdf.get("risk", {})
    dq = pdf.get("data_quality", {})
    return [
        {
            "title": "Normalization",
            "read": "Compares raw movement across coins by scaling price with ATR, CVD with traded volume, and OI with prior OI.",
            "items": [
                _indicator_item("Price ATR return", n.get("price_atr_return_6"), "impulsive up" if n.get("price_atr_return_6", 0) > 1 else "impulsive down" if n.get("price_atr_return_6", 0) < -1 else "contained", "Price move over the last trigger window measured in ATR units."),
                _indicator_item("Spot CVD / volume", n.get("spot_cvd_volume_ratio_6"), _flow_read(n.get("spot_cvd_volume_ratio_6")), "Spot aggressive flow normalized by recent volume."),
                _indicator_item("Futures CVD / volume", n.get("futures_cvd_volume_ratio_6"), _flow_read(n.get("futures_cvd_volume_ratio_6")), "Futures aggressive flow normalized by recent volume."),
                _indicator_item("OI return", n.get("oi_return_6"), "leverage expanding" if n.get("oi_return_6", 0) > 0.002 else "leverage unwinding" if n.get("oi_return_6", 0) < -0.002 else "flat commitment", "Open interest change as a share of prior OI."),
            ],
        },
        {
            "title": "Slope And Divergence",
            "read": "Tests whether price, spot flow, futures flow, and OI are moving together or separating.",
            "items": [
                _indicator_item("Price slope", slopes.get("price"), _slope_read(slopes.get("price")), "OLS slope of normalized price."),
                _indicator_item("Spot CVD slope", slopes.get("spot_cvd"), _slope_read(slopes.get("spot_cvd")), "OLS slope of spot CVD."),
                _indicator_item("Futures CVD slope", slopes.get("futures_cvd"), _slope_read(slopes.get("futures_cvd")), "OLS slope of futures CVD."),
                _indicator_item("OI slope", slopes.get("open_interest"), _slope_read(slopes.get("open_interest")), "OLS slope of open interest."),
                _indicator_item("Price vs spot divergence", div.get("price_vs_spot_cvd"), _divergence_read(div.get("price_vs_spot_cvd")), "Positive means price is stronger than spot flow; negative means spot flow is stronger than price."),
                _indicator_item("Price vs futures divergence", div.get("price_vs_futures_cvd"), _divergence_read(div.get("price_vs_futures_cvd")), "Positive means price is stronger than futures flow; negative means futures flow is stronger than price."),
                _indicator_item("Spot vs futures divergence", div.get("spot_vs_futures_cvd"), _divergence_read(div.get("spot_vs_futures_cvd")), "Positive leans real-capital leadership; negative leans leverage leadership."),
            ],
        },
        {
            "title": "TDT Structure",
            "read": "Checks equal-high/equal-low quality, nearest pool, raid state, and structural confirmation.",
            "items": [
                _indicator_item("Cluster quality", structure.get("cluster_quality"), "clean pool" if structure.get("cluster_quality", 0) >= 0.65 else "messy pool", "Tightness of the three-wick liquidity cluster."),
                _indicator_item("Nearest pool", structure.get("nearest_pool"), "sell-side liquidity" if structure.get("nearest_pool") == "SSL" else "buy-side liquidity" if structure.get("nearest_pool") == "BSL" else "unknown", "The liquidity pool expected to be raided first."),
                _indicator_item("Pool distance ATR", structure.get("pool_distance_atr"), "nearby" if structure.get("pool_distance_atr", 99) <= 1 else "distant", "Distance from current price to nearest pool in ATR units."),
                _indicator_item("Raid reclaimed", structure.get("raid_reclaimed"), "confirmed" if structure.get("raid_reclaimed") else "not confirmed", "Whether price swept and closed back through the liquidity boundary."),
                _indicator_item("MSS confirmed", structure.get("mss_confirmed"), "confirmed" if structure.get("mss_confirmed") else "not confirmed", "Whether the post-raid move displaced through recent structure."),
            ],
        },
        {
            "title": "Efficiency, Risk, Data",
            "read": "Checks whether the move is efficient, whether trigger/RR are acceptable, and whether data quality permits trust.",
            "items": [
                _indicator_item("Price path efficiency", efficiency.get("price_path_efficiency"), "clean travel" if efficiency.get("price_path_efficiency", 0) >= 0.45 else "choppy travel", "Net price travel divided by total path length."),
                _indicator_item("Participation score", efficiency.get("participation_score"), "broad participation" if efficiency.get("participation_score", 0) >= 0.35 else "thin participation", "How much price, CVD, and OI slopes agree in magnitude."),
                _indicator_item("Trigger score", risk.get("trigger_score"), "trigger mature" if risk.get("trigger_score", 0) >= 0.65 else "trigger incomplete", "Raid, MSS, and RR confluence."),
                _indicator_item("RR at mid", risk.get("rr_at_mid"), "acceptable" if (risk.get("rr_at_mid") or 0) >= 1.5 else "weak or unavailable", "Reward-to-risk from the midpoint of the entry zone."),
                _indicator_item("Data quality", dq.get("score"), dq.get("label", "unknown"), "Coverage, freshness, continuity, and spot/futures agreement."),
            ],
        },
    ]


def _indicator_item(name: str, value: Any, read: str, detail: str) -> dict[str, Any]:
    return {"name": name, "value": value, "read": read, "detail": detail}


def _flow_read(value: Any) -> str:
    val = float(value or 0)
    if val > 0.01:
        return "aggressive buying"
    if val < -0.01:
        return "aggressive selling"
    return "muted flow"


def _slope_read(value: Any) -> str:
    val = float(value or 0)
    if val > 0.05:
        return "rising"
    if val < -0.05:
        return "falling"
    return "flat"


def _divergence_read(value: Any) -> str:
    val = float(value or 0)
    if val > 0.25:
        return "price leading"
    if val < -0.25:
        return "flow leading"
    return "aligned"


def _zscore(series: pd.Series) -> pd.Series:
    clean = pd.to_numeric(series, errors="coerce").ffill().fillna(0.0)
    std = clean.std(ddof=0)
    if not std:
        return clean * 0.0
    return (clean - clean.mean()) / std


def _ols_slope(series: pd.Series) -> float:
    values = [float(x) for x in series.tail(min(24, len(series))).fillna(0.0)]
    if len(values) < 2:
        return 0.0
    mean_x = (len(values) - 1) / 2
    mean_y = sum(values) / len(values)
    denom = sum((i - mean_x) ** 2 for i in range(len(values)))
    if denom <= 0:
        return 0.0
    return sum((i - mean_x) * (y - mean_y) for i, y in enumerate(values)) / denom


def _data_quality(data: pd.DataFrame) -> dict[str, Any]:
    recent = data.tail(min(72, len(data)))
    coverage = min(1.0, len(recent) / 72)
    continuity = 1.0
    if len(recent) > 3:
        diffs = recent["bucket"].diff().dropna()
        continuity = float((diffs == diffs.mode().iloc[0]).mean()) if not diffs.empty else 1.0
    freshness = 1.0
    spot_sum = float(recent["spot_cvd_delta"].sum())
    futures_sum = float(recent["futures_cvd_delta"].sum())
    if abs(spot_sum) < 1e-9:
        cross_venue = 0.55
    else:
        cross_venue = 1.0 if spot_sum * futures_sum >= 0 else 0.65
    score = coverage * 0.30 + freshness * 0.20 + continuity * 0.25 + cross_venue * 0.25
    label = "good" if score >= 0.75 else "partial" if score >= 0.55 else "weak"
    return {
        "score": round(score, 3),
        "label": label,
        "coverage": round(coverage, 3),
        "freshness": round(freshness, 3),
        "continuity": round(continuity, 3),
        "cross_venue_agreement": round(cross_venue, 3),
    }


def _contradictions(
    f1: dict[str, Any],
    f2: dict[str, Any],
    orientation: str,
    rr: float | None,
    min_rr: float,
    raid: dict[str, Any],
    mss: dict[str, Any],
    unicorn: tuple[float, float] | None,
) -> list[str]:
    out = []
    state = f2.get("market_state_label")
    if orientation == "long" and state in {"distribution", "trap pump", "leveraged blow-off"}:
        out.append(f"F2 state {state} conflicts with long orientation")
    if orientation == "short" and state in {"accumulation", "trap reversal"}:
        out.append(f"F2 state {state} conflicts with short orientation")
    if not raid.get("reclaimed"):
        out.append("raid has not reclaimed liquidity boundary")
    if mss["status"] != "confirmed":
        out.append("MSS/CHoCH not confirmed")
    if not unicorn:
        out.append("breaker/FVG overlap not present")
    if rr is None or rr < min_rr:
        out.append(f"RR below minimum {min_rr}")
    if f1.get("radar_action") == "discard":
        out.append("F1 vector discarded the market")
    return out


def _signal_confidence(
    f1: dict[str, Any],
    f2: dict[str, Any],
    raid: dict[str, Any],
    mss: dict[str, Any],
    unicorn: tuple[float, float] | None,
    rr: float | None,
    min_rr: float,
    contradictions: list[str],
) -> float:
    score = 0.15
    score += 0.15 if raid.get("reclaimed") else 0.0
    score += 0.18 if mss["status"] == "confirmed" else 0.0
    score += 0.14 if unicorn else 0.0
    score += min(float(f1.get("f1_confidence") or 0), 1.0) * 0.14
    score += min(float(f2.get("confidence_level") or 0), 1.0) * 0.16
    score += 0.12 if rr and rr >= min_rr else 0.0
    score -= min(0.30, len(contradictions) * 0.06)
    return round(max(0.0, min(0.96, score)), 2)


def _status(
    raid: dict[str, Any],
    mss: dict[str, Any],
    entry_zone: tuple[float, float] | None,
    rr: float | None,
    min_rr: float,
    contradictions: list[str],
) -> str:
    if not raid.get("reclaimed"):
        return "watch"
    if mss["status"] != "confirmed":
        return "pending_mss"
    if not entry_zone:
        return "no_entry_zone"
    if rr is None:
        return "awaiting level to hit trade"
    if rr is None or rr < min_rr:
        return "rejected_rr"
    hard_blocks = [c for c in contradictions if "conflicts" in c or "discarded" in c]
    return "blocked" if hard_blocks else "armed"


def _narrative(
    symbol: str,
    orientation: str,
    status: str,
    nearest: str,
    raid: dict[str, Any],
    mss: dict[str, Any],
    unicorn: tuple[float, float] | None,
    rr: float | None,
    contradictions: list[str],
) -> str:
    text = (
        f"{symbol} {orientation.upper()} {status}: nearest pool was {nearest}; "
        f"raid is {raid['status']}; MSS is {mss['status']}; "
        f"breaker/FVG overlap {'found' if unicorn else 'not found'}; RR {rr:.2f}."
        if rr is not None
        else f"{symbol} {orientation.upper()} {status}: structure incomplete."
    )
    if contradictions:
        text += " Blocks: " + "; ".join(contradictions[:4]) + "."
    return text


def _simulate_outcome(future: pd.DataFrame, sig: TradeSignal) -> str:
    if sig.entry_mid is None or sig.hard_stop is None or not sig.targets:
        return "open"
    target = sig.targets[-1]
    for _, row in future.iterrows():
        if sig.orientation == "long":
            if float(row["low"]) <= sig.hard_stop:
                return "stop"
            if float(row["high"]) >= target:
                return "target"
        else:
            if float(row["high"]) >= sig.hard_stop:
                return "stop"
            if float(row["low"]) <= target:
                return "target"
    return "open"


def _watch(
    symbol: str,
    timeframe: str,
    status: str,
    nearest: str,
    bsl: dict[str, Any],
    ssl: dict[str, Any],
    f1: dict[str, Any],
    f2: dict[str, Any],
    narrative: str,
    pdf_indicators: dict[str, Any] | None = None,
    execution_plan: dict[str, Any] | None = None,
) -> TradeSignal:
    return TradeSignal(
        symbol=symbol,
        timeframe=timeframe,
        orientation="watch",
        status=status,
        confidence=0.0,
        entry_mode="none",
        entry_zone=None,
        entry_mid=None,
        hard_stop=None,
        soft_stop=None,
        targets=[],
        rr=None,
        position_units=None,
        notional=None,
        setup_type="AHYP-TDT watch",
        first_pool=nearest,
        raid_status="not swept",
        mss_status="not confirmed",
        breaker_zone=None,
        fvg_zone=None,
        unicorn_zone=None,
        contradictions=[],
        narrative=narrative,
        context={
            "f1": f1,
            "f2_state": f2.get("market_state_label"),
            "bsl": bsl,
            "ssl": ssl,
            "pdf_indicators": pdf_indicators,
            "execution_plan": execution_plan,
        },
    )


def _empty(symbol: str, timeframe: str, reason: str) -> TradeSignal:
    return TradeSignal(
        symbol=symbol,
        timeframe=timeframe,
        orientation="none",
        status="no_signal",
        confidence=0.0,
        entry_mode="none",
        entry_zone=None,
        entry_mid=None,
        hard_stop=None,
        soft_stop=None,
        targets=[],
        rr=None,
        position_units=None,
        notional=None,
        setup_type="none",
        first_pool="none",
        raid_status="none",
        mss_status="none",
        breaker_zone=None,
        fvg_zone=None,
        unicorn_zone=None,
        contradictions=[reason],
        narrative=reason,
        context={},
    )


def _mid(zone: tuple[float, float] | None) -> float | None:
    if not zone:
        return None
    return (min(zone) + max(zone)) / 2


def _round(value: float | None) -> float | None:
    return None if value is None else round(float(value), 8)


def _round_zone(zone: tuple[float, float] | None) -> tuple[float, float] | None:
    if not zone:
        return None
    return (_round(min(zone)), _round(max(zone)))
