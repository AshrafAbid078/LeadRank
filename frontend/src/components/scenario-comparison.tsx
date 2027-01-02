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
function resultRows(result: Scenario["result"]) {
  return [
    ["Eligible unique customers", result.eligibleCustomers],
    ["Upper-bound reachable customers", result.reachableCustomers],
    ["Expected subscriptions", Number(result.expectedSubscriptions).toFixed(4)],
    ["Calling cost", money(result.callingCostMinor)],
    ["Gross value", money(result.grossValueMinor)],
    ["Net value", money(result.netValueMinor)],
    ["Unused budget", money(result.unusedBudgetMinor)],
  ] as const;
}
function Result({ result }: { result: Scenario["result"] }) {
  return (
    <dl className="scenario-totals">
      {resultRows(result).map(([label, value]) => (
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
  const [demo, setDemo] = useState(false);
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
        setDemo(user.role === "demo");
        const selected =
          items.find((item) => item.id === initialCampaign) ??
          (!initialCampaign
            ? items.find((item) => item.modelVersion)
            : undefined);
        if (selected) {
          setCampaign(selected.id);
          setA(
            user.role === "demo"
              ? defaults
              : scenarioInputsFromWire(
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
    setBusy(true);
    try {
      if (id) {
        const row = await api<CampaignWire>("/campaigns/" + id);
        setA(demo ? defaults : scenarioInputsFromWire(row));
      }
    } catch (error) {
      setCampaign("");
      setMessage(
        error instanceof Error ? error.message : "Could not load source.",
      );
    } finally {
      setBusy(false);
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
  const first = comparison?.items[0];
  const second = comparison?.items[1];
  const capacityLimits = [first, second].every((item) => {
    if (!item) return false;
    const inputs = scenarioInputsToWire(item.form);
    const reach = item.result.reachableCustomers;
    return (
      reach === inputs.daily_capacity * inputs.duration_days &&
      item.result.eligibleCustomers > reach &&
      BigInt(inputs.budget_minor) / BigInt(inputs.cost_per_call_minor) >
        BigInt(reach)
    );
  });
  return (
    <main>
      <Link href="/campaigns">Back to campaigns</Link>
      <p className="eyebrow">
        {demo ? "Synthetic demo · Unsaved comparisons" : "Planning workspace"}
      </p>
      <h1>Scenario simulator</h1>
      <p>
        Compare two plans against the same original ranking. These are scenario
        estimates; retries can reduce reach. Campaign settings and budgets are
        unchanged.
      </p>
      <p role="status">{message}</p>
      <form onSubmit={calculate} className="panel simulator-inputs">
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
        <div className="actions">
          <button className="primary" disabled={busy || !campaign}>
            Compare scenarios
          </button>
          {demo && (
            <button
              className="secondary"
              type="button"
              disabled={busy || !campaign}
              onClick={() => {
                setA({ ...a, capacity: "3" });
                setB({ ...b, capacity: "3" });
                setComparison(null);
                setMessage(
                  "Both plans now use three calls a day. Compare scenarios to see the new reach.",
                );
              }}
            >
              Try three calls a day
            </button>
          )}
        </div>
      </form>
      {comparison && first && second && (
        <section
          aria-label="Scenario comparison"
          className="panel comparison-results"
        >
          <div className="notice">
            <p className="eyebrow">Scenario estimates</p>
            <h2>
              {first.result.reachableCustomers ===
              second.result.reachableCustomers
                ? "Both plans reach up to " + first.result.reachableCustomers
                : "Plan A reaches up to " +
                  first.result.reachableCustomers +
                  " · Plan B up to " +
                  second.result.reachableCustomers}
            </h2>
            <p>
              {capacityLimits
                ? "Available call slots limit both plans. Increasing the budget alone won’t add a slot."
                : "These figures show the maximum number of unique leads you can reach with one call each. Retries can use some slots."}
            </p>
          </div>
          <div
            className="table-scroll"
            role="region"
            tabIndex={0}
            aria-label="Side-by-side scenario estimates"
          >
            <table>
              <caption className="sr-only">Plan A and Plan B results</caption>
              <thead>
                <tr>
                  <th scope="col">Metric</th>
                  <th scope="col">Plan A</th>
                  <th scope="col">Plan B</th>
                </tr>
              </thead>
              <tbody>
                {resultRows(first.result).map(([label, value], index) => (
                  <tr
                    key={label}
                    className={index === 1 ? "top-rank" : undefined}
                  >
                    <th scope="row">{label}</th>
                    <td>{value}</td>
                    <td>{resultRows(second.result)[index][1]}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted">
            Expected subscriptions are an average estimate from the model. A
            campaign can finish with a different whole number.
          </p>
          <details>
            <summary>Inputs, model version and assumptions</summary>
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
          </details>
          {registered && (
            <div className="card-grid">
              {["A", "B"].map((label, index) => (
                <article className="panel" key={label}>
                  <h3>Scenario {index === 0 ? "A" : "B"}</h3>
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
                </article>
              ))}
            </div>
          )}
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
