import { useState, useEffect, useCallback } from "react";
import Navbar from "./Navbar";
import Dashboard from "./Dashboard";
import ResultsView from "./ResultsView";
import MLInsights from "./MLInsights";

const TABS = ["dashboard", "results", "ml"];

export default function App() {
  const [activeTab, setActiveTab] = useState("dashboard");
  const [results, setResults] = useState(null);

  const handleResultsReady = useCallback((data) => {
    setResults(data);
    setTimeout(() => setActiveTab("results"), 500);
  }, []);

  // F1/F2/F3 keyboard shortcuts
  useEffect(() => {
    const handler = (e) => {
      if (e.key === "F1") { e.preventDefault(); setActiveTab("dashboard"); }
      if (e.key === "F2") { e.preventDefault(); setActiveTab("results"); }
      if (e.key === "F3") { e.preventDefault(); setActiveTab("ml"); }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, []);

  return (
    <div style={{
      minHeight: "100vh", background: "#070710", color: "#ccc",
      fontFamily: "'JetBrains Mono', monospace",
    }}>
      <Navbar activeTab={activeTab} onTabChange={setActiveTab} />
      <main>
        {activeTab === "dashboard" && (
          <Dashboard onResultsReady={handleResultsReady} onTabChange={setActiveTab} />
        )}
        {activeTab === "results" && <ResultsView results={results} />}
        {activeTab === "ml" && <MLInsights results={results} />}
      </main>
    </div>
  );
}

