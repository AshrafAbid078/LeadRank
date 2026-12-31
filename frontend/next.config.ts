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
      "/api/v1/campaigns/:id/exports/ranking.csv",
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
