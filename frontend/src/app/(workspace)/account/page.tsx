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
    <main>
      <div className="page-heading">
        <div>
          <p className="eyebrow">Account access</p>
          <h1>Your account</h1>
          <p className="muted">Manage your session and account data.</p>
        </div>
        <Link href="/campaigns" className="secondary">
          Open campaigns
        </Link>
      </div>
      <section className="panel">
        <h2>Current session</h2>
        {role === "demo" ? (
          <p className="mt-5">
            Demo session. Explore synthetic data and compare plans without
            saving them.
          </p>
        ) : (
          <p className="mt-5">{email}</p>
        )}
        <p role="status" className="mt-4 text-sm">
          {message}
        </p>
        <button onClick={logout} disabled={pending} className="secondary">
          Sign out
        </button>
      </section>
      {role === "registered" && (
        <details className="panel">
          <summary className="cursor-pointer font-medium">
            Delete account
          </summary>
          <p className="mt-4 text-sm">
            This permanently removes your account and its live data. A minimal
            deletion audit event is retained for up to 180 days.
          </p>
          <form onSubmit={remove} className="delete-form">
            <label className="block text-sm">
              Current password
              <input
                type="password"
                name="password"
                required
                autoComplete="current-password"
              />
            </label>
            <label className="block text-sm">
              Type DELETE to confirm
              <input
                name="confirmation"
                required
                pattern="DELETE"
                autoComplete="off"
              />
            </label>
            <button disabled={pending} className="danger">
              Delete my account permanently
            </button>
          </form>
        </details>
      )}
    </main>
  );
}
