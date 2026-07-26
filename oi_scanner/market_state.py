from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd

from .binance import utc_ms_to_iso
from .config import ScannerConfig, TIMEFRAMES


REGIMES = (
    "continuation",
    "accumulation",
    "distribution",
    "absorption",
    "exhaustion",
    "capitulation",
    "chop / drainage",
    "trap pump",
    "trap reversal",
    "leveraged blow-off",
)


@dataclass(frozen=True)
class VolumeProfile:
    poc: float | None
    vah: float | None
    val: float | None
    hvn: list[float]
    lvn: list[float]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MarketFeatures:
    timestamp: int
    time: str
    close: float
    price_delta_pct: float
    price_trend_pct: float
    oi_delta: float
    oi_delta_pct: float
    oi_trend_pct: float
    spot_cvd_delta: float
    spot_cvd_trend: float
    futures_cvd_delta: float
    futures_cvd_trend: float
    volume_delta: float
    volume_ratio: float
    oi_z: float | None
    profile: VolumeProfile
    acceptance_vs_rejection: str

    def to_metrics(self) -> dict[str, Any]:
        return {
            "close": round(self.close, 6),
            "price_delta_pct": round(self.price_delta_pct, 4),
            "price_trend_pct": round(self.price_trend_pct, 4),
            "oi_delta": round(self.oi_delta, 4),
            "oi_delta_pct": round(self.oi_delta_pct, 4),
            "oi_trend_pct": round(self.oi_trend_pct, 4),
            "spot_cvd_delta": round(self.spot_cvd_delta, 2),
            "spot_cvd_trend": round(self.spot_cvd_trend, 2),
            "futures_cvd_delta": round(self.futures_cvd_delta, 2),
            "futures_cvd_trend": round(self.futures_cvd_trend, 2),
            "volume_delta": round(self.volume_delta, 2),
            "volume_ratio": round(self.volume_ratio, 4),
            "oi_z": None if self.oi_z is None else round(self.oi_z, 4),
            "volume_profile": self.profile.to_dict(),
        }


def interpret_timeframes(
    symbol: str,
    frames: dict[str, pd.DataFrame],
    config: ScannerConfig,
) -> dict[str, Any]:
    reports: dict[str, dict[str, Any]] = {}
    for timeframe in TIMEFRAMES:
        frame = frames.get(timeframe)
        if frame is None or frame.empty:
            continue
        reports[timeframe] = interpret_frame(symbol, timeframe, frame, config)

    primary = reports.get("1h") or next(iter(reports.values()), None)
    one_hour_trend = _label_trend(reports.get("1h"))
    four_hour_bias = _label_trend(reports.get("4h"))
    alignment = _timeframe_alignment(reports)
    for report in reports.values():
        report["timeframe_alignment"] = alignment
    alerts = _dashboard_items(symbol, reports)

    return {
        "symbol": symbol,
        "one_hour_trend": one_hour_trend,
        "four_hour_bias": four_hour_bias,
        "timeframe_alignment": alignment,
        "market_state_label": primary.get("market_state_label") if primary else "unknown",
        "main_interpretation": primary.get("main_interpretation") if primary else "No market state available.",
        "short_narrative": primary.get("short_narrative") if primary else "Insufficient data.",
        "confidence_level": primary.get("confidence_level") if primary else 0.0,
        "signals": reports,
        "alerts": alerts,
        "alert_count": len(alerts),
    }


def interpret_frame(
    symbol: str,
    timeframe: str,
    frame: pd.DataFrame,
    config: ScannerConfig,
) -> dict[str, Any]:
    data = _prepare_frame(frame, config)
    if data.empty or len(data) < 14:
        return _empty_report(symbol, timeframe)

    history = _state_history(symbol, timeframe, data, config)
    prior = history[-2] if len(history) >= 2 else None
    features = extract_features(data, config)
    scores, evidence = score_regimes(features, prior)
    label = max(scores, key=scores.get)
    confidence = _confidence(scores, evidence[label])
    divergence_flags = _divergence_flags(features)
    transition = _transition_text(prior, label)

    report = {
        "symbol": symbol,
        "timeframe": timeframe,
        "timestamp": features.timestamp,
        "time": features.time,
        "market_state_label": label,
        "state": label,
        "regime_score_breakdown": {key: round(value, 3) for key, value in scores.items()},
        "main_interpretation": _main_interpretation(label, features),
        "divergence_flags": divergence_flags,
        "acceptance_vs_rejection": features.acceptance_vs_rejection,
        "confidence_level": confidence,
        "short_narrative": _narrative(label, features, divergence_flags, transition, confidence),
        "key_metrics_used": features.to_metrics(),
        "timeframe_alignment": {},
        "state_transition": transition,
        "history": history[-8:],
        "evidence": evidence[label],
        # Compatibility fields keep the existing UI components and old endpoint shape alive.
        "alert": confidence >= 0.52,
        "alert_reason": _narrative(label, features, divergence_flags, transition, confidence),
        "oi": round(float(data["oi"].iloc[-1]), 4),
        "oi_delta": round(features.oi_delta, 4),
        "oi_z": None if features.oi_z is None else round(features.oi_z, 4),
        "volume": round(float(data["quote_volume"].iloc[-1]), 2),
        "volume_delta": round(features.volume_delta, 2),
        "volume_ratio": round(features.volume_ratio, 4),
        "oi_up_streak": int(_streak(data["oi_delta"] > 0).iloc[-1]),
    }
    return report


