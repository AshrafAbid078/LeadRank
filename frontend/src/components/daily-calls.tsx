"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";

import { api, mutate, session } from "@/lib/api";
import {
  bulkFromWire,
  campaignFromWire,
  dailyFromWire,
  historyFromWire,
  ledgerFromWire,
  money,
} from "@/lib/adapters";
import type {
  Attempt,
  Bulk,
  BulkWire,
  Campaign,
  CampaignWire,
  Daily,
  DailyWire,
  HistoryWire,
  Ledger,
  LedgerWire,
  OutcomeCode,
} from "@/lib/adapters";

const outcomeNames: Record<OutcomeCode, string> = {
  subscribed: "Subscribed",
  not_subscribed: "Not subscribed",
  no_response: "No response",
  call_failed: "Call failed",
  not_contacted: "Not contacted",
};

function OutcomeEditor({
  item,
  campaignId,
  disabled,
  onSaved,
}: {
  item: Attempt;
  campaignId: string;
  disabled: boolean;
  onSaved: () => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const [outcome, setOutcome] = useState<OutcomeCode | "">(item.outcome ?? "");
  const [day, setDay] = useState(item.occurredOn ?? item.listedOn);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState("");
  const [history, setHistory] = useState<ReturnType<
    typeof historyFromWire
  > | null>(null);
  const submission = useRef<{ signature: string; key: string } | null>(null);
  const path = "/campaigns/" + campaignId + "/attempts/" + item.id;
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setMessage("");
    try {
      const body = { outcome, occurred_on: day, revision: item.revision };
      const signature = JSON.stringify(body);
      if (submission.current?.signature !== signature)
        submission.current = { signature, key: crypto.randomUUID() };
      await mutate(
        path + "/outcome",
        body,
        "PUT",
        undefined,
        submission.current.key,
      );
      await onSaved();
      setOpen(false);
    } catch (error) {
      setMessage(
        (error instanceof Error ? error.message : "Could not save.") +
          " Refresh before retrying a conflicting edit.",
      );
    } finally {
      setPending(false);
    }
  }
  async function showHistory(after = 0) {
    try {
      const result = historyFromWire(
        await api<HistoryWire>(path + "/history?after_revision=" + after),
      );
      setHistory((old) =>
        after && old
          ? { ...result, items: [...old.items, ...result.items] }
          : result,
      );
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "History is unavailable.",
      );
    }
  }
  return (
    <div className="outcome-editor">
      <button
        className="secondary"
        type="button"
        disabled={disabled || pending}
        onClick={() => setOpen(!open)}
      >
        {item.status === "pending" ? "Record outcome" : "Correct outcome"}
      </button>
      <button
        className="text-button"
        type="button"
        onClick={() => void showHistory()}
      >
        Revision history
      </button>
      {open && (
        <form
          aria-label={"Outcome for " + item.customerId}
          onSubmit={save}
          className="outcome-form"
        >
          <p>
            Revision {item.revision}. Corrections adjust only the charge
            difference and preserve later calls.
          </p>
          <label htmlFor={"outcome-" + item.id}>Outcome</label>
          <select
            id={"outcome-" + item.id}
            value={outcome}
            required
            onChange={(event) => {
              const value = event.target.value as OutcomeCode | "";
              setOutcome(value);
              if (value === "not_contacted") setDay(item.listedOn);
            }}
          >
            <option value="">Choose outcome</option>
            {Object.entries(outcomeNames).map(([code, name]) => (
              <option key={code} value={code}>
                {name}
              </option>
            ))}
          </select>
          <label>
            Occurred on
            <input
              type="date"
              required
              value={day}
              min={item.listedOn}
              onChange={(event) => setDay(event.target.value)}
            />
          </label>
          <p className="muted">
            Use the actual call date. Not contacted uses the listing date and
            releases its hold.
          </p>
          <button className="primary" disabled={pending}>
            {pending ? "Saving…" : "Save outcome"}
          </button>
        </form>
      )}
      {message && <p role="alert">{message}</p>}
      {history && (
        <div className="revision-history">
          <h3>Outcome revisions</h3>
          {history.items.length ? (
            history.items.map((row) => (
              <p key={row.revision}>
                Revision {row.revision}: {row.outcome} · {row.occurredOn} ·{" "}
                {money(row.chargeMinor)} charged
              </p>
            ))
          ) : (
            <p>No settled outcome yet.</p>
          )}
          {history.nextRevision !== null && (
            <button
              type="button"
              className="secondary"
              onClick={() => void showHistory(history.nextRevision!)}
            >
              More revisions
            </button>
          )}
        </div>
      )}
    </div>
  );
}

