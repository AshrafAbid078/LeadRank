"use client";

import { useCallback, useEffect, useState } from "react";

type ConnectionStatus =
  | "checking"
  | "ready"
  | "database-unavailable"
  | "app-not-ready"
  | "api-unavailable";

const statusText: Record<ConnectionStatus, string> = {
  checking: "Checking connection…",
  ready: "API and database connected.",
  "database-unavailable": "API is reachable. PostgreSQL is unavailable.",
  "app-not-ready":
    "API is reachable. The application is not ready. Try again after setup.",
  "api-unavailable": "Could not reach the LeadRank API.",
};

async function checkConnection(): Promise<ConnectionStatus> {
  try {
    const response = await fetch("/api/v1/ready", {
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    });
    const result = await response.json();
    if (response.ok && result.status === "ready" && result.database === "ok") {
      return "ready";
    }
    if (response.status === 503 && result.status === "not_ready") {
      return result.database === "unavailable"
        ? "database-unavailable"
        : "app-not-ready";
    }
    return "api-unavailable";
  } catch {
    return "api-unavailable";
  }
}

export default function SystemStatus() {
  const [status, setStatus] = useState<ConnectionStatus>("checking");
  const readStatus = useCallback(() => checkConnection().then(setStatus), []);

  useEffect(() => {
    void readStatus();
  }, [readStatus]);

  function refresh() {
    setStatus("checking");
    void readStatus();
  }

  return (
    <section aria-labelledby="system-status" className="service-status panel">
      <div>
        <h2 id="system-status">System status</h2>
        <p role="status">{statusText[status]}</p>
      </div>
      <button
        type="button"
        onClick={refresh}
        disabled={status === "checking"}
        className="secondary"
      >
        Check again
      </button>
    </section>
  );
}
