"use client";
import { money, type Report } from "@/lib/adapters";
import Chart from "@/components/chart";
export function RateCards({ rates }: { rates: Report["rates"] }) {
  return (
    <div className="card-grid">
      <section className="panel">
        <h2>Observed conversion</h2>
        <p className="stat">
          {rates.conversion === null
            ? "No final outcomes"
            : (rates.conversion * 100).toFixed(2) + "%"}
        </p>
        <p>
          {rates.subscribed} subscribed / {rates.finalCustomers} final customers
        </p>
        <p>
          {rates.notSubscribed} not subscribed. No-response and failed calls are
          not negative labels.
        </p>
      </section>
      <section className="panel">
        <h2>Outcome coverage</h2>
        <p className="stat">
          {rates.coverage === null
            ? "No listed customers"
            : (rates.coverage * 100).toFixed(2) + "%"}
        </p>
        <p>
          {rates.finalCustomers} final / {rates.listedCustomers} distinct listed
          customers
        </p>
        <p className="muted">
          Coverage shows how much of the list has a final answer.
        </p>
      </section>
    </div>
  );
}
export default function ReportView({ report }: { report: Report }) {
  const drift = [
    ...report.monitoring.features,
    ...(report.monitoring.prediction ? [report.monitoring.prediction] : []),
  ];
  return (
    <section aria-label="Report snapshot">
      <h2>
        {report.id ? "Pinned report snapshot" : "Live campaign analytics"}
      </h2>
      <p>
        As of {new Date(report.asOf).toLocaleString()} · Model:{" "}
        {report.modelVersion} · Revision: {report.revision} · {report.state}
      </p>
      {report.id && <p>Report ID: {report.id}</p>}
      <p>{report.cohort}</p>
      <RateCards rates={report.rates} />
      <section className="panel">
        <h2>Actual budget ledger</h2>
        <dl className="scenario-totals">
          {Object.entries(report.balances).map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{money(value)}</dd>
            </div>
          ))}
        </dl>
      </section>
      <section className="panel">
        <h2>Unique customer populations</h2>
        <dl className="scenario-totals">
          {report.population.populations.map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
          <div>
            <dt>Expected pending subscriptions · scenario estimate</dt>
            <dd>
              {Number(report.population.expectedPendingSubscriptions).toFixed(
                4,
              )}
            </dd>
          </div>
        </dl>
        {report.population.conflicts > 0 && (
          <p className="notice">
            {report.population.conflicts} conflicting final histories. Any
            effective Subscribed counts once; conflicting histories are not
            training labels.
          </p>
        )}
        {report.population.finalHolds > 0 && (
          <p className="notice">
            {report.population.finalHolds} final customers still have holds.
            Review assignments.
          </p>
        )}
      </section>
      <section className="panel">
        <h2>Original-ranking forecast · scenario estimate</h2>
        <p>
          Same inputs and arithmetic as Simulator; actual calling progress does
          not change this planning cohort.
        </p>
        <dl className="scenario-totals">
          {Object.entries(report.forecast.inputs).map(([label, value]) => (
            <div key={label}>
              <dt>
                {
                  (
                    {
                      budget: "Budget (BDT)",
                      cost: "Cost per call (BDT)",
                      capacity: "Daily capacity",
                      days: "Duration (days)",
                      value: "Value per subscription (BDT)",
                    } as Record<string, string>
                  )[label]
                }
              </dt>
              <dd>{value}</dd>
            </div>
          ))}
          {(
            [
              [
                "Reachable unique customers",
                report.forecast.results.reachableCustomers,
              ],
              [
                "Expected subscriptions",
                Number(report.forecast.results.expectedSubscriptions).toFixed(
                  4,
                ),
              ],
              ["Calling cost", money(report.forecast.results.callingCostMinor)],
              ["Gross value", money(report.forecast.results.grossValueMinor)],
              ["Net value", money(report.forecast.results.netValueMinor)],
              [
                "Unused budget",
                money(report.forecast.results.unusedBudgetMinor),
              ],
            ] as const
          ).map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
        <ul>
          {report.forecast.assumptions.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      </section>
      <section className="panel">
        <h2>Monitoring · Has the lead mix changed?</h2>
        <p>
          Drift compares the campaign’s inputs and estimates with the reference
          sample. A change is a prompt to review the data, not a direct measure
          of model accuracy.
        </p>
        <p>
          Eligible scored population: {report.monitoring.sampleSize} · Measured{" "}
          {new Date(report.monitoring.measuredAt).toLocaleString()}
        </p>
        <p>
          Reference SHA-256:{" "}
          {report.monitoring.referenceDigest ?? "Unavailable"}
        </p>
        <p>{report.monitoring.triageNote}</p>
        {!report.monitoring.available ? (
          <p className="notice">{report.monitoring.reason}</p>
        ) : (
          drift.map((item) => (
            <details key={item.field}>
              <summary>
                {item.field} · TV{" "}
                {item.totalVariation === null
                  ? "Unavailable"
                  : item.totalVariation.toFixed(4)}
                {item.reviewSuggested ? " · Review suggested" : ""}
              </summary>
              <p>
                {item.context} Current n={item.currentTotal}; reference n=
                {item.referenceTotal}.
              </p>
              {item.edges && (
                <p>
                  Fixed edges: {item.edges.join(", ")}. bin_0 is below the first
                  edge; bin_k uses [edge[k−1], edge[k]); the last bin includes
                  the upper tail. Missing and never-contacted states are
                  separate.
                </p>
              )}
              <Chart
                caption={item.field + " distribution"}
                rows={item.bins.map((bin) => ({
                  label: bin.label,
                  value: bin.currentShare,
                  reference: bin.referenceShare,
                }))}
              />
              <details>
                <summary>Exact bin counts</summary>
                <dl className="scenario-totals">
                  {item.bins.map((bin) => (
                    <div key={bin.label}>
                      <dt>{bin.label}</dt>
                      <dd>
                        {bin.currentCount} current / {bin.referenceCount}{" "}
                        reference
                      </dd>
                    </div>
                  ))}
                </dl>
              </details>
              {item.quality &&
                (item.quality.available ? (
                  <p>
                    Before exclusions: {item.quality.rowsExamined} rows
                    examined; missing {item.quality.missing}, unknown{" "}
                    {item.quality.unknown}, unseen {item.quality.unseen}.
                    Missing change:{" "}
                    {((item.quality.missingChange ?? 0) * 100).toFixed(2)}{" "}
                    percentage points; unknown change:{" "}
                    {((item.quality.unknownChange ?? 0) * 100).toFixed(2)}{" "}
                    percentage points.
                    {item.quality.reviewSuggested
                      ? " Review suggested (unvalidated threshold)."
                      : ""}
                  </p>
                ) : (
                  <p>{item.quality.reason}</p>
                ))}
            </details>
          ))
        )}
      </section>
      <section className="panel">
        <h2>Import reconciliation</h2>
        {report.importCounts ? (
          <dl className="scenario-totals">
            {Object.entries(report.importCounts).map(([label, value]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
        ) : (
          <p>Import aggregates unavailable.</p>
        )}
        <ul>
          {report.interpretation.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      </section>
    </section>
  );
}
