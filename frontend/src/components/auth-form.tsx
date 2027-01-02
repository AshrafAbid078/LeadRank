"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import type { FormEvent } from "react";

import { mutate } from "@/lib/api";
import Brand from "@/components/brand";
import DemoStart from "@/components/demo-start";
import { useThemePreference } from "@/lib/theme-preference";
import { useHydrated } from "@/lib/hydrated";

type Mode = "sign-in" | "sign-up" | "forgot-password" | "reset-password";
const headings: Record<Mode, string> = {
  "sign-in": "Sign in",
  "sign-up": "Create your account",
  "forgot-password": "Reset your password",
  "reset-password": "Set a new password",
};
const paths: Record<Mode, string> = {
  "sign-in": "signin",
  "sign-up": "signup",
  "forgot-password": "forgot",
  "reset-password": "reset",
};
const description: Record<Mode, string> = {
  "sign-in": "Open your campaigns and continue planning calls.",
  "sign-up": "Create a workspace to score leads and track call outcomes.",
  "forgot-password": "Enter the email address associated with your account.",
  "reset-password": "Choose a new password for your LeadRank account.",
};

export default function AuthForm({ mode }: { mode: Mode }) {
  const token = useRef("");
  const [dark, toggleTheme] = useThemePreference();
  const hydrated = useHydrated();
  const router = useRouter();
  const [message, setMessage] = useState("");
  const [pending, setPending] = useState(false);

  useEffect(() => {
    if (mode === "reset-password") {
      const value =
        new URLSearchParams(window.location.hash.slice(1)).get("token") || "";
      if (value) token.current = value;
      window.history.replaceState({}, "", window.location.pathname);
    }
  }, [mode]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setPending(true);
    setMessage("");
    const body =
      mode === "reset-password"
        ? { token: token.current, password: form.get("password") }
        : mode === "forgot-password"
          ? { email: form.get("email") }
          : { email: form.get("email"), password: form.get("password") };
    try {
      await mutate("/auth/" + paths[mode], body);
      if (mode === "forgot-password") {
        setMessage(
          "If this email can receive a reset link, it will arrive shortly.",
        );
      } else if (mode === "reset-password") {
        token.current = "";
        setMessage("Password updated. Sign in with your new password.");
      } else {
        router.push("/account");
      }
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Please try again.");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="auth-surface" data-theme={dark ? "dark" : "light"}>
      <main className="auth-layout">
        <Brand />
        <div className="auth-grid">
          <aside className="auth-story">
            <p className="eyebrow">Campaign workspace</p>
            <h2>Plan the calls your team can afford.</h2>
            <p>
              Rank anonymous leads, review the reasons behind each score and
              track outcomes in one workspace.
            </p>
          </aside>
          <section className="panel">
            <h1>{headings[mode]}</h1>
            <p className="muted mt-2">{description[mode]}</p>
            <form method="post" onSubmit={submit}>
              {mode !== "reset-password" && (
                <label className="block text-sm font-medium">
                  Email
                  <input
                    type="email"
                    disabled={!hydrated}
                    name="email"
                    required
                    maxLength={254}
                    autoComplete="email"
                  />
                </label>
              )}
              {mode !== "forgot-password" && (
                <div>
                  <label
                    htmlFor="password"
                    className="block text-sm font-medium"
                  >
                    {mode === "reset-password" ? "New password" : "Password"}
                  </label>
                  <input
                    id="password"
                    aria-describedby="password-help"
                    type="password"
                    disabled={!hydrated}
                    name="password"
                    required
                    minLength={12}
                    maxLength={128}
                    autoComplete={
                      mode === "sign-in" ? "current-password" : "new-password"
                    }
                  />
                  <span id="password-help" className="muted mt-2 block text-sm">
                    Use at least 12 characters.
                  </span>
                </div>
              )}
              <button className="primary" disabled={pending || !hydrated}>
                {pending ? "Please wait…" : headings[mode]}
              </button>
            </form>
            <p role="status" className="muted text-sm">
              {message}
            </p>
            <nav aria-label="Account options" className="auth-nav">
              {mode !== "sign-in" && <Link href="/sign-in">Sign in</Link>}
              {mode === "sign-in" && (
                <>
                  <Link href="/sign-up">Create account</Link>
                  <Link href="/forgot-password">Forgot password?</Link>
                </>
              )}
            </nav>
            {mode === "sign-in" && <DemoStart className="secondary" />}
          </section>
        </div>
        <button
          type="button"
          className="secondary auth-theme"
          onClick={toggleTheme}
          aria-pressed={dark}
        >
          {dark ? "Light mode" : "Dark mode"}
        </button>
      </main>
    </div>
  );
}
