from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from oi_scanner.binance import BinanceFuturesClient, normalize_symbol
from oi_scanner.config import ScannerConfig, TIMEFRAMES
from oi_scanner.discord_webhook import send_quality_webhook
from oi_scanner.engine import analyze_timeframes, replay_alerts
from oi_scanner.hyper_radar import analyze_symbol, backtest_symbol, regimes, run_hyper_pipeline
from oi_scanner.trading_bot import backtest_quality_scanner, backtest_trade_signals, build_pdf_indicator_report, build_quality_trade_scan, build_trade_signal
from oi_scanner.ui import ADRA_HTML


ROOT = Path(__file__).resolve().parent


def _html() -> str:
    return ADRA_HTML


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        try:
            if parsed.path == "/":
                self._send_text(_html(), "text/html; charset=utf-8")
            elif parsed.path == "/api/config":
                self._send_json(self._config())
            elif parsed.path == "/api/scan":
                self._send_json(self._scan(parsed.query))
            elif parsed.path.startswith("/api/symbol/"):
                symbol = unquote(parsed.path.rsplit("/", 1)[-1])
                self._send_json(self._symbol(symbol, parsed.query))
            elif parsed.path == "/api/backtest":
                self._send_json(self._backtest(parsed.query))
            elif parsed.path == "/api/hyper/scan":
                self._send_json(self._hyper_scan(parsed.query))
            elif parsed.path == "/api/hyper/symbol":
                self._send_json(self._hyper_symbol(parsed.query))
            elif parsed.path == "/api/hyper/backtest":
                self._send_json(self._hyper_backtest(parsed.query))
            elif parsed.path == "/api/trade/signal":
                self._send_json(self._trade_signal(parsed.query))
            elif parsed.path == "/api/trade/backtest":
                self._send_json(self._trade_backtest(parsed.query))
            elif parsed.path == "/api/trade/quality-backtest":
                self._send_json(self._quality_backtest(parsed.query))
            elif parsed.path == "/api/pdf/indicators":
                self._send_json(self._pdf_indicators(parsed.query))
            elif parsed.path == "/api/trade/quality-scan":
                self._send_json(self._quality_trade_scan(parsed.query))
            else:
                self.send_error(404)
        except Exception as exc:
            self._send_json({"detail": str(exc)}, status=502)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8") if length else "{}"
            body = json.loads(raw or "{}")
            if parsed.path == "/api/discord/quality":
                event = str(body.get("event", "result"))
                data = body.get("data") or {}
                self._send_json(send_quality_webhook(event, data))
            else:
                self.send_error(404)
        except Exception as exc:
            self._send_json({"detail": str(exc)}, status=502)

    def log_message(self, format: str, *args) -> None:
        return

    def _config(self) -> dict:
        cfg = ScannerConfig().normalized()
        return {
            "timeframes": TIMEFRAMES,
            "defaults": cfg.__dict__,
            "rules": [
                "Weighted regime scoring across price, OI, spot CVD, futures CVD, volume and value context",
                "Acceptance/rejection is inferred from POC, VAH, VAL and recent candle behavior",
                "State memory is used to detect transitions rather than isolated one-candle events",
            ],
            "regimes": regimes(),
        }

    def _hyper_scan(self, query: str) -> dict:
        params = parse_qs(query)
        return run_hyper_pipeline(
            universe=_int(params, "universe", _int(params, "limit", 100)),
            final_count=_int(params, "final_count", _int(params, "top", 10)),
            lookback=_int(params, "lookback", 72),
            candle_limit=_int(params, "candle_limit", _int(params, "candles", 180)),
            timeframe=_str(params, "timeframe", "4h"),
            target_state=_str(params, "target_state", "any"),
            engine=_str(params, "engine", "both"),
        )

    def _hyper_symbol(self, query: str) -> dict:
        params = parse_qs(query)
        return analyze_symbol(
            symbol=_str(params, "symbol", "BTCUSDT"),
            engine=_str(params, "engine", "both"),
            lookback=_int(params, "lookback", 72),
            candle_limit=_int(params, "candle_limit", 180),
            timeframe=_str(params, "timeframe", "4h"),
        )

    def _hyper_backtest(self, query: str) -> dict:
        params = parse_qs(query)
        return backtest_symbol(
            symbol=_str(params, "symbol", "BTCUSDT"),
            engine=_str(params, "engine", "both"),
            timeframe=_str(params, "timeframe", "1h"),
            lookback=_int(params, "lookback", 72),
            candle_limit=_int(params, "candle_limit", 400),
        )

    def _trade_signal(self, query: str) -> dict:
        params = parse_qs(query)
        return build_trade_signal(
            symbol=_str(params, "symbol", "BTCUSDT"),
            timeframe=_str(params, "timeframe", "15m"),
            lookback=_int(params, "lookback", 72),
            candle_limit=_int(params, "candle_limit", 220),
            entry_mode=_str(params, "entry_mode", "standard"),
            indicator_profile=_str(params, "indicator_profile", "execution"),
            risk_equity=_float(params, "risk_equity", 10000.0),
            risk_fraction=_float(params, "risk_fraction", 0.005),
            min_rr=_float(params, "min_rr", 1.5),
            soft_stop=_bool(params, "soft_stop", True),
        )

    def _trade_backtest(self, query: str) -> dict:
        params = parse_qs(query)
        return backtest_trade_signals(
            symbol=_str(params, "symbol", "BTCUSDT"),
            timeframe=_str(params, "timeframe", "15m"),
            lookback=_int(params, "lookback", 72),
            candle_limit=_int(params, "candle_limit", 300),
            min_rr=_float(params, "min_rr", 1.5),
        )

    def _quality_backtest(self, query: str) -> dict:
        params = parse_qs(query)
        return backtest_quality_scanner(
            symbols=_str(params, "symbols", "BTCUSDT,ETHUSDT"),
            timeframe=_str(params, "timeframe", "15m"),
            market_type=_str(params, "market_type", "any"),
            accuracy=_str(params, "accuracy", "balanced"),
            lookback=_int(params, "lookback", 72),
            candle_limit=_int(params, "candle_limit", 400),
            min_quality=_float(params, "min_quality", 0.58),
            min_rr=_float(params, "min_rr", 1.5),
            hold_candles=_int(params, "hold_candles", 12),
            start_time=_str(params, "start_time", ""),
            end_time=_str(params, "end_time", ""),
            csv_path=_str(params, "csv_path", ""),
        )

    def _pdf_indicators(self, query: str) -> dict:
        params = parse_qs(query)
        return build_pdf_indicator_report(
            symbol=_str(params, "symbol", "BTCUSDT"),
            timeframe=_str(params, "timeframe", "15m"),
            lookback=_int(params, "lookback", 72),
            candle_limit=_int(params, "candle_limit", 220),
        )

    def _quality_trade_scan(self, query: str) -> dict:
        params = parse_qs(query)
        return build_quality_trade_scan(
            universe=_int(params, "universe", 80),
            top_candidates=_int(params, "top_candidates", 12),
            timeframe=_str(params, "timeframe", "15m"),
            market_type=_str(params, "market_type", "any"),
            lookback=_int(params, "lookback", 72),
            candle_limit=_int(params, "candle_limit", 220),
            min_quality=_float(params, "min_quality", 0.58),
            min_rr=_float(params, "min_rr", 1.5),
            accuracy=_str(params, "accuracy", "balanced"),
        )

    def _scan(self, query: str) -> dict:
        params = parse_qs(query)
        cfg = _cfg(params, default_candles=160)
        client = BinanceFuturesClient(cfg)
        symbols = client.top_usdt_perpetuals(cfg.market_limit)
        raw = [_scan_symbol(client, symbol, cfg) for symbol in symbols]
        results = [item for item in raw if item.get("ok")]
        errors = [item for item in raw if not item.get("ok")]
        alerts = [alert for item in results for alert in item["analysis"]["alerts"]]
        alerts.sort(
            key=lambda item: (item.get("confidence_level") or 0, item.get("volume_ratio") or 0),
            reverse=True,
        )
        return {
            "ok": True,
            "symbols_scanned": len(results),
            "lookback": cfg.lookback,
            "alerts": alerts,
            "markets": [item["analysis"] for item in results],
            "errors": errors,
        }

    def _symbol(self, symbol: str, query: str) -> dict:
        params = parse_qs(query)
        cfg = _cfg(params, default_candles=180)
        client = BinanceFuturesClient(cfg)
        result = _scan_symbol(client, normalize_symbol(symbol), cfg)
        if not result.get("ok"):
            raise RuntimeError(result.get("error", "Unable to scan symbol"))
        return result["analysis"]

    def _backtest(self, query: str) -> dict:
        params = parse_qs(query)
        symbol = _str(params, "symbol", "BTCUSDT")
        timeframe = _str(params, "timeframe", "1h")
        if timeframe not in TIMEFRAMES:
            raise RuntimeError(f"timeframe must be one of {TIMEFRAMES}")
        cfg = _cfg(params, default_candles=400)
        client = BinanceFuturesClient(cfg)
        frame = client.market_frame(normalize_symbol(symbol), timeframe, cfg.candle_limit)
        if frame.empty:
            raise RuntimeError("No aligned OI/volume history returned by Binance")
        return replay_alerts(normalize_symbol(symbol), timeframe, frame, cfg)

    def _send_text(self, body: str, content_type: str, status: int = 200) -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, body: dict, status: int = 200) -> None:
        self._send_text(json.dumps(body, ensure_ascii=False), "application/json; charset=utf-8", status)


