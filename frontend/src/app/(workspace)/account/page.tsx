"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { FormEvent } from "react";

import { api, mutate, session } from "@/lib/api";

export default function Account() {
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("");
  const [message, setMessage] = useState("");
  const [pending, setPending] = useState(false);

  useEffect(() => {
    async function load() {
      try {
        const current = await session();
        if (current.role === "anonymous") {
          window.location.replace("/sign-in");
          return;
        }
        setRole(current.role);
        if (current.role === "registered") {
          const account = await api<{ email: string }>("/account");
          setEmail(account.email);
        }
      } catch (error) {
        setMessage(
          error instanceof Error ? error.message : "Please try again.",
        );
      }
    }
    void load();
  }, []);

  async function logout() {
    setPending(true);
    try {
      await mutate("/auth/signout");
      window.location.replace("/sign-in");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Please try again.");
      setPending(false);
    }
  }

  async function remove(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setPending(true);
    try {
      await mutate(
        "/account",
        {
          password: form.get("password"),
          confirmation: form.get("confirmation"),
        },
        "DELETE",
      );
      window.location.replace("/sign-up");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Please try again.");
      setPending(false);
    }
  }

  return (
    <main className="mx-auto max-w-xl px-6 py-16">
      <Link href="/" className="font-semibold text-teal-800">
        LeadRank
      </Link>
      <h1 className="mt-8 text-3xl font-semibold">Your account</h1>
      <p className="mt-4">
        <Link href="/campaigns" className="underline">
          Open campaigns
        </Link>
      </p>
      {role === "demo" ? (
        <p className="mt-5">
          Demo session. You can explore sample data and unsaved simulations as
          those features become available.
        </p>
      ) : (
        <p className="mt-5">{email}</p>
      )}
      <p role="status" className="mt-4 text-sm">
        {message}
      </p>
      <button
        onClick={logout}
        disabled={pending}
        className="mt-6 rounded-lg bg-teal-800 px-5 py-2.5 text-white disabled:opacity-50"
      >
        Sign out
      </button>
      {role === "registered" && (
        <details className="mt-12 border-t border-slate-200 pt-6">
          <summary className="cursor-pointer font-medium">
            Delete account
          </summary>
          <p className="mt-4 text-sm">
            This permanently removes your account and its live data. A minimal
            deletion audit event is retained for up to 180 days.
          </p>
          <form onSubmit={remove} className="mt-5 space-y-4">
            <label className="block text-sm">
              Current password
              <input
                type="password"
                name="password"
                required
                autoComplete="current-password"
                className="mt-2 block w-full rounded-lg border p-2"
              />
            </label>
            <label className="block text-sm">
              Type DELETE to confirm
              <input
                name="confirmation"
                required
                pattern="DELETE"
                autoComplete="off"
                className="mt-2 block w-full rounded-lg border p-2"
              />
            </label>
            <button
              disabled={pending}
              className="rounded-lg bg-red-800 px-4 py-2 text-white disabled:opacity-50"
            >
              Delete my account permanently
            </button>
          </form>
        </details>
      )}
    </main>
  );
}
