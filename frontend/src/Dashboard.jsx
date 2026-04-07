import { useState, useEffect } from "react";
import { getStrategies, getSymbols, runBacktest, runPortfolioBacktest } from "./api";

const FIELD = ({ label, children, span = 1 }) => (
  <div style={{ gridColumn: `span ${span}` }}>
    <label style={{
      display: "block", fontSize: "9px", letterSpacing: "0.15em",
      color: "#445", marginBottom: "5px", textTransform: "uppercase",
    }}>{label}</label>
    {children}
  </div>
);

const inputStyle = {
  width: "100%", background: "#0a0a14", border: "1px solid #1a1a30",
  color: "#ccc", fontFamily: "'JetBrains Mono', monospace",
  fontSize: "12px", padding: "7px 10px", borderRadius: "2px",
  outline: "none", boxSizing: "border-box",
};
const selectStyle = { ...inputStyle, cursor: "pointer" };

const METRIC = ({ label, value, accent = false }) => (
  <div style={{
    background: "#0a0a14", border: "1px solid #1a1a2e",
    padding: "12px 16px", borderRadius: "2px",
    borderLeft: accent ? "2px solid #ffb700" : "2px solid #1a1a2e",
  }}>
    <div style={{ fontSize: "9px", color: "#445", letterSpacing: "0.15em", marginBottom: "4px" }}>{label}</div>
    <div style={{
      fontSize: "18px", color: accent ? "#ffb700" : "#aaa",
      fontFamily: "'JetBrains Mono', monospace", fontWeight: 700,
    }}>{value ?? "—"}</div>
  </div>
);

