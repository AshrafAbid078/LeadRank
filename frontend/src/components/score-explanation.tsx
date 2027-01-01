"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { leadFromWire, type LeadWire } from "@/lib/adapters";

export default function ScoreExplanation({
  campaignId,
  leadId,
}: {
  campaignId: string;
  leadId: string;
}) {
  const [lead, setLead] = useState<ReturnType<typeof leadFromWire> | null>(
    null,
  );
  const [message, setMessage] = useState("Loading lead…");
  const [reload, setReload] = useState(0);
  useEffect(() => {
    let live = true;
    api<LeadWire>("/campaigns/" + campaignId + "/leads/" + leadId)
      .then((row) => {
        if (live) {
          setLead(leadFromWire(row));
          setMessage("");
        }
      })
      .catch((error) => {
        if (live) setMessage(error.message);
      });
    return () => {
      live = false;
    };
  }, [campaignId, leadId, reload]);
  const e = lead?.explanation;
  const maximum = Math.max(
    1,
    ...(e?.contributions.map(([, v]) => Math.abs(v)) ?? []),
  );
  return (
    <main>
      <Link href={"/campaigns/" + campaignId + "/ranking"}>
        Back to ranking
      </Link>
      <h1>Lead detail</h1>
      <p role="status">{message}</p>
      <button className="secondary" onClick={() => setReload(reload + 1)}>
        Reload lead
      </button>
      {lead && (
        <>
          <div className="page-heading">
            <h2>{lead.customerId}</h2>
            <span className="badge">Rank {lead.rank}</span>
          </div>
          <div className="card-grid">
            <section className="panel">
              <h2>Calibrated propensity</h2>
              <p className="stat">{(lead.probability * 100).toFixed(2)}%</p>
              <p>Subscription estimate, not a guarantee or a causal effect.</p>
              <p>Model: {lead.modelVersion}</p>
              <p>Raw score: {lead.rawScore.toFixed(6)} log-odds</p>
            </section>
            <section className="panel">
              <h2>Calling status</h2>
              <p>Effective attempts used: {lead.usedAttempts}</p>
              <p>
                {lead.terminal
                  ? "A final outcome blocks further assignments."
                  : "No final outcome recorded."}
              </p>
              {lead.historyWarning && (
                <p className="notice">
                  History warning: review historical corrections and later
                  assignments.
                </p>
              )}
              <Link href={"/campaigns/" + campaignId + "/outcomes"}>
                Review outcomes
              </Link>
            </section>
          </div>
          <section className="panel">
            <h2>Individual score explanation</h2>
            {!e?.available ? (
              <p className="notice">{e?.reason}</p>
            ) : (
              <>
                <p>{e.interpretation}</p>
                <p>
                  Class: Subscribed · Model: {e.modelVersion} · Scale: raw
                  log-odds
                </p>
                <p>
                  Frozen background baseline:{" "}
                  <strong>{e.baseValue?.toFixed(6)}</strong> + feature
                  influences = <strong>{e.rawScore?.toFixed(6)}</strong>
                </p>
                <div
                  className="table-scroll"
                  role="region"
                  aria-label="Feature influences"
                  tabIndex={0}
                >
                  <table>
                    <caption>
                      Grouped additive SHAP influences; positive raises the raw
                      score.
                    </caption>
                    <thead>
                      <tr>
                        <th>Feature</th>
                        <th>Input</th>
                        <th>Influence (raw log-odds)</th>
                        <th>Magnitude</th>
                      </tr>
                    </thead>
                    <tbody>
                      {e.contributions.map(([field, value]) => (
                        <tr key={field}>
                          <th scope="row">{field}</th>
                          <td>{String(lead.features[field] ?? "Missing")}</td>
                          <td>
                            {value >= 0 ? "+" : ""}
                            {value.toFixed(6)}
                          </td>
                          <td>
                            <span
                              className="influence-track"
                              aria-hidden="true"
                            >
                              <span
                                style={{
                                  width:
                                    (Math.abs(value) / maximum) * 100 + "%",
                                }}
                              />
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </section>
        </>
      )}
    </main>
  );
}
