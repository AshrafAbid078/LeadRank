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
      <p className="eyebrow">Frozen evidence</p>
      <h1>Model analytics</h1>
      <p role="status">{message}</p>
      <button className="secondary" onClick={() => setRefresh(refresh + 1)}>
        Reload model evidence
      </button>
      {model && (
        <>
          <h2>{model.modelVersion}</h2>
          <p>Inputs: {model.fields.join(", ")}</p>
          <ul>
            {model.limitations.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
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
                  rows={model.globalShap.items}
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
                <pre className="report-document">{document.content}</pre>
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
