import { useState, useEffect } from "react";
import { getMLInsights } from "./api";

function BarChart({ items, color = "#ffb700", maxVal }) {
  const max = maxVal ?? Math.max(...items.map((i) => Math.abs(i.value)), 0.001);
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
      {items.map((item, idx) => {
        const pct = (Math.abs(item.value) / max) * 100;
        const neg = item.value < 0;
        return (
          <div key={item.name ?? idx} style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <div style={{ width: "160px", fontSize: "10px", color: "#778", textAlign: "right", flexShrink: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
              {item.name}
            </div>
            <div style={{ flex: 1, height: "16px", background: "#0a0a14", borderRadius: "1px", position: "relative" }}>
              <div style={{ position: "absolute", left: 0, top: 0, bottom: 0, width: `${pct}%`, background: neg ? "#ff4444" : color, opacity: 0.8, borderRadius: "1px", transition: "width 0.4s ease" }} />
            </div>
            <div style={{ width: "56px", fontSize: "10px", color: neg ? "#ff6666" : color, textAlign: "right", flexShrink: 0 }}>
              {typeof item.value === "number" ? item.value.toFixed(4) : item.value}
            </div>
          </div>
        );
      })}
    </div>
  );
}

const Section = ({ title, badge, children }) => (
  <div style={{ marginBottom: "28px" }}>
    <div style={{ fontSize: "9px", letterSpacing: "0.2em", color: "#445", marginBottom: "12px", display: "flex", alignItems: "center", gap: "10px" }}>
      {title}
      {badge && <span style={{ fontSize: "9px", background: "#1a1100", border: "1px solid #332200", color: "#ffb700", padding: "1px 6px", borderRadius: "2px" }}>{badge}</span>}
      <div style={{ flex: 1, height: "1px", background: "#111122" }} />
    </div>
    {children}
  </div>
);

const KPIS = ({ items }) => (
  <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "10px" }}>
    {items.map(({ label, value, color = "#aaa" }) => (
      <div key={label} style={{ background: "#0a0a14", border: "1px solid #1a1a2e", padding: "12px 14px", borderRadius: "2px" }}>
        <div style={{ fontSize: "9px", color: "#445", letterSpacing: "0.12em", marginBottom: "4px" }}>{label}</div>
        <div style={{ fontSize: "18px", color, fontFamily: "'JetBrains Mono', monospace", fontWeight: 700 }}>{value}</div>
      </div>
    ))}
  </div>
);

