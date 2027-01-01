import type { NextConfig } from "next";

const api = new URL(process.env.LEADRANK_API_ORIGIN || "http://127.0.0.1:8000");
const isLocal = ["127.0.0.1", "localhost", "[::1]"].includes(api.hostname);
if (
  (api.protocol !== "https:" && !(isLocal && api.protocol === "http:")) ||
  api.username ||
  api.password ||
  api.href !== api.origin + "/"
) {
  throw new Error(
    "LEADRANK_API_ORIGIN must be an HTTPS origin or a local HTTP origin.",
  );
}

const nextConfig: NextConfig = {
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "no-referrer" },
        ],
      },
    ];
  },
  async rewrites() {
    return [
      "/api/v1/health",
      "/api/v1/ready",
      "/api/v1/account",
      "/api/v1/samples/leads.csv",
      "/api/v1/campaigns",
      "/api/v1/campaigns/:id",
      "/api/v1/campaigns/:id/duplicate",
      "/api/v1/campaigns/:id/transitions",
      "/api/v1/campaigns/:id/imports",
      "/api/v1/campaigns/:id/imports/:preview/errors",
      "/api/v1/campaigns/:id/imports/:preview/accept",
      "/api/v1/campaigns/:id/score",
      "/api/v1/campaigns/:id/ranking",
      "/api/v1/campaigns/:id/leads/:lead",
      "/api/v1/campaigns/:id/leads/:lead/explanation",
      "/api/v1/campaigns/:id/simulate",
      "/api/v1/campaigns/:id/estimates",
      "/api/v1/campaigns/:id/scenarios",
      "/api/v1/scenarios",
      "/api/v1/scenarios/:scenario",
      "/api/v1/dashboard",
      "/api/v1/models",
      "/api/v1/models/:version/documents/:kind",
      "/api/v1/campaigns/:id/monitoring",
      "/api/v1/campaigns/:id/reports",
      "/api/v1/campaigns/:id/reports/:report",
      "/api/v1/campaigns/:id/exports/report.csv",
      "/api/v1/campaigns/:id/exports/report.pdf",
      "/api/v1/campaigns/:id/exports/ranking.csv",
      "/api/v1/campaigns/:id/daily-lists",
      "/api/v1/campaigns/:id/daily-lists/:day",
      "/api/v1/campaigns/:id/attempts/:attempt/outcome",
      "/api/v1/campaigns/:id/attempts/:attempt/history",
      "/api/v1/campaigns/:id/ledger",
      "/api/v1/campaigns/:id/exports/daily.csv",
      "/api/v1/campaigns/:id/outcomes/template.csv",
      "/api/v1/campaigns/:id/outcomes/import",
      "/api/v1/campaigns/:id/outcomes/imports/:batch",
      "/api/v1/campaigns/:id/outcomes/imports/:batch/process",
      ...[
        "session",
        "signup",
        "signin",
        "signout",
        "demo",
        "forgot",
        "reset",
      ].map((action) => "/api/v1/auth/" + action),
    ].map((source) => ({
      source,
      destination: api.origin + source,
    }));
  },
};

export default nextConfig;