def replay_market_states(
    symbol: str,
    timeframe: str,
    frame: pd.DataFrame,
    config: ScannerConfig,
) -> dict[str, Any]:
    data = _prepare_frame(frame, config)
    if data.empty:
        return {"symbol": symbol, "timeframe": timeframe, "alerts": [], "stats": {}}

    alerts: list[dict[str, Any]] = []
    labels: list[str] = []
    start = max(14, config.normalized().lookback)
    prior_label: str | None = None
    for idx in range(start, len(data)):
        sub = data.iloc[: idx + 1].copy()
        features = _extract_features_prepared(sub, config)
        scores, evidence = score_regimes(features, prior_label)
        label = max(scores, key=scores.get)
        confidence = _confidence(scores, evidence[label])
        divergence_flags = _divergence_flags(features)
        transition = _transition_text(prior_label, label)
        labels.append(label)
        prior_label = label
        if confidence >= 0.52:
            alerts.append(
                {
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "time": features.time,
                    "state": label,
                    "reason": _narrative(label, features, divergence_flags, transition, confidence),
                    "oi_z": None if features.oi_z is None else round(features.oi_z, 4),
                    "volume_ratio": round(features.volume_ratio, 4),
                    "confidence_level": confidence,
                }
            )

    state_counts = {regime: labels.count(regime) for regime in REGIMES}
    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "candles": int(len(data)),
        "alerts": alerts,
        "stats": {
            "alert_count": len(alerts),
            "state_counts": state_counts,
            "lookback": config.normalized().lookback,
        },
    }


def extract_features(frame: pd.DataFrame, config: ScannerConfig) -> MarketFeatures:
    data = _prepare_frame(frame, config.normalized())
    return _extract_features_prepared(data, config)


def _extract_features_prepared(frame: pd.DataFrame, config: ScannerConfig) -> MarketFeatures:
    cfg = config.normalized()
    data = frame.sort_values("bucket").copy()
    row = data.iloc[-1]
    prev = data.iloc[-2]
    recent = data.tail(min(6, len(data)))
    profile = _volume_profile(data.tail(cfg.lookback))
    return MarketFeatures(
        timestamp=int(row["bucket"]),
        time=utc_ms_to_iso(int(row["bucket"])),
        close=float(row["close"]),
        price_delta_pct=_pct(float(prev["close"]), float(row["close"])),
        price_trend_pct=_pct(float(recent["close"].iloc[0]), float(row["close"])),
        oi_delta=float(row["oi_delta"]),
        oi_delta_pct=_pct(float(prev["oi"]), float(row["oi"])),
        oi_trend_pct=_pct(float(recent["oi"].iloc[0]), float(row["oi"])),
        spot_cvd_delta=float(row["spot_cvd_delta"]),
        spot_cvd_trend=float(recent["spot_cvd_delta"].sum()),
        futures_cvd_delta=float(row["futures_cvd_delta"]),
        futures_cvd_trend=float(recent["futures_cvd_delta"].sum()),
        volume_delta=float(row["volume_delta"]),
        volume_ratio=float(row["volume_ratio"] if pd.notna(row["volume_ratio"]) else 1.0),
        oi_z=_maybe_float(row.get("oi_z")),
        profile=profile,
        acceptance_vs_rejection=_acceptance_context(data, profile),
    )


