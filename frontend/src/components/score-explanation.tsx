"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { leadFromWire, type LeadWire } from "@/lib/adapters";
import { modelFieldName } from "@/lib/model-labels";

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
  const contributions = [...(e?.contributions ?? [])].sort(
    (a, b) => Math.abs(b[1]) - Math.abs(a[1]),
  );
  const maximum = Math.max(
    0.000001,
    ...contributions.map(([, value]) => Math.abs(value)),
  );
  return (
    <main>
      <Link
        className="secondary"
        href={"/campaigns/" + campaignId + "/ranking"}
      >
        Back to ranking
      </Link>
      <div className="page-heading">
        <div>
          <p className="eyebrow">
            {lead ? "Lead detail · Rank " + lead.rank : "Lead detail"}
          </p>
          <h1>{lead?.customerId ?? "Lead detail"}</h1>
          <p className="muted">
            See which inputs raised or lowered this lead’s score.
          </p>
        </div>
        <button className="secondary" onClick={() => setReload(reload + 1)}>
          Reload lead
        </button>
      </div>
      <p role="status">{message}</p>
      {lead && (
        <div className="work-columns">
          <section className="panel">
            <h2>What raised or lowered the score?</h2>
            {!e?.available ? (
              <p className="notice">{e?.reason}</p>
            ) : (
              <>
                <p className="muted">
                  The bars start at zero. Signed values show how far each input
                  moved the raw score.
                </p>
                <div className="actions sign-legend">
                  <span>Lowers score ←</span>
                  <span>→ Raises score</span>
                </div>
                <div role="region" aria-label="Feature influences">
                  {contributions.map(([field, value]) => (
                    <div className="signed-factor" key={field}>
                      <div className="factor-caption">
                        <span>{modelFieldName(field)}</span>
                        <strong>
                          {value >= 0 ? "+" : "−"}
                          {Math.abs(value).toFixed(3)}
                        </strong>
                      </div>
                      <span className="signed-bar" aria-hidden="true">
                        <span>
                          {value < 0 && (
                            <i
                              style={{
                                width: (Math.abs(value) / maximum) * 100 + "%",
                              }}
                            />
                          )}
                        </span>
                        <span>
                          {value >= 0 && (
                            <i
                              style={{ width: (value / maximum) * 100 + "%" }}
                            />
                          )}
                        </span>
                      </span>
                    </div>
                  ))}
                </div>
                <details>
                  <summary>How SHAP works and exact inputs</summary>
                  <p>
                    SHAP splits the difference between the background score and
                    this lead’s raw score across inputs.
                  </p>
                  <p>{e.interpretation}</p>
                  <p>
                    Class: Subscribed · Model: {e.modelVersion} · Scale: raw
                    log-odds
                  </p>
                  <p>
                    Background baseline{" "}
                    <strong>{e.baseValue?.toFixed(6)}</strong> + feature
                    influences = <strong>{e.rawScore?.toFixed(6)}</strong>
                  </p>
                  <div
                    className="table-scroll"
                    role="region"
                    aria-label="Exact SHAP values"
                    tabIndex={0}
                  >
                    <table>
                      <thead>
                        <tr>
                          <th>Feature</th>
                          <th>Input</th>
                          <th>Influence (raw log-odds)</th>
                        </tr>
                      </thead>
                      <tbody>
                        {contributions.map(([field, value]) => (
                          <tr key={field}>
                            <th scope="row">{field}</th>
                            <td>{String(lead.features[field] ?? "Missing")}</td>
                            <td>
                              {value >= 0 ? "+" : ""}
                              {value.toFixed(6)}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </details>
              </>
            )}
          </section>
          <aside>
            <section className="panel context-panel">
              <h2>Estimated chance</h2>
              <p className="score-stat">
                {(lead.probability * 100).toFixed(2)}%
              </p>
              <p>
                Estimated chance of subscribing under past campaign conditions.
                The estimate can be wrong.
              </p>
              <p className="muted">
                Model {lead.modelVersion} · Raw score {lead.rawScore.toFixed(6)}
              </p>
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
                  Review historical corrections and later assignments.
                </p>
              )}
              <div className="actions">
                <Link
                  className="secondary"
                  href={"/campaigns/" + campaignId + "/outcomes"}
                >
                  Review outcomes
                </Link>
                <Link
                  className="primary"
                  href={"/simulator?campaign_id=" + campaignId}
                >
                  Compare plans
                </Link>
              </div>
            </section>
          </aside>
        </div>
      )}
    </main>
  );
}
