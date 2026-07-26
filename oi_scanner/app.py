from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse

from .binance import BinanceFuturesClient, normalize_symbol
from .config import ScannerConfig, TIMEFRAMES
from .discord_webhook import send_quality_webhook
from .engine import analyze_timeframes, replay_alerts
from .hyper_radar import analyze_symbol, backtest_symbol, regimes, run_hyper_pipeline
from .trading_bot import backtest_quality_scanner, backtest_trade_signals, build_pdf_indicator_report, build_quality_trade_scan, build_trade_signal
from .ui import ADRA_HTML


app = FastAPI(title="Market State Interpreter")
EXECUTOR = ThreadPoolExecutor(max_workers=8)


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return ADRA_HTML


@app.get("/api/config")
async def config() -> dict[str, Any]:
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


@app.get("/api/hyper/scan")
async def hyper_scan(
    universe: int = Query(100, ge=1, le=1500),
    final_count: int = Query(10, ge=1, le=100),
    lookback: int = Query(72, ge=12, le=120),
    candle_limit: int = Query(180, ge=40, le=500),
    timeframe: str = Query("4h"),
    target_state: str = Query("any"),
    engine: str = Query("both"),
) -> dict[str, Any]:
    def work() -> dict[str, Any]:
        return run_hyper_pipeline(
            universe=universe,
            final_count=final_count,
            lookback=lookback,
            candle_limit=candle_limit,
            timeframe=timeframe,
            target_state=target_state,
            engine=engine,
        )

    return await asyncio.get_running_loop().run_in_executor(EXECUTOR, work)


@app.get("/api/hyper/symbol")
async def hyper_symbol(
    symbol: str = Query("BTCUSDT"),
    engine: str = Query("both"),
    lookback: int = Query(72, ge=12, le=120),
    candle_limit: int = Query(180, ge=40, le=500),
    timeframe: str = Query("4h"),
) -> dict[str, Any]:
    def work() -> dict[str, Any]:
        return analyze_symbol(symbol, engine, lookback, candle_limit, timeframe)

    return await asyncio.get_running_loop().run_in_executor(EXECUTOR, work)


@app.get("/api/hyper/backtest")
async def hyper_backtest(
    symbol: str = Query("BTCUSDT"),
    engine: str = Query("both"),
    timeframe: str = Query("1h"),
    lookback: int = Query(72, ge=12, le=120),
    candle_limit: int = Query(400, ge=80, le=500),
) -> dict[str, Any]:
    def work() -> dict[str, Any]:
        return backtest_symbol(symbol, engine, timeframe, lookback, candle_limit)

    return await asyncio.get_running_loop().run_in_executor(EXECUTOR, work)


@app.get("/api/trade/signal")
async def trade_signal(
    symbol: str = Query("BTCUSDT"),
    timeframe: str = Query("15m"),
    lookback: int = Query(72, ge=12, le=120),
    candle_limit: int = Query(220, ge=80, le=500),
    entry_mode: str = Query("standard"),
    indicator_profile: str = Query("execution"),
    risk_equity: float = Query(10000.0, gt=0),
    risk_fraction: float = Query(0.005, gt=0, le=0.05),
    min_rr: float = Query(1.5, ge=0.5, le=10),
    soft_stop: bool = Query(True),
) -> dict[str, Any]:
    def work() -> dict[str, Any]:
        return build_trade_signal(
            symbol=symbol,
            timeframe=timeframe,
            lookback=lookback,
            candle_limit=candle_limit,
            entry_mode=entry_mode,
            indicator_profile=indicator_profile,
            risk_equity=risk_equity,
            risk_fraction=risk_fraction,
            min_rr=min_rr,
            soft_stop=soft_stop,
        )

    return await asyncio.get_running_loop().run_in_executor(EXECUTOR, work)


@app.get("/api/trade/backtest")
async def trade_backtest(
    symbol: str = Query("BTCUSDT"),
    timeframe: str = Query("15m"),
    lookback: int = Query(72, ge=12, le=120),
    candle_limit: int = Query(300, ge=100, le=500),
    min_rr: float = Query(1.5, ge=0.5, le=10),
) -> dict[str, Any]:
    def work() -> dict[str, Any]:
        return backtest_trade_signals(
            symbol=symbol,
            timeframe=timeframe,
            lookback=lookback,
            candle_limit=candle_limit,
            min_rr=min_rr,
        )

    return await asyncio.get_running_loop().run_in_executor(EXECUTOR, work)


