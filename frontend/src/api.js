/**
 * API service layer — NO hardcoded URLs.
 * Base URL is configurable via environment variable.
 * Includes: retry logic, timeout, error typing, WebSocket connection.
 */

const BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";
const WS_URL = BASE_URL.replace(/^http/, "ws");
const TIMEOUT = 60000;
const MAX_RETRIES = 2;

class ApiError extends Error {
  constructor(message, status, detail) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

async function fetchWithTimeout(url, options = {}, timeout = TIMEOUT) {
  const ctrl = new AbortController();
  const id = setTimeout(() => ctrl.abort(), timeout);
  try {
    const res = await fetch(url, { ...options, signal: ctrl.signal });
    clearTimeout(id);
    return res;
  } catch (err) {
    clearTimeout(id);
    if (err.name === "AbortError") throw new ApiError("Request timed out", 0, "Server took too long");
    throw err;
  }
}

async function request(endpoint, options = {}, retries = MAX_RETRIES) {
  const url = `${BASE_URL}${endpoint}`;
  let lastErr;
  for (let i = 0; i <= retries; i++) {
    try {
      const res = await fetchWithTimeout(url, options);
      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new ApiError(body.detail || `HTTP ${res.status}`, res.status, body.detail);
      }
      return await res.json();
    } catch (err) {
      lastErr = err;
      if (err instanceof ApiError && err.status >= 400 && err.status < 500) throw err;
      if (i < retries) await new Promise((r) => setTimeout(r, 500 * (i + 1)));
    }
  }
  throw lastErr || new ApiError("Request failed", 0, "Unknown");
}

// ── Public API ──────────────────────────────────────────────────────────────

export const healthCheck = () => request("/health");
export const getStrategies = async () => (await request("/strategies")).strategies;
export const getSymbols = async (source = "synthetic") =>
  (await request(`/symbols?source=${source}`)).symbols;
export const getDataSources = async () => (await request("/data-sources")).sources;

export const runBacktest = (params) =>
  request("/backtest", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  }, 0);

export const runPortfolioBacktest = (params) =>
  request("/portfolio/backtest", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  }, 0);

export const trainModel = (params) =>
  request("/ml/train", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  }, 0);

export const getMLInsights = (symbol, strategy) =>
  request("/ml/insights", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ symbol, strategy }),
  });

// ── WebSocket ───────────────────────────────────────────────────────────────
export function connectLogStream(onMessage) {
  try {
    const ws = new WebSocket(`${WS_URL}/ws/logs`);
    ws.onmessage = (e) => {
      try { onMessage(JSON.parse(e.data)); } catch {}
    };
    ws.onerror = () => {};
    return ws;
  } catch {
    return null;
  }
}

export { ApiError };

