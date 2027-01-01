"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { estimatesFromWire, type EstimatesWire } from "@/lib/adapters";
export default function CallingEstimates({
  campaignId,
  revision,
}: {
  campaignId: string;
  revision: number;
}) {
  const [data, setData] = useState<ReturnType<typeof estimatesFromWire> | null>(
      null,
    ),
    [message, setMessage] = useState("Loading estimates…");
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let live = true;
    api<EstimatesWire>("/campaigns/" + campaignId + "/estimates")
      .then((row) => {
        if (live) {
          setData(estimatesFromWire(row));
          setMessage("");
        }
      })
      .catch((error) => {
        if (live) setMessage(error.message);
      });
    return () => {
      live = false;
    };
  }, [campaignId, revision, reload]);
  return (
    <section className="panel">
      <h2>Calling results and pending estimates</h2>
      <p role="status">{message}</p>
      <button className="secondary" onClick={() => setReload(reload + 1)}>
        Refresh calling estimates
      </button>
      {data && (
        <>
          <p>
            As of {new Date(data.asOf).toLocaleString()} · {data.state} · Model:{" "}
            {data.modelVersion}
          </p>
          <dl className="scenario-totals">
            {data.populations.map(([label, count]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{count}</dd>
              </div>
            ))}
            <div>
              <dt>Expected pending subscriptions · scenario estimate</dt>
              <dd>{Number(data.expectedPendingSubscriptions).toFixed(4)}</dd>
            </div>
          </dl>
          {data.conflicts > 0 && (
            <p className="notice">
              {data.conflicts} customers have conflicting final outcomes. Any
              effective Subscribed outcome counts once.
            </p>
          )}
          {data.finalHolds > 0 && (
            <p className="notice">
              {data.finalHolds} final-outcome customers still have holds. Review
              and settle or release their assignments.
            </p>
          )}
          <h3>Unlisted customers · separate scenario estimate</h3>
          <p>
            Upper-bound future reach: {data.unlistedForecast.reachableCustomers}
            . Expected subscriptions:{" "}
            {Number(data.unlistedForecast.expectedSubscriptions).toFixed(4)}.
            Retries and released customers compete for these slots.
          </p>
          <ul>
            {data.assumptions.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