export default function DailyCalls({
  id,
  mode = "daily",
}: {
  id: string;
  mode?: "daily" | "outcomes";
}) {
  const [campaign, setCampaign] = useState<Campaign | null>(null);
  const [daily, setDaily] = useState<Daily | null>(null);
  const [ledger, setLedger] = useState<Ledger | null>(null);
  const [selectedDate, setSelectedDate] = useState("");
  const [message, setMessage] = useState("Loading calling workspace…");
  const [pending, setPending] = useState(false);
  const [bulk, setBulk] = useState<Bulk | null>(null);
  const sequence = useRef(0);
  const commandKeys = useRef(new Map<string, string>());
  const bulkKey = useRef("");
  const path = "/campaigns/" + id;

  const load = useCallback(
    async (day?: string, cursor?: string) => {
      const ticket = ++sequence.current;
      const wire = await api<CampaignWire>(path);
      const current = campaignFromWire(wire);
      if (ticket !== sequence.current) return;
      if (current.demo) {
        setCampaign(current);
        setMessage(
          "Demo has no live calling assignments. You can review the synthetic ranking.",
        );
        return;
      }
      const date = day || current.localDate;
      const [listResult, ledgerResult] = await Promise.all([
        api<DailyWire>(
          path +
            "/daily-lists/" +
            date +
            (cursor ? "?cursor=" + encodeURIComponent(cursor) : ""),
        ),
        api<LedgerWire>(path + "/ledger"),
      ]);
      if (ticket !== sequence.current) return;
      const data = dailyFromWire(listResult);
      setCampaign(data.campaign);
      setSelectedDate(date);
      setDaily((old) =>
        cursor && old
          ? { ...data, items: [...old.items, ...data.items] }
          : data,
      );
      setLedger(ledgerFromWire(ledgerResult));
      setMessage("");
    },
    [path],
  );

  useEffect(() => {
    async function boot() {
      try {
        const current = await session();
        if (current.role === "anonymous") {
          window.location.replace("/sign-in");
          return;
        }
        await load();
        const batch = new URLSearchParams(window.location.search).get("batch");
        if (batch && current.role === "registered")
          setBulk(
            bulkFromWire(
              await api<BulkWire>(
                "/campaigns/" +
                  id +
                  "/outcomes/imports/" +
                  encodeURIComponent(batch),
              ),
            ),
          );
      } catch (error) {
        setMessage(
          error instanceof Error
            ? error.message
            : "Could not load calling data.",
        );
      }
    }
    void boot();
    return () => {
      sequence.current += 1;
    };
  }, [id, load]);

  async function command(operation: string, body: unknown) {
    const identity = JSON.stringify([operation, body]);
    const key = commandKeys.current.get(identity) ?? crypto.randomUUID();
    commandKeys.current.set(identity, key);
    const result = await mutate<Record<string, unknown>>(
      path + operation,
      body,
      "POST",
      undefined,
      key,
    );
    commandKeys.current.delete(identity);
    return result;
  }

  async function generate() {
    setPending(true);
    setMessage("");
    try {
      const result = await command("/daily-lists", {});
      const list = result.list as { local_date?: string } | null;
      await load(list?.local_date);
    } catch (error) {
      setMessage(
        (error instanceof Error ? error.message : "Could not generate.") +
          " Refresh today's list before retrying.",
      );
    } finally {
      setPending(false);
    }
  }

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setPending(true);
    setMessage("Validating and processing the first 200 outcome records…");
    try {
      if (!bulkKey.current) bulkKey.current = crypto.randomUUID();
      const result = bulkFromWire(
        await mutate<BulkWire>(
          path + "/outcomes/import",
          form,
          "POST",
          undefined,
          bulkKey.current,
        ),
      );
      setBulk(result);
      const url = new URL(window.location.href);
      url.searchParams.set("batch", result.id);
      window.history.replaceState({}, "", url);
      await load(selectedDate);
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Outcome import failed.",
      );
    } finally {
      setPending(false);
    }
  }

  async function continueBulk() {
    if (!bulk?.nextPendingRecord) return;
    setPending(true);
    try {
      const result = await command(
        "/outcomes/imports/" + bulk.id + "/process",
        { start_record: bulk.nextPendingRecord },
      );
      setBulk(bulkFromWire(result as BulkWire));
      await load(selectedDate);
    } catch (error) {
      setMessage(
        (error instanceof Error ? error.message : "Processing failed.") +
          " Refresh this import before retrying.",
      );
    } finally {
      setPending(false);
    }
  }

  async function moreResults() {
    if (!bulk?.nextCursor) return;
    try {
      const result = bulkFromWire(
        await api<BulkWire>(
          path +
            "/outcomes/imports/" +
            bulk.id +
            "?cursor=" +
            encodeURIComponent(bulk.nextCursor),
        ),
      );
      setBulk({ ...result, items: [...bulk.items, ...result.items] });
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Could not load more results.",
      );
    }
  }

  async function moreLedger() {
    if (!ledger?.nextCursor) return;
    try {
      const result = ledgerFromWire(
        await api<LedgerWire>(
          path + "/ledger?cursor=" + encodeURIComponent(ledger.nextCursor),
        ),
      );
      setLedger({ ...result, items: [...ledger.items, ...result.items] });
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not load more ledger entries.",
      );
    }
  }

  const editable =
    campaign && ["Active", "Paused", "Completed"].includes(campaign.state);
  return (
    <main>
      <Link href={path}>Campaign overview</Link>
      <div className="page-heading">
        <div>
          <p className="eyebrow">{campaign?.name ?? "Campaign"}</p>
          <h1>{mode === "outcomes" ? "Outcomes" : "Daily calls"}</h1>
          <p className="muted">
            {mode === "outcomes"
              ? "Record results or review corrections for a list date."
              : "Review today’s assignments and how much budget is available."}
          </p>
        </div>
        {campaign && <span className="badge">{campaign.state}</span>}
      </div>
      <nav className="tabs" aria-label="Campaign">
        <Link href={path}>Overview</Link>
        <Link href={path + "/ranking"}>Ranking</Link>
        <Link
          href={path + "/daily-calls"}
          aria-current={mode === "daily" ? "page" : undefined}
        >
          Daily calls
        </Link>
        <Link
          href={path + "/outcomes"}
          aria-current={mode === "outcomes" ? "page" : undefined}
        >
          Outcomes
        </Link>
      </nav>
      <p role="status">{message}</p>
      {campaign && !campaign.demo && (
        <>
          <p className="muted">
            Local date {campaign.localDate} · {campaign.timeZone} · Calling end{" "}
            {campaign.endDateExclusive} (exclusive).
          </p>
          {campaign.completionReason && (
            <p className="notice">
              Completed: {campaign.completionReason.replaceAll("_", " ")}.
              Existing assignments may still settle or be released. Corrections
              do not reopen calling.
            </p>
          )}
          <div
            className="balance-grid summary-grid"
            aria-label="Campaign balances"
          >
            <section className="panel">
              <h2>Remaining</h2>
              <p className="stat">{money(campaign.remainingMinor)}</p>
              <p className="muted">Available for more calls</p>
            </section>
            <section className="panel">
              <h2>Reserved</h2>
              <p className="stat">{money(campaign.reservedMinor)}</p>
              <p className="muted">Set aside for open assignments</p>
            </section>
            <section className="panel">
              <h2>Spent</h2>
              <p className="stat">{money(campaign.spentMinor)}</p>
              <p className="muted">Charged for settled calls</p>
            </section>
          </div>
          <p className="muted">
            BDT campaign scenario amounts. Server outcomes determine charges.
            Failed calls{" "}
            {campaign.chargeFailedCalls ? "are charged" : "are not charged"}.
          </p>
          <form
            className="toolbar"
            onSubmit={(event) => {
              event.preventDefault();
              setPending(true);
              void load(selectedDate)
                .catch((error) => setMessage(error.message))
                .finally(() => setPending(false));
            }}
          >
            <label>
              List date
              <input
                type="date"
                required
                value={selectedDate}
                onChange={(event) => setSelectedDate(event.target.value)}
              />
            </label>
            <button className="secondary" disabled={pending}>
              View date
            </button>
            <button
              className="secondary"
              type="button"
              disabled={pending}
              onClick={() => {
                setPending(true);
                void load()
                  .catch((error) => setMessage(error.message))
                  .finally(() => setPending(false));
              }}
            >
              Today / refresh
            </button>
            {campaign.state === "Active" && (
              <button
                className="primary"
                type="button"
                disabled={pending}
                onClick={() => void generate()}
              >
                Generate today&apos;s list
              </button>
            )}
          </form>
          {campaign.state === "Paused" && (
            <p className="notice">
              Calling is paused. Existing assignments and outcomes remain
              available.
            </p>
          )}
          {daily?.list ? (
            <section className="panel">
              <div className="page-heading">
                <div>
                  <h2>Assignments for {daily.list.localDate}</h2>
                  <p>
                    {daily.list.total} slots · {daily.list.pending} pending.
                    Released slots are not refilled.
                  </p>
                </div>
                <a
                  className="secondary"
                  href={
                    "/api/v1" +
                    path +
                    "/exports/daily.csv?date=" +
                    daily.list.localDate
                  }
                  download
                >
                  Download daily CSV
                </a>
              </div>
              <div
                className="table-scroll"
                role="region"
                aria-label="Daily assignments"
                tabIndex={0}
              >
                <table className="assignment-table" role="table">
                  <thead role="rowgroup">
                    <tr role="row">
                      <th scope="col" role="columnheader">
                        Slot / rank
                      </th>
                      <th scope="col" role="columnheader">
                        Customer ID
                      </th>
                      <th scope="col" role="columnheader">
                        Attempt
                      </th>
                      <th scope="col" role="columnheader">
                        Outcome
                      </th>
                      <th scope="col" role="columnheader">
                        Charge (BDT)
                      </th>
                      <th scope="col" role="columnheader">
                        Actions
                      </th>
                    </tr>
                  </thead>
                  <tbody role="rowgroup">
                    {daily.items.map((item) => (
                      <tr key={item.id} role="row">
                        <td role="cell">
                          <span className="assignment-label" aria-hidden="true">
                            Slot / rank
                          </span>
                          {item.slot} / {item.rank}
                        </td>
                        <td role="cell">
                          <span className="assignment-label" aria-hidden="true">
                            Customer ID
                          </span>
                          {item.customerId}
                          {item.historyWarning && (
                            <p className="notice">
                              Historical correction affects this lead. Later
                              calls and charges are preserved. Review an
                              uncalled assignment before calling.
                            </p>
                          )}
                        </td>
                        <td role="cell">
                          <span className="assignment-label" aria-hidden="true">
                            Attempt
                          </span>
                          Sequence {item.sequence}
                          <br />
                          Used {item.usedAttempts} / {campaign.maxAttempts}
                          <br />
                          Revision {item.revision}
                        </td>
                        <td role="cell">
                          <span className="assignment-label" aria-hidden="true">
                            Outcome
                          </span>
                          {item.outcome
                            ? outcomeNames[item.outcome]
                            : "Pending"}
                          <br />
                          {item.occurredOn ?? item.listedOn}
                        </td>
                        <td role="cell">
                          <span className="assignment-label" aria-hidden="true">
                            Charge
                          </span>
                          {money(item.chargeMinor)}
                        </td>
                        <td role="cell" className="assignment-actions">
                          <OutcomeEditor
                            key={item.id + ":" + item.revision}
                            item={item}
                            campaignId={id}
                            disabled={!editable || pending}
                            onSaved={() => load(daily.list!.localDate)}
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {daily.nextCursor && (
                <button
                  className="secondary"
                  disabled={pending}
                  onClick={() =>
                    void load(daily.list!.localDate, daily.nextCursor!).catch(
                      (error) => setMessage(error.message),
                    )
                  }
                >
                  More assignments
                </button>
              )}
            </section>
          ) : (
            <p className="notice">
              No list for this date.
              {daily?.nextDue
                ? " Next possible work: " + daily.nextDue + "."
                : ""}{" "}
              An Active campaign generates a list only when eligible leads and
              available funds permit it.
            </p>
          )}
          <section className="panel">
            <h2>Bulk outcomes</h2>
            <p>
              Valid records commit individually in file order. Structural file
              errors change nothing. Duplicate attempts are rejected. Up to
              50,000 records and 10,000,000 bytes.
            </p>
            {daily?.list && (
              <a
                href={
                  "/api/v1" +
                  path +
                  "/outcomes/template.csv?date=" +
                  daily.list.localDate
                }
                download
              >
                Download outcome template
              </a>
            )}
            <form onSubmit={upload} className="upload-form">
              <label>
                Outcome CSV
                <input
                  type="file"
                  name="file"
                  accept=".csv,text/csv"
                  required
                  disabled={!editable || pending}
                  onChange={() => {
                    bulkKey.current = crypto.randomUUID();
                  }}
                />
              </label>
              <button className="primary" disabled={!editable || pending}>
                Import outcomes
              </button>
            </form>
            {bulk && (
              <div>
                <h3>Import results</h3>
                <div className="count-grid">
                  {Object.entries(bulk.counts).map(([name, count]) => (
                    <div key={name}>
                      <strong>{count}</strong>
                      <span>{name}</span>
                    </div>
                  ))}
                </div>
                {!bulk.complete && (
                  <p className="notice">
                    Import is partially processed. Continue with the next block
                    of at most 200 records. Refreshing this URL can resume the
                    same import.
                  </p>
                )}
                {!bulk.complete && (
                  <button
                    className="primary"
                    disabled={!editable || pending}
                    onClick={() => void continueBulk()}
                  >
                    Continue bulk import
                  </button>
                )}
                <div
                  className="table-scroll"
                  role="region"
                  aria-label="Outcome import results"
                  tabIndex={0}
                >
                  <table>
                    <thead>
                      <tr>
                        <th>Record</th>
                        <th>Status</th>
                        <th>Reason</th>
                      </tr>
                    </thead>
                    <tbody>
                      {bulk.items.map((item) => (
                        <tr key={item.recordNumber}>
                          <td>{item.recordNumber}</td>
                          <td>{item.status}</td>
                          <td>
                            {item.detail ??
                              (item.revision === undefined
                                ? "Awaiting processing"
                                : "Revision " + item.revision)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {bulk.nextCursor && (
                  <button
                    className="secondary"
                    onClick={() => void moreResults()}
                  >
                    More import results
                  </button>
                )}
              </div>
            )}
          </section>
          <section className="panel">
            <h2>Budget ledger</h2>
            <p className={ledger?.reconciled ? "muted" : "notice"}>
              {ledger?.reconciled
                ? "Reconciled: counters match ledger entries and pending holds."
                : "Ledger mismatch. Stop calling and review the account."}
            </p>
            <details>
              <summary>View ledger entries</summary>
              <div
                className="table-scroll"
                role="region"
                aria-label="Budget entries"
                tabIndex={0}
              >
                <table>
                  <thead>
                    <tr>
                      <th>Entry</th>
                      <th>Kind</th>
                      <th>Revision</th>
                      <th>Reserved delta</th>
                      <th>Spent delta</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ledger?.items.map((item) => (
                      <tr key={item.id}>
                        <td>{item.id}</td>
                        <td>{item.kind}</td>
                        <td>{item.revision}</td>
                        <td>{money(item.reservedDelta)}</td>
                        <td>{money(item.spentDelta)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {ledger?.nextCursor && (
                <button className="secondary" onClick={() => void moreLedger()}>
                  More ledger entries
                </button>
              )}
            </details>
          </section>
        </>
      )}
    </main>
  );
}
