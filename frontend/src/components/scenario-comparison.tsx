"use client";
import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { api, mutate, session } from "@/lib/api";
import {
  campaignFromWire,
  comparisonFromWire,
  scenarioFromWire,
  scenarioInputsFromWire,
  scenarioInputsToWire,
  money,
  type Campaign,
  type CampaignWire,
  type ComparisonWire,
  type Page,
  type Scenario,
  type ScenarioWire,
  type ScenarioForm,
} from "@/lib/adapters";

const defaults: ScenarioForm = {
  budget: "100.00",
  cost: "20.00",
  capacity: "2",
  days: "2",
  value: "150.00",
};
function Inputs({
  title,
  value,
  onChange,
  disabled,
}: {
  title: string;
  value: ScenarioForm;
  onChange: (v: ScenarioForm) => void;
  disabled: boolean;
}) {
  return (
    <fieldset className="panel" disabled={disabled}>
      <legend>{title}</legend>
      <div className="form-grid">
        {(
          [
            ["budget", "Budget (BDT)"],
            ["cost", "Cost per call (BDT)"],
            ["capacity", "Daily capacity"],
            ["days", "Duration (days)"],
            ["value", "Value per subscription (BDT)"],
          ] as const
        ).map(([key, label]) => (
          <label key={key}>
            {label}
            <input
              required
              type="number"
              min={
                key === "budget" || key === "value"
                  ? "0"
                  : key === "cost"
                    ? "0.01"
                    : "1"
              }
              step={key === "capacity" || key === "days" ? "1" : "0.01"}
              value={value[key]}
              onChange={(e) => onChange({ ...value, [key]: e.target.value })}
            />
          </label>
        ))}
      </div>
    </fieldset>
  );
}
function Result({ result }: { result: Scenario["result"] }) {
  return (
    <dl className="scenario-totals">
      {(
        [
          ["Eligible unique customers", result.eligibleCustomers],
          ["Upper-bound reachable customers", result.reachableCustomers],
          [
            "Expected subscriptions",
            Number(result.expectedSubscriptions).toFixed(4),
          ],
          ["Calling cost", money(result.callingCostMinor)],
          ["Gross value", money(result.grossValueMinor)],
          ["Net value", money(result.netValueMinor)],
          ["Unused budget", money(result.unusedBudgetMinor)],
        ] as const
      ).map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}
export default function ScenarioComparison({
  initialCampaign,
}: {
  initialCampaign: string;
}) {
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [campaign, setCampaign] = useState("");
  const [a, setA] = useState<ScenarioForm>(defaults),
    [b, setB] = useState<ScenarioForm>({ ...defaults, budget: "200.00" });
  const [comparison, setComparison] = useState<ReturnType<
    typeof comparisonFromWire
  > | null>(null);
  const [saved, setSaved] = useState<Scenario[]>([]);
  const [cursor, setCursor] = useState<string | null>(null),
    [campaignCursor, setCampaignCursor] = useState<string | null>(null);
  const [loaded, setLoaded] = useState<Scenario | null>(null);
  const [registered, setRegistered] = useState(false),
    [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("Loading simulator…");
  const saveReceipt = useRef<{ body: string; key: string } | null>(null);
  async function loadSaved(next?: string) {
    const data = await api<Page<ScenarioWire>>(
      "/scenarios" + (next ? "?cursor=" + encodeURIComponent(next) : ""),
    );
    setSaved((old) =>
      next
        ? [...old, ...data.items.map(scenarioFromWire)]
        : data.items.map(scenarioFromWire),
    );
    setCursor(data.next_cursor);
  }
  useEffect(() => {
    let live = true;
    Promise.all([
      session(),
      api<Page<CampaignWire>>("/campaigns?include_archived=true"),
    ])
      .then(async ([user, rows]) => {
        if (!live) return;
        let sourceUnavailable = false;
        if (
          initialCampaign &&
          !rows.items.some((item) => item.id === initialCampaign)
        ) {
          try {
            rows.items.unshift(
              await api<CampaignWire>(
                "/campaigns/" + encodeURIComponent(initialCampaign),
              ),
            );
          } catch {
            sourceUnavailable = true;
          }
          if (!live) return;
        }
        const items = rows.items.map(campaignFromWire);
        setCampaigns(items);
        setCampaignCursor(rows.next_cursor);
        setRegistered(user.role === "registered");
        const selected =
          items.find((item) => item.id === initialCampaign) ??
          (!initialCampaign
            ? items.find((item) => item.modelVersion)
            : undefined);
        if (selected) {
          setCampaign(selected.id);
          setA(
            scenarioInputsFromWire(
              rows.items.find((item) => item.id === selected.id)!,
            ),
          );
        }
        setMessage(
          user.role === "demo"
            ? "Synthetic demo: unsaved comparisons only."
            : sourceUnavailable
              ? "Source campaign unavailable. Saved scenarios remain accessible below."
              : "",
        );
        if (user.role === "registered") await loadSaved();
      })
      .catch((error) => {
        if (live) setMessage(error.message);
      });
    return () => {
      live = false;
    };
  }, [initialCampaign]);
  async function choose(id: string) {
    setCampaign(id);
    setComparison(null);
    setLoaded(null);
    try {
      if (id) {
        const row = await api<CampaignWire>("/campaigns/" + id);
        setA(scenarioInputsFromWire(row));
      }
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Could not load source.",
      );
    }
  }
  async function calculate(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    setComparison(null);
    try {
      const row = await mutate<ComparisonWire>(
        "/campaigns/" + campaign + "/simulate",
        { scenarios: [scenarioInputsToWire(a), scenarioInputsToWire(b)] },
      );
      setComparison(comparisonFromWire(row));
      setMessage("Comparison calculated from one ranking snapshot.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Simulation failed.");
    } finally {
      setBusy(false);
    }
  }
  async function save(event: FormEvent<HTMLFormElement>, index: number) {
    event.preventDefault();
    if (!comparison) return;
    const name = String(new FormData(event.currentTarget).get("name") ?? "");
    setBusy(true);
    try {
      const payload = {
        name,
        inputs: scenarioInputsToWire(comparison.items[index].form),
        model_version: comparison.modelVersion,
        ranking_revision: comparison.rankingRevision,
      };
      const body = JSON.stringify({ campaign, ...payload });
      if (saveReceipt.current?.body !== body)
        saveReceipt.current = { body, key: crypto.randomUUID() };
      await mutate<ScenarioWire>(
        "/campaigns/" + campaign + "/scenarios",
        payload,
        "POST",
        undefined,
        saveReceipt.current.key,
      );
      await loadSaved();
      setMessage(
        "Scenario saved. Its inputs and aggregate results are immutable.",
      );
    } catch (error) {
      setMessage(
        (error instanceof Error ? error.message : "Save failed.") +
          " Refresh saved scenarios before retrying an uncertain save.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function view(id: string) {
    setBusy(true);
    try {
      setLoaded(scenarioFromWire(await api<ScenarioWire>("/scenarios/" + id)));
      setMessage("Saved snapshot loaded.");
    } catch (error) {
      setMessage(
        error instanceof Error ? error.message : "Snapshot unavailable.",
      );
    } finally {
      setBusy(false);
    }
  }
  async function remove(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!loaded) return;
    setBusy(true);
    try {
      await mutate("/scenarios/" + loaded.id, undefined, "DELETE");
      setLoaded(null);
      await loadSaved();
      setMessage("Scenario deleted.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Delete failed.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <main>
      <Link href="/campaigns">Back to campaigns</Link>
      <p className="eyebrow">Planning workspace</p>
      <h1>Scenario simulator</h1>
      <p>
        Compare two plans against the same original ranking. These are scenario
        estimates; retries can reduce reach. Campaign settings and budgets are
        unchanged.
      </p>
      <p role="status">{message}</p>
      <form onSubmit={calculate}>
        <label>
          Source campaign
          <select
            required
            value={campaign}
            onChange={(e) => void choose(e.target.value)}
            disabled={busy}
          >
            <option value="">Choose a scored campaign</option>
            {campaigns
              .filter((item) => item.modelVersion)
              .map((item) => (
                <option key={item.id} value={item.id}>
                  {item.name} · {item.state}
                </option>
              ))}
          </select>
        </label>
        {campaignCursor && (
          <button
            type="button"
            className="secondary"
            onClick={async () => {
              try {
                const row = await api<Page<CampaignWire>>(
                  "/campaigns?include_archived=true&cursor=" +
                    encodeURIComponent(campaignCursor),
                );
                setCampaigns((old) => [
                  ...old,
                  ...row.items.map(campaignFromWire),
                ]);
                setCampaignCursor(row.next_cursor);
              } catch (error) {
                setMessage(
                  error instanceof Error
                    ? error.message
                    : "Could not load campaigns.",
                );
              }
            }}
          >
            More source campaigns
          </button>
        )}
        <div className="card-grid">
          <Inputs
            title="Scenario A"
            disabled={busy}
            value={a}
            onChange={(v) => {
              setA(v);
              setComparison(null);
            }}
          />
          <Inputs
            title="Scenario B"
            disabled={busy}
            value={b}
            onChange={(v) => {
              setB(v);
              setComparison(null);
            }}
          />
        </div>
        <button className="primary" disabled={busy || !campaign}>
          Compare scenarios
        </button>
      </form>
      {comparison && (
        <section aria-label="Scenario comparison">
          <h2>Comparison · scenario estimates</h2>
          <p>
            Model: {comparison.modelVersion} · Source revision:{" "}
            {comparison.rankingRevision}
            {" · As of "}
            {new Date(comparison.asOf).toLocaleString()}
          </p>
          <ul>
            {comparison.assumptions.map((text) => (
              <li key={text}>{text}</li>
            ))}
          </ul>
          <div className="card-grid">
            {comparison.items.map((item, index) => (
              <article className="panel" key={index}>
                <h3>Scenario {index === 0 ? "A" : "B"}</h3>
                <Result result={item.result} />
                {registered && (
                  <form onSubmit={(event) => void save(event, index)}>
                    <label>
                      Scenario {index === 0 ? "A" : "B"} name
                      <input
                        name="name"
                        required
                        maxLength={120}
                        defaultValue={"Plan " + (index === 0 ? "A" : "B")}
                      />
                    </label>
                    <button className="secondary" disabled={busy}>
                      Save scenario {index === 0 ? "A" : "B"}
                    </button>
                  </form>
                )}
              </article>
            ))}
          </div>
        </section>
      )}
      {registered && (
        <section className="panel">
          <h2>Saved scenarios</h2>
          <button
            className="secondary"
            disabled={busy}
            onClick={() =>
              void loadSaved().catch((error) => setMessage(error.message))
            }
          >
            Refresh saved scenarios
          </button>
          {saved.length === 0 ? (
            <p>No saved scenarios yet.</p>
          ) : (
            <ul>
              {saved.map((item) => (
                <li key={item.id}>
                  <button
                    className="secondary"
                    disabled={busy}
                    onClick={() => void view(item.id)}
                  >
                    Load {item.name}
                  </button>{" "}
                  · {item.modelVersion} ·{" "}
                  {new Date(item.createdAt).toLocaleString()}
                </li>
              ))}
            </ul>
          )}
          {cursor && (
            <button
              className="secondary"
              onClick={() =>
                void loadSaved(cursor).catch((error) =>
                  setMessage(error.message),
                )
              }
            >
              More saved scenarios
            </button>
          )}
        </section>
      )}
      {loaded && (
        <section className="panel" aria-label="Saved snapshot">
          <h2>{loaded.name} · saved snapshot</h2>
          <p>
            {new Date(loaded.createdAt).toLocaleString()} · Model:{" "}
            {loaded.modelVersion} · Source revision: {loaded.rankingRevision}
          </p>
          {comparison && comparison.modelVersion !== loaded.modelVersion && (
            <p className="notice">
              Different model versions: this snapshot and the live comparison
              use different models.
            </p>
          )}
          <p>
            Immutable scenario estimate.{" "}
            {loaded.campaignId
              ? "Recalculation requires the source ranking to remain available."
              : "Source campaign removed; these aggregate results remain available."}
          </p>
          <dl className="scenario-totals">
            {Object.entries(loaded.form).map(([key, value]) => (
              <div key={key}>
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
                    )[key]
                  }
                </dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
          <Result result={loaded.result} />
          <form onSubmit={remove}>
            <label className="checkbox">
              <input required type="checkbox" />
              Permanently delete this saved scenario
            </label>
            <button className="danger" disabled={busy}>
              Delete saved scenario
            </button>
          </form>
        </section>
      )}
    </main>
  );
}