export default function Dashboard({ onResultsReady, onTabChange }) {
  const [strategies, setStrategies] = useState([]);
  const [symbols, setSymbols] = useState([]);
  const [loadError, setLoadError] = useState(null);
  const [mode, setMode] = useState("single"); // "single" | "portfolio"

  const [form, setForm] = useState({
    strategy: "", symbol: "", symbols: [],
    start_date: "2023-01-01", end_date: "2024-01-01",
    capital: "100000", leverage: "1", fees_bps: "2",
    data_source: "synthetic", position_sizing: "fixed",
    allocation_method: "equal",
  });
  const [running, setRunning] = useState(false);
  const [log, setLog] = useState([]);
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState(null);

  // Load strategies + symbols
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [strats, syms] = await Promise.all([getStrategies(), getSymbols()]);
        if (cancelled) return;
        setStrategies(strats);
        setSymbols(syms);
        setForm((f) => ({ ...f, strategy: strats[0] || "", symbol: syms[0] || "", symbols: syms.slice(0, 3) }));
        setLoadError(null);
      } catch {
        if (!cancelled) setLoadError("Cannot connect to backend. Run: uvicorn backend.main:app --reload --port 8000");
      }
    })();
    return () => { cancelled = true; };
  }, []);

  const appendLog = (msg, type = "info") => {
    const colors = { info: "#445", ok: "#00cc66", warn: "#ffaa00", err: "#ff4444" };
    setLog((l) => [...l.slice(-80), { msg, color: colors[type], ts: new Date().toISOString().slice(11, 19) }]);
  };

  const handleRun = async () => {
    setRunning(true);
    setError(null);
    setSummary(null);
    setLog([]);

    const isPortfolio = mode === "portfolio";
    appendLog(`Mode: ${isPortfolio ? "Portfolio" : "Single Asset"}`);
    appendLog(`Strategy: ${form.strategy}`);
    appendLog(`${isPortfolio ? "Symbols: " + form.symbols.join(", ") : "Symbol: " + form.symbol}`);
    appendLog(`Capital: $${Number(form.capital).toLocaleString()} | Leverage: ${form.leverage}x | Fees: ${form.fees_bps}bps`);
    appendLog(`Data source: ${form.data_source} | Position sizing: ${form.position_sizing}`);
    appendLog("Connecting to engine...");

    try {
      let data;
      if (isPortfolio) {
        data = await runPortfolioBacktest({
          strategy: form.strategy,
          symbols: form.symbols,
          start_date: form.start_date,
          end_date: form.end_date,
          capital: parseFloat(form.capital),
          leverage: parseFloat(form.leverage),
          fees_bps: parseFloat(form.fees_bps),
          allocation_method: form.allocation_method,
          data_source: form.data_source,
        });
      } else {
        data = await runBacktest({
          strategy: form.strategy,
          symbol: form.symbol,
          start_date: form.start_date,
          end_date: form.end_date,
          capital: parseFloat(form.capital),
          leverage: parseFloat(form.leverage),
          fees_bps: parseFloat(form.fees_bps),
          data_source: form.data_source,
          position_sizing: form.position_sizing,
        });
      }

      appendLog("Engine complete.", "ok");
      appendLog(`Sharpe: ${data.sharpe_ratio?.toFixed(3) ?? "N/A"}`, "ok");
      appendLog(`Max DD: ${((data.max_drawdown ?? 0) * 100).toFixed(2)}%`, "ok");
      appendLog(`Trades: ${data.total_trades ?? 0} | Win rate: ${((data.win_rate ?? 0) * 100).toFixed(1)}%`, "ok");
      if (data.total_fees != null) appendLog(`Fees: $${data.total_fees.toFixed(2)} | Slippage: $${data.total_slippage?.toFixed(2) ?? "0"}`, "ok");
      if (data.diversification_ratio) appendLog(`Diversification ratio: ${data.diversification_ratio}`, "ok");

      setSummary(data);
      onResultsReady(data);
    } catch (e) {
      const msg = e.detail || e.message || "Unknown error";
      appendLog(`ERROR: ${msg}`, "err");
      setError(msg);
    } finally {
      setRunning(false);
    }
  };

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const toggleSymbol = (sym) => {
    setForm((f) => {
      const cur = f.symbols || [];
      return { ...f, symbols: cur.includes(sym) ? cur.filter((s) => s !== sym) : [...cur, sym] };
    });
  };

  return (
    <div style={{ padding: "24px", fontFamily: "'JetBrains Mono', monospace", color: "#ccc", maxWidth: "1400px" }}>
      <div style={{ marginBottom: "24px" }}>
        <div style={{ fontSize: "10px", color: "#445", letterSpacing: "0.2em", marginBottom: "4px" }}>CONFIGURATION</div>
        <h2 style={{ margin: 0, fontSize: "18px", color: "#ddd", fontWeight: 400, letterSpacing: "0.05em" }}>
          Backtest Parameters
        </h2>
      </div>

      {/* Backend error */}
      {loadError && (
        <div style={{
          marginBottom: "20px", padding: "14px 18px", background: "#110000",
          border: "1px solid #440000", borderRadius: "3px",
          fontSize: "11px", color: "#ff8888", lineHeight: "1.7",
        }}>
          <div style={{ fontWeight: 700, marginBottom: "4px", color: "#ff6666" }}>⚠ BACKEND OFFLINE</div>
          {loadError}
          <button onClick={() => window.location.reload()} style={{
            marginTop: "10px", display: "block", background: "#1a0000",
            border: "1px solid #660000", color: "#ff8888", fontFamily: "inherit",
            fontSize: "10px", padding: "6px 14px", cursor: "pointer", borderRadius: "2px",
          }}>↻ RETRY</button>
        </div>
      )}

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "24px", alignItems: "start" }}>
        {/* LEFT — Form */}
        <div style={{ background: "#09090f", border: "1px solid #1a1a2e", borderRadius: "3px", padding: "20px" }}>
          {/* Mode toggle */}
          <div style={{ display: "flex", gap: "8px", marginBottom: "16px" }}>
            {["single", "portfolio"].map((m) => (
              <button key={m} onClick={() => setMode(m)} style={{
                flex: 1, padding: "6px", background: mode === m ? "#1a1100" : "#0a0a14",
                border: `1px solid ${mode === m ? "#ffb700" : "#1a1a2e"}`,
                color: mode === m ? "#ffb700" : "#445",
                fontFamily: "inherit", fontSize: "10px", letterSpacing: "0.12em",
                cursor: "pointer", borderRadius: "2px",
              }}>
                {m === "single" ? "SINGLE ASSET" : "PORTFOLIO"}
              </button>
            ))}
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "14px" }}>
            <FIELD label="Strategy" span={2}>
              <select style={selectStyle} value={form.strategy} onChange={set("strategy")} disabled={!strategies.length}>
                {strategies.length === 0 && <option value="">Loading...</option>}
                {strategies.map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </FIELD>

            {mode === "single" ? (
              <FIELD label="Symbol" span={2}>
                <select style={selectStyle} value={form.symbol} onChange={set("symbol")} disabled={!symbols.length}>
                  {symbols.map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </FIELD>
            ) : (
              <FIELD label="Symbols (select 2+)" span={2}>
                <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
                  {symbols.map((s) => {
                    const selected = (form.symbols || []).includes(s);
                    return (
                      <button key={s} onClick={() => toggleSymbol(s)} style={{
                        padding: "4px 10px", background: selected ? "#1a1100" : "#0a0a14",
                        border: `1px solid ${selected ? "#ffb700" : "#1a1a2e"}`,
                        color: selected ? "#ffb700" : "#556",
                        fontFamily: "inherit", fontSize: "10px", cursor: "pointer", borderRadius: "2px",
                      }}>{s}</button>
                    );
                  })}
                </div>
              </FIELD>
            )}

            <FIELD label="Capital (USD)">
              <input style={inputStyle} value={form.capital} onChange={set("capital")} type="number" />
            </FIELD>
            <FIELD label="Data Source">
              <select style={selectStyle} value={form.data_source} onChange={set("data_source")}>
                <option value="synthetic">Synthetic (GARCH)</option>
                <option value="csv">CSV Upload</option>
              </select>
            </FIELD>
            <FIELD label="Start Date">
              <input style={inputStyle} value={form.start_date} onChange={set("start_date")} type="date" />
            </FIELD>
            <FIELD label="End Date">
              <input style={inputStyle} value={form.end_date} onChange={set("end_date")} type="date" />
            </FIELD>
            <FIELD label="Leverage">
              <input style={inputStyle} value={form.leverage} onChange={set("leverage")} type="number" step="0.5" min="1" max="10" />
            </FIELD>
            <FIELD label="Fees (bps)">
              <input style={inputStyle} value={form.fees_bps} onChange={set("fees_bps")} type="number" step="0.5" />
            </FIELD>
            {mode === "single" && (
              <FIELD label="Position Sizing">
                <select style={selectStyle} value={form.position_sizing} onChange={set("position_sizing")}>
                  <option value="fixed">Fixed Fraction</option>
                  <option value="volatility_target">Vol Target (15%)</option>
                  <option value="kelly">Quarter-Kelly</option>
                </select>
              </FIELD>
            )}
            {mode === "portfolio" && (
              <FIELD label="Allocation">
                <select style={selectStyle} value={form.allocation_method} onChange={set("allocation_method")}>
                  <option value="equal">Equal Weight</option>
                  <option value="risk_parity">Risk Parity</option>
                </select>
              </FIELD>
            )}
          </div>

          <button
            onClick={handleRun}
            disabled={running || !!loadError || (mode === "portfolio" && (form.symbols?.length || 0) < 2)}
            style={{
              marginTop: "20px", width: "100%",
              background: running || loadError ? "#0a0a14" : "#1a1100",
              border: `1px solid ${running || loadError ? "#222233" : "#ffb700"}`,
              color: running || loadError ? "#445" : "#ffb700",
              fontFamily: "inherit", fontSize: "11px", letterSpacing: "0.2em",
              padding: "10px", cursor: running || loadError ? "not-allowed" : "pointer",
              borderRadius: "2px", transition: "all 0.2s",
            }}
          >
            {running ? "▶ RUNNING..." : mode === "portfolio" ? "▶ RUN PORTFOLIO BACKTEST" : "▶ RUN BACKTEST"}
          </button>

          {error && (
            <div style={{
              marginTop: "12px", padding: "8px 12px", background: "#110000",
              border: "1px solid #440000", borderRadius: "2px", fontSize: "11px", color: "#ff6666",
            }}>
              ✗ {error}
              <button onClick={handleRun} style={{
                marginLeft: "12px", background: "none", border: "1px solid #440000",
                color: "#ff8888", fontFamily: "inherit", fontSize: "9px",
                padding: "2px 8px", cursor: "pointer", borderRadius: "2px",
              }}>RETRY</button>
            </div>
          )}
        </div>

        {/* RIGHT — Log + metrics */}
        <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
          <div style={{
            background: "#06060d", border: "1px solid #111122", borderRadius: "3px",
            padding: "12px", height: "280px", overflowY: "auto", fontSize: "11px", lineHeight: "1.7",
          }}>
            <div style={{ fontSize: "9px", color: "#334", letterSpacing: "0.15em", marginBottom: "8px" }}>ENGINE LOG</div>
            {log.length === 0 && <div style={{ color: "#223" }}>Awaiting backtest...</div>}
            {log.map((l, i) => (
              <div key={i} style={{ display: "flex", gap: "10px" }}>
                <span style={{ color: "#334", minWidth: "60px" }}>{l.ts}</span>
                <span style={{ color: l.color }}>{l.msg}</span>
              </div>
            ))}
          </div>

          {summary && (
            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px" }}>
              <METRIC label="TOTAL RETURN" value={`${((summary.total_return ?? 0) * 100).toFixed(2)}%`} accent />
              <METRIC label="SHARPE RATIO" value={(summary.sharpe_ratio ?? 0).toFixed(3)} accent />
              <METRIC label="MAX DRAWDOWN" value={`${((summary.max_drawdown ?? 0) * 100).toFixed(2)}%`} />
              <METRIC label="TOTAL TRADES" value={summary.total_trades ?? "—"} />
              <METRIC label="WIN RATE" value={`${((summary.win_rate ?? 0) * 100).toFixed(1)}%`} />
              <METRIC label="PROFIT FACTOR" value={(summary.profit_factor ?? 0).toFixed(2)} />
            </div>
          )}

          {summary && (
            <button onClick={() => onTabChange("results")} style={{
              background: "#08080f", border: "1px solid #2a2a44", color: "#88aaff",
              fontFamily: "inherit", fontSize: "10px", letterSpacing: "0.15em",
              padding: "8px", cursor: "pointer", borderRadius: "2px",
            }}>VIEW FULL RESULTS →</button>
          )}
        </div>
      </div>
    </div>
  );
}

