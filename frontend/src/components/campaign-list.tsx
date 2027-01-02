"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { api, session } from "@/lib/api";
import { campaignFromWire, money } from "@/lib/adapters";
import type { Campaign, CampaignWire, Page } from "@/lib/adapters";

export default function CampaignList() {
  const [items, setItems] = useState<Campaign[]>([]);
  const [next, setNext] = useState<string | null>(null);
  const [archived, setArchived] = useState(false);
  const [demo, setDemo] = useState(false);
  const [message, setMessage] = useState("Loading campaigns…");
  const [pending, setPending] = useState(false);

  async function load(includeArchived: boolean, cursor?: string) {
    try {
      const current = await session();
      if (current.role === "anonymous") {
        window.location.replace("/sign-in");
        return;
      }
      setDemo(current.role === "demo");
      const page = await api<Page<CampaignWire>>(
        "/campaigns?include_archived=" +
          includeArchived +
          (cursor ? "&cursor=" + encodeURIComponent(cursor) : ""),
      );
      const rows = page.items.map(campaignFromWire);
      setItems((old) => (cursor ? [...old, ...rows] : rows));
      setNext(page.next_cursor);
      setMessage(
        rows.length
          ? ""
          : "No campaigns yet. Create a campaign to get started.",
      );
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Could not load campaigns.",
      );
    } finally {
      setPending(false);
    }
  }
  useEffect(() => {
    async function initialLoad() {
      try {
        const current = await session();
        if (current.role === "anonymous") {
          window.location.replace("/sign-in");
          return;
        }
        const page = await api<Page<CampaignWire>>(
          "/campaigns?include_archived=false",
        );
        setDemo(current.role === "demo");
        setItems(page.items.map(campaignFromWire));
        setNext(page.next_cursor);
        setMessage(
          page.items.length
            ? ""
            : "No campaigns yet. Create a campaign to get started.",
        );
      } catch (error) {
        setMessage(
          error instanceof Error ? error.message : "Could not load campaigns.",
        );
      }
    }
    void initialLoad();
  }, []);

  return (
    <main>
      <div className="page-heading">
        <div>
          <p className="eyebrow">Workspace</p>
          <h1>Campaigns</h1>
          <p className="muted">
            Open a campaign to review its leads, call plan or outcomes.
          </p>
        </div>
        {!demo && (
          <Link className="primary" href="/campaigns/new">
            New campaign
          </Link>
        )}
      </div>
      {demo && (
        <p className="notice">
          Demo workspace. All displayed leads are synthetic samples. Persistent
          changes are disabled.
        </p>
      )}
      <div className="toolbar">
        <label className="checkbox">
          <input
            type="checkbox"
            checked={archived}
            onChange={(event) => {
              setArchived(event.target.checked);
              void load(event.target.checked);
            }}
          />{" "}
          Include archived
        </label>
        <button
          className="secondary"
          disabled={pending}
          onClick={() => void load(archived)}
        >
          Refresh
        </button>
      </div>
      <p role="status">{message}</p>
      <div className="campaign-grid">
        {items.map((item) => (
          <article className="panel" key={item.id}>
            <div className="page-heading">
              <h2>
                <Link href={"/campaigns/" + item.id}>{item.name}</Link>
              </h2>
              <span className="badge">{item.state}</span>
            </div>
            <p>
              {item.startDate} · {item.durationDays} days
            </p>
            <p className="muted">{item.timeZone}</p>
            <p>Budget {money(item.budgetMinor)} · Scenario estimate</p>
            <p>{item.dailyCapacity} calls per day</p>
            <Link
              className="secondary"
              href={
                "/campaigns/" +
                item.id +
                (item.modelVersion ? "/ranking" : "/upload")
              }
            >
              {item.modelVersion ? "View ranking" : "Review upload"}
            </Link>
          </article>
        ))}
      </div>
      {next && (
        <button
          className="secondary"
          disabled={pending}
          onClick={() => void load(archived, next)}
        >
          Load more campaigns
        </button>
      )}
    </main>
  );
}