// ── Walk-Forward Results ────────────────────────────────────────────────────
function WalkForwardPanel({ data }) {
  if (!data) return null;

  const cell = { padding: "6px 12px", fontSize: "10px", borderBottom: "1px solid #111122" };
  const hdr = { ...cell, color: "#445", fontSize: "9px", letterSpacing: "0.1em", borderBottom: "1px solid #1a1a2e" };

  return (
    <div>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: "10px", marginBottom: "12px" }}>
        <div style={{ background: "#0a0a14", border: "1px solid #1a1a2e", padding: "10px 14px", borderRadius: "2px" }}>
          <div style={{ fontSize: "9px", color: "#445", letterSpacing: "0.1em", marginBottom: "4px" }}>MEAN OOS ACC</div>
          <div style={{ fontSize: "16px", color: "#ffb700", fontWeight: 700 }}>{(data.mean_test_accuracy * 100).toFixed(1)}%</div>
        </div>
        <div style={{ background: "#0a0a14", border: "1px solid #1a1a2e", padding: "10px 14px", borderRadius: "2px" }}>
          <div style={{ fontSize: "9px", color: "#445", letterSpacing: "0.1em", marginBottom: "4px" }}>STD</div>
          <div style={{ fontSize: "16px", color: "#aaa", fontWeight: 700 }}>{(data.std_test_accuracy * 100).toFixed(1)}%</div>
        </div>
        <div style={{ background: "#0a0a14", border: "1px solid #1a1a2e", padding: "10px 14px", borderRadius: "2px" }}>
          <div style={{ fontSize: "9px", color: "#445", letterSpacing: "0.1em", marginBottom: "4px" }}>OVERFIT RATIO</div>
          <div style={{ fontSize: "16px", color: data.mean_overfit_ratio > 2 ? "#ff6666" : "#00cc66", fontWeight: 700 }}>{data.mean_overfit_ratio?.toFixed(2)}x</div>
        </div>
        <div style={{ background: "#0a0a14", border: "1px solid #1a1a2e", padding: "10px 14px", borderRadius: "2px" }}>
          <div style={{ fontSize: "9px", color: "#445", letterSpacing: "0.1em", marginBottom: "4px" }}>STABLE</div>
          <div style={{ fontSize: "16px", color: data.stable ? "#00cc66" : "#ff6666", fontWeight: 700 }}>{data.stable ? "YES" : "NO"}</div>
        </div>
      </div>

      <div style={{ border: "1px solid #111122", borderRadius: "3px", background: "#07070e", overflow: "hidden" }}>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <thead>
            <tr>
              {["WINDOW", "TRAIN SIZE", "TEST SIZE", "TRAIN ACC", "TEST ACC", "OVERFIT"].map((h) => (
                <th key={h} style={{ ...hdr, textAlign: "right" }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(data.windows || []).map((w, i) => (
              <tr key={i} style={{ background: i % 2 === 0 ? "#07070e" : "#08080f" }}>
                <td style={{ ...cell, textAlign: "right", color: "#ffb700" }}>{w.window}</td>
                <td style={{ ...cell, textAlign: "right", color: "#556" }}>{w.train_size?.toLocaleString()}</td>
                <td style={{ ...cell, textAlign: "right", color: "#556" }}>{w.test_size?.toLocaleString()}</td>
                <td style={{ ...cell, textAlign: "right", color: "#aaa" }}>{(w.train_accuracy * 100).toFixed(1)}%</td>
                <td style={{ ...cell, textAlign: "right", color: "#ffb700" }}>{(w.test_accuracy * 100).toFixed(1)}%</td>
                <td style={{ ...cell, textAlign: "right", color: w.overfit_ratio > 2 ? "#ff6666" : "#00cc66" }}>{w.overfit_ratio?.toFixed(2)}x</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// ── Leakage Check Panel ─────────────────────────────────────────────────────
function LeakagePanel({ data }) {
  if (!data) return null;
  const clean = data.clean;

  return (
    <div style={{
      padding: "12px 16px", borderRadius: "3px",
      background: clean ? "#001a0a" : "#1a0a00",
      border: `1px solid ${clean ? "#003322" : "#331100"}`,
    }}>
      <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: clean ? 0 : "8px" }}>
        <span style={{ fontSize: "14px" }}>{clean ? "✓" : "⚠"}</span>
        <span style={{ fontSize: "11px", color: clean ? "#00cc66" : "#ffaa00", fontWeight: 600 }}>
          {clean ? "No feature leakage detected" : `Leakage score: ${data.leakage_score} — review warnings below`}
        </span>
      </div>
      {!clean && data.warnings?.map((w, i) => (
        <div key={i} style={{ fontSize: "10px", color: "#cc8844", marginTop: "4px", paddingLeft: "22px" }}>
          <span style={{ color: w.severity === "HIGH" ? "#ff6666" : "#ffaa00" }}>[{w.severity}]</span>{" "}
          {w.feature}: {w.reason}
        </div>
      ))}
    </div>
  );
}

// ── Model Comparison ────────────────────────────────────────────────────────
function ModelComparison({ models }) {
  if (!models?.length) return null;

  return (
    <div style={{ display: "flex", gap: "12px" }}>
      {models.map((m, i) => {
        const best = i === 0;
        return (
          <div key={m.model} style={{
            flex: 1, padding: "12px 16px", background: "#0a0a14",
            border: `1px solid ${best ? "#332200" : "#1a1a2e"}`,
            borderLeft: best ? "3px solid #ffb700" : "1px solid #1a1a2e",
            borderRadius: "2px",
          }}>
            <div style={{ fontSize: "9px", color: "#445", letterSpacing: "0.1em", marginBottom: "4px" }}>
              {best ? "BEST MODEL" : "COMPARISON"}
            </div>
            <div style={{ fontSize: "14px", color: best ? "#ffb700" : "#556", fontWeight: 700 }}>{m.model}</div>
            <div style={{ fontSize: "11px", color: best ? "#ffb700" : "#445", marginTop: "4px" }}>
              OOS: {(m.test_accuracy * 100).toFixed(1)}%
            </div>
          </div>
        );
      })}
    </div>
  );
}

// ── Main ────────────────────────────────────────────────────────────────────
export default function MLInsights({ results }) {
  const [mlData, setMlData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!results) return;
    let cancelled = false;
    setLoading(true);
    setError(null);

    const symbol = results.symbol || (results.symbols && results.symbols[0]) || "ES";

    getMLInsights(symbol, results.strategy)
      .then((d) => { if (!cancelled) setMlData(d); })
      .catch((err) => { if (!cancelled) setError(err.detail || err.message || "ML insights failed"); })
      .finally(() => { if (!cancelled) setLoading(false); });

    return () => { cancelled = true; };
  }, [results]);

  if (!results) {
    return (
      <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: "60vh", fontFamily: "'JetBrains Mono', monospace", color: "#334", fontSize: "12px", letterSpacing: "0.1em" }}>
        <div style={{ textAlign: "center" }}>
          <div style={{ fontSize: "32px", marginBottom: "12px", opacity: 0.3 }}>◈</div>
          <div>NO RESULTS — RUN A BACKTEST FIRST</div>
        </div>
      </div>
    );
  }

  if (loading) {
    return (
      <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: "60vh", fontFamily: "'JetBrains Mono', monospace", color: "#445", fontSize: "12px" }}>
        <div style={{ textAlign: "center" }}>
          <div style={{ fontSize: "18px", marginBottom: "12px", animation: "spin 1s linear infinite" }}>⟳</div>
          <div>TRAINING MODEL + WALK-FORWARD VALIDATION + SHAP...</div>
          <div style={{ fontSize: "10px", color: "#334", marginTop: "6px" }}>
            XGBoost + walk-forward + leakage check + SHAP (~15-30s)
          </div>
          <style>{`@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }`}</style>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div style={{ padding: "24px", fontFamily: "'JetBrains Mono', monospace", maxWidth: "1400px" }}>
        <div style={{ padding: "20px", background: "#110000", border: "1px solid #440000", borderRadius: "3px", color: "#ff8888", fontSize: "11px" }}>
          <div style={{ fontWeight: 700, marginBottom: "8px", color: "#ff6666" }}>⚠ ML INSIGHTS ERROR</div>
          <div>{error}</div>
          <button onClick={() => {
            setError(null); setLoading(true);
            const sym = results.symbol || results.symbols?.[0] || "ES";
            getMLInsights(sym, results.strategy)
              .then((d) => setMlData(d)).catch((e) => setError(e.detail || e.message))
              .finally(() => setLoading(false));
          }} style={{ marginTop: "12px", background: "#1a0000", border: "1px solid #660000", color: "#ff8888", fontFamily: "inherit", fontSize: "10px", padding: "6px 14px", cursor: "pointer", borderRadius: "2px" }}>↻ RETRY</button>
        </div>
      </div>
    );
  }

  if (!mlData) return null;
  const ml = mlData;

  const modelKpis = [
    { label: "MODEL TYPE", value: ml.model_type ?? "XGBoost", color: "#aabbff" },
    { label: "TRAIN ACC", value: ml.train_accuracy != null ? `${(ml.train_accuracy * 100).toFixed(1)}%` : "—" },
    { label: "OOS ACCURACY", value: ml.oos_accuracy != null ? `${(ml.oos_accuracy * 100).toFixed(1)}%` : "—", color: "#00cc66" },
    { label: "AUC-ROC", value: ml.auc_roc?.toFixed(3) ?? "—", color: "#00cc66" },
  ];
  const modelKpis2 = [
    { label: "PRECISION", value: ml.precision != null ? `${(ml.precision * 100).toFixed(1)}%` : "—" },
    { label: "RECALL", value: ml.recall != null ? `${(ml.recall * 100).toFixed(1)}%` : "—" },
    { label: "DATASET SIZE", value: ml.dataset_size?.toLocaleString() ?? "—" },
    { label: "N FEATURES", value: ml.n_features ?? "—" },
  ];
  const signalKpis = [
    { label: "IC (INFO COEFF)", value: ml.ic?.toFixed(4) ?? "—", color: "#ffb700" },
    { label: "ICIR", value: ml.icir?.toFixed(3) ?? "—", color: "#ffb700" },
    { label: "TURNOVER", value: ml.turnover != null ? `${(ml.turnover * 100).toFixed(1)}%` : "—" },
    { label: "SIGNAL DECAY", value: ml.signal_decay_bars != null ? `${ml.signal_decay_bars} bars` : "—" },
  ];

  return (
    <div style={{ padding: "24px", fontFamily: "'JetBrains Mono', monospace", color: "#ccc", maxWidth: "1400px" }}>
      <div style={{ marginBottom: "24px" }}>
        <div style={{ fontSize: "10px", color: "#445", letterSpacing: "0.2em", marginBottom: "4px" }}>ML / ALPHA ANALYSIS</div>
        <h2 style={{ margin: 0, fontSize: "18px", color: "#ddd", fontWeight: 400 }}>
          Feature Importances, Walk-Forward & Signal Attribution
        </h2>
        {ml.trained_at && (
          <div style={{ fontSize: "10px", color: "#334", marginTop: "4px" }}>
            Model: {ml.model_id} · Trained: {ml.trained_at?.slice(0, 19)}
            · Split: {ml.train_size?.toLocaleString()} train / {ml.test_size?.toLocaleString()} test
          </div>
        )}
      </div>

      {/* Leakage check */}
      <Section title="FEATURE LEAKAGE CHECK" badge={ml.leakage_check?.clean ? "CLEAN" : "REVIEW"}>
        <LeakagePanel data={ml.leakage_check} />
      </Section>

      {/* Model metrics */}
      <Section title="MODEL METRICS">
        <KPIS items={modelKpis} />
        <div style={{ marginTop: "10px" }}><KPIS items={modelKpis2} /></div>
      </Section>

      {/* Model comparison */}
      {ml.model_comparison?.length > 0 && (
        <Section title="MODEL COMPARISON" badge="XGBoost vs Logistic">
          <ModelComparison models={ml.model_comparison} />
        </Section>
      )}

      <Section title="SIGNAL QUALITY">
        <KPIS items={signalKpis} />
      </Section>

      {/* Walk-forward */}
      {ml.walk_forward && (
        <Section title="WALK-FORWARD VALIDATION" badge={`${ml.walk_forward.windows?.length ?? 0} windows`}>
          <WalkForwardPanel data={ml.walk_forward} />
        </Section>
      )}

      {/* Feature importance + SHAP */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "24px" }}>
        <Section title="FEATURE IMPORTANCES" badge="XGBoost gain">
          <div style={{ background: "#07070e", border: "1px solid #111122", borderRadius: "3px", padding: "16px" }}>
            {ml.importances?.length ? <BarChart items={ml.importances} color="#ffb700" /> : (
              <div style={{ fontSize: "11px", color: "#334", textAlign: "center", padding: "20px 0" }}>No data</div>
            )}
          </div>
        </Section>

        <Section title="SHAP VALUES" badge="mean |SHAP|">
          <div style={{ background: "#07070e", border: "1px solid #111122", borderRadius: "3px", padding: "16px" }}>
            {ml.shap?.length ? <BarChart items={ml.shap} color="#88aaff" /> : (
              <div style={{ fontSize: "11px", color: "#334", textAlign: "center", padding: "20px 0" }}>SHAP not available</div>
            )}
          </div>
        </Section>
      </div>

      {/* Notes */}
      <div style={{ background: "#080812", border: "1px solid #111122", borderRadius: "3px", padding: "12px 16px", fontSize: "10px", color: "#334", lineHeight: "1.7" }}>
        <span style={{ color: "#445", letterSpacing: "0.1em" }}>NOTE: </span>
        All metrics from real XGBoost model with strict temporal split (70/10/20, no shuffling).
        Walk-forward validation uses expanding windows — each fold trains on all prior data, tests on next unseen period.
        Overfit ratio = train_acc / test_acc; values &gt;2x indicate overfitting.
        SHAP computed on OOS holdout only.
        Feature leakage check flags features with suspiciously high correlation to the target.
      </div>
    </div>
  );
}

