"use client";
import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { api } from "@/lib/api";
import { dashboardFromWire, money, type DashboardWire } from "@/lib/adapters";
import { RateCards } from "@/components/report-view";
export default function Dashboard() {
  const [data, setData] = useState<ReturnType<typeof dashboardFromWire> | null>(
      null,
    ),
    [message, setMessage] = useState("Loading dashboard…");
  const [start, setStart] = useState(""),
    [end, setEnd] = useState(""),
    [query, setQuery] = useState(""),
    [refresh, setRefresh] = useState(0);
  useEffect(() => {
    let live = true;
    api<DashboardWire>("/dashboard" + query)
      .then((row) => {
        if (live) {
          setData(dashboardFromWire(row));
          setMessage("");
        }
      })
      .catch((error) => {
        if (live) {
          setData(null);
          setMessage(error.message);
        }
      });
    return () => {
      live = false;
    };
  }, [query, refresh]);
  function filter(event: FormEvent) {
    event.preventDefault();
    const params = new URLSearchParams();
    if (start) params.set("date_from", start);
    if (end) params.set("date_to", end);
    setQuery("?" + params.toString());
    setRefresh(refresh + 1);
  }
  return (
    <main>
      <p className="eyebrow">Owner workspace</p>
      <h1>Dashboard</h1>
      <p role="status">{message}</p>
      <form className="toolbar" onSubmit={filter}>
        <label>
          Campaigns created from (UTC)
          <input
            type="date"
            value={start}
            onChange={(e) => setStart(e.target.value)}
          />
        </label>
        <label>
          Campaigns created through (UTC)
          <input
            type="date"
            value={end}
            onChange={(e) => setEnd(e.target.value)}
          />
        </label>
        <button className="secondary">Apply date filter</button>
      </form>
      <button className="secondary" onClick={() => setRefresh(refresh + 1)}>
        Refresh dashboard
      </button>
      {data && (
        <>
          <p>
            {data.demo ? "Synthetic demo · " : ""}As of{" "}
            {new Date(data.asOf).toLocaleString()}
          </p>
          <p>{data.cohort}</p>
          <div className="card-grid">
            <section className="panel">
              <h2>Campaigns</h2>
              <p className="stat">{data.campaigns}</p>
              {data.states.map((item) => (
                <p key={item.state}>
                  {item.state}: {item.count}
                </p>
              ))}
            </section>
            <section className="panel">
              <h2>Outstanding work</h2>
              <p>{data.heldCustomers} held customer assignments</p>
              <p>{data.conflicts} conflicting final histories</p>
              <Link href="/campaigns">Open campaigns</Link>
            </section>
          </div>
          <RateCards rates={data.rates} />
          <section className="panel">
            <h2>Selected campaign budgets</h2>
            <p>
              Aggregated campaign settings and ledger counters; each campaign
              has its own budget.
            </p>
            <dl className="scenario-totals">
              {Object.entries(data.balances).map(([label, value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{money(value)}</dd>
                </div>
              ))}
            </dl>
          </section>
          <section className="panel">
            <h2>Recent campaigns</h2>
            {data.recent.length ? (
              <ul>
                {data.recent.map((item) => (
                  <li key={item.id}>
                    <Link href={"/campaigns/" + item.id}>{item.name}</Link> ·{" "}
                    {item.state} · {item.modelVersion ?? "Not scored"}
                  </li>
                ))}
              </ul>
            ) : (
              <>
                <p>No campaigns in this date interval.</p>
                <Link href="/campaigns/new">Create a campaign</Link>
              </>
            )}
          </section>
        </>
      )}
    </main>
  );
}
