import { useBackendStatus, useClock } from "./hooks/useBackend";

const TABS = [
  { id: "dashboard", label: "BACKTEST", shortcut: "F1" },
  { id: "results",   label: "RESULTS",  shortcut: "F2" },
  { id: "ml",        label: "ML/ALPHA", shortcut: "F3" },
];

export default function Navbar({ activeTab, onTabChange }) {
  const time = useClock();
  const backendStatus = useBackendStatus();

  const statusColor = { online: "#00ff88", offline: "#ff4444", checking: "#666" }[backendStatus];
  const pad = (n) => String(n).padStart(2, "0");
  const timeStr = `${pad(time.getHours())}:${pad(time.getMinutes())}:${pad(time.getSeconds())}`;

  return (
    <nav style={{
      background: "#070710", borderBottom: "1px solid #1a1a2e",
      fontFamily: "'JetBrains Mono', monospace", userSelect: "none",
    }}>
      {/* Top strip */}
      <div style={{
        display: "flex", alignItems: "center", justifyContent: "space-between",
        padding: "6px 20px", borderBottom: "1px solid #111122",
        fontSize: "11px", color: "#444",
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: "16px" }}>
          <span style={{ color: "#ffb700", fontWeight: 700, letterSpacing: "0.15em", fontSize: "12px" }}>
            ▲ ORDERFLOW
          </span>
          <span style={{ color: "#333" }}>|</span>
          <span>BACKTESTER v3.0</span>
          <span style={{ color: "#333" }}>|</span>
          <span style={{ color: "#222" }}>PORTFOLIO + ML</span>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: "20px" }}>
          <span style={{ display: "flex", alignItems: "center", gap: "6px" }}>
            <span style={{
              width: "6px", height: "6px", borderRadius: "50%",
              background: statusColor,
              boxShadow: backendStatus === "online" ? `0 0 6px ${statusColor}` : "none",
              display: "inline-block",
            }} />
            <span style={{ color: statusColor, textTransform: "uppercase", fontSize: "10px" }}>
              API {backendStatus}
            </span>
          </span>
          <span style={{ color: "#335" }}>{time.toISOString().slice(0, 10)}</span>
          <span style={{ color: "#556", minWidth: "68px", textAlign: "right" }}>{timeStr} IST</span>
        </div>
      </div>

      {/* Tabs */}
      <div style={{ display: "flex", alignItems: "stretch", padding: "0 20px" }}>
        {TABS.map((tab) => {
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => onTabChange(tab.id)}
              style={{
                background: "none", border: "none",
                borderBottom: active ? "2px solid #ffb700" : "2px solid transparent",
                padding: "10px 20px 8px", cursor: "pointer",
                fontFamily: "inherit", fontSize: "11px",
                letterSpacing: "0.12em", fontWeight: active ? 700 : 400,
                color: active ? "#ffb700" : "#445",
                transition: "color 0.15s, border-color 0.15s",
                display: "flex", alignItems: "center", gap: "8px",
              }}
              onMouseEnter={(e) => { if (!active) e.currentTarget.style.color = "#778"; }}
              onMouseLeave={(e) => { if (!active) e.currentTarget.style.color = "#445"; }}
            >
              {tab.label}
              <span style={{
                fontSize: "9px",
                color: active ? "#665500" : "#222",
                background: active ? "#221100" : "#0d0d1a",
                border: `1px solid ${active ? "#443300" : "#1a1a2e"}`,
                padding: "1px 4px", borderRadius: "2px",
              }}>
                {tab.shortcut}
              </span>
            </button>
          );
        })}
        <div style={{ marginLeft: "auto", display: "flex", alignItems: "center", paddingBottom: "2px" }}>
          <span style={{ fontSize: "10px", color: "#223", letterSpacing: "0.08em" }}>
            XGBoost · SHAP · Walk-Forward
          </span>
        </div>
      </div>
    </nav>
  );
}

