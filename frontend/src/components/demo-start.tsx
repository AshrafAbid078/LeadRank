"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, session, type Session } from "@/lib/api";
import { type CampaignWire, type Page } from "@/lib/adapters";
import { useHydrated } from "@/lib/hydrated";

export default function DemoStart({
  className = "primary",
}: {
  className?: string;
}) {
  const router = useRouter();
  const hydrated = useHydrated();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function open() {
    setBusy(true);
    setError("");
    try {
      const user = await session();
      if (user.role === "registered") {
        router.push("/dashboard");
        return;
      }
      if (user.role === "anonymous") {
        await api<Session>("/auth/demo", {
          method: "POST",
          headers: { "X-CSRF-Token": user.csrf_token },
        });
      }
      const campaigns = await api<Page<CampaignWire>>("/campaigns");
      const sample = campaigns.items.find(
        (item) => item.demo && item.model_version,
      );
      if (!sample) {
        setError("The sample ranking is unavailable. Try again shortly.");
        return;
      }
      router.push("/campaigns/" + encodeURIComponent(sample.id) + "/ranking");
    } catch {
      setError(
        "Could not open the demo. Try again or check System status on the home page.",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="demo-entry">
      <button
        className={className}
        onClick={open}
        disabled={busy || !hydrated}
        type="button"
      >
        {busy ? "Opening demo…" : "Explore demo"}{" "}
        <span aria-hidden="true">→</span>
      </button>
      {error && (
        <p role="alert" className="entry-error">
          {error}
        </p>
      )}
    </div>
  );
}
