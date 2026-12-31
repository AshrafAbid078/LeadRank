"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import type { FormEvent } from "react";

import { mutate } from "@/lib/api";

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
const inputStyle =
  "mt-2 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 focus:border-teal-700 focus:outline-2 focus:outline-teal-700";

export default function AuthForm({ mode }: { mode: Mode }) {
  const token = useRef("");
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

  async function demo() {
    setPending(true);
    try {
      await mutate("/auth/demo");
      router.push("/account");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Please try again.");
      setPending(false);
    }
  }

  return (
    <main className="mx-auto max-w-md px-6 py-16">
      <Link href="/" className="font-semibold text-teal-800">
        LeadRank
      </Link>
      <h1 className="mt-8 text-3xl font-semibold tracking-tight">
        {headings[mode]}
      </h1>
      <form onSubmit={submit} className="mt-8 space-y-5">
        {mode !== "reset-password" && (
          <label className="block text-sm font-medium">
            Email
            <input
              className={inputStyle}
              type="email"
              name="email"
              required
              maxLength={254}
              autoComplete="email"
            />
          </label>
        )}
        {mode !== "forgot-password" && (
          <div>
            <label htmlFor="password" className="block text-sm font-medium">
              {mode === "reset-password" ? "New password" : "Password"}
            </label>
            <input
              id="password"
              aria-describedby="password-help"
              className={inputStyle}
              type="password"
              name="password"
              required
              minLength={12}
              maxLength={128}
              autoComplete={
                mode === "sign-in" ? "current-password" : "new-password"
              }
            />
            <span
              id="password-help"
              className="mt-2 block text-xs text-slate-600"
            >
              Use at least 12 characters.
            </span>
          </div>
        )}
        <button
          className="w-full rounded-lg bg-teal-800 px-4 py-3 font-medium text-white disabled:opacity-50"
          disabled={pending}
        >
          {pending ? "Please wait…" : headings[mode]}
        </button>
      </form>
      <p role="status" className="mt-5 text-sm text-slate-700">
        {message}
      </p>
      <nav
        aria-label="Account options"
        className="mt-6 flex flex-wrap gap-4 text-sm text-teal-800 underline"
      >
        {mode !== "sign-in" && <Link href="/sign-in">Sign in</Link>}
        {mode === "sign-in" && (
          <>
            <Link href="/sign-up">Create account</Link>
            <Link href="/forgot-password">Forgot password?</Link>
          </>
        )}
      </nav>
      {mode === "sign-in" && (
        <button
          type="button"
          onClick={demo}
          disabled={pending}
          className="mt-6 w-full rounded-lg border border-slate-300 px-4 py-3 disabled:opacity-50"
        >
          Explore demo
        </button>
      )}
    </main>
  );
}