@app.get("/api/trade/quality-backtest")
async def quality_backtest(
    symbols: str = Query("BTCUSDT,ETHUSDT"),
    timeframe: str = Query("15m"),
    market_type: str = Query("any"),
    accuracy: str = Query("balanced"),
    lookback: int = Query(72, ge=12, le=120),
    candle_limit: int = Query(5000, ge=120, le=250000),
    min_quality: float = Query(0.58, ge=0.0, le=1.0),
    min_rr: float = Query(1.5, ge=0.5, le=10),
    hold_candles: int = Query(12, ge=2, le=80),
    start_time: str = Query(""),
    end_time: str = Query(""),
    csv_path: str = Query(""),
) -> dict[str, Any]:
    def work() -> dict[str, Any]:
        return backtest_quality_scanner(
            symbols=symbols,
            timeframe=timeframe,
            market_type=market_type,
            accuracy=accuracy,
            lookback=lookback,
            candle_limit=candle_limit,
            min_quality=min_quality,
            min_rr=min_rr,
            hold_candles=hold_candles,
            start_time=start_time,
            end_time=end_time,
            csv_path=csv_path,
        )

    return await asyncio.get_running_loop().run_in_executor(EXECUTOR, work)


@app.get("/api/pdf/indicators")
async def pdf_indicators(
    symbol: str = Query("BTCUSDT"),
    timeframe: str = Query("15m"),
    lookback: int = Query(72, ge=12, le=120),
    candle_limit: int = Query(220, ge=80, le=500),
) -> dict[str, Any]:
    def work() -> dict[str, Any]:
        return build_pdf_indicator_report(
            symbol=symbol,
            timeframe=timeframe,
            lookback=lookback,
            candle_limit=candle_limit,
        )

    return await asyncio.get_running_loop().run_in_executor(EXECUTOR, work)


@app.get("/api/trade/quality-scan")
async def quality_trade_scan(
    universe: int = Query(80, ge=1, le=1500),
    top_candidates: int = Query(12, ge=1, le=100),
    timeframe: str = Query("15m"),
    market_type: str = Query("any"),
    lookback: int = Query(72, ge=12, le=120),
    candle_limit: int = Query(220, ge=80, le=500),
    min_quality: float = Query(0.58, ge=0.0, le=1.0),
    min_rr: float = Query(1.5, ge=0.5, le=10.0),
    accuracy: str = Query("balanced"),
) -> dict[str, Any]:
    def work() -> dict[str, Any]:
        return build_quality_trade_scan(
            universe=universe,
            top_candidates=top_candidates,
            timeframe=timeframe,
            market_type=market_type,
            lookback=lookback,
            candle_limit=candle_limit,
            min_quality=min_quality,
            min_rr=min_rr,
            accuracy=accuracy,
        )

    return await asyncio.get_running_loop().run_in_executor(EXECUTOR, work)


