import { useState, useEffect, useRef } from "react";

// ── Canvas chart ────────────────────────────────────────────────────────────
function LineChart({ data, height = 200, color = "#ffb700", fill = true }) {
  const canvasRef = useRef(null);
  const containerRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const container = containerRef.current;
    if (!canvas || !container || !data?.length) return;
    const W = container.offsetWidth;
    canvas.width = W;
    const H = canvas.height;
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, W, H);

    const min = Math.min(...data);
    const max = Math.max(...data);
    const range = max - min || 1;
    const px = (i) => (i / (data.length - 1)) * W;
    const py = (v) => H - ((v - min) / range) * (H - 20) - 10;

    ctx.strokeStyle = "#111122";
    ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i++) {
      const y = 10 + (i / 4) * (H - 20);
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
    }

    if (fill) {
      const grad = ctx.createLinearGradient(0, 0, 0, H);
      grad.addColorStop(0, color + "33");
      grad.addColorStop(1, color + "00");
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.moveTo(px(0), py(data[0]));
      data.forEach((v, i) => ctx.lineTo(px(i), py(v)));
      ctx.lineTo(px(data.length - 1), H);
      ctx.lineTo(0, H);
      ctx.closePath();
      ctx.fill();
    }

    ctx.strokeStyle = color;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    data.forEach((v, i) => (i === 0 ? ctx.moveTo(px(i), py(v)) : ctx.lineTo(px(i), py(v))));
    ctx.stroke();

    if (data.length > 1) {
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(px(data.length - 1), py(data[data.length - 1]), 3, 0, Math.PI * 2);
      ctx.fill();
    }
  }, [data, color, fill]);

  return (
    <div ref={containerRef} style={{ width: "100%" }}>
      <canvas ref={canvasRef} height={height} style={{ width: "100%", display: "block", cursor: "crosshair" }} />
    </div>
  );
}

const METRIC = ({ label, value, color = "#aaa", sub = "" }) => (
  <div style={{ padding: "14px 16px", background: "#0a0a14", border: "1px solid #1a1a2e", borderRadius: "2px" }}>
    <div style={{ fontSize: "9px", color: "#445", letterSpacing: "0.15em", marginBottom: "5px" }}>{label}</div>
    <div style={{ fontSize: "20px", color, fontFamily: "'JetBrains Mono', monospace", fontWeight: 700 }}>{value}</div>
    {sub && <div style={{ fontSize: "10px", color: "#334", marginTop: "3px" }}>{sub}</div>}
  </div>
);

const Section = ({ title, badge, children }) => (
  <div style={{ marginBottom: "28px" }}>
    <div style={{
      fontSize: "9px", letterSpacing: "0.2em", color: "#445",
      marginBottom: "12px", display: "flex", alignItems: "center", gap: "10px",
    }}>
      {title}
      {badge && (
        <span style={{
          fontSize: "9px", background: "#1a1100", border: "1px solid #332200",
          color: "#ffb700", padding: "1px 6px", borderRadius: "2px",
        }}>{badge}</span>
      )}
      <div style={{ flex: 1, height: "1px", background: "#111122" }} />
    </div>
    {children}
  </div>
);