def _scan_symbol(client: BinanceFuturesClient, symbol: str, config: ScannerConfig) -> dict:
    try:
        frames = {
            timeframe: client.market_frame(symbol, timeframe, config.candle_limit)
            for timeframe in TIMEFRAMES
        }
        return {"ok": True, "analysis": analyze_timeframes(symbol, frames, config)}
    except Exception as exc:
        return {"ok": False, "symbol": symbol, "error": str(exc)}


def _cfg(params: dict[str, list[str]], default_candles: int) -> ScannerConfig:
    lookback = _int(params, "lookback", 72)
    candle_limit = max(_int(params, "candle_limit", default_candles), lookback + 10)
    return ScannerConfig(
        market_limit=_int(params, "limit", 30),
        lookback=lookback,
        candle_limit=candle_limit,
    ).normalized()


def _int(params: dict[str, list[str]], key: str, default: int) -> int:
    try:
        return int(params.get(key, [default])[0])
    except (TypeError, ValueError):
        return default


def _str(params: dict[str, list[str]], key: str, default: str) -> str:
    return str(params.get(key, [default])[0])


def _float(params: dict[str, list[str]], key: str, default: float) -> float:
    try:
        return float(params.get(key, [default])[0])
    except (TypeError, ValueError):
        return default


def _bool(params: dict[str, list[str]], key: str, default: bool) -> bool:
    value = str(params.get(key, [str(default)])[0]).lower()
    return value in {"1", "true", "yes", "on"}


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    print("Market State Interpreter running at http://127.0.0.1:8000")
    server.serve_forever()


if __name__ == "__main__":
    main()