@app.post("/api/discord/quality")
async def discord_quality(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
    event = str(payload.get("event", "result"))
    data = payload.get("data") or {}

    def work() -> dict[str, Any]:
        return send_quality_webhook(event, data)

    return await asyncio.get_running_loop().run_in_executor(EXECUTOR, work)


@app.get("/api/scan")
async def scan(
    limit: int = Query(30, ge=1, le=120),
    lookback: int = Query(72, ge=12, le=120),
    candle_limit: int = Query(160, ge=40, le=500),
) -> dict[str, Any]:
    cfg = ScannerConfig(
        market_limit=limit,
        lookback=lookback,
        candle_limit=max(candle_limit, lookback + 10),
    ).normalized()

    def work() -> dict[str, Any]:
        client = BinanceFuturesClient(cfg)
        symbols = client.top_usdt_perpetuals(cfg.market_limit)
        raw_results = [_scan_symbol(client, symbol, cfg) for symbol in symbols]
        results = [result for result in raw_results if result.get("ok")]
        errors = [result for result in raw_results if not result.get("ok")]
        alerts = [alert for result in results for alert in result["analysis"]["alerts"]]
        alerts.sort(
            key=lambda item: (
                item.get("confidence_level") or 0,
                item.get("volume_ratio") or 0,
            ),
            reverse=True,
        )
        return {
            "ok": True,
            "symbols_scanned": len(results),
            "lookback": cfg.lookback,
            "alerts": alerts,
            "markets": [result["analysis"] for result in results],
            "errors": errors,
        }

    return await asyncio.get_running_loop().run_in_executor(EXECUTOR, work)


@app.get("/api/symbol/{symbol}")
async def symbol_detail(
    symbol: str,
    lookback: int = Query(72, ge=12, le=120),
    candle_limit: int = Query(180, ge=40, le=500),
) -> dict[str, Any]:
    cfg = ScannerConfig(
        lookback=lookback,
        candle_limit=max(candle_limit, lookback + 10),
    ).normalized()

    def work() -> dict[str, Any]:
        client = BinanceFuturesClient(cfg)
        result = _scan_symbol(client, normalize_symbol(symbol), cfg)
        if not result.get("ok"):
            raise RuntimeError(result.get("error", "Unable to scan symbol"))
        return result["analysis"]

    try:
        return await asyncio.get_running_loop().run_in_executor(EXECUTOR, work)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/backtest")
async def backtest(
    symbol: str = Query("BTCUSDT"),
    timeframe: str = Query("1h"),
    lookback: int = Query(72, ge=12, le=120),
    candle_limit: int = Query(400, ge=80, le=500),
) -> dict[str, Any]:
    if timeframe not in TIMEFRAMES:
        raise HTTPException(status_code=400, detail=f"timeframe must be one of {TIMEFRAMES}")

    cfg = ScannerConfig(
        lookback=lookback,
        candle_limit=max(candle_limit, lookback + 10),
    ).normalized()

    def work() -> dict[str, Any]:
        client = BinanceFuturesClient(cfg)
        frame = client.market_frame(normalize_symbol(symbol), timeframe, cfg.candle_limit)
        if frame.empty:
            raise RuntimeError("No aligned OI/volume history returned by Binance")
        return replay_alerts(normalize_symbol(symbol), timeframe, frame, cfg)

    try:
        return await asyncio.get_running_loop().run_in_executor(EXECUTOR, work)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


def _scan_symbol(
    client: BinanceFuturesClient,
    symbol: str,
    config: ScannerConfig,
) -> dict[str, Any]:
    try:
        frames = {
            timeframe: client.market_frame(symbol, timeframe, config.candle_limit)
            for timeframe in TIMEFRAMES
        }
        return {"ok": True, "analysis": analyze_timeframes(symbol, frames, config)}
    except Exception as exc:
        return {"ok": False, "symbol": symbol, "error": str(exc)}


def main() -> None:
    import uvicorn

    uvicorn.run("oi_scanner.app:app", host="127.0.0.1", port=8000, reload=False)


HTML = r"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Market State Interpreter</title>
  <style>
    :root {
      color-scheme: light;
      --ink: #18212f;
      --muted: #657083;
      --line: #d9dee8;
      --panel: #ffffff;
      --page: #f4f1ea;
      --accent: #176f7a;
      --build: #1d7f55;
      --absorb: #8a5b12;
      --liq: #b33a34;
      --quiet: #667085;
      --shadow: 0 12px 28px rgba(24, 33, 47, .08);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background: var(--page);
      color: var(--ink);
      letter-spacing: 0;
    }
    header {
      border-bottom: 1px solid var(--line);
      background: #fffaf2;
    }
    .topbar {
      display: grid;
      grid-template-columns: minmax(240px, 1fr) auto;
      gap: 20px;
      align-items: center;
      max-width: 1280px;
      margin: 0 auto;
      padding: 20px 24px;
    }
    h1 {
      margin: 0;
      font-size: clamp(24px, 3vw, 38px);
      line-height: 1.05;
      font-weight: 760;
    }
    .sub {
      margin-top: 8px;
      color: var(--muted);
      max-width: 720px;
      line-height: 1.45;
      font-size: 14px;
    }
    .status {
      display: grid;
      gap: 7px;
      min-width: 230px;
      padding: 12px;
      border: 1px solid var(--line);
      background: #ffffff;
      box-shadow: var(--shadow);
      border-radius: 8px;
      font-size: 13px;
    }
    main {
      max-width: 1280px;
      margin: 0 auto;
      padding: 18px 24px 34px;
    }
    .controls {
      display: grid;
      grid-template-columns: repeat(5, minmax(120px, 1fr));
      gap: 10px;
      align-items: end;
      margin-bottom: 16px;
    }
    label { display: grid; gap: 6px; color: var(--muted); font-size: 12px; font-weight: 650; }
    input, select, button {
      width: 100%;
      min-height: 40px;
      border: 1px solid var(--line);
      background: #fff;
      color: var(--ink);
      border-radius: 7px;
      padding: 9px 10px;
      font: inherit;
    }
    button {
      cursor: pointer;
      background: var(--accent);
      color: #fff;
      border-color: var(--accent);
      font-weight: 750;
    }
    button.secondary {
      background: #ffffff;
      color: var(--accent);
    }
    button:disabled { opacity: .65; cursor: wait; }
    .tabs {
      display: flex;
      gap: 8px;
      margin: 6px 0 16px;
    }
    .tabs button {
      width: auto;
      min-width: 108px;
      background: #fff;
      color: var(--ink);
      border-color: var(--line);
    }
    .tabs button.active {
      color: #fff;
      background: var(--ink);
      border-color: var(--ink);
    }
    .grid {
      display: grid;
      grid-template-columns: minmax(360px, .95fr) minmax(440px, 1.35fr);
      gap: 16px;
      align-items: start;
    }
    .panel {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: var(--shadow);
      overflow: hidden;
    }
    .panel-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 13px 14px;
      border-bottom: 1px solid var(--line);
    }
    .panel-head h2 {
      margin: 0;
      font-size: 15px;
    }
    .list {
      max-height: 680px;
      overflow: auto;
    }
    .row {
      display: grid;
      grid-template-columns: 80px minmax(120px, 1fr) 88px;
      gap: 10px;
      align-items: center;
      min-height: 72px;
      padding: 11px 14px;
      border-bottom: 1px solid var(--line);
      cursor: pointer;
    }
    .row:hover { background: #f8fafc; }
    .sym { font-weight: 800; }
    .meta { color: var(--muted); font-size: 12px; margin-top: 3px; }
    .badge {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      min-height: 26px;
      padding: 4px 8px;
      border-radius: 6px;
      background: var(--quiet);
      color: #fff;
      font-size: 12px;
      font-weight: 800;
      text-align: center;
    }
    .Build-up { background: var(--build); }
    .Absorption { background: var(--absorb); }
    .Liquidity-event { background: var(--liq); }
    .No-interest { background: var(--quiet); }
    .metric-line {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 10px;
      padding: 14px;
    }
    .metric {
      min-height: 82px;
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px;
      background: #fffdf8;
    }
    .metric b {
      display: block;
      font-size: 21px;
      margin-bottom: 5px;
    }
    .metric span { color: var(--muted); font-size: 12px; }
    .tf-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(130px, 1fr));
      gap: 10px;
      padding: 0 14px 14px;
    }
    .tf {
      border: 1px solid var(--line);
      border-radius: 8px;
      min-height: 158px;
      padding: 10px;
      background: #fff;
    }
    .tf h3 { margin: 0 0 8px; font-size: 14px; }
    .kv {
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 8px;
      padding: 5px 0;
      border-bottom: 1px solid #edf0f5;
      font-size: 12px;
    }
    .kv span:first-child { color: var(--muted); }
    .reason {
      margin: 0 14px 14px;
      padding: 12px;
      border: 1px solid var(--line);
      border-radius: 8px;
      background: #f8fafc;
      color: var(--muted);
      line-height: 1.45;
    }
    .chart {
      min-height: 210px;
      padding: 14px;
      border-top: 1px solid var(--line);
    }
    canvas {
      width: 100%;
      height: 180px;
      display: block;
    }
    .empty {
      padding: 24px 14px;
      color: var(--muted);
      line-height: 1.5;
    }
    .hidden { display: none; }
    @media (max-width: 900px) {
      .topbar, .grid, .controls { grid-template-columns: 1fr; }
      .tf-grid, .metric-line { grid-template-columns: 1fr 1fr; }
      .row { grid-template-columns: 72px 1fr; }
      .row .badge { grid-column: 1 / -1; }
    }
    @media (max-width: 560px) {
      main, .topbar { padding-left: 14px; padding-right: 14px; }
      .tf-grid, .metric-line { grid-template-columns: 1fr; }
      .tabs { overflow-x: auto; }
    }
  </style>