def score_regimes(
    features: MarketFeatures,
    prior_label: str | None = None,
) -> tuple[dict[str, float], dict[str, list[str]]]:
    scores = {regime: 0.0 for regime in REGIMES}
    evidence = {regime: [] for regime in REGIMES}

    def add(regime: str, weight: float, reason: str) -> None:
        scores[regime] += weight
        evidence[regime].append(reason)

    price_up = features.price_trend_pct > 0.12
    price_down = features.price_trend_pct < -0.12
    oi_up = features.oi_trend_pct > 0.08
    oi_down = features.oi_trend_pct < -0.08
    spot_up = features.spot_cvd_trend > 0
    spot_down = features.spot_cvd_trend < 0
    futures_up = features.futures_cvd_trend > 0
    futures_down = features.futures_cvd_trend < 0
    volume_hot = features.volume_ratio >= 1.35
    volume_dry = features.volume_ratio <= 0.75
    accepted = "accept" in features.acceptance_vs_rejection
    rejected = "reject" in features.acceptance_vs_rejection or "failed" in features.acceptance_vs_rejection

    if price_up and oi_up and spot_up and futures_up:
        add("continuation", 2.6, "price, OI, spot CVD and futures CVD are advancing together")
    if price_up and oi_up and spot_up and not futures_up:
        add("continuation", 1.8, "spot CVD is leading while leverage is not forcing the move")
    if accepted and price_up:
        add("continuation", 1.0, "price is being accepted above or through value")

    if not price_down and spot_up and (oi_down or not futures_up):
        add("accumulation", 1.8, "spot demand is present while leverage is muted or unwinding")
    if "rejected below" in features.acceptance_vs_rejection:
        add("accumulation", 1.4, "lower value was rejected")

    if price_up and oi_up and spot_down and futures_up:
        add("distribution", 2.3, "futures aggression is lifting price while spot CVD diverges down")
        add("trap pump", 1.7, "price lift depends on futures aggression without spot confirmation")
    if price_up and spot_down and rejected:
        add("distribution", 1.3, "price pushed higher but failed to hold value with weak spot flow")

    if price_down and oi_down and spot_up:
        add("absorption", 2.1, "price falls while OI unwinds and spot CVD absorbs")
        add("trap reversal", 1.4, "sell pressure is being absorbed into spot demand")
    if rejected and spot_up and not futures_up:
        add("absorption", 1.4, "rejection is meeting spot demand without futures follow-through")

    if price_up and volume_hot and (not spot_up or not futures_up):
        add("exhaustion", 1.7, "price extends on hot volume while one CVD layer fails to confirm")
    if price_up and oi_up and futures_up and not spot_up:
        add("leveraged blow-off", 2.4, "OI and futures CVD lead while spot CVD is weak")
    if features.oi_z is not None and features.oi_z >= 2.0 and futures_up and not spot_up:
        add("leveraged blow-off", 1.2, "OI z-score is elevated with leverage-led aggression")

    if price_down and volume_hot and spot_down and futures_down:
        add("capitulation", 2.5, "price, spot CVD and futures CVD are dumping together on high volume")
    if price_down and oi_down and volume_hot:
        add("capitulation", 1.3, "OI is being forced out during the selloff")

    if volume_dry and abs(features.price_trend_pct) < 0.18 and abs(features.oi_trend_pct) < 0.12:
        add("chop / drainage", 2.2, "volume, price expansion and OI commitment are all muted")
    if abs(features.spot_cvd_trend) > 0 and abs(features.futures_cvd_trend) > 0:
        if (features.spot_cvd_trend > 0) != (features.futures_cvd_trend > 0):
            add("chop / drainage", 0.8, "spot and futures CVD are fighting each other")

    if price_down and spot_up and futures_down:
        add("trap reversal", 1.8, "futures sell aggression is being met by spot buying")
    if prior_label and prior_label != "unknown" and prior_label in scores:
        add(prior_label, 0.35, "prior state memory favors continuity until a stronger transition appears")

    return scores, evidence


def _prepare_frame(frame: pd.DataFrame, config: ScannerConfig) -> pd.DataFrame:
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
    data["futures_cvd_delta"] = data["futures_cvd_delta"].fillna(0.0)
    data["spot_cvd_delta"] = data["spot_cvd_delta"].fillna(0.0)
    return data