// ── Trade Log ───────────────────────────────────────────────────────────────
function TradeLog({ trades }) {
  const [page, setPage] = useState(0);
  const perPage = 20;
  if (!trades?.length) return null;

  const totalPages = Math.ceil(trades.length / perPage);
  const visible = trades.slice(page * perPage, (page + 1) * perPage);

  const cell = { padding: "6px 10px", fontSize: "10px", borderBottom: "1px solid #111122", whiteSpace: "nowrap" };
  const hdr = { ...cell, color: "#445", fontSize: "9px", letterSpacing: "0.1em", borderBottom: "1px solid #1a1a2e", position: "sticky", top: 0, background: "#09090f" };

  return (
    <div>
      <div style={{ maxHeight: "400px", overflowY: "auto", border: "1px solid #111122", borderRadius: "3px", background: "#07070e" }}>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr>
              {["#", "SYM", "DIR", "ENTRY TIME", "ENTRY $", "EXIT $", "BARS", "PNL", "PNL%", "FEES", "SLIP"].map((h) => (
                <th key={h} style={{ ...hdr, textAlign: h === "#" ? "center" : "right" }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visible.map((t, i) => {
              const c = (t.pnl ?? 0) >= 0 ? "#00cc66" : "#ff4444";
              return (
                <tr key={i} style={{ background: i % 2 === 0 ? "#07070e" : "#08080f" }}>
                  <td style={{ ...cell, textAlign: "center", color: "#334" }}>{page * perPage + i + 1}</td>
                  <td style={{ ...cell, textAlign: "right", color: "#556" }}>{t.symbol || "—"}</td>
                  <td style={{ ...cell, textAlign: "right", color: t.direction === "LONG" ? "#00cc66" : "#ff6666" }}>{t.direction}</td>
                  <td style={{ ...cell, textAlign: "right", color: "#556" }}>{t.entry_time?.slice(0, 16) ?? "—"}</td>
                  <td style={{ ...cell, textAlign: "right", color: "#aaa" }}>{t.entry_price?.toFixed(2) ?? "—"}</td>
                  <td style={{ ...cell, textAlign: "right", color: "#aaa" }}>{t.exit_price?.toFixed(2) ?? "—"}</td>
                  <td style={{ ...cell, textAlign: "right", color: "#556" }}>{t.hold_bars ?? "—"}</td>
                  <td style={{ ...cell, textAlign: "right", color: c, fontWeight: 600 }}>
                    ${(t.pnl ?? 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                  </td>
                  <td style={{ ...cell, textAlign: "right", color: c }}>{((t.pnl_pct ?? 0) * 100).toFixed(3)}%</td>
                  <td style={{ ...cell, textAlign: "right", color: "#445" }}>${(t.fees_paid ?? 0).toFixed(2)}</td>
                  <td style={{ ...cell, textAlign: "right", color: "#445" }}>${(t.slippage_paid ?? 0).toFixed(2)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {totalPages > 1 && (
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: "8px", fontSize: "10px", color: "#445" }}>
          <span>{trades.length} trades</span>
          <div style={{ display: "flex", gap: "8px" }}>
            <button onClick={() => setPage((p) => Math.max(0, p - 1))} disabled={page === 0}
              style={{ background: "#09090f", border: "1px solid #1a1a2e", color: page === 0 ? "#222" : "#778", fontFamily: "inherit", fontSize: "9px", padding: "3px 10px", cursor: page === 0 ? "default" : "pointer", borderRadius: "2px" }}>← PREV</button>
            <span style={{ color: "#556", padding: "3px 0" }}>{page + 1} / {totalPages}</span>
            <button onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))} disabled={page >= totalPages - 1}
              style={{ background: "#09090f", border: "1px solid #1a1a2e", color: page >= totalPages - 1 ? "#222" : "#778", fontFamily: "inherit", fontSize: "9px", padding: "3px 10px", cursor: page >= totalPages - 1 ? "default" : "pointer", borderRadius: "2px" }}>NEXT →</button>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Portfolio Asset Breakdown ───────────────────────────────────────────────
function AssetBreakdown({ assets, correlation }) {
  if (!assets?.length) return null;

  const cell = { padding: "8px 12px", fontSize: "10px", borderBottom: "1px solid #111122" };
  const hdr = { ...cell, color: "#445", fontSize: "9px", letterSpacing: "0.1em", borderBottom: "1px solid #1a1a2e" };

  return (
    <div>
      <div style={{ border: "1px solid #111122", borderRadius: "3px", background: "#07070e", overflow: "hidden" }}>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr>
              {["SYMBOL", "ALLOC %", "RETURN", "SHARPE", "MAX DD", "TRADES", "WIN RATE"].map((h) => (
                <th key={h} style={{ ...hdr, textAlign: "right" }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {assets.map((a, i) => {
              const retColor = (a.total_return ?? 0) >= 0 ? "#00cc66" : "#ff4444";
              return (
                <tr key={i} style={{ background: i % 2 === 0 ? "#07070e" : "#08080f" }}>
                  <td style={{ ...cell, textAlign: "right", color: "#ffb700", fontWeight: 600 }}>{a.symbol}</td>
                  <td style={{ ...cell, textAlign: "right", color: "#aaa" }}>{a.allocation_pct?.toFixed(1)}%</td>
                  <td style={{ ...cell, textAlign: "right", color: retColor }}>{((a.total_return ?? 0) * 100).toFixed(2)}%</td>
                  <td style={{ ...cell, textAlign: "right", color: "#aaa" }}>{a.sharpe_ratio?.toFixed(3) ?? "—"}</td>
                  <td style={{ ...cell, textAlign: "right", color: "#ff6666" }}>{((a.max_drawdown ?? 0) * 100).toFixed(2)}%</td>
                  <td style={{ ...cell, textAlign: "right", color: "#aaa" }}>{a.total_trades ?? "—"}</td>
                  <td style={{ ...cell, textAlign: "right", color: "#00cc66" }}>{((a.win_rate ?? 0) * 100).toFixed(1)}%</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Correlation matrix */}
      {correlation && (
        <div style={{ marginTop: "16px" }}>
          <div style={{ fontSize: "9px", color: "#445", letterSpacing: "0.15em", marginBottom: "8px" }}>CORRELATION MATRIX</div>
          <div style={{ display: "inline-block", border: "1px solid #111122", borderRadius: "3px", background: "#07070e", padding: "12px" }}>
            <table style={{ borderCollapse: "collapse" }}>
              <thead>
                <tr>
                  <th style={{ padding: "4px 12px", fontSize: "10px", color: "#445" }}></th>
                  {correlation.symbols.map((s) => (
                    <th key={s} style={{ padding: "4px 12px", fontSize: "10px", color: "#ffb700" }}>{s}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {correlation.symbols.map((s, i) => (
                  <tr key={s}>
                    <td style={{ padding: "4px 12px", fontSize: "10px", color: "#ffb700" }}>{s}</td>
                    {correlation.matrix[i].map((v, j) => {
                      const abs = Math.abs(v);
                      const bg = i === j ? "#111122" : abs > 0.7 ? "#331100" : abs > 0.4 ? "#1a1100" : "transparent";
                      return (
                        <td key={j} style={{
                          padding: "4px 12px", fontSize: "10px", textAlign: "center",
                          color: abs > 0.7 ? "#ff9966" : "#556", background: bg,
                        }}>
                          {v.toFixed(2)}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Main ────────────────────────────────────────────────────────────────────
export default function ResultsView({ results }) {
  if (!results) {
    return (
      <div style={{
        display: "flex", alignItems: "center", justifyContent: "center",
        height: "60vh", fontFamily: "'JetBrains Mono', monospace",
        color: "#334", fontSize: "12px", letterSpacing: "0.1em",
      }}>
        <div style={{ textAlign: "center" }}>
          <div style={{ fontSize: "32px", marginBottom: "12px", opacity: 0.3 }}>◈</div>
          <div>NO RESULTS — RUN A BACKTEST FIRST</div>
        </div>
      </div>
    );
  }

  const r = results;
  const equity = r.equity_curve || [];
  const dd = r.drawdown_curve || [];
  const isPortfolio = !!r.asset_summary;

  const pct = (v) => (v != null ? `${(v * 100).toFixed(2)}%` : "—");
  const fix = (v, n = 3) => (v != null ? v.toFixed(n) : "—");
  const cur = (v) => (v != null ? `$${Number(v).toLocaleString("en-US", { maximumFractionDigits: 0 })}` : "—");
  const retColor = (r.total_return ?? 0) >= 0 ? "#00cc66" : "#ff4444";

  return (
    <div style={{ padding: "24px", fontFamily: "'JetBrains Mono', monospace", color: "#ccc", maxWidth: "1400px" }}>
      {/* Header */}
      <div style={{ marginBottom: "24px", display: "flex", justifyContent: "space-between", alignItems: "flex-end" }}>
        <div>
          <div style={{ fontSize: "10px", color: "#445", letterSpacing: "0.2em", marginBottom: "4px" }}>
            {isPortfolio ? "PORTFOLIO RESULTS" : "BACKTEST RESULTS"}
          </div>
          <h2 style={{ margin: 0, fontSize: "18px", color: "#ddd", fontWeight: 400 }}>
            {r.strategy ?? "Strategy"} · {isPortfolio ? r.symbols?.join(" / ") : (r.symbol ?? "Symbol")}
          </h2>
        </div>
        <div style={{ fontSize: "10px", color: "#334", textAlign: "right" }}>
          <div>{r.start_date} → {r.end_date}</div>
          <div>{r.total_bars?.toLocaleString() ?? "—"} bars · {r.data_source ?? "synthetic"}</div>
        </div>
      </div>

      {/* KPIs */}
      <Section title="PERFORMANCE SUMMARY">
        <div style={{ display: "grid", gridTemplateColumns: "repeat(6, 1fr)", gap: "10px" }}>
          <METRIC label="TOTAL RETURN" value={pct(r.total_return)} color={retColor} />
          <METRIC label="SHARPE RATIO" value={fix(r.sharpe_ratio)}
            color={(r.sharpe_ratio ?? 0) > 1.5 ? "#00cc66" : (r.sharpe_ratio ?? 0) > 0 ? "#ffb700" : "#ff4444"} />
          <METRIC label="SORTINO RATIO" value={fix(r.sortino_ratio)} />
          <METRIC label="CALMAR RATIO" value={fix(r.calmar_ratio)} />
          <METRIC label="MAX DRAWDOWN" value={pct(r.max_drawdown)} color="#ff6666" />
          <METRIC label="FINAL EQUITY" value={cur(r.final_equity)} color="#aabbff" />
        </div>
      </Section>

      {/* Portfolio asset breakdown */}
      {isPortfolio && (
        <Section title="PORTFOLIO BREAKDOWN" badge={`${r.allocation_method ?? "equal"} · div=${r.diversification_ratio ?? "—"}`}>
          <AssetBreakdown assets={r.asset_summary} correlation={r.correlation_matrix} />
          {r.high_correlation_warnings?.length > 0 && (
            <div style={{
              marginTop: "10px", padding: "8px 12px", background: "#1a1100",
              border: "1px solid #332200", borderRadius: "2px", fontSize: "10px", color: "#ffaa00",
            }}>
              ⚠ High correlation: {r.high_correlation_warnings.map((w) => `${w.pair} (${w.correlation})`).join(", ")}
            </div>
          )}
        </Section>
      )}

      {/* Equity */}
      <Section title="EQUITY CURVE">
        <div style={{ background: "#07070e", border: "1px solid #111122", borderRadius: "3px", padding: "16px" }}>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "10px", fontSize: "10px", color: "#445" }}>
            <span>Cumulative P&L</span>
            <span style={{ color: retColor }}>{pct(r.total_return)} total</span>
          </div>
          {equity.length > 0 ? <LineChart data={equity} height={180} color="#ffb700" /> : (
            <div style={{ height: 180, display: "flex", alignItems: "center", justifyContent: "center", color: "#223", fontSize: "11px" }}>No data</div>
          )}
        </div>
      </Section>

      {/* Drawdown */}
      <Section title="DRAWDOWN PROFILE">
        <div style={{ background: "#07070e", border: "1px solid #111122", borderRadius: "3px", padding: "16px" }}>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "10px", fontSize: "10px", color: "#445" }}>
            <span>Underwater curve (%){r.max_drawdown_duration_bars ? ` · Max duration: ${r.max_drawdown_duration_bars} bars` : ""}</span>
            <span style={{ color: "#ff6666" }}>Max: {pct(r.max_drawdown)}</span>
          </div>
          {dd.length > 0 ? <LineChart data={dd.map((v) => v * 100)} height={120} color="#ff4444" fill /> : (
            <div style={{ height: 120, display: "flex", alignItems: "center", justifyContent: "center", color: "#223", fontSize: "11px" }}>No data</div>
          )}
        </div>
      </Section>

      {/* Trade stats */}
      <Section title="TRADE STATISTICS">
        <div style={{ display: "grid", gridTemplateColumns: "repeat(6, 1fr)", gap: "10px" }}>
          <METRIC label="TOTAL TRADES" value={r.total_trades ?? "—"} />
          <METRIC label="WIN RATE" value={pct(r.win_rate)} color="#00cc66" />
          <METRIC label="AVG WIN" value={cur(r.avg_win)} color="#00cc66" />
          <METRIC label="AVG LOSS" value={cur(r.avg_loss)} color="#ff6666" />
          <METRIC label="PROFIT FACTOR" value={fix(r.profit_factor, 2)} color={(r.profit_factor ?? 0) > 1 ? "#00cc66" : "#ff4444"} />
          <METRIC label="AVG HOLD (BAR)" value={fix(r.avg_hold_bars, 1)} />
        </div>
      </Section>

      {/* Risk metrics */}
      <Section title="RISK METRICS">
        <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "10px" }}>
          <METRIC label="ANNUALIZED VOL" value={pct(r.annualized_vol)} />
          <METRIC label="VAR (95%, 1D)" value={pct(r.var_95)} color="#ff9966" />
          <METRIC label="CVAR (95%, 1D)" value={pct(r.cvar_95)} color="#ff7744" />
          <METRIC label="SKEWNESS" value={fix(r.skewness, 3)} />
        </div>
      </Section>

      {/* Execution cost analysis */}
      {(r.total_fees != null || r.total_slippage != null) && (
        <Section title="EXECUTION COST ANALYSIS">
          <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "10px" }}>
            <METRIC label="TOTAL FEES" value={cur(r.total_fees)} color="#ff9966" />
            <METRIC label="TOTAL SLIPPAGE" value={cur(r.total_slippage)} color="#ff9966" />
            <METRIC label="MAX WIN STREAK" value={r.max_win_streak ?? "—"} color="#00cc66" />
            <METRIC label="MAX LOSS STREAK" value={r.max_loss_streak ?? "—"} color="#ff6666" />
          </div>
        </Section>
      )}

      {/* Trade log */}
      <Section title="TRADE LOG">
        {r.trades?.length > 0 ? <TradeLog trades={r.trades} /> : (
          <div style={{ padding: "20px", textAlign: "center", color: "#223", fontSize: "11px", background: "#07070e", border: "1px solid #111122", borderRadius: "3px" }}>
            No trades executed
          </div>
        )}
      </Section>
    </div>
  );
}

