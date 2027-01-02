"use client";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, mutate, session } from "@/lib/api";
import {
  campaignFromWire,
  reportFromWire,
  reportListFromWire,
  type Campaign,
  type CampaignWire,
  type Page,
  type Report,
  type ReportWire,
  type ReportListWire,
} from "@/lib/adapters";
import ReportView from "@/components/report-view";
export default function ReportsWorkspace({
  initialCampaign = "",
  initialReport = "",
}: {
  initialCampaign?: string;
  initialReport?: string;
}) {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]),
    [campaign, setCampaign] = useState(""),
    [campaignCursor, setCampaignCursor] = useState<string | null>(null);
  const [report, setReport] = useState<Report | null>(null),
    [saved, setSaved] = useState<ReturnType<typeof reportListFromWire>>({
      items: [],
      nextAfter: null,
    });
  const [message, setMessage] = useState("Loading reports…"),
    [busy, setBusy] = useState(false),
    [registered, setRegistered] = useState(false);
  const key = useRef<string | null>(null),
    selection = useRef("");
  const loadList = useCallback(async (id: string, after?: string) => {
    const row = reportListFromWire(
      await api<ReportListWire>(
        "/campaigns/" +
          id +
          "/reports" +
          (after ? "?after=" + encodeURIComponent(after) : ""),
      ),
    );
    if (selection.current === id)
      setSaved((old) =>
        after
          ? { items: [...old.items, ...row.items], nextAfter: row.nextAfter }
          : row,
      );
  }, []);
  const load = useCallback(
    async (id: string, reportId = "") => {
      selection.current = id;
      setCampaign(id);
      setReport(null);
      setSaved({ items: [], nextAfter: null });
      setBusy(true);
      setMessage("");
      key.current = null;
      try {
        await loadList(id);
        const result = await api<ReportWire>(
          "/campaigns/" +
            id +
            (reportId ? "/reports/" + reportId : "/monitoring"),
        );
        if (selection.current === id) {
          setReport(reportFromWire(result));
        }
      } catch (error) {
        if (selection.current === id)
          setMessage(
            error instanceof Error ? error.message : "Report unavailable.",
          );
      } finally {
        if (selection.current === id) setBusy(false);
      }
    },
    [loadList],
  );
  useEffect(() => {
    let live = true;
    Promise.all([
      session(),
      api<Page<CampaignWire>>("/campaigns?include_archived=true"),
    ])
      .then(async ([user, page]) => {
        if (!live) return;
        setRegistered(user.role === "registered");
        if (
          initialCampaign &&
          !page.items.some((item) => item.id === initialCampaign)
        ) {
          try {
            page.items.unshift(
              await api<CampaignWire>(
                "/campaigns/" + encodeURIComponent(initialCampaign),
              ),
            );
          } catch {
            if (live)
              setMessage(
                "Source campaign unavailable. Reports are removed with their source campaign.",
              );
            return;
          }
        }
        if (!live) return;
        const items = page.items.map(campaignFromWire);
        setCampaigns(items);
        setCampaignCursor(page.next_cursor);
        if (user.role !== "registered") {
          setMessage(
            "Demo can view model evidence and the synthetic dashboard. Campaign reports require a registered account.",
          );
          return;
        }
        const chosen =
          initialCampaign ||
          items.find((item) => item.modelVersion)?.id ||
          items[0]?.id;
        if (chosen) await load(chosen, initialReport);
        else
          setMessage(
            "No scored campaigns yet. Create and score a campaign first.",
          );
      })
      .catch((error) => {
        if (live) setMessage(error.message);
      });
    return () => {
      live = false;
    };
  }, [initialCampaign, initialReport, load]);
  async function pin() {
    if (!campaign) return;
    setBusy(true);
    key.current ??= crypto.randomUUID();
    try {
      const result = reportFromWire(
        await mutate<ReportWire>(
          "/campaigns/" + campaign + "/reports",
          {},
          "POST",
          undefined,
          key.current,
        ),
      );
      setReport(result);
      key.current = null;
      await loadList(campaign);
      window.history.replaceState(
        null,
        "",
        "/reports?campaign_id=" + campaign + "&report_id=" + result.id,
      );
      setMessage(
        "Pinned report created. Both downloads use this exact snapshot.",
      );
    } catch (error) {
      setMessage(
        (error instanceof Error ? error.message : "Report creation failed.") +
          " Refresh the report list or explicitly retry to reconcile an uncertain response.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function reopen(id: string) {
    setBusy(true);
    try {
      setReport(
        reportFromWire(
          await api<ReportWire>("/campaigns/" + campaign + "/reports/" + id),
        ),
      );
      window.history.replaceState(
        null,
        "",
        "/reports?campaign_id=" + campaign + "&report_id=" + id,
      );
      setMessage(
        "Historical report loaded; it does not include later corrections.",
      );
    } catch (error) {
      setReport(null);
      setMessage(
        error instanceof Error ? error.message : "Report unavailable.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <main>
      <Link href="/campaigns">Back to campaigns</Link>
      <p className="eyebrow">Measured activity and planning estimates</p>
      <h1>Analytics and reports</h1>
      <p className="muted">
        Review recorded outcomes and compare the current lead mix with the
        reference. Pin a snapshot before sharing the same results as CSV or PDF.
      </p>
      <p role="status">{message}</p>
      <label>
        Report campaign
        <select
          value={campaign}
          disabled={busy || !registered}
          onChange={(event) => {
            if (event.target.value) void load(event.target.value);
            else {
              selection.current = "";
              setCampaign("");
              setReport(null);
            }
          }}
        >
          <option value="">Choose a scored campaign</option>
          {campaigns.map((item) => (
            <option key={item.id} value={item.id}>
              {item.name} · {item.state}
            </option>
          ))}
        </select>
      </label>
      {campaignCursor && (
        <button
          className="secondary"
          disabled={busy}
          onClick={async () => {
            try {
              const row = await api<Page<CampaignWire>>(
                "/campaigns?include_archived=true&cursor=" +
                  encodeURIComponent(campaignCursor),
              );
              setCampaigns((old) => [
                ...old,
                ...row.items.map(campaignFromWire),
              ]);
              setCampaignCursor(row.next_cursor);
            } catch (error) {
              setMessage(
                error instanceof Error
                  ? error.message
                  : "Source list unavailable.",
              );
            }
          }}
        >
          More report campaigns
        </button>
      )}
      {registered && campaign && (
        <div className="toolbar">
          <button
            className="secondary"
            disabled={
              busy ||
              !campaigns.find((item) => item.id === campaign)?.modelVersion
            }
            onClick={() => void load(campaign)}
          >
            Refresh live analytics
          </button>
          <button
            className="primary"
            disabled={
              busy ||
              !campaigns.find((item) => item.id === campaign)?.modelVersion
            }
            onClick={() => void pin()}
          >
            Create pinned report
          </button>
          <Link href={"/simulator?campaign_id=" + campaign}>
            Compare in simulator
          </Link>
        </div>
      )}
      {report?.id && (
        <nav className="toolbar" aria-label="Pinned report downloads">
          <a
            className="secondary"
            href={
              "/api/v1/campaigns/" +
              campaign +
              "/exports/report.csv?report_id=" +
              report.id
            }
            download
          >
            Download report CSV
          </a>
          <a
            className="secondary"
            href={
              "/api/v1/campaigns/" +
              campaign +
              "/exports/report.pdf?report_id=" +
              report.id
            }
            download
          >
            Download report PDF
          </a>
        </nav>
      )}
      {registered && campaign && (
        <section className="panel">
          <h2>Historical report snapshots</h2>
          <button
            className="secondary"
            disabled={busy}
            onClick={() =>
              void loadList(campaign).catch((error) =>
                setMessage(error.message),
              )
            }
          >
            Refresh report list
          </button>
          {saved.items.length ? (
            <ul>
              {saved.items.map((item) => (
                <li key={item.id}>
                  <button
                    className="secondary"
                    disabled={busy}
                    onClick={() => void reopen(item.id)}
                  >
                    Open report {new Date(item.createdAt).toLocaleString()}
                  </button>{" "}
                  · {item.modelVersion}
                </li>
              ))}
            </ul>
          ) : (
            <p>No pinned reports yet.</p>
          )}
          {saved.nextAfter && (
            <button
              className="secondary"
              onClick={() =>
                void loadList(campaign, saved.nextAfter!).catch((error) =>
                  setMessage(error.message),
                )
              }
            >
              More report snapshots
            </button>
          )}
        </section>
      )}
      {report && <ReportView report={report} />}
    </main>
  );
}