def _volume_profile(frame: pd.DataFrame, bins: int = 28) -> VolumeProfile:
    if frame.empty:
        return VolumeProfile(None, None, None, [], [])
    low = float(frame["low"].min())
    high = float(frame["high"].max())
    if high <= low:
        close = float(frame["close"].iloc[-1])
        return VolumeProfile(close, close, close, [close], [])

    step = (high - low) / bins
    buckets = [0.0 for _ in range(bins)]
    for _, row in frame.iterrows():
        typical = (float(row["high"]) + float(row["low"]) + float(row["close"])) / 3.0
        idx = min(bins - 1, max(0, int((typical - low) / step)))
        buckets[idx] += float(row["quote_volume"])

    centers = [low + (idx + 0.5) * step for idx in range(bins)]
    ranked = sorted(range(bins), key=lambda idx: buckets[idx], reverse=True)
    poc_idx = ranked[0]
    total = sum(buckets)
    included = set()
    running = 0.0
    for idx in ranked:
        included.add(idx)
        running += buckets[idx]
        if total > 0 and running / total >= 0.70:
            break

    nonzero_low = [idx for idx in range(bins) if buckets[idx] > 0]
    lvn_idx = sorted(nonzero_low, key=lambda idx: buckets[idx])[:3]
    hvn_idx = ranked[:3]
    return VolumeProfile(
        poc=round(centers[poc_idx], 6),
        vah=round(max(centers[idx] for idx in included), 6),
        val=round(min(centers[idx] for idx in included), 6),
        hvn=[round(centers[idx], 6) for idx in hvn_idx],
        lvn=[round(centers[idx], 6) for idx in lvn_idx],
    )


def _acceptance_context(frame: pd.DataFrame, profile: VolumeProfile) -> str:
    if profile.poc is None or profile.vah is None or profile.val is None or len(frame) < 2:
        return "value context unavailable"
    row = frame.iloc[-1]
    prev = frame.iloc[-2]
    close = float(row["close"])
    high = float(row["high"])
    low = float(row["low"])
    prev_close = float(prev["close"])

    if high > profile.vah and close < profile.vah:
        return "rejected above VAH"
    if low < profile.val and close > profile.val:
        return "rejected below VAL"
    if close > profile.vah and low >= profile.vah:
        return "accepted above value"
    if close < profile.val and high <= profile.val:
        return "accepted below value"
    if prev_close >= profile.poc and close < profile.poc:
        return "failed to hold POC"
    if prev_close <= profile.poc and close > profile.poc:
        return "accepted through POC"
    return "rotating inside value"


def _state_history(
    symbol: str,
    timeframe: str,
    data: pd.DataFrame,
    config: ScannerConfig,
    depth: int = 8,
) -> list[str]:
    labels: list[str] = []
    start = max(14, len(data) - depth)
    for idx in range(start, len(data)):
        sub = data.iloc[: idx + 1].copy()
        features = extract_features(sub, config)
        prior = labels[-1] if labels else None
        scores, _ = score_regimes(features, prior)
        labels.append(max(scores, key=scores.get))
    return labels or ["unknown"]


