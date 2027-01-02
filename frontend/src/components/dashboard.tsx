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
      <div className="page-heading">
        <div>
          <p className="eyebrow">
            {data?.demo ? "Synthetic demo" : "Campaign workspace"}
          </p>
          <h1>Dashboard</h1>
          <p className="muted">
            See what needs attention and resume campaign work.
          </p>
        </div>
        {data && !data.demo && (
          <Link href="/campaigns/new" className="primary">
            New campaign
          </Link>
        )}
      </div>
      <p role="status">{message}</p>
      {data && (
        <>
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
            <section className="panel context-panel">
              <h2>Outstanding work</h2>
              <p className="stat">{data.heldCustomers}</p>
              <p>Assignments awaiting an outcome</p>
              <p>{data.conflicts} conflicting final histories</p>
              <Link href="/campaigns">Open campaigns</Link>
            </section>
          </div>
          <div className="work-columns">
            <section className="panel">
              <h2>Recent campaigns</h2>
              {data.recent.length ? (
                <ul className="recent-campaigns">
                  {data.recent.map((item) => (
                    <li key={item.id}>
                      <div>
                        <Link href={"/campaigns/" + item.id}>{item.name}</Link>
                        <p className="muted">
                          {item.modelVersion ?? "Not scored"}
                        </p>
                      </div>
                      <span className="badge">{item.state}</span>
                      {data.demo && (
                        <Link
                          className="secondary"
                          href={"/campaigns/" + item.id + "/ranking"}
                        >
                          View sample ranking
                        </Link>
                      )}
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
            <section className="panel">
              <h2>Selected campaign budgets</h2>
              <p>
                Ledger totals for the selected campaigns. Each campaign manages
                its own budget.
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
          </div>
          <RateCards rates={data.rates} />
          <p className="muted">
            As of {new Date(data.asOf).toLocaleString()} · {data.cohort}
          </p>
        </>
      )}
      <div className="toolbar">
        {data && !data.demo && (
          <form className="actions" onSubmit={filter}>
            <label>
              Campaigns created from (UTC)
              <input
                type="date"
                value={start}
                onChange={(event) => setStart(event.target.value)}
              />
            </label>
            <label>
              Campaigns created through (UTC)
              <input
                type="date"
                value={end}
                onChange={(event) => setEnd(event.target.value)}
              />
            </label>
            <button className="secondary">Apply date filter</button>
          </form>
        )}
        <button className="secondary" onClick={() => setRefresh(refresh + 1)}>
          Refresh dashboard
        </button>
      </div>
    </main>
  );
}
