"use client";

import Link from "next/link";
import { useState } from "react";

export default function Workspace({ children }: { children: React.ReactNode }) {
  const [dark, setDark] = useState(false);
  return (
    <div className="workspace" data-theme={dark ? "dark" : "light"}>
      <a href="#workspace-content" className="skip-link">
        Skip to content
      </a>
      <header className="workspace-header">
        <Link href="/" className="brand">
          LeadRank
        </Link>
        <nav aria-label="Workspace">
          <Link href="/dashboard">Dashboard</Link>
          <Link href="/campaigns">Campaigns</Link>
          <Link href="/simulator">Simulator</Link>
          <Link href="/models">Model analytics</Link>
          <Link href="/reports">Reports</Link>
          <Link href="/account">Your account</Link>
          <button
            type="button"
            className="secondary"
            onClick={() => setDark(!dark)}
            aria-pressed={dark}
          >
            {dark ? "Light mode" : "Dark mode"}
          </button>
        </nav>
      </header>
      <div id="workspace-content" tabIndex={-1} className="workspace-content">
        {children}
      </div>
    </div>
  );
}