def _dashboard_items(symbol: str, reports: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    items = []
    for report in reports.values():
        if report["confidence_level"] >= 0.52:
            item = dict(report)
            item["symbol"] = symbol
            items.append(item)
    items.sort(key=lambda row: row["confidence_level"], reverse=True)
    return items


def _timeframe_alignment(reports: dict[str, dict[str, Any]]) -> dict[str, Any]:
    labels = {tf: report["market_state_label"] for tf, report in reports.items()}
    primary = labels.get("1h")
    aligned = [tf for tf, label in labels.items() if primary and label == primary]
    conflicts = [tf for tf, label in labels.items() if primary and label != primary]
    return {
        "labels": labels,
        "primary_timeframe": "1h" if "1h" in labels else next(iter(labels), "unknown"),
        "aligned_timeframes": aligned,
        "conflicting_timeframes": conflicts,
        "summary": _alignment_summary(labels),
    }


def _alignment_summary(labels: dict[str, str]) -> str:
    if not labels:
        return "No timeframe alignment available."
    counts = {label: list(labels.values()).count(label) for label in set(labels.values())}
    best = max(counts, key=counts.get)
    return f"{counts[best]}/{len(labels)} timeframes point to {best}."


def _divergence_flags(features: MarketFeatures) -> list[str]:
    flags: list[str] = []
    if features.price_trend_pct > 0 and features.spot_cvd_trend < 0:
        flags.append("price up while spot CVD falls")
    if features.price_trend_pct > 0 and features.futures_cvd_trend < 0:
        flags.append("price up while futures CVD fades")
    if features.price_trend_pct < 0 and features.spot_cvd_trend > 0:
        flags.append("price down while spot CVD absorbs")
    if features.spot_cvd_trend * features.futures_cvd_trend < 0:
        flags.append("spot and futures CVD diverge")
    if features.price_trend_pct > 0 and features.oi_trend_pct > 0 and features.spot_cvd_trend <= 0:
        flags.append("leverage-led upside without spot confirmation")
    return flags


def _confidence(scores: dict[str, float], evidence: list[str]) -> float:
    ordered = sorted(scores.values(), reverse=True)
    if not ordered or ordered[0] <= 0:
        return 0.0
    separation = ordered[0] - (ordered[1] if len(ordered) > 1 else 0.0)
    layer_factor = min(len(evidence), 4) / 4
    raw = 0.42 + min(0.36, ordered[0] / 8) + min(0.16, separation / 5) + layer_factor * 0.06
    return round(min(raw, 0.96), 2)


def _main_interpretation(label: str, features: MarketFeatures) -> str:
    templates = {
        "continuation": "Participation is aligned: price acceptance, OI commitment and CVD flow support continuation.",
        "accumulation": "Spot demand is showing up while leverage is muted or unwinding, suggesting quiet accumulation.",
        "distribution": "Upside is being sold into or carried by futures flow, suggesting distribution risk.",
        "absorption": "Aggressive selling or deleveraging is being absorbed by opposing spot flow.",
        "exhaustion": "Price has extended but participation is thinning or diverging, so continuation quality is weakening.",
        "capitulation": "High-volume downside with broad CVD pressure and OI unwind points to forced liquidation behavior.",
        "chop / drainage": "Commitment is low and flows are mixed, so the market is draining inside value.",
        "trap pump": "Price is lifting without clean spot confirmation, creating pump-trap risk.",
        "trap reversal": "Directional pressure is failing into opposite flow, creating reversal-trap conditions.",
        "leveraged blow-off": "Leverage is leading the move through rising OI and futures CVD while spot confirmation is weak.",
    }
    return templates.get(label, "Market state is unclear.")


def _narrative(
    label: str,
    features: MarketFeatures,
    divergence_flags: list[str],
    transition: str,
    confidence: float,
) -> str:
    divergence = "; ".join(divergence_flags[:2]) if divergence_flags else "no major divergence"
    return (
        f"{label.title()} with {int(confidence * 100)}% confidence. "
        f"{features.acceptance_vs_rejection}; price {features.price_trend_pct:.2f}% over recent candles, "
        f"OI {features.oi_trend_pct:.2f}%, spot CVD {features.spot_cvd_trend:.0f}, "
        f"futures CVD {features.futures_cvd_trend:.0f}. {divergence}. {transition}."
    )


def _transition_text(prior: str | None, label: str) -> str:
    if not prior or prior == label:
        return f"State memory is stable at {label}"
    return f"Transition detected: {prior} -> {label}"


def _label_trend(report: dict[str, Any] | None) -> str:
    if not report:
        return "unknown"
    label = report["market_state_label"]
    if label in {"continuation", "accumulation", "trap reversal"}:
        return "constructive"
    if label in {"distribution", "capitulation", "leveraged blow-off", "trap pump"}:
        return "fragile"
    return "neutral"


def _empty_report(symbol: str, timeframe: str) -> dict[str, Any]:
    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "timestamp": 0,
        "time": "",
        "market_state_label": "unknown",
        "state": "unknown",
        "regime_score_breakdown": {},
        "main_interpretation": "Not enough aligned market data to interpret state.",
        "divergence_flags": [],
        "acceptance_vs_rejection": "unknown",
        "confidence_level": 0.0,
        "short_narrative": "Insufficient data.",
        "key_metrics_used": {},
        "timeframe_alignment": {},
        "alert": False,
        "alert_reason": "",
        "oi_delta": 0.0,
        "oi_z": None,
        "volume_delta": 0.0,
        "volume_ratio": None,
        "oi_up_streak": 0,
    }


def _pct(start: float, end: float) -> float:
    if start == 0:
        return 0.0
    return (end - start) / abs(start) * 100


def _streak(series: pd.Series) -> pd.Series:
    count = 0
    values: list[int] = []
    for item in series.fillna(False):
        count = count + 1 if bool(item) else 0
        values.append(count)
    return pd.Series(values, index=series.index)


def _maybe_float(value: Any) -> float | None:
    try:
        if pd.isna(value):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None