</head>
<body>
  <header>
    <div class="topbar">
      <div>
        <h1>Market State Interpreter</h1>
        <div class="sub">Binance USDT perpetuals interpreted through price, open interest, spot CVD, futures CVD, volume and value context across 5m, 15m, 1h, and 4h structure.</div>
      </div>
      <div class="status">
        <div><b id="scanState">Idle</b></div>
        <div id="scanMeta">No scan loaded</div>
        <div id="clock"></div>
      </div>
    </div>
  </header>
  <main>
    <div class="tabs">
      <button class="active" data-tab="scanner">Scanner</button>
      <button data-tab="symbol">Symbol</button>
      <button data-tab="backtest">Backtest</button>
    </div>

    <section id="scanner" class="tab">
      <div class="controls">
        <label>Markets <input id="marketLimit" type="number" min="1" max="120" value="30"></label>
        <label>Lookback <input id="lookback" type="number" min="12" max="120" value="72"></label>
        <label>Candles <input id="candleLimit" type="number" min="80" max="500" value="180"></label>
        <label>Refresh <select id="refresh"><option value="0">Manual</option><option value="60">60 sec</option><option value="180">3 min</option><option value="300">5 min</option></select></label>
        <button id="runScan">Run Scan</button>
      </div>
      <div class="grid">
        <div class="panel">
          <div class="panel-head"><h2>Alerts</h2><span id="alertCount">0</span></div>
          <div id="alerts" class="list"><div class="empty">Run a scan to load current market-state reads.</div></div>
        </div>
        <div class="panel">
          <div class="panel-head"><h2 id="detailTitle">Market Detail</h2><button class="secondary" id="openBinance">Binance</button></div>
          <div id="detail"><div class="empty">Select an alert or market after scanning.</div></div>
        </div>
      </div>
    </section>

    <section id="symbol" class="tab hidden">
      <div class="controls">
        <label>Symbol <input id="symbolInput" value="BTCUSDT"></label>
        <label>Lookback <input id="symbolLookback" type="number" min="12" max="120" value="72"></label>
        <label>Candles <input id="symbolCandles" type="number" min="80" max="500" value="180"></label>
        <button id="runSymbol">Analyze</button>
      </div>
      <div class="panel">
        <div class="panel-head"><h2>Symbol Structure</h2><span id="symbolMeta"></span></div>
        <div id="symbolDetail"><div class="empty">Load any USDT perpetual symbol.</div></div>
      </div>
    </section>

    <section id="backtest" class="tab hidden">
      <div class="controls">
        <label>Symbol <input id="backtestSymbol" value="BTCUSDT"></label>
        <label>Timeframe <select id="backtestTf"><option>5m</option><option>15m</option><option selected>1h</option><option>4h</option></select></label>
        <label>Lookback <input id="backtestLookback" type="number" min="12" max="120" value="72"></label>
        <label>Candles <input id="backtestCandles" type="number" min="80" max="500" value="400"></label>
        <button id="runBacktest">Replay</button>
      </div>
      <div class="grid">
        <div class="panel">
          <div class="panel-head"><h2>Replay Alerts</h2><span id="backtestCount">0</span></div>
          <div id="backtestAlerts" class="list"><div class="empty">Replay historical market-state interpretations for one market.</div></div>
        </div>
        <div class="panel">
          <div class="panel-head"><h2>State Distribution</h2><span id="backtestMeta"></span></div>
          <div class="chart"><canvas id="stateChart" width="700" height="180"></canvas></div>
          <div class="reason">Backtest is an event replay of the interpreter. It shows historical regime transitions and confidence, not PnL.</div>
        </div>
      </div>
    </section>
  </main>

  <script>
    const $ = (id) => document.getElementById(id);
    let scanData = null;
    let selectedSymbol = null;
    let refreshTimer = null;

    function fmt(value, digits = 2) {
      if (value === null || value === undefined || Number.isNaN(Number(value))) return "n/a";
      return Number(value).toFixed(digits);
    }
    function cls(state) { return String(state || "unknown").replace(/[^a-z0-9]+/gi, "-"); }
    function setBusy(text) {
      $("scanState").textContent = text;
      $("clock").textContent = new Date().toLocaleTimeString();
    }
    function setTabs(name) {
      document.querySelectorAll(".tab").forEach(node => node.classList.toggle("hidden", node.id !== name));
      document.querySelectorAll(".tabs button").forEach(node => node.classList.toggle("active", node.dataset.tab === name));
    }
    document.querySelectorAll(".tabs button").forEach(node => node.addEventListener("click", () => setTabs(node.dataset.tab)));

    async function getJson(url) {
      const res = await fetch(url);
      if (!res.ok) {
        const body = await res.json().catch(() => ({detail: res.statusText}));
        throw new Error(body.detail || res.statusText);
      }
      return res.json();
    }

    async function runScan() {
      $("runScan").disabled = true;
      setBusy("Scanning");
      try {
        const url = `/api/scan?limit=${$("marketLimit").value}&lookback=${$("lookback").value}&candle_limit=${$("candleLimit").value}`;
        scanData = await getJson(url);
        $("scanMeta").textContent = `${scanData.symbols_scanned} markets scanned, ${scanData.alerts.length} regime reads`;
        renderAlerts(scanData.alerts);
        const first = scanData.alerts[0]?.symbol || scanData.markets[0]?.symbol;
        if (first) selectMarket(first);
        setBusy("Live data loaded");
      } catch (err) {
        $("alerts").innerHTML = `<div class="empty">${err.message}</div>`;
        setBusy("Scan failed");
      } finally {
        $("runScan").disabled = false;
      }
    }

    function renderAlerts(alerts) {
      $("alertCount").textContent = alerts.length;
      if (!alerts.length) {
        $("alerts").innerHTML = `<div class="empty">No high-confidence regime reads right now. Markets can be mixed when layers disagree.</div>`;
        return;
      }
      $("alerts").innerHTML = alerts.map(item => `
        <div class="row" data-symbol="${item.symbol}">
          <div>
            <div class="sym">${item.symbol.replace("USDT", "")}</div>
            <div class="meta">${item.timeframe} · ${item.time}</div>
          </div>
          <div>
            <div>${item.short_narrative || item.alert_reason}</div>
            <div class="meta">${Math.round((item.confidence_level || 0) * 100)}% · ${item.acceptance_vs_rejection || "value n/a"}</div>
          </div>
          <span class="badge ${cls(item.state)}">${item.state}</span>
        </div>
      `).join("");
      document.querySelectorAll("#alerts .row").forEach(row => row.addEventListener("click", () => selectMarket(row.dataset.symbol)));
    }

    function selectMarket(symbol) {
      selectedSymbol = symbol;
      const market = scanData?.markets.find(item => item.symbol === symbol);
      if (market) renderDetail(market, "detail", "detailTitle");
    }

    function renderDetail(market, targetId, titleId) {
      $(titleId).textContent = `${market.symbol} Structure`;
      const signals = ["5m", "15m", "1h", "4h"].map(tf => market.signals[tf]).filter(Boolean);
      const active = market.alerts[0] || signals.find(item => item.timeframe === "1h") || signals[0];
      $(targetId).innerHTML = `
        <div class="metric-line">
          <div class="metric"><b>${market.one_hour_trend}</b><span>1h regime tone</span></div>
          <div class="metric"><b>${market.four_hour_bias}</b><span>4h bias context</span></div>
          <div class="metric"><b>${market.alert_count}</b><span>regime reads</span></div>
          <div class="metric"><b>${active ? active.timeframe : "n/a"}</b><span>focused timeframe</span></div>
        </div>
        <div class="tf-grid">${signals.map(renderTf).join("")}</div>
        <div class="reason">${active?.short_narrative || active?.alert_reason || "No high-confidence state. Latest interpretations are shown for structure only."}</div>
      `;
    }

    function renderTf(item) {
      const metrics = item.key_metrics_used || {};
      return `
        <div class="tf">
          <h3>${item.timeframe} <span class="badge ${cls(item.state)}">${item.state}</span></h3>
          <div class="kv"><span>Confidence</span><b>${Math.round((item.confidence_level || 0) * 100)}%</b></div>
          <div class="kv"><span>Acceptance</span><b>${item.acceptance_vs_rejection || "n/a"}</b></div>
          <div class="kv"><span>Price trend</span><b>${fmt(metrics.price_trend_pct)}%</b></div>
          <div class="kv"><span>OI trend</span><b>${fmt(metrics.oi_trend_pct)}%</b></div>
          <div class="kv"><span>Spot CVD</span><b>${fmt(metrics.spot_cvd_trend, 0)}</b></div>
          <div class="kv"><span>Futures CVD</span><b>${fmt(metrics.futures_cvd_trend, 0)}</b></div>
        </div>
      `;
    }

    async function runSymbol() {
      $("runSymbol").disabled = true;
      $("symbolMeta").textContent = "loading";
      try {
        const url = `/api/symbol/${$("symbolInput").value}?lookback=${$("symbolLookback").value}&candle_limit=${$("symbolCandles").value}`;
        const data = await getJson(url);
        renderDetail(data, "symbolDetail", "symbolMeta");
        $("symbolMeta").textContent = `${data.alert_count} regime reads`;
      } catch (err) {
        $("symbolDetail").innerHTML = `<div class="empty">${err.message}</div>`;
      } finally {
        $("runSymbol").disabled = false;
      }
    }

    async function runBacktest() {
      $("runBacktest").disabled = true;
      $("backtestMeta").textContent = "loading";
      try {
        const url = `/api/backtest?symbol=${$("backtestSymbol").value}&timeframe=${$("backtestTf").value}&lookback=${$("backtestLookback").value}&candle_limit=${$("backtestCandles").value}`;
        const data = await getJson(url);
        $("backtestCount").textContent = data.stats.alert_count;
        $("backtestMeta").textContent = `${data.candles} candles`;
        renderBacktestAlerts(data.alerts);
        drawStateChart(data.stats.state_counts);
      } catch (err) {
        $("backtestAlerts").innerHTML = `<div class="empty">${err.message}</div>`;
      } finally {
        $("runBacktest").disabled = false;
      }
    }

    function renderBacktestAlerts(alerts) {
      if (!alerts.length) {
        $("backtestAlerts").innerHTML = `<div class="empty">No high-confidence regime transitions appeared in this replay window.</div>`;
        return;
      }
      $("backtestAlerts").innerHTML = alerts.slice().reverse().map(item => `
        <div class="row">
          <div>
            <div class="sym">${item.symbol.replace("USDT", "")}</div>
            <div class="meta">${item.timeframe}</div>
          </div>
          <div>
            <div>${item.reason}</div>
            <div class="meta">${item.time} · ${Math.round((item.confidence_level || 0) * 100)}% confidence</div>
          </div>
          <span class="badge ${cls(item.state)}">${item.state}</span>
        </div>
      `).join("");
    }

    function drawStateChart(counts) {
      const canvas = $("stateChart");
      const ctx = canvas.getContext("2d");
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const labels = Object.keys(counts);
      const values = Object.values(counts);
      const max = Math.max(...values, 1);
      const colors = {"Build-up":"#1d7f55","Absorption":"#8a5b12","Liquidity event":"#b33a34","No interest":"#667085"};
      labels.forEach((label, i) => {
        const width = (canvas.width - 160) * values[i] / max;
        const y = 8 + i * 17;
        ctx.fillStyle = colors[label] || "#176f7a";
        ctx.fillRect(135, y, width, 11);
        ctx.fillStyle = "#18212f";
        ctx.font = "11px system-ui";
        ctx.fillText(label, 8, y + 10);
        ctx.fillText(values[i], 145 + width, y + 10);
      });
    }

    $("runScan").addEventListener("click", runScan);
    $("runSymbol").addEventListener("click", runSymbol);
    $("runBacktest").addEventListener("click", runBacktest);
    $("openBinance").addEventListener("click", () => {
      if (selectedSymbol) window.open(`https://www.binance.com/en/futures/${selectedSymbol}`, "_blank");
    });
    $("refresh").addEventListener("change", () => {
      if (refreshTimer) clearInterval(refreshTimer);
      const seconds = Number($("refresh").value);
      if (seconds > 0) refreshTimer = setInterval(runScan, seconds * 1000);
    });
    $("clock").textContent = new Date().toLocaleTimeString();
  </script>
</body>
</html>
"""
