# Arthur Conan Doge

ADRA Hyper-Radar dashboard for Binance USDT perpetuals.

The app is now a dual-radar intelligence pipeline:

- **ADRA Filter 1**: long-range Smart OI / Volume surveillance radar.
- **ADRA Filter 2**: AHYP orderflow and market-state precision radar.

Filter 1 sweeps the broad market, scores and ranks assets, removes weak/noisy markets, and forwards intelligence packages to Filter 2. Filter 2 performs deeper market-state interpretation using price, OI, spot/futures CVD, volume profile context, acceptance/rejection, divergences, and multi-timeframe structure.

## Dashboard Modes

- Automated Hyper Filter: broad universe scan -> F1 shortlist -> F2 final shortlist.
- Manual Bulk To Final Count: choose universe size and exact number of final coins.
- Results: final high-confidence leaderboard.
- Symbol Lab: analyze one coin with F1 only, F2 only, or F1 + F2.
- Signal Bot: AHYP-TDT execution plan with TDT pools, breaker/FVG overlap, hard/soft stops, RR, targets, and stop-risk sizing.
- Quality Scanner: continuous/non-ending browser scan that uses Arthur Conan Doge to find coins, AHYP/PDF math to score market type, then TDT plus the Entry Models Framework to wait for quality trades.
- PDF Tests: manual coin lab that runs the AHYP x TDT PDF indicator stack and explains each indicator reading.
- Backtest: replay F1 and/or F2 historical reads.
- Signal Backtest: replay armed AHYP-TDT trade signals as research episodes.
- Diagnostics: raw pipeline payload for debugging.

Quality Scanner posts Discord updates when a scan starts, when a result cycle finishes, and when continuous scanning stops. Messages include the selected market type, timeframe, accuracy, frequency, universe, quality threshold, RR threshold, and top setup levels.

## Run

Preferred:

```bash
python OpenInterestBot.py
```

Fallback server without FastAPI:

```bash
python simple_server.py
```

If port 8000 is already occupied, run the same app on another local port:

```bash
python serve_app.py 8001
```

Open:

```text
http://127.0.0.1:8000
```

## Main Endpoints

- `GET /api/hyper/scan?universe=100&final_count=10&timeframe=4h&target_state=accumulation&engine=both`
- `GET /api/hyper/symbol?symbol=BTCUSDT&engine=both&timeframe=4h`
- `GET /api/hyper/backtest?symbol=BTCUSDT&engine=both&timeframe=1h`
- `GET /api/trade/signal?symbol=BTCUSDT&timeframe=15m&entry_mode=standard&indicator_profile=pdf_math&min_rr=1.5`
- `GET /api/trade/backtest?symbol=BTCUSDT&timeframe=15m&min_rr=1.5`
- `GET /api/trade/quality-scan?universe=80&top_candidates=12&market_type=accumulation&timeframe=15m&accuracy=balanced`
- `GET /api/pdf/indicators?symbol=BTCUSDT&timeframe=15m&lookback=72&candle_limit=220`

## Signal Bot Logic

The signal bot uses the ADRA F1/F2 detector as the context vector, then applies the AHYP x TDT execution model:

1. Detect three-wick equal high/equal low liquidity pools.
2. Select the nearest external liquidity pool.
3. Require raid/sweep and reclaim.
4. Require MSS/CHoCH displacement for active signals.
5. Detect breaker zone, FVG zone, and their overlap as the refined entry area.
6. Place hard stop beyond the failed raid and optional soft stop near failed absorption/reclaim.
7. Target opposing external liquidity and intermediate profile/liquidity levels.
8. Reject or block signals when RR is too low, AHYP state conflicts, or invalidation is not satisfied.

The separate `PDF Tests` tab adds the normalized feature set from the AHYP x TDT report: ATR-normalized price return, spot/futures CVD-to-volume ratios, OI return, OLS slopes, price/flow divergences, price-path efficiency, cluster quality, pool distance, trigger score, RR-at-mid, and a data-quality gate. It is a manual symbol lab and explains what each indicator is saying.

This is a research and paper-trading signal engine, not live order execution.

## Quality Scanner Logic

The quality scanner is designed to be left running from the browser. Each cycle:

1. Arthur Conan Doge scans the selected universe and forwards only watch/forward coins.
2. AHYP Filter 2 checks the selected market type.
3. PDF math scores normalized price, spot/futures CVD, OI, divergence, efficiency, structure, risk and data quality.
4. TDT detects equal high/equal low pools, nearest raid, reclaim, MSS/CHoCH, breaker/FVG zones and RR.
5. Entry Models Framework labels the setup as Equal High Absorption Short, Equal Low Absorption Long, FVG / Imbalance Entry, Deviation / Liquidity Sweep, or TDT Watch.
6. The quality equation ranks only forming or armed setups.
