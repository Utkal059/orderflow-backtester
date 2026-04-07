/**
 * Custom hooks for backend connection, data fetching, and state management.
 */

import { useState, useEffect, useCallback, useRef } from "react";
import { healthCheck } from "../api";

/**
 * Track backend connection status. Polls every 10s.
 */
export function useBackendStatus() {
  const [status, setStatus] = useState("checking");

  useEffect(() => {
    let mounted = true;
    const check = async () => {
      try {
        await healthCheck();
        if (mounted) setStatus("online");
      } catch {
        if (mounted) setStatus("offline");
      }
    };
    check();
    const id = setInterval(check, 10000);
    return () => { mounted = false; clearInterval(id); };
  }, []);

  return status;
}

/**
 * Generic async data fetcher with loading/error states.
 */
export function useAsync(asyncFn, deps = []) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const execute = useCallback(async (...args) => {
    setLoading(true);
    setError(null);
    try {
      const result = await asyncFn(...args);
      setData(result);
      return result;
    } catch (err) {
      setError(err.detail || err.message || "An error occurred");
      throw err;
    } finally {
      setLoading(false);
    }
  }, deps);

  return { data, loading, error, execute, setData };
}

/**
 * Clock hook — updates every second.
 */
export function useClock() {
  const [time, setTime] = useState(new Date());
  useEffect(() => {
    const id = setInterval(() => setTime(new Date()), 1000);
    return () => clearInterval(id);
  }, []);
  return time;
}

