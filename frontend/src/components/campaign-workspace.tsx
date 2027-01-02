"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";

import CampaignForm from "@/components/campaign-form";
import CallingEstimates from "@/components/calling-estimates";
import { useRankingReturn } from "@/components/ranking-return";
import { api, mutate, session } from "@/lib/api";
import {
  campaignFromWire,
  diagnosticFromWire,
  money,
  rankingFromWire,
} from "@/lib/adapters";
import type {
  Campaign,
  CampaignWire,
  Diagnostic,
  DiagnosticWire,
  Page,
  Ranking,
  RankingWire,
} from "@/lib/adapters";

type View = "overview" | "upload" | "ranking" | "settings";

export default function CampaignWorkspace({
  id,
  view = "overview",
}: {
  id: string;
  view?: View;
}) {
  const router = useRouter();
  const commandKeys = useRef(new Map<string, string>());
  const [campaign, setCampaign] = useState<Campaign | null>(null);
  const [message, setMessage] = useState("Loading campaign…");
  const [pending, setPending] = useState(false);
  const [acknowledged, setAcknowledged] = useState(false);
  const [diagnostics, setDiagnostics] = useState<Diagnostic[]>([]);
  const [errorCursor, setErrorCursor] = useState<string | null>(null);
  const [ranking, setRanking] = useState<Ranking[]>([]);
  const [rankCursor, setRankCursor] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [appliedQuery, setAppliedQuery] = useState("");
  const [rankingBusy, setRankingBusy] = useState(true);
  const rankingReturn = useRankingReturn();
  const rankingKey = id + ":" + campaign?.revision;
  const focusLead = useRef("");
  const rankingRequest = useRef(0);
  const pageCursors = useRef(new Map<string, string | undefined>());
  const path = "/campaigns/" + id;

  async function refresh() {
    const current = await session();
    if (current.role === "anonymous") {
      window.location.replace("/sign-in");
      return;
    }
    const row = await api<CampaignWire>(path);
    setCampaign(campaignFromWire(row));
    setAcknowledged(false);
    setMessage("");
  }
  useEffect(() => {
    async function load() {
      try {
        const current = await session();
        if (current.role === "anonymous") {
          window.location.replace("/sign-in");
          return;
        }
        const row = await api<CampaignWire>("/campaigns/" + id);
        setCampaign(campaignFromWire(row));
        setMessage("");
      } catch (error) {
        setMessage(
          error instanceof Error
            ? error.message
            : "Could not load this campaign.",
        );
      }
    }
    void load();
  }, [id]);

  useEffect(() => {
    if (view !== "ranking" || !campaign?.modelVersion) return;
    let live = true;
    const request = ++rankingRequest.current;
    const previous = rankingReturn?.take(rankingKey);
    const filter = previous?.query ?? "";
    const search = new URLSearchParams();
    if (filter) search.set("customer_id", filter);
    if (previous?.cursor) search.set("cursor", previous.cursor);
    api<Page<RankingWire>>("/campaigns/" + id + "/ranking?" + search)
      .then((page) => {
        if (!live || request !== rankingRequest.current) return;
        focusLead.current = previous?.leadId ?? "";
        setQuery(filter);
        setAppliedQuery(filter);
        pageCursors.current = new Map(
          page.items.map((row) => [row.lead_id, previous?.cursor]),
        );
        setRanking(page.items.map(rankingFromWire));
        setRankCursor(page.next_cursor);
        setMessage(page.items.length ? "" : "No matching customer ID.");
      })
      .catch((error) => {
        if (!live || request !== rankingRequest.current) return;
        setMessage(
          error instanceof Error ? error.message : "Could not load ranking.",
        );
      })
      .finally(() => {
        if (live && request === rankingRequest.current) setRankingBusy(false);
      });
    return () => {
      live = false;
    };
  }, [id, campaign?.modelVersion, view, rankingKey, rankingReturn]);

  useEffect(() => {
    if (!focusLead.current) return;
    document.getElementById("rank-lead-" + focusLead.current)?.focus();
    focusLead.current = "";
  }, [ranking]);

  async function act(operation: string, body: unknown, method = "POST") {
    if (!campaign) return;
    setPending(true);
    setMessage(
      operation === "/score"
        ? "Scoring eligible leads. Please keep this page open…"
        : "",
    );
    try {
      const identity = JSON.stringify([
        operation,
        method,
        body,
        campaign.revision,
      ]);
      const key = commandKeys.current.get(identity) ?? crypto.randomUUID();
      commandKeys.current.set(identity, key);
      const result = await mutate<CampaignWire>(
        path + operation,
        body,
        method,
        campaign.revision,
        key,
      );
      commandKeys.current.delete(identity);
      if (operation === "/duplicate") {
        router.push("/campaigns/" + result.id);
        return;
      }
      if (method === "DELETE") {
        router.push("/campaigns");
        return;
      }
      await refresh();
    } catch (error) {
      setMessage(
        (error instanceof Error ? error.message : "The operation failed.") +
          " Refresh to check the latest state before retrying.",
      );
    } finally {
      setPending(false);
    }
  }

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!campaign) return;
    const form = new FormData(event.currentTarget);
    setPending(true);
    setMessage("Validating CSV…");
    setDiagnostics([]);
    setAcknowledged(false);
    try {
      const result = await mutate<CampaignWire>(
        path + "/imports",
        form,
        "POST",
        campaign.revision,
      );
      setCampaign(campaignFromWire(result));
      setMessage("Preview ready. Review exclusions before accepting.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Upload failed.");
    } finally {
      setPending(false);
    }
  }

  async function loadErrors(cursor?: string) {
    if (!campaign?.importPreview?.id) return;
    try {
      const page = await api<Page<DiagnosticWire>>(
        path +
          "/imports/" +
          campaign.importPreview.id +
          "/errors" +
          (cursor ? "?cursor=" + encodeURIComponent(cursor) : ""),
      );
      const rows = page.items.map(diagnosticFromWire);
      setDiagnostics((old) => (cursor ? [...old, ...rows] : rows));
      setErrorCursor(page.next_cursor);
      if (!page.items.length) setMessage("No row errors were found.");
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Could not load diagnostics.",
      );
    }
  }

  async function loadRanking(cursor?: string) {
    const request = ++rankingRequest.current;
    setRankingBusy(true);
    try {
      const params = new URLSearchParams();
      const filter = cursor ? appliedQuery : query.trim();
      if (filter) params.set("customer_id", filter);
      if (cursor) params.set("cursor", cursor);
      const page = await api<Page<RankingWire>>(
        path + "/ranking?" + params.toString(),
      );
      if (request !== rankingRequest.current) return;
      setAppliedQuery(filter);
      if (!cursor) pageCursors.current.clear();
      page.items.forEach((row) => pageCursors.current.set(row.lead_id, cursor));
      setRanking((old) =>
        cursor
          ? [...old, ...page.items.map(rankingFromWire)]
          : page.items.map(rankingFromWire),
      );
      setRankCursor(page.next_cursor);
      setMessage(page.items.length ? "" : "No matching customer ID.");
    } catch (error) {
      if (request !== rankingRequest.current) return;
      setMessage(
        error instanceof Error ? error.message : "Could not load ranking.",
      );
    } finally {
      if (request === rankingRequest.current) setRankingBusy(false);
    }
  }

  if (!campaign)
    return (
      <main>
        <h1>Campaign</h1>
        <p role="status">{message}</p>
        <Link href="/campaigns">Back to campaigns</Link>
        <p>
          <Link href="/simulator">Open saved scenarios</Link>
        </p>
      </main>
    );
  const preview = campaign.importPreview;

  return (
    <main>
      <Link href="/campaigns" className="back-link">
        All campaigns
      </Link>
      <div className="page-heading">
        <div>
          <p className="eyebrow">
            {campaign.demo ? "Synthetic demo" : "Campaign"} · Revision{" "}
            {campaign.revision}
          </p>
          {view === "ranking" ? (
            <>
              <h1>Lead ranking</h1>
              <p className="muted">
                {campaign.name} · Select a lead to see what influenced its
                score.
              </p>
            </>
          ) : (
            <h1>{campaign.name}</h1>
          )}
        </div>
        {view === "ranking" && campaign.modelVersion ? (
          <Link className="primary" href={"/simulator?campaign_id=" + id}>
            Open simulator
          </Link>
        ) : (
          <span className="badge">{campaign.state}</span>
        )}
      </div>
      <nav aria-label="Campaign" className="tabs">
        <Link
          href={path}
          aria-current={view === "overview" ? "page" : undefined}
        >
          Overview
        </Link>
        {!campaign.demo && (
          <Link
            href={path + "/settings"}
            aria-current={view === "settings" ? "page" : undefined}
          >
            Settings
          </Link>
        )}
        {!campaign.demo && (
          <Link
            href={path + "/upload"}
            aria-current={view === "upload" ? "page" : undefined}
          >
            Upload
          </Link>
        )}
        <Link
          href={path + "/ranking"}
          aria-current={view === "ranking" ? "page" : undefined}
        >
          Ranking
        </Link>
        {!campaign.demo && campaign.modelVersion && (
          <>
            <Link href={path + "/daily-calls"}>Daily calls</Link>
            <Link href={path + "/outcomes"}>Outcomes</Link>
            <Link href={path + "/monitoring"}>Monitoring and reports</Link>
          </>
        )}
      </nav>
      {campaign.modelVersion && view !== "ranking" && (
        <Link href={"/simulator?campaign_id=" + id}>Open simulator</Link>
      )}
      <p role="status" className="status-message">
        {message}
      </p>
      <button
        type="button"
        className="secondary"
        disabled={pending}
        onClick={() =>
          void refresh().catch((error) => setMessage(String(error.message)))
        }
      >
        Refresh campaign
      </button>
      {campaign.demo && (
        <p className="notice">
          Synthetic sample workspace. Changes are disabled. Scores illustrate
          the current model and do not measure performance on real customers.
        </p>
      )}

      {view === "overview" && (
        <>
          <div className="campaign-grid summary-grid">
            <section className="panel">
              <h2>Campaign budget</h2>
              <p className="stat">{money(campaign.budgetMinor)}</p>
              <p className="muted">BDT · Scenario estimate</p>
              <p>Remaining {money(campaign.remainingMinor)}</p>
              <p>
                Reserved {money(campaign.reservedMinor)} · Spent{" "}
                {money(campaign.spentMinor)}
              </p>
            </section>
            <section className="panel">
              <h2>Calling settings</h2>
              <p>{campaign.dailyCapacity} calls per day</p>
              <p>
                {money(campaign.costPerCallMinor)} per call · Scenario estimate
              </p>
              <p>
                {campaign.startDate} to {campaign.endDateExclusive} (exclusive)
              </p>
              <p>{campaign.timeZone}</p>
            </section>
          </div>
          {!campaign.demo && campaign.modelVersion && (
            <CallingEstimates campaignId={id} revision={campaign.revision} />
          )}
          <section className="panel">
            <h2>Prepare the ranking</h2>
            {campaign.state === "Draft" && (
              <p>
                Review settings, download the sample, then upload anonymous lead
                records.
              </p>
            )}
            {campaign.state === "Validated" && (
              <>
                <p>
                  The reviewed import is accepted. Score the eligible leads with
                  the available frozen model.
                </p>
                {!campaign.demo && (
                  <button
                    className="primary"
                    disabled={pending}
                    onClick={() => void act("/score", {})}
                  >
                    Score leads
                  </button>
                )}
              </>
            )}
            {campaign.state === "Scored" && (
              <p>
                Ranking is ready.{" "}
                <Link href={path + "/ranking"}>View ranked leads</Link>.
                Activate the campaign to begin daily calling.
              </p>
            )}
            {campaign.state === "Archived" && (
              <p>
                This archived campaign is read-only. You can duplicate settings
                into a new Draft.
              </p>
            )}
            {campaign.completionReason && (
              <p className="notice">
                Completed: {campaign.completionReason.replaceAll("_", " ")}.
                Existing calls can still settle. Corrections do not reopen
                calling.
              </p>
            )}
            {["Active", "Paused", "Completed"].includes(campaign.state) && (
              <p>
                Campaign-local date {campaign.localDate}.{" "}
                <Link href={path + "/daily-calls"}>Open daily calls</Link> to
                review assignments, outcomes and the budget ledger.
              </p>
            )}
            {preview && (
              <p>
                {preview.counts.eligible} eligible of {preview.counts.total}{" "}
                uploaded records.
              </p>
            )}
            {campaign.modelVersion && (
              <p className="muted">
                Model {campaign.modelVersion}. Propensity is not causal impact.
                Probabilities can underpredict when customer populations change.
              </p>
            )}
            <div className="toolbar">
              <a
                className="secondary"
                href="/api/v1/samples/leads.csv"
                download
              >
                Download sample CSV
              </a>
              {campaign.allowedActions.includes("upload") && (
                <Link className="primary" href={path + "/upload"}>
                  Upload CSV
                </Link>
              )}
            </div>
          </section>
          {!campaign.demo && (
            <section className="panel">
              <h2>Campaign actions</h2>
              <div className="toolbar">
                {campaign.allowedActions.includes("activate") && (
                  <button
                    className="primary"
                    disabled={pending}
                    onClick={() =>
                      void act("/transitions", { target: "Active" })
                    }
                  >
                    Activate campaign
                  </button>
                )}
                {campaign.allowedActions.includes("pause") && (
                  <button
                    className="secondary"
                    disabled={pending}
                    onClick={() =>
                      void act("/transitions", { target: "Paused" })
                    }
                  >
                    Pause campaign
                  </button>
                )}
                {campaign.allowedActions.includes("resume") && (
                  <button
                    className="primary"
                    disabled={pending}
                    onClick={() =>
                      void act("/transitions", { target: "Active" })
                    }
                  >
                    Resume campaign
                  </button>
                )}
                {campaign.allowedActions.includes("complete") && (
                  <button
                    className="secondary"
                    disabled={pending}
                    onClick={() => {
                      if (
                        window.confirm(
                          "Stop new calling permanently? Existing held calls can still settle or be released.",
                        )
                      )
                        void act("/transitions", { target: "Completed" });
                    }}
                  >
                    Complete campaign
                  </button>
                )}
                <button
                  className="secondary"
                  disabled={pending}
                  onClick={() => void act("/duplicate", {})}
                >
                  Duplicate settings
                </button>
                {campaign.allowedActions.includes("return_to_draft") && (
                  <button
                    className="secondary"
                    disabled={pending}
                    onClick={() => {
                      if (
                        window.confirm(
                          "Discard the ranking and accepted import, then return to Draft?",
                        )
                      )
                        void act("/transitions", { target: "Draft" });
                    }}
                  >
                    Return to Draft
                  </button>
                )}
                {campaign.allowedActions.includes("archive") && (
                  <button
                    className="secondary"
                    disabled={pending}
                    onClick={() =>
                      void act("/transitions", { target: "Archived" })
                    }
                  >
                    Archive campaign
                  </button>
                )}
              </div>
              {campaign.allowedActions.includes("delete") && (
                <details>
                  <summary>Delete campaign</summary>
                  <p>
                    This permanently removes the campaign, imported leads and
                    ranking from the live database.
                  </p>
                  <form
                    onSubmit={(event) => {
                      event.preventDefault();
                      void act("", { confirmation: "DELETE" }, "DELETE");
                    }}
                    className="delete-form"
                  >
                    <label>
                      Type DELETE to confirm
                      <input required pattern="DELETE" autoComplete="off" />
                    </label>
                    <button className="danger" disabled={pending}>
                      Delete campaign permanently
                    </button>
                  </form>
                </details>
              )}
            </section>
          )}
        </>
      )}

      {view === "settings" &&
        (campaign.state === "Draft" && !campaign.demo ? (
          <CampaignForm key={campaign.revision} initial={campaign} />
        ) : (
          <p className="notice">
            Settings are editable only in Draft. Return to Draft from Overview
            before changing them.
          </p>
        ))}

      {view === "upload" && (
        <>
          <section className="panel">
            <h2>Upload anonymous leads</h2>
            <p className="muted">
              UTF-8 CSV, up to 10,000,000 file bytes and 50,000 data records.
              Use the current sample columns.
            </p>
            <p className="muted">
              Use opaque IDs. Never upload names, phone numbers or addresses.
              Automated checks cannot guarantee anonymity. Extra columns are
              discarded.
            </p>
            <a href="/api/v1/samples/leads.csv" className="secondary" download>
              Download sample CSV
            </a>
            {campaign.state === "Draft" && !campaign.demo ? (
              <form onSubmit={upload} className="upload-form">
                <label>
                  Customer CSV
                  <input
                    className="file-picker"
                    type="file"
                    name="file"
                    accept=".csv,text/csv"
                    required
                  />
                </label>
                <button className="primary" disabled={pending}>
                  {pending ? "Validating…" : "Preview CSV"}
                </button>
              </form>
            ) : (
              <p className="notice">
                Return to Draft before uploading a replacement file.
              </p>
            )}
          </section>
          {preview && (
            <section className="panel">
              <h2>Import preview</h2>
              <p>
                Review the counts and fix exclusions before accepting the
                eligible leads.
              </p>
              <div className="count-grid">
                {Object.entries(preview.counts).map(([name, count]) => (
                  <div key={name}>
                    <strong>{count}</strong>
                    <span>{name}</span>
                  </div>
                ))}
              </div>
              {preview.warnings?.map((warning) => (
                <p className="notice" key={warning}>
                  {warning}
                </p>
              ))}
              {preview.expiresAt && (
                <p className="muted">
                  Preview expires at {preview.expiresAt}. Accepted imports
                  remain with the campaign.
                </p>
              )}
              <p>
                All duplicate occurrences are excluded. Each record is counted
                once, using duplicate, invalid, then restricted precedence.
              </p>
              {preview.id && (
                <button className="secondary" onClick={() => void loadErrors()}>
                  View row diagnostics
                </button>
              )}
              {diagnostics.length > 0 && (
                <div
                  className="table-scroll"
                  role="region"
                  aria-label="Row diagnostics"
                  tabIndex={0}
                >
                  <table>
                    <thead>
                      <tr>
                        <th>Record</th>
                        <th>Column</th>
                        <th>Reason</th>
                        <th>Correction</th>
                      </tr>
                    </thead>
                    <tbody>
                      {diagnostics.map((error) => (
                        <tr key={error.id}>
                          <td>{error.recordNumber}</td>
                          <td>{error.columnName}</td>
                          <td>{error.code}</td>
                          <td>{error.hint}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {errorCursor && (
                <button
                  className="secondary"
                  onClick={() => void loadErrors(errorCursor)}
                >
                  More diagnostics
                </button>
              )}
              {!preview.accepted &&
                campaign.state === "Draft" &&
                preview.id && (
                  <div className="accept-preview">
                    <label className="checkbox">
                      <input
                        type="checkbox"
                        checked={acknowledged}
                        onChange={(event) =>
                          setAcknowledged(event.target.checked)
                        }
                      />{" "}
                      I reviewed the counts and exclusions.
                    </label>
                    <button
                      className="primary"
                      disabled={
                        pending ||
                        !acknowledged ||
                        preview.counts.eligible === 0
                      }
                      onClick={() =>
                        void act("/imports/" + preview.id + "/accept", {
                          counts: preview.counts,
                        })
                      }
                    >
                      Accept eligible leads
                    </button>
                  </div>
                )}
              {preview.accepted && (
                <p>
                  Import accepted. <Link href={path}>Continue to scoring</Link>.
                </p>
              )}
              {preview.counts.eligible === 0 && (
                <p className="notice">
                  No eligible leads. Correct the file and upload it again.
                </p>
              )}
            </section>
          )}
        </>
      )}

      {view === "ranking" &&
        (campaign.modelVersion ? (
          <div className="work-columns">
            <section className="panel">
              <div className="page-heading">
                <h2>Ranked leads</h2>
                {!campaign.demo && (
                  <a
                    href={"/api/v1" + path + "/exports/ranking.csv"}
                    className="secondary"
                    download
                  >
                    Download ranked CSV
                  </a>
                )}
              </div>
              <form
                className="toolbar"
                onSubmit={(event) => {
                  event.preventDefault();
                  void loadRanking();
                }}
              >
                <label>
                  Exact customer ID
                  <input
                    value={query}
                    onChange={(event) => setQuery(event.target.value)}
                    maxLength={64}
                  />
                </label>
                <button className="secondary" disabled={rankingBusy}>
                  Search ranking
                </button>
              </form>
              <div
                className="table-scroll"
                role="region"
                aria-label="Lead ranking"
                aria-busy={rankingBusy}
                tabIndex={0}
              >
                <table>
                  <thead>
                    <tr>
                      <th scope="col">Rank</th>
                      <th scope="col">Anonymous ID</th>
                      <th scope="col">Estimated chance</th>
                      <th scope="col">Raw score</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ranking.map((row) => (
                      <tr
                        key={row.leadId}
                        className={row.rank === 1 ? "top-rank" : undefined}
                      >
                        <td className="rank-number">{row.rank}</td>
                        <td>
                          <Link
                            id={"rank-lead-" + row.leadId}
                            href={path + "/leads/" + row.leadId}
                            onClick={() => {
                              rankingReturn?.remember(rankingKey, {
                                query: appliedQuery,
                                leadId: row.leadId,
                                cursor: pageCursors.current.get(row.leadId),
                              });
                            }}
                          >
                            {row.customerId}
                          </Link>
                        </td>
                        <td>
                          <strong>
                            {new Intl.NumberFormat("en", {
                              style: "percent",
                              maximumFractionDigits: 2,
                            }).format(row.probability)}
                          </strong>
                          <span aria-hidden="true" className="score-meter">
                            <i style={{ width: row.probability * 100 + "%" }} />
                          </span>
                        </td>
                        <td>{row.rawScore.toFixed(6)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {rankingBusy && (
                <p className="muted" role="status">
                  Loading ranking…
                </p>
              )}
              <div className="actions">
                <p className="muted">
                  {ranking.length} {ranking.length === 1 ? "lead" : "leads"}{" "}
                  shown
                </p>
                {rankCursor && (
                  <button
                    className="secondary"
                    disabled={rankingBusy}
                    onClick={() => void loadRanking(rankCursor)}
                  >
                    Load more ranked leads
                  </button>
                )}
              </div>
            </section>
            <aside>
              <section className="panel context-panel">
                <h2>Read the estimate</h2>
                <p>
                  The probability estimates how likely a lead is to subscribe
                  under past campaign conditions. Estimates can run low, and
                  calling may have a different effect.
                </p>
                <details>
                  <summary>How ties are ordered</summary>
                  <p>
                    The model orders by raw score. If raw scores match, the
                    case-sensitive anonymous ID breaks the tie. Rounded
                    percentages can look equal even when raw scores differ.
                  </p>
                </details>
              </section>
              <section className="panel">
                <h2>What influenced the score?</h2>
                <p>
                  Select an anonymous ID to see which inputs raised or lowered
                  its score.
                </p>
                <Link
                  href={"/models/" + encodeURIComponent(campaign.modelVersion)}
                >
                  View model evidence · {campaign.modelVersion}
                </Link>
              </section>
            </aside>
          </div>
        ) : (
          <p className="notice">
            Accept an import and score it to see a ranking.
          </p>
        ))}
    </main>
  );
}
