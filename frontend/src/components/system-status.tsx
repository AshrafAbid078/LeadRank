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
    <section
      aria-labelledby="system-status"
      className="mt-8 rounded-lg border border-slate-200 p-5"
    >
      <h2 id="system-status" className="text-lg font-medium">
        System status
      </h2>
      <p role="status" className="mt-2 text-slate-700">
        {statusText[status]}
      </p>
      <button
        type="button"
        onClick={refresh}
        disabled={status === "checking"}
        className="mt-4 rounded-md border border-slate-300 px-3 py-2 text-sm font-medium focus-visible:outline-2 focus-visible:outline-offset-2 disabled:opacity-50"
      >
        Check again
      </button>
    </section>
  );
}
