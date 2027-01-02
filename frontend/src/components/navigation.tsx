"use client";

import Brand from "@/components/brand";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useRef } from "react";
import { useThemePreference } from "@/lib/theme-preference";

const links = [
  ["/dashboard", "Dashboard", "▦"],
  ["/campaigns", "Campaigns", "≡"],
  ["/simulator", "Simulator", "⇄"],
  ["/models", "Model analytics", "▥"],
  ["/reports", "Reports", "▤"],
  ["/account", "Your account", "◉"],
] as const;

export default function Workspace({ children }: { children: React.ReactNode }) {
  const [dark, toggleTheme] = useThemePreference();
  const path = usePathname();
  const menu = useRef<HTMLDetailsElement>(null);
  const content = useRef<HTMLDivElement>(null);
  const active = links.find(
    ([href]) => path === href || path.startsWith(href + "/"),
  );

  function closeMenu() {
    if (menu.current) menu.current.open = false;
  }

  function navItems() {
    return links.map(([href, label, symbol]) => (
      <Link
        key={href}
        href={href}
        aria-current={active?.[0] === href ? "page" : undefined}
        onClick={() => {
          if (!menu.current?.open) return;
          closeMenu();
          content.current?.focus();
        }}
      >
        <span className="nav-symbol" aria-hidden="true">
          {symbol}
        </span>
        {label}
      </Link>
    ));
  }

  return (
    <div
      className="workspace workspace-shell"
      data-theme={dark ? "dark" : "light"}
    >
      <a href="#workspace-content" className="skip-link">
        Skip to content
      </a>
      <aside className="workspace-rail">
        <Brand />
        <nav aria-label="Workspace">{navItems()}</nav>
        <p>Campaign workspace</p>
      </aside>
      <div className="workspace-body">
        <header className="workspace-header">
          <div className="mobile-brand">
            <Brand />
          </div>
          <p className="desktop-breadcrumb">
            <span>Workspace</span> / {active?.[1] ?? "Overview"}
          </p>
          <div className="actions">
            <details
              ref={menu}
              className="workspace-menu"
              onKeyDown={(event) => {
                if (event.key === "Escape" && menu.current?.open) {
                  closeMenu();
                  menu.current.querySelector("summary")?.focus();
                }
              }}
            >
              <summary className="secondary">Menu</summary>
              <nav aria-label="Mobile workspace">{navItems()}</nav>
            </details>
            <button
              type="button"
              className="secondary"
              onClick={toggleTheme}
              aria-pressed={dark}
            >
              {dark ? "Light mode" : "Dark mode"}
            </button>
          </div>
        </header>
        <div
          id="workspace-content"
          ref={content}
          tabIndex={-1}
          className="workspace-content"
        >
          {children}
        </div>
      </div>
    </div>
  );
}
