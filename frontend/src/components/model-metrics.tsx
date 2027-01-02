"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import {
  documentFromWire,
  modelOverviewFromWire,
  type DocumentWire,
  type ModelOverviewWire,
} from "@/lib/adapters";
import Chart from "@/components/chart";
import ModelDocument from "@/components/model-document";
import { modelFieldName } from "@/lib/model-labels";
const titles: Record<string, string> = {
  model_card: "Model card",
  data_quality: "Data quality report",
  experiments: "Experiment comparison",
  model_improvement: "Model improvement",
  evaluation: "Published final evaluation",
};
export default function ModelMetrics({ version }: { version?: string }) {
  const [model, setModel] = useState<ReturnType<
      typeof modelOverviewFromWire
    > | null>(null),
    [document, setDocument] = useState<ReturnType<
      typeof documentFromWire
    > | null>(null);
  const [message, setMessage] = useState("Loading model analytics…"),
    [refresh, setRefresh] = useState(0),
    [busy, setBusy] = useState(false);
  useEffect(() => {
    let live = true;
    api<ModelOverviewWire>("/models")
      .then((row) => {
        if (live) {
          if (version && version !== row.model_version) {
            setModel(null);
            setMessage(
              "This model version is unavailable. No newer version was substituted.",
            );
            return;
          }
          setModel(modelOverviewFromWire(row));
          setMessage("");
        }
      })
      .catch((error) => {
        if (live) {
          setModel(null);
          setMessage(error.message);
        }
      });
    return () => {
      live = false;
    };
  }, [version, refresh]);
  async function open(kind: string) {
    if (!model) return;
    setBusy(true);
    setDocument(null);
    try {
      setDocument(
        documentFromWire(
          await api<DocumentWire>(
            "/models/" +
              encodeURIComponent(model.modelVersion) +
              "/documents/" +
              kind,
          ),
        ),
      );
      setMessage("");
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Verified document unavailable.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <main>
      <div className="page-heading">
        <div>
          <p className="eyebrow">Model evidence</p>
          <h1>Model analytics</h1>
          <p className="muted">
            See how the model ranked historical leads, which features influenced
            it and where to be careful.
          </p>
        </div>
        <button className="secondary" onClick={() => setRefresh(refresh + 1)}>
          Reload model evidence
        </button>
      </div>
      <p role="status">{message}</p>
      {model && (
        <>
          <div className="work-columns">
            <section className="panel">
              <p className="eyebrow">
                Published historical evaluation · {model.modelVersion}
              </p>
              <h2>Among the first 100 leads, how many subscribed?</h2>
              {model.rankingSummary ? (
                <>
                  {[
                    ["LeadRank model", model.rankingSummary.mean, false],
                    [
                      "Random selection (expected)",
                      model.rankingSummary.random,
                      true,
                    ],
                  ].map(([label, value, baseline]) => {
                    const rate = Number(value);
                    return (
                      <div className="evidence-meter" key={String(label)}>
                        <div className="factor-caption">
                          <span>{label}</span>
                          <strong>{(rate * 100).toFixed(2)} per 100</strong>
                        </div>
                        <span className="score-meter" aria-hidden="true">
                          <i
                            className={baseline ? "baseline" : undefined}
                            style={{ width: rate * 100 + "%" }}
                          />
                        </span>
                      </div>
                    );
                  })}
                  <p className="muted">
                    Average across {model.rankingSummary.groups} historical
                    groups of 1,000. The model ranged from{" "}
                    {(model.rankingSummary.min * 100).toFixed(0)} to{" "}
                    {(model.rankingSummary.max * 100).toFixed(0)} subscribers
                    per 100.
                  </p>
                </>
              ) : (
                <p>
                  {model.syntheticEvidence
                    ? "Synthetic fixture. Historical accuracy is unavailable for this model."
                    : "The published ranking comparison is unavailable for this version."}
                </p>
              )}
              <details>
                <summary>What do Precision@100 and lift mean?</summary>
                <p>
                  Precision@100 is the share of the top 100 ranked leads that
                  subscribed. Lift compares the ranking result with a baseline.
                  These measures describe historical ranking and do not measure
                  subscriptions caused by calling.
                </p>
              </details>
            </section>
            <aside className="panel context-panel">
              <h2>Where to be careful</h2>
              <ul className="explanation-list">
                {model.limitations.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
              <details>
                <summary>What is calibration?</summary>
                <p>
                  Calibration asks whether estimated chances agree with how
                  often people actually subscribe. It can change as the lead
                  population changes.
                </p>
              </details>
              <details>
                <summary>Model inputs</summary>
                <p>{model.fields.map(modelFieldName).join(", ")}</p>
              </details>
            </aside>
          </div>
          <section className="panel">
            <h2>Global score influences</h2>
            {model.globalShap.available ? (
              <>
                <p>
                  {model.globalShap.method} ·{" "}
                  {model.globalShap.synthetic ? "Synthetic fixture · " : ""}n=
                  {model.globalShap.rows}, background n=
                  {model.globalShap.backgroundRows}. Units: raw log-odds. These
                  influences are not causes or calibrated percentage-point
                  contributions.
                </p>
                <Chart
                  caption="Global mean absolute SHAP"
                  rows={model.globalShap.items.map((item) => ({
                    ...item,
                    label: modelFieldName(item.label),
                  }))}
                  unit="raw log-odds"
                />
              </>
            ) : (
              <p>{model.globalShap.reason}</p>
            )}
          </section>
          <section className="panel">
            <h2>Versioned reports</h2>
            <nav className="toolbar" aria-label="Model documents">
              {model.documents.map((kind) => (
                <button
                  className="secondary"
                  key={kind}
                  disabled={busy}
                  aria-pressed={document?.document === kind}
                  onClick={() => void open(kind)}
                >
                  {titles[kind] ?? kind}
                </button>
              ))}
            </nav>
            {document && (
              <article aria-label="Model document">
                <h3>{titles[document.document]}</h3>
                <p>
                  Model: {document.modelVersion} · SHA-256: {document.digest}
                </p>
                <ModelDocument source={document.content} />
              </article>
            )}
          </section>
          <section className="panel">
            <h2>Published evaluation aggregates</h2>
            <p>
              Read-only evidence from the existing frozen artifact; opening this
              page does not run evaluation or access final labels.
            </p>
            {model.evaluation.available ? (
              <details>
                <summary>Show recorded evaluation metrics</summary>
                <pre className="report-document">
                  {JSON.stringify(model.evaluation.data, null, 2)}
                </pre>
              </details>
            ) : (
              <p>{model.evaluation.reason}</p>
            )}
          </section>
        </>
      )}
    </main>
  );
}
