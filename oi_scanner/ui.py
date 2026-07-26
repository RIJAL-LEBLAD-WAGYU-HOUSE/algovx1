ADRA_HTML = r"""
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Arthur Conan Doge</title>
  <style>
    :root {
      --bg: #0c1118;
      --panel: #151b23;
      --panel2: #1b222c;
      --line: #2a3544;
      --ink: #eef3fb;
      --muted: #9aa6b7;
      --blue: #3136d8;
      --green: #58bd83;
      --gold: #d8a94d;
      --red: #d45f5f;
      --cyan: #70d1dd;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      letter-spacing: 0;
    }
    header {
      display: grid;
      grid-template-columns: 1fr 250px;
      gap: 24px;
      padding: 26px 34px 22px;
      border-bottom: 1px solid var(--line);
    }
    h1 { margin: 0; font-size: clamp(34px, 5vw, 54px); line-height: 1.05; }
    .sub { color: var(--muted); max-width: 980px; margin-top: 10px; font-size: 15px; line-height: 1.45; }
    .status {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 14px;
      display: grid;
      gap: 8px;
      align-content: start;
    }
    .status b { font-size: 15px; }
    .switchline { border-top: 1px solid var(--line); padding-top: 10px; display: flex; align-items: center; justify-content: space-between; color: var(--muted); font-weight: 700; }
    .toggle { width: 44px; height: 24px; border-radius: 99px; background: #64c7d3; position: relative; }
    .toggle:after { content: ""; position: absolute; right: 4px; top: 4px; width: 16px; height: 16px; border-radius: 50%; background: #ecf4f8; }
    main { padding: 18px 34px 34px; }
    .tabs { display: flex; gap: 8px; margin: 4px 0 16px; flex-wrap: wrap; }
    .tabs button {
      width: auto;
      min-width: 116px;
      background: var(--panel2);
      border: 1px solid var(--line);
      color: var(--ink);
      border-radius: 7px;
      padding: 13px 18px;
      font-weight: 800;
      font-size: 15px;
    }
    .tabs button.active { background: #303b4b; }
    .bar, .panel, .card {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
    }
    .trade-ready { border-color: rgba(88, 189, 131, .75); box-shadow: inset 4px 0 0 var(--green); }
    .trade-invalid { border-color: rgba(212, 95, 95, .75); box-shadow: inset 4px 0 0 var(--red); }
    tr.trade-ready-row td { background: rgba(88, 189, 131, .08); }
    tr.trade-invalid-row td { background: rgba(212, 95, 95, .09); }
    .bar { padding: 14px; margin-bottom: 14px; }
    .controls { display: grid; grid-template-columns: repeat(6, minmax(120px, 1fr)); gap: 10px; align-items: end; }
    label { display: grid; gap: 6px; color: var(--muted); font-size: 12px; font-weight: 800; }
    input, select, button {
      min-height: 42px;
      width: 100%;
      border-radius: 7px;
      border: 1px solid var(--line);
      background: #1a212b;
      color: var(--ink);
      padding: 9px 10px;
      font: inherit;
      font-weight: 700;
    }
    button { cursor: pointer; background: var(--blue); border-color: var(--blue); }
    button.secondary { background: #212a36; border-color: var(--line); }
    button:disabled { opacity: .6; cursor: wait; }
    .section-title { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 14px; border-bottom: 1px solid var(--line); }
    .section-title h2, .section-title h3 { margin: 0; font-size: 16px; }
    .muted { color: var(--muted); }
    .cards { display: grid; grid-template-columns: repeat(6, 1fr); gap: 10px; margin-bottom: 14px; }
    .card { padding: 12px; min-height: 78px; }
    .card .label { color: var(--muted); font-size: 12px; font-weight: 800; }
    .card b { display: block; font-size: 25px; line-height: 1.05; margin-top: 5px; }
    .card span { color: var(--muted); font-size: 12px; }
    table { width: 100%; border-collapse: collapse; }
    th, td { text-align: left; padding: 12px; border-bottom: 1px solid var(--line); vertical-align: top; }
    th { color: var(--muted); font-size: 12px; }
    td { font-size: 14px; }
    .sym { font-size: 16px; font-weight: 900; }
    .badge { display: inline-flex; align-items: center; justify-content: center; min-height: 25px; border-radius: 6px; padding: 4px 8px; background: #7f8da0; color: white; font-size: 12px; font-weight: 900; }
    .continuation, .accumulation, .Build-up, .High-participation { background: var(--green); }
    .absorption, .Compression { background: var(--gold); }
    .distribution, .capitulation, .trap-pump, .leveraged-blow-off, .Liquidity-event { background: var(--red); }
    .chop-drainage, .Drainage, .Watch { background: #7f8da0; }
    .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
    .tfgrid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; padding: 14px; }
    .tf { border: 1px solid var(--line); background: #181f28; border-radius: 8px; padding: 12px; min-height: 160px; }
    .tf h4 { margin: 0 0 8px; display: flex; justify-content: space-between; gap: 8px; }
    .kv { display: grid; grid-template-columns: 1fr auto; gap: 8px; padding: 5px 0; border-bottom: 1px solid #253140; color: var(--muted); font-size: 12px; }
    .kv b { color: var(--ink); }
    .kv em, .kv small { display: block; color: var(--muted); font-style: normal; font-weight: 700; margin-top: 2px; }
    .kv small { text-align: right; }
    .narrative { padding: 14px; color: var(--muted); line-height: 1.45; }
    .hidden { display: none; }
    pre { white-space: pre-wrap; margin: 0; color: var(--muted); padding: 14px; max-height: 460px; overflow: auto; }
    @media (max-width: 1100px) {
      header, .grid2 { grid-template-columns: 1fr; }
      .controls, .cards { grid-template-columns: repeat(2, 1fr); }
    }
    @media (max-width: 640px) {
      main, header { padding-left: 14px; padding-right: 14px; }
      .controls, .cards, .tfgrid { grid-template-columns: 1fr; }
      th:nth-child(5), td:nth-child(5) { display: none; }
    }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>Arthur Conan Doge</h1>
      <div class="sub">ADRA Hyper-Radar: Filter 1 long-range OI/volume surveillance feeds Filter 2 AHYP orderflow intelligence for final market-state shortlists, symbol labs, and backtests.</div>
    </div>
    <div class="status">
      <b id="statusText">Idle</b>
      <div id="statusMeta" class="muted">single-pass | 0 scanned | 0 final</div>
      <div id="clock">--:-- GMT+8</div>
      <div class="switchline"><span>Theme</span><span class="toggle"></span><span>Dark</span></div>
    </div>
  </header>
  <main>
    <div class="tabs">
      <button class="active" data-tab="scanner">Scanner</button>
      <button data-tab="results">Results</button>
      <button data-tab="symbol">Symbol Lab</button>
      <button data-tab="signal">Signal Bot</button>
      <button data-tab="quality">Quality Scanner</button>
      <button data-tab="pdfTests">PDF Tests</button>
      <button data-tab="backtest">Backtest</button>
      <button data-tab="diagnostics">Diagnostics</button>
    </div>

    <section id="scanner" class="tab">
      <div class="bar">
        <div class="controls">
          <label>Universe <input id="universe" type="number" value="100" min="1" max="1500"></label>
          <label>Final Coins <input id="finalCount" type="number" value="10" min="1" max="100"></label>
          <label>Lookback <input id="lookback" type="number" value="72" min="12" max="120"></label>
          <label>Candles <input id="candles" type="number" value="180" min="80" max="500"></label>
          <label>Timeframe <select id="timeframe"><option>5m</option><option>15m</option><option>1h</option><option selected>4h</option></select></label>
          <label>Target State <select id="targetState"></select></label>
          <label>Engine <select id="engine"><option value="both">F1 -> F2</option><option value="f1">F1 only</option><option value="f2">F2 on F1 shortlist</option></select></label>
          <button id="runAuto">Run Automated Hyper Filter</button>
          <button id="runBulk" class="secondary">Manual Bulk To Final Count</button>
        </div>
      </div>
      <div class="cards">
        <div class="card"><div class="label">Mode</div><b id="modeCard">Universal</b><span>state frequency scan</span></div>
        <div class="card"><div class="label">Target</div><b id="targetCard">Any</b><span>market regime</span></div>
        <div class="card"><div class="label">Engine</div><b id="engineCard">F1 -> F2</b><span>radar pipeline</span></div>
        <div class="card"><div class="label">Scanned</div><b id="scannedCard">0</b><span>markets checked</span></div>
        <div class="card"><div class="label">Forwarded</div><b id="forwardedCard">0</b><span>F1 packages</span></div>
        <div class="card"><div class="label">Returned</div><b id="returnedCard">0</b><span>final shortlist</span></div>
      </div>
      <div class="panel">
        <div class="section-title"><h2>Universal State Leaderboard</h2><span id="leaderMeta" class="muted">Run a scan to rank coins.</span></div>
        <div id="leaderboard"></div>
      </div>
    </section>

    <section id="results" class="tab hidden">
      <div class="panel">
        <div class="section-title"><h2>Final High-Confidence Signals</h2><span id="resultsMeta" class="muted">No run loaded</span></div>
        <div id="resultsTable"></div>
      </div>
    </section>

    <section id="symbol" class="tab hidden">
      <div class="bar">
        <div class="controls">
          <label>Symbol <input id="symbolInput" value="BTCUSDT"></label>
          <label>Engine <select id="symbolEngine"><option value="both">F1 + F2</option><option value="f1">F1 only</option><option value="f2">F2 only</option></select></label>
          <label>Timeframe <select id="symbolTf"><option>5m</option><option>15m</option><option>1h</option><option selected>4h</option></select></label>
          <label>Lookback <input id="symbolLookback" type="number" value="72"></label>
          <label>Candles <input id="symbolCandles" type="number" value="180"></label>
          <button id="runSymbol">Analyze Symbol</button>
        </div>
      </div>
      <div class="cards">
        <div class="card"><div class="label">Symbol</div><b id="symbolCard">--</b><span>manual symbol lab</span></div>
        <div class="card"><div class="label">F1 Score</div><b id="f1ScoreCard">0</b><span>surveillance score</span></div>
        <div class="card"><div class="label">F1 State</div><b id="f1StateCard">--</b><span>radar classification</span></div>
        <div class="card"><div class="label">F2 Confidence</div><b id="f2ConfCard">0%</b><span>confidence level</span></div>
        <div class="card"><div class="label">F2 State</div><b id="f2StateCard">--</b><span>market regime</span></div>
        <div class="card"><div class="label">Candles</div><b id="symbolCandlesCard">0</b><span>history loaded</span></div>
      </div>
      <div class="panel">
        <div class="section-title"><h2>Combined Read</h2><span id="symbolMeta" class="muted"></span></div>
        <div id="symbolRead" class="narrative">Run a symbol analysis.</div>
      </div>
      <div class="grid2">
        <div class="panel"><div class="section-title"><h3>Filter 1 Structure</h3><span id="f1Tone" class="muted"></span></div><div id="f1Detail" class="narrative"></div></div>
        <div class="panel"><div class="section-title"><h3>Filter 2 Structure</h3><span id="f2Tone" class="muted"></span></div><div id="f2Detail"></div></div>
      </div>
    </section>

    <section id="signal" class="tab hidden">
      <div class="bar">
        <div class="controls">
          <label>Symbol <input id="sigSymbol" value="BTCUSDT"></label>
          <label>Timeframe <select id="sigTf"><option>5m</option><option selected>15m</option><option>1h</option><option>4h</option></select></label>
          <label>Entry Mode <select id="sigMode"><option value="aggressive">Aggressive</option><option value="standard" selected>Standard</option><option value="conservative">Conservative</option></select></label>
          <label>Lookback <input id="sigLookback" type="number" value="72" min="12" max="120"></label>
          <label>Candles <input id="sigCandles" type="number" value="220" min="100" max="500"></label>
          <label>Min RR <input id="sigMinRr" type="number" value="1.5" step="0.1"></label>
          <label>Equity <input id="sigEquity" type="number" value="10000"></label>
          <label>Risk % <input id="sigRisk" type="number" value="0.5" step="0.1"></label>
          <button id="runSignal">Generate Signal</button>
          <button id="runSignalBacktest" class="secondary">Backtest Signal Bot</button>
        </div>
      </div>
      <div class="cards">
        <div class="card"><div class="label">Orientation</div><b id="sigOrientation">--</b><span>long / short / watch</span></div>
        <div class="card"><div class="label">Status</div><b id="sigStatus">--</b><span>armed, watch, blocked</span></div>
        <div class="card"><div class="label">Confidence</div><b id="sigConfidence">0%</b><span>confluence score</span></div>
        <div class="card"><div class="label">RR</div><b id="sigRr">--</b><span>target vs hard stop</span></div>
        <div class="card"><div class="label">Entry</div><b id="sigEntry">--</b><span>mid of entry zone</span></div>
        <div class="card"><div class="label">Size</div><b id="sigSize">--</b><span>units by stop risk</span></div>
      </div>
      <div class="grid2">
        <div class="panel">
          <div class="section-title"><h3>Trade Plan</h3><span id="sigPlanMeta" class="muted"></span></div>
          <div id="sigPlan" class="narrative">Generate a signal to load AHYP-TDT execution plan.</div>
        </div>
        <div class="panel">
          <div class="section-title"><h3>Structure Map</h3><span class="muted">TDT + breaker/FVG</span></div>
          <div id="sigStructure" class="narrative">Waiting for signal.</div>
        </div>
      </div>
      <div class="panel">
        <div class="section-title"><h3>Signal Backtest</h3><span id="sigBtMeta" class="muted">No replay loaded</span></div>
        <div id="sigBacktest" class="narrative">Run a signal bot backtest to inspect historical armed setups.</div>
      </div>
    </section>

    <section id="quality" class="tab hidden">
      <div class="bar">
        <div class="controls">
          <label>Universe <input id="qUniverse" type="number" value="80" min="1" max="1500"></label>
          <label>Top Candidates <input id="qTop" type="number" value="12" min="1" max="100"></label>
          <label>Market Type <select id="qMarketType"></select></label>
          <label>Timeframe <select id="qTf"><option>5m</option><option selected>15m</option><option>1h</option><option>4h</option></select></label>
          <label>Accuracy <select id="qAccuracy"><option value="fast">Fast</option><option value="balanced" selected>Balanced</option><option value="deep">Deep</option></select></label>
          <label>Frequency <select id="qFrequency"><option value="30">30 sec</option><option value="60" selected>60 sec</option><option value="180">3 min</option><option value="300">5 min</option><option value="900">15 min</option></select></label>
          <label>Min Quality <input id="qMinQuality" type="number" value="0.58" min="0" max="1" step="0.01"></label>
          <label>Min RR <input id="qMinRr" type="number" value="1.5" min="0.5" max="10" step="0.1"></label>
          <label>Lookback <input id="qLookback" type="number" value="72" min="12" max="120"></label>
          <label>Candles <input id="qCandles" type="number" value="220" min="100" max="500"></label>
          <button id="runQualityScan">Run Once</button>
          <button id="toggleQualityLoop" class="secondary">Start Continuous Scan</button>
        </div>
      </div>
      <div class="cards">
        <div class="card"><div class="label">Mode</div><b id="qModeCard">Idle</b><span>continuous quality scan</span></div>
        <div class="card"><div class="label">Scanned</div><b id="qScannedCard">0</b><span>markets checked</span></div>
        <div class="card"><div class="label">Forwarded</div><b id="qForwardedCard">0</b><span>Arthur Conan Doge queue</span></div>
        <div class="card"><div class="label">Tested</div><b id="qTestedCard">0</b><span>AHYP/TDT candidates</span></div>
        <div class="card"><div class="label">Matches</div><b id="qMatchesCard">0</b><span>quality trades forming</span></div>
        <div class="card"><div class="label">Last Run</div><b id="qLastRunCard">--</b><span>local time</span></div>
      </div>
      <div class="panel">
        <div class="section-title"><h2>Quality Trade Feed</h2><span id="qMeta" class="muted">Arthur Conan Doge -> AHYP -> PDF math -> TDT -> entry model.</span></div>
        <div id="qResults" class="narrative">Run once or start continuous scan to wait for quality trades.</div>
      </div>
      <div class="grid2">
        <div class="panel trade-ready">
          <div class="section-title"><h3>Actual Trade Processed</h3><span id="qProcessedMeta" class="muted">confirmed entries</span></div>
          <div id="qProcessedTrades" class="narrative">No confirmed trade yet.</div>
        </div>
        <div class="panel trade-invalid">
          <div class="section-title"><h3>Invalidated Trade Plans</h3><span id="qInvalidMeta" class="muted">failed plans stay visible</span></div>
          <div id="qInvalidatedPlans" class="narrative">No invalidated plan yet.</div>
        </div>
      </div>
      <div class="panel">
        <div class="section-title"><h3>Quality Scanner Backtest</h3><span id="qBacktestMeta" class="muted">Replay scanner entries on one selected coin</span></div>
        <div class="controls">
          <label>Coin <input id="qBtSymbol" value="BTCUSDT"></label>
          <label>Timeframe <select id="qBtTf"><option>5m</option><option selected>15m</option><option>1h</option><option>4h</option></select></label>
          <label>State <select id="qBtMarketType"></select></label>
          <label>Accuracy <select id="qBtAccuracy"><option value="fast">Fast</option><option value="balanced" selected>Balanced</option><option value="deep">Deep</option></select></label>
          <label>CSV Path <input id="qBtCsvPath" placeholder="optional Kaggle/Binance CSV path"></label>
          <label>Start UTC <input id="qBtStart" type="datetime-local"></label>
          <label>End UTC <input id="qBtEnd" type="datetime-local"></label>
          <label>Min Quality <input id="qBtMinQuality" type="number" value="0.58" min="0" max="1" step="0.01"></label>
          <label>Min RR <input id="qBtMinRr" type="number" value="1.5" min="0.5" max="10" step="0.1"></label>
          <label>Lookback <input id="qBtLookback" type="number" value="72" min="12" max="120"></label>
          <label>Candles <input id="qBtCandles" type="number" value="5000" min="120" max="250000"></label>
          <label>Hold <input id="qBtHold" type="number" value="12" min="2" max="80"></label>
          <button id="runQualityBacktest" class="secondary">Backtest Scanner</button>
        </div>
        <div id="qBacktestResults" class="narrative">Choose a coin and run the scanner backtest to see RR gained, wins, losses, and accuracy.</div>
      </div>
    </section>

    <section id="pdfTests" class="tab hidden">
      <div class="bar">
        <div class="controls">
          <label>Symbol <input id="pdfSymbol" value="BTCUSDT"></label>
          <label>Timeframe <select id="pdfTf"><option>5m</option><option selected>15m</option><option>1h</option><option>4h</option></select></label>
          <label>Lookback <input id="pdfLookback" type="number" value="72" min="12" max="120"></label>
          <label>Candles <input id="pdfCandles" type="number" value="220" min="100" max="500"></label>
          <button id="runPdfTests">Run PDF Indicator Tests</button>
        </div>
      </div>
      <div class="cards">
        <div class="card"><div class="label">Symbol</div><b id="pdfSymbolCard">--</b><span>manual test target</span></div>
        <div class="card"><div class="label">State</div><b id="pdfStateCard">--</b><span>AHYP regime</span></div>
        <div class="card"><div class="label">Orientation</div><b id="pdfOrientationCard">--</b><span>TDT bias</span></div>
        <div class="card"><div class="label">Confluence</div><b id="pdfConfluenceCard">0%</b><span>PDF stack score</span></div>
        <div class="card"><div class="label">Data Quality</div><b id="pdfDqCard">--</b><span>execution gate</span></div>
        <div class="card"><div class="label">Status</div><b id="pdfStatusCard">--</b><span>watch / armed / blocked</span></div>
      </div>
      <div class="panel">
        <div class="section-title"><h2>Indicator Read</h2><span id="pdfMeta" class="muted">Run a manual coin test.</span></div>
        <div id="pdfNarrative" class="narrative">Enter a symbol and run the PDF indicator tests.</div>
      </div>
      <div id="pdfIndicatorGroups" class="grid2"></div>
      <div class="panel">
        <div class="section-title"><h3>Signal Context</h3><span class="muted">TDT execution state</span></div>
        <div id="pdfSignalContext" class="narrative">Waiting for test.</div>
      </div>
    </section>

    <section id="backtest" class="tab hidden">
      <div class="bar">
        <div class="controls">
          <label>Symbol <input id="btSymbol" value="BTCUSDT"></label>
          <label>Timeframe <select id="btTf"><option>5m</option><option>15m</option><option selected>1h</option><option>4h</option></select></label>
          <label>Engine <select id="btEngine"><option value="both">F1 + F2</option><option value="f1">F1 only</option><option value="f2">F2 only</option></select></label>
          <label>Lookback <input id="btLookback" type="number" value="72"></label>
          <label>Candles <input id="btCandles" type="number" value="400"></label>
          <button id="runBacktest">Run Backtest</button>
        </div>
      </div>
      <div class="cards">
        <div class="card"><div class="label">Engine</div><b id="btEngineCard">--</b><span>backtest mode</span></div>
        <div class="card"><div class="label">Symbol</div><b id="btSymbolCard">--</b><span>replay target</span></div>
        <div class="card"><div class="label">Timeframe</div><b id="btTfCard">--</b><span>replay timeframe</span></div>
        <div class="card"><div class="label">F1 Alerts</div><b id="btF1Card">0</b><span>historical reads</span></div>
        <div class="card"><div class="label">F2 Alerts</div><b id="btF2Card">0</b><span>historical reads</span></div>
        <div class="card"><div class="label">Delta</div><b id="btDeltaCard">0</b><span>F2 minus F1</span></div>
      </div>
      <div class="grid2">
        <div class="panel"><div class="section-title"><h3>Filter 1 Alert Types</h3><span id="btF1Meta" class="muted"></span></div><div id="btF1Types" class="narrative">Run a backtest to load Filter 1 alert types.</div></div>
        <div class="panel"><div class="section-title"><h3>Filter 2 Alert Types</h3><span id="btF2Meta" class="muted"></span></div><div id="btF2Types" class="narrative">Run a backtest to load Filter 2 alert types.</div></div>
      </div>
    </section>

    <section id="diagnostics" class="tab hidden">
      <div class="panel">
        <div class="section-title"><h2>Pipeline Diagnostics</h2><span class="muted">last API payload</span></div>
        <pre id="diagnosticsPre">No diagnostics yet.</pre>
      </div>
    </section>
  </main>
  <script>
    const $ = (id) => document.getElementById(id);
    let lastRun = null;
    let qualityTimer = null;
    let qualityRunning = false;
    const regimes = ["any","continuation","accumulation","distribution","absorption","exhaustion","capitulation","chop / drainage","trap pump","trap reversal","leveraged blow-off"];
    $("targetState").innerHTML = regimes.map(x => `<option value="${x}">${title(x)}</option>`).join("");
    $("qMarketType").innerHTML = regimes.map(x => `<option value="${x}">${title(x)}</option>`).join("");
    $("qBtMarketType").innerHTML = regimes.map(x => `<option value="${x}">${title(x)}</option>`).join("");
    document.querySelectorAll(".tabs button").forEach(btn => btn.addEventListener("click", () => switchTab(btn.dataset.tab)));
    $("runAuto").addEventListener("click", () => runPipeline("automated"));
    $("runBulk").addEventListener("click", () => runPipeline("manual bulk"));
    $("runSymbol").addEventListener("click", runSymbol);
    $("runSignal").addEventListener("click", runSignal);
    $("runSignalBacktest").addEventListener("click", runSignalBacktest);
    $("runQualityScan").addEventListener("click", runQualityOnce);
    $("toggleQualityLoop").addEventListener("click", toggleQualityLoop);
    $("runQualityBacktest").addEventListener("click", runQualityScannerBacktest);
    $("qProcessedTrades").addEventListener("click", (event) => {
      const button = event.target.closest("[data-quality-backtest]");
      if (button) runQualityTradeBacktest(button.dataset.qualityBacktest);
    });
    $("runPdfTests").addEventListener("click", runPdfTests);
    $("runBacktest").addEventListener("click", runBacktest);
    tickClock();
    setInterval(tickClock, 1000);

    function switchTab(name) {
      document.querySelectorAll(".tab").forEach(el => el.classList.toggle("hidden", el.id !== name));
      document.querySelectorAll(".tabs button").forEach(el => el.classList.toggle("active", el.dataset.tab === name));
    }
    function title(x) { return String(x || "--").replace(/\b\w/g, c => c.toUpperCase()); }
    function cls(x) { return String(x || "unknown").replace(/[^a-z0-9]+/gi, "-"); }
    function pct(x) { return `${Math.round((Number(x) || 0) * 100)}%`; }
    function num(x, d = 0) { return Number(x || 0).toLocaleString(undefined, { maximumFractionDigits: d }); }
    function setStatus(text, meta) { $("statusText").textContent = text; if (meta) $("statusMeta").textContent = meta; }
    function tickClock() {
      $("clock").textContent = new Date().toLocaleTimeString("en-GB", { timeZone: "Asia/Singapore" }) + " GMT+8";
    }
    async function getJson(url) {
      const res = await fetch(url);
      const body = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(body.detail || res.statusText);
      return body;
    }
    function paramsBase() {
      return new URLSearchParams({
        universe: $("universe").value,
        final_count: $("finalCount").value,
        lookback: $("lookback").value,
        candle_limit: $("candles").value,
        timeframe: $("timeframe").value,
        target_state: $("targetState").value,
        engine: $("engine").value
      });
    }
    async function runPipeline(mode) {
      $("runAuto").disabled = true; $("runBulk").disabled = true;
      setStatus("Sweeping", `${mode} | F1 radar active`);
      try {
        const data = await getJson(`/api/hyper/scan?${paramsBase().toString()}`);
        lastRun = data;
        renderPipeline(data, mode);
        $("diagnosticsPre").textContent = JSON.stringify(data, null, 2);
        setStatus("Idle", `${mode} | ${data.scanned} scanned | ${data.returned} final`);
      } catch (err) {
        setStatus("Error", err.message);
        $("leaderboard").innerHTML = `<div class="narrative">${err.message}</div>`;
      } finally {
        $("runAuto").disabled = false; $("runBulk").disabled = false;
      }
    }
    function renderPipeline(data, mode) {
      $("modeCard").textContent = title(mode);
      $("targetCard").textContent = title(data.target_state);
      $("engineCard").textContent = $("engine").selectedOptions[0].textContent;
      $("scannedCard").textContent = data.scanned;
      $("forwardedCard").textContent = data.f1_forwarded;
      $("returnedCard").textContent = data.returned;
      $("leaderMeta").textContent = `${title(data.target_state)} | ${data.timeframe} | ${$("engine").selectedOptions[0].textContent}`;
      $("resultsMeta").textContent = `${data.returned} final from ${data.scanned} scanned`;
      renderRows("leaderboard", data.rows);
      renderRows("resultsTable", data.rows);
    }
    function renderRows(target, rows) {
      if (!rows || !rows.length) {
        $(target).innerHTML = `<div class="narrative">No matching coins returned. Try a broader target state or larger universe.</div>`;
        return;
      }
      $(target).innerHTML = `<table>
        <thead><tr><th>Rank</th><th>Symbol</th><th>F1</th><th>F2</th><th>Last Flash</th><th>Read</th><th>F1/F2 Agree</th></tr></thead>
        <tbody>${rows.map(row => `<tr>
          <td>#${row.rank}</td>
          <td><div class="sym">${row.symbol}</div><div class="muted">${row.timeframe} | Arthur Conan Doge</div></td>
          <td><b>${num(row.f1_score, 1)}</b><div class="muted">${row.f1_state} | ${pct(row.f1_confidence)}</div></td>
          <td><span class="badge ${cls(row.f2_state || row.final_state)}">${row.f2_state || row.final_state}</span><div class="muted">${pct(row.f2_confidence || row.final_confidence)}</div></td>
          <td>${row.last_flash || "--"}</td>
          <td class="muted">${row.narrative || ""}</td>
          <td>${row.f1_f2_agree ? "yes" : "no"}</td>
        </tr>`).join("")}</tbody>
      </table>`;
    }
    async function runSymbol() {
      $("runSymbol").disabled = true;
      setStatus("Analyzing", $("symbolInput").value);
      try {
        const p = new URLSearchParams({
          symbol: $("symbolInput").value,
          engine: $("symbolEngine").value,
          timeframe: $("symbolTf").value,
          lookback: $("symbolLookback").value,
          candle_limit: $("symbolCandles").value
        });
        const data = await getJson(`/api/hyper/symbol?${p.toString()}`);
        renderSymbol(data);
        $("diagnosticsPre").textContent = JSON.stringify(data, null, 2);
        setStatus("Idle", `${data.symbol} analyzed`);
      } catch (err) {
        $("symbolRead").textContent = err.message;
        setStatus("Error", err.message);
      } finally {
        $("runSymbol").disabled = false;
      }
    }
    function renderSymbol(data) {
      const f1 = data.f1 || {};
      const f2 = data.f2 || {};
      $("symbolCard").textContent = data.symbol;
      $("f1ScoreCard").textContent = num(f1.f1_score, 1);
      $("f1StateCard").textContent = f1.f1_state || "--";
      $("f2ConfCard").textContent = pct(f2.confidence_level);
      $("f2StateCard").textContent = f2.market_state_label || "--";
      $("symbolCandlesCard").textContent = $("symbolCandles").value;
      $("symbolMeta").textContent = `${data.symbol} | ${data.engine}`;
      $("symbolRead").textContent = data.combined?.narrative || f1.narrative || "No combined read.";
      $("f1Tone").textContent = `${pct(f1.f1_confidence)} | ${f1.radar_action || "--"}`;
      $("f1Detail").innerHTML = f1.metrics ? metricsList(f1.metrics) + `<p>${f1.narrative}</p>` : "No F1 data.";
      $("f2Tone").textContent = `${f2.one_hour_trend || "--"} 1h tone | ${f2.four_hour_bias || "--"} 4h bias`;
      $("f2Detail").innerHTML = f2.signals ? `<div class="tfgrid">${["5m","15m","1h","4h"].map(tf => tfCard(tf, f2.signals[tf])).join("")}</div>` : `<div class="narrative">F2 was not run.</div>`;
    }
    function tfCard(tf, item) {
      if (!item) return "";
      const m = item.key_metrics_used || {};
      return `<div class="tf"><h4>${tf}<span class="badge ${cls(item.state)}">${item.state}</span></h4>
        <div class="kv"><span>Confidence</span><b>${pct(item.confidence_level)}</b></div>
        <div class="kv"><span>Acceptance</span><b>${item.acceptance_vs_rejection || "n/a"}</b></div>
        <div class="kv"><span>OI z-score</span><b>${num(m.oi_z, 2)}</b></div>
        <div class="kv"><span>Volume Ratio</span><b>${num(m.volume_ratio, 2)}</b></div>
        <div class="kv"><span>Spot CVD</span><b>${num(m.spot_cvd_trend, 0)}</b></div>
        <div class="kv"><span>Futures CVD</span><b>${num(m.futures_cvd_trend, 0)}</b></div>
        <p class="muted">${item.short_narrative || ""}</p></div>`;
    }
    function metricsList(m) {
      return `<div class="kv"><span>OI z-score</span><b>${num(m.oi_z, 2)}</b></div>
      <div class="kv"><span>Relative Volume</span><b>${num(m.volume_ratio, 2)}x</b></div>
      <div class="kv"><span>Liquidity</span><b>${num(m.quote_volume / 1000000, 2)}M</b></div>
      <div class="kv"><span>Volatility</span><b>${num(m.volatility_pct, 2)}%</b></div>
      <div class="kv"><span>Participation</span><b>${num(m.participation, 3)}</b></div>`;
    }
    async function runBacktest() {
      $("runBacktest").disabled = true;
      setStatus("Backtesting", $("btSymbol").value);
      try {
        const p = new URLSearchParams({
          symbol: $("btSymbol").value,
          engine: $("btEngine").value,
          timeframe: $("btTf").value,
          lookback: $("btLookback").value,
          candle_limit: $("btCandles").value
        });
        const data = await getJson(`/api/hyper/backtest?${p.toString()}`);
        renderBacktest(data);
        $("diagnosticsPre").textContent = JSON.stringify(data, null, 2);
        setStatus("Idle", `${data.symbol} backtest loaded`);
      } catch (err) {
        $("btF1Types").textContent = err.message;
        setStatus("Error", err.message);
      } finally {
        $("runBacktest").disabled = false;
      }
    }
    function renderBacktest(data) {
      const f1c = data.f1?.stats?.alert_count || 0;
      const f2c = data.f2?.stats?.alert_count || 0;
      $("btEngineCard").textContent = title(data.engine);
      $("btSymbolCard").textContent = data.symbol;
      $("btTfCard").textContent = data.timeframe;
      $("btF1Card").textContent = f1c;
      $("btF2Card").textContent = f2c;
      $("btDeltaCard").textContent = data.delta || 0;
      $("btF1Meta").textContent = `${f1c} alerts logged`;
      $("btF2Meta").textContent = `${f2c} alerts logged`;
      $("btF1Types").innerHTML = stateCounts(data.f1?.stats?.state_counts || {});
      $("btF2Types").innerHTML = stateCounts(data.f2?.stats?.state_counts || {});
    }
    function stateCounts(counts) {
      const entries = Object.entries(counts);
      if (!entries.length) return "No alerts logged.";
      return entries.sort((a,b) => b[1]-a[1]).map(([k,v]) => `<div class="kv"><span>${k}</span><b>${v}</b></div>`).join("");
    }
    function signalParams() {
      return new URLSearchParams({
        symbol: $("sigSymbol").value,
        timeframe: $("sigTf").value,
        entry_mode: $("sigMode").value,
        lookback: $("sigLookback").value,
        candle_limit: $("sigCandles").value,
        min_rr: $("sigMinRr").value,
        risk_equity: $("sigEquity").value,
        risk_fraction: String(Number($("sigRisk").value || 0.5) / 100),
        soft_stop: "true"
      });
    }
    function qualityParams() {
      return new URLSearchParams({
        universe: $("qUniverse").value,
        top_candidates: $("qTop").value,
        market_type: $("qMarketType").value,
        timeframe: $("qTf").value,
        accuracy: $("qAccuracy").value,
        min_quality: $("qMinQuality").value,
        min_rr: $("qMinRr").value,
        lookback: $("qLookback").value,
        candle_limit: $("qCandles").value
      });
    }
    function qualityFilters() {
      return {
        universe: $("qUniverse").value,
        top_candidates: $("qTop").value,
        market_type: $("qMarketType").value,
        timeframe: $("qTf").value,
        accuracy: $("qAccuracy").value,
        frequency: $("qFrequency").selectedOptions[0].textContent,
        min_quality: $("qMinQuality").value,
        min_rr: $("qMinRr").value,
        lookback: $("qLookback").value,
        candle_limit: $("qCandles").value
      };
    }
    async function notifyDiscord(event, data = {}) {
      try {
        await fetch("/api/discord/quality", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({event, data})
        });
      } catch (_) {}
    }
    async function runQualityOnce() {
      notifyDiscord("start", {filters: qualityFilters()});
      await runQualityScan();
      notifyDiscord("end", {filters: qualityFilters()});
    }
    async function runQualityScan() {
      $("runQualityScan").disabled = true;
      setStatus("Quality scan", `${$("qMarketType").value} | ${$("qTf").value}`);
      try {
        const data = await getJson(`/api/trade/quality-scan?${qualityParams().toString()}`);
        renderQualityScan(data);
        if (data.notify_rows && data.notify_rows.length) {
          notifyDiscord("result", {...data, rows: data.notify_rows, filters: qualityFilters()});
        }
        $("diagnosticsPre").textContent = JSON.stringify(data, null, 2);
        setStatus("Idle", `${data.matches} quality matches | ${data.tested} tested`);
      } catch (err) {
        $("qResults").textContent = err.message;
        setStatus("Error", err.message);
      } finally {
        $("runQualityScan").disabled = false;
      }
    }
    function toggleQualityLoop() {
      if (qualityTimer) {
        clearInterval(qualityTimer);
        qualityTimer = null;
        qualityRunning = false;
        $("toggleQualityLoop").textContent = "Start Continuous Scan";
        $("qModeCard").textContent = "Idle";
        notifyDiscord("end", {filters: qualityFilters()});
        return;
      }
      qualityRunning = true;
      $("toggleQualityLoop").textContent = "Stop Continuous Scan";
      $("qModeCard").textContent = "Running";
      notifyDiscord("start", {filters: qualityFilters()});
      runQualityScan();
      qualityTimer = setInterval(runQualityScan, Number($("qFrequency").value || 60) * 1000);
    }
    function renderQualityScan(data) {
      $("qModeCard").textContent = qualityRunning ? "Running" : title(data.accuracy);
      $("qScannedCard").textContent = data.scanned;
      $("qForwardedCard").textContent = data.f1_forwarded;
      $("qTestedCard").textContent = data.tested;
      $("qMatchesCard").textContent = data.matches;
      $("qLastRunCard").textContent = new Date().toLocaleTimeString();
      $("qMeta").textContent = `${title(data.market_type)} | ${data.timeframe} | ${title(data.accuracy)} | min quality ${data.min_quality}`;
      renderProcessedTrades(data.processed_trades || []);
      renderInvalidatedPlans(data.invalidated_rows || []);
      if (!data.rows || !data.rows.length) {
        $("qResults").innerHTML = `No quality trades yet. Continuous scan will keep checking every ${$("qFrequency").selectedOptions[0].textContent}.`;
        return;
      }
      $("qResults").innerHTML = `<table>
        <thead><tr><th>Rank</th><th>Symbol</th><th>Setup</th><th>Quality</th><th>Level / Entry</th><th>SL / TP</th><th>Read</th></tr></thead>
        <tbody>${data.rows.map(row => `<tr class="${rowClass(row)}">
          <td>#${row.rank}</td>
          <td><div class="sym">${row.symbol}</div><div class="muted">${row.timeframe} | ${title(row.market_type)}</div></td>
          <td><span class="badge ${cls(row.setup_model)}">${row.setup_model}</span><div class="muted">${row.execution_action || "watch"} | ${row.orientation}</div></td>
          <td><b>${pct(row.quality_score)}</b><div class="muted">${row.quality_label} | confluence ${pct(row.confluence_score)}</div></td>
          <td><div>Hit ${row.level_to_hit ?? "--"}</div><div class="muted">${row.activation_status || row.status} | Entry ${zone(row.entry_zone)}</div></td>
          <td>${riskDisplay(row)}</td>
          <td class="muted">${row.narrative}<br>${row.soft_stop_rule || ""}<br>${(row.checks || []).slice(0, 4).join(" | ")}</td>
        </tr>`).join("")}</tbody>
      </table>`;
    }
    function renderProcessedTrades(rows) {
      $("qProcessedMeta").textContent = `${rows.length} confirmed`;
      if (!rows.length) {
        $("qProcessedTrades").textContent = "No confirmed trade yet.";
        return;
      }
      $("qProcessedTrades").innerHTML = rows.map(row => `
        <div class="kv"><span>${row.symbol}<em>${row.setup_model} | ${row.activation_status || "entry trigger confirmed"}</em></span><b>${row.execution_action || "enter"}<small>level ${row.level_to_hit ?? "--"}</small></b></div>
        <div class="kv"><span>Entry / stops<em>${row.soft_stop_rule || ""}</em></span><b>${zone(row.entry_zone)}<small>soft ${row.soft_stop ?? "--"} | hard ${row.hard_stop ?? "--"}</small></b></div>
        <div class="kv"><span>Targets</span><b>${tpLadder(row.tp_ladder, row.targets)}<small>RR ${row.rr ?? "--"}</small></b></div>
        <button class="secondary" data-quality-backtest="${row.symbol}">Backtest ${row.symbol}</button>
      `).join("");
    }
    function renderInvalidatedPlans(rows) {
      $("qInvalidMeta").textContent = `${rows.length} invalidated`;
      if (!rows.length) {
        $("qInvalidatedPlans").textContent = "No invalidated plan yet.";
        return;
      }
      $("qInvalidatedPlans").innerHTML = rows.map(row => `
        <div class="kv"><span>${row.symbol}<em>${row.setup_model || "plan"} | ${row.activation_status || row.status || "invalidated"}</em></span><b>invalidated<small>level ${row.level_to_hit ?? "--"}</small></b></div>
        <div class="kv"><span>Reason</span><b>${row.narrative || "structure failed"}<small>${(row.checks || []).slice(0, 2).join(" | ")}</small></b></div>
      `).join("");
    }
    function rowClass(row) {
      if (row.show_trade_plan || row.execution_action === "enter") return "trade-ready-row";
      if (row.execution_action === "invalidate" || row.memory_state === "invalidated") return "trade-invalid-row";
      return "";
    }
    async function runQualityTradeBacktest(symbol) {
      if (!symbol) return;
      $("qBtSymbol").value = symbol;
      runQualityScannerBacktest();
    }
    async function runQualityScannerBacktest() {
      $("runQualityBacktest").disabled = true;
      $("qBacktestMeta").textContent = `loading ${$("qBtSymbol").value}`;
      $("qBacktestResults").textContent = "Replaying the Quality Scanner through historical candles...";
      try {
        const p = new URLSearchParams({
          symbols: $("qBtSymbol").value,
          timeframe: $("qBtTf").value,
          market_type: $("qBtMarketType").value,
          accuracy: $("qBtAccuracy").value,
          lookback: $("qBtLookback").value,
          candle_limit: $("qBtCandles").value,
          min_quality: $("qBtMinQuality").value,
          min_rr: $("qBtMinRr").value,
          hold_candles: $("qBtHold").value,
          start_time: $("qBtStart").value,
          end_time: $("qBtEnd").value,
          csv_path: $("qBtCsvPath").value
        });
        const data = await getJson(`/api/trade/quality-backtest?${p.toString()}`);
        const windowText = data.window_start ? `${data.window_start} -> ${data.window_end}` : `${data.candles_loaded || 0} candles loaded`;
        $("qBacktestMeta").textContent = `${data.symbols.join(", ")} | ${data.timeframe} | ${title(data.market_type)} | ${title(data.accuracy)} | ${windowText}`;
        $("qBacktestResults").innerHTML = `
          <div class="kv"><span>Data</span><b>${data.data_source}<small>OI ${data.oi_source}</small></b></div>
          <div class="kv"><span>Filters</span><b>Min RR ${data.min_rr}<small>min quality ${pct(data.min_quality)} | hold ${data.hold_candles} candles</small></b></div>
          <div class="kv"><span>Total RR</span><b>${data.stats.rr_total}<small>sum of wins/losses</small></b></div>
          <div class="kv"><span>Wins / Losses / Open</span><b>${data.stats.wins} / ${data.stats.losses} / ${data.stats.open}<small>${data.stats.closed} closed</small></b></div>
          <div class="kv"><span>Accuracy</span><b>${pct(data.stats.accuracy)}<small>closed trades only</small></b></div>
          <div class="kv"><span>Average RR</span><b>${data.stats.avg_rr ?? "n/a"}<small>per registered setup</small></b></div>
          ${qualityBacktestFunnel(data.stats)}
          ${qualityBacktestTable(data.events)}
          ${qualityDecisionLog(data.decision_log)}
          ${qualityBacktestErrors(data.errors)}
        `;
        $("diagnosticsPre").textContent = JSON.stringify(data, null, 2);
      } catch (err) {
        $("qBacktestMeta").textContent = "backtest error";
        $("qBacktestResults").textContent = err.message;
      } finally {
        $("runQualityBacktest").disabled = false;
      }
    }
    function qualityBacktestTable(events) {
      if (!events || !events.length) return "No historical trigger";
      return `<h3>Trade Ledger</h3><table><thead><tr><th>Time</th><th>Symbol</th><th>State</th><th>Setup</th><th>Side</th><th>Level</th><th>Entry</th><th>SL</th><th>TP</th><th>Exit</th><th>RR</th><th>Outcome</th></tr></thead>
        <tbody>${events.slice().reverse().slice(0, 40).map(item => `<tr class="${item.outcome === "target" ? "trade-ready-row" : item.outcome === "stop" ? "trade-invalid-row" : ""}">
          <td>${item.time}</td><td>${item.symbol}</td><td>${title(item.market_state)}</td><td>${item.setup_model}</td><td>${title(item.orientation)}</td><td>${item.level_to_hit ?? "--"}</td><td>${item.entry ?? "--"}</td><td>${item.hard_stop ?? "--"}</td><td>${(item.targets || []).slice(-1)[0] ?? "--"}</td><td>${item.exit_price ?? "--"}</td><td>${item.rr_result}</td><td>${item.outcome}<br><span class="muted">${item.exit_time || "not closed"}</span></td>
        </tr>`).join("")}</tbody></table>`;
    }
    function qualityBacktestFunnel(stats) {
      return `<h3>Decision Funnel</h3>
        <div class="kv"><span>Candles evaluated</span><b>${stats.candles_evaluated || 0}</b></div>
        <div class="kv"><span>F1 passed / rejected</span><b>${stats.f1_passed || 0} / ${stats.f1_rejected || 0}</b></div>
        <div class="kv"><span>State rejected</span><b>${stats.state_rejected || 0}</b></div>
        <div class="kv"><span>Quality rejected</span><b>${stats.quality_rejected || 0}</b></div>
        <div class="kv"><span>Entry rejected</span><b>${stats.entry_rejected || 0}<small>watch/arm but not actual entry</small></b></div>
        <div class="kv"><span>Entries / Stops / Targets</span><b>${stats.entries || 0} / ${stats.stops_hit || 0} / ${stats.targets_hit || 0}</b></div>`;
    }
    function qualityDecisionLog(rows) {
      if (!rows || !rows.length) return "";
      return `<h3>Recent Decisions</h3><table><thead><tr><th>Time</th><th>Stage</th><th>State</th><th>Setup</th><th>Quality</th><th>Why</th></tr></thead>
        <tbody>${rows.slice().reverse().slice(0, 60).map(item => `<tr>
          <td>${item.time}</td><td>${item.stage}</td><td>${title(item.state)}</td><td>${item.setup_model || "--"}</td><td>${pct(item.quality_score)}</td><td>${item.reason}</td>
        </tr>`).join("")}</tbody></table>`;
    }
    function qualityBacktestErrors(errors) {
      if (!errors || !errors.length) return "";
      return `<div class="muted">${errors.map(item => `${item.symbol}: ${item.error}`).join(" | ")}</div>`;
    }
    async function runSignal() {
      $("runSignal").disabled = true;
      setStatus("Signal scan", $("sigSymbol").value);
      try {
        const data = await getJson(`/api/trade/signal?${signalParams().toString()}`);
        renderSignal(data.signal);
        $("diagnosticsPre").textContent = JSON.stringify(data, null, 2);
        setStatus("Idle", `${data.symbol} signal loaded`);
      } catch (err) {
        $("sigPlan").textContent = err.message;
        setStatus("Error", err.message);
      } finally {
        $("runSignal").disabled = false;
      }
    }
    function renderSignal(sig) {
      const plan = sig.context?.execution_plan || {};
      const showTradePlan = plan.execution_action === "enter";
      $("sigOrientation").textContent = title(sig.orientation);
      $("sigStatus").textContent = title(sig.status);
      $("sigConfidence").textContent = pct(sig.confidence);
      $("sigRr").textContent = showTradePlan ? (sig.rr ?? "--") : "--";
      $("sigEntry").textContent = sig.entry_mid ?? "--";
      $("sigSize").textContent = sig.position_units ?? "--";
      $("sigPlanMeta").textContent = `${sig.symbol} | ${sig.timeframe} | ${sig.entry_mode}`;
      $("sigPlan").innerHTML = `
        <p>${sig.narrative}</p>
        <div class="kv"><span>Action</span><b>${plan.execution_action || "--"}<small>${plan.activation_status || sig.status}</small></b></div>
        <div class="kv"><span>Level to hit<em>${plan.level_source || "exact trade activation level"}</em></span><b>${plan.level_to_hit ?? "--"}<small>${plan.distance_to_level_atr ?? "--"} ATR away</small></b></div>
        <div class="kv"><span>Entry trigger<em>${plan.entry_trigger || ""}</em></span><b>${zone(sig.entry_zone)}</b></div>
        <div class="kv"><span>Soft SL<em>${plan.soft_stop_rule || "participation failure"}</em></span><b>${sig.soft_stop ?? "--"}</b></div>
        <div class="kv"><span>Hard SL<em>${plan.hard_stop_rule || "structural invalidation"}</em></span><b>${sig.hard_stop ?? "--"}</b></div>
        <div class="kv"><span>Take profits<em>${showTradePlan ? "next real liquidity objectives" : "hidden until trigger confirms"}</em></span><b>${showTradePlan ? tpLadder(plan.tp_ladder, sig.targets) : "-- awaiting entry confirmation"}</b></div>
        <div class="kv"><span>Notional</span><b>${sig.notional ?? "--"}</b></div>
        <div class="kv"><span>Blocks</span><b>${(sig.contradictions || []).length}</b></div>`;
      $("sigStructure").innerHTML = `
        <div class="kv"><span>First pool</span><b>${sig.first_pool}</b></div>
        <div class="kv"><span>Raid</span><b>${sig.raid_status}</b></div>
        <div class="kv"><span>MSS/CHoCH</span><b>${sig.mss_status}</b></div>
        <div class="kv"><span>Breaker zone</span><b>${zone(sig.breaker_zone)}</b></div>
        <div class="kv"><span>FVG zone</span><b>${zone(sig.fvg_zone)}</b></div>
        <div class="kv"><span>Breaker/FVG overlap</span><b>${zone(sig.unicorn_zone)}</b></div>
        <p class="muted">${(sig.contradictions || []).join("; ") || "No hard contradictions."}</p>`;
    }
    function zone(z) {
      return z && z.length ? `${z[0]} - ${z[1]}` : "--";
    }
    function riskDisplay(row) {
      if (row.show_trade_plan) {
        const tps = (row.tp_ladder || []).map(x => `${x.label} ${x.price}`).join(" / ") || (row.targets || []).join(" / ") || "--";
        return `<div>Soft ${row.soft_stop ?? "--"} | Hard ${row.hard_stop ?? "--"}</div><div class="muted">TP ${tps} | RR ${row.rr ?? "--"}</div>`;
      }
      return `<div>Awaiting confirmation</div><div class="muted">${row.activation_status || row.status || "watching"} at ${row.level_to_hit ?? "--"}</div>`;
    }
    function tpLadder(ladder, fallback) {
      if (ladder && ladder.length) return ladder.map(x => `${x.label} ${x.price}`).join(" / ");
      return (fallback || []).join(" / ") || "--";
    }
    async function runPdfTests() {
      $("runPdfTests").disabled = true;
      setStatus("PDF tests", $("pdfSymbol").value);
      try {
        const p = new URLSearchParams({
          symbol: $("pdfSymbol").value,
          timeframe: $("pdfTf").value,
          lookback: $("pdfLookback").value,
          candle_limit: $("pdfCandles").value
        });
        const data = await getJson(`/api/pdf/indicators?${p.toString()}`);
        renderPdfTests(data);
        $("diagnosticsPre").textContent = JSON.stringify(data, null, 2);
        setStatus("Idle", `${data.symbol} PDF tests loaded`);
      } catch (err) {
        $("pdfNarrative").textContent = err.message;
        setStatus("Error", err.message);
      } finally {
        $("runPdfTests").disabled = false;
      }
    }
    function renderPdfTests(data) {
      const summary = data.summary || {};
      const dq = summary.data_quality || {};
      $("pdfSymbolCard").textContent = data.symbol;
      $("pdfStateCard").textContent = title(summary.state || "--");
      $("pdfOrientationCard").textContent = title(summary.orientation || "--");
      $("pdfConfluenceCard").textContent = pct(summary.confluence_score);
      $("pdfDqCard").textContent = `${title(dq.label || "--")} ${pct(dq.score)}`;
      $("pdfStatusCard").textContent = title(summary.status || "--");
      $("pdfMeta").textContent = `${data.timeframe} | ${data.candles} candles | lookback ${data.lookback}`;
      $("pdfNarrative").textContent = summary.narrative || "PDF indicator tests loaded.";
      $("pdfIndicatorGroups").innerHTML = (data.indicator_groups || []).map(group => `
        <div class="panel">
          <div class="section-title"><h3>${group.title}</h3><span class="muted">${group.read}</span></div>
          <div class="narrative">${(group.items || []).map(indicatorRow).join("")}</div>
        </div>`).join("");
      const ctx = data.signal_context || {};
      $("pdfSignalContext").innerHTML = `
        <div class="kv"><span>First pool</span><b>${ctx.first_pool || "--"}</b></div>
        <div class="kv"><span>Raid</span><b>${ctx.raid_status || "--"}</b></div>
        <div class="kv"><span>MSS/CHoCH</span><b>${ctx.mss_status || "--"}</b></div>
        <div class="kv"><span>RR</span><b>${ctx.rr ?? "--"}</b></div>
        <p class="muted">${(ctx.contradictions || []).join("; ") || "No hard contradictions."}</p>`;
    }
    function indicatorRow(item) {
      const value = typeof item.value === "boolean" ? (item.value ? "yes" : "no") : item.value;
      return `<div class="kv"><span>${item.name}<em>${item.detail}</em></span><b>${value ?? "--"}<small>${item.read || ""}</small></b></div>`;
    }
    async function runSignalBacktest() {
      $("runSignalBacktest").disabled = true;
      setStatus("Signal backtest", $("sigSymbol").value);
      try {
        const p = signalParams();
        const data = await getJson(`/api/trade/backtest?${p.toString()}`);
        $("sigBtMeta").textContent = `${data.stats.signals} signals | win rate ${data.stats.win_rate ?? "n/a"}`;
        $("sigBacktest").innerHTML = `
          <div class="kv"><span>Signals</span><b>${data.stats.signals}</b></div>
          <div class="kv"><span>Wins</span><b>${data.stats.wins}</b></div>
          <div class="kv"><span>Losses</span><b>${data.stats.losses}</b></div>
          <div class="kv"><span>Open</span><b>${data.stats.open}</b></div>
          <div class="kv"><span>Win rate</span><b>${data.stats.win_rate ?? "n/a"}</b></div>
          <p class="muted">${(data.events || []).slice(-1)[0]?.narrative || "No armed historical setup in this window."}</p>`;
        $("diagnosticsPre").textContent = JSON.stringify(data, null, 2);
        setStatus("Idle", `${data.symbol} signal replay loaded`);
      } catch (err) {
        $("sigBacktest").textContent = err.message;
        setStatus("Error", err.message);
      } finally {
        $("runSignalBacktest").disabled = false;
      }
    }
  </script>
</body>
</html>
"""
