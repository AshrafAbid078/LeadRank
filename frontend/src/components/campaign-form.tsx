"use client";

import { useRef, useState } from "react";
import type { FormEvent } from "react";
import { useRouter } from "next/navigation";

import { mutate } from "@/lib/api";
import { moneyInput, toMinor } from "@/lib/adapters";
import type { Campaign, CampaignWire } from "@/lib/adapters";

export default function CampaignForm({ initial }: { initial?: Campaign }) {
  const router = useRouter();
  const [message, setMessage] = useState("");
  const [pending, setPending] = useState(false);
  const submission = useRef<{ signature: string; key: string } | null>(null);
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setMessage("");
    setPending(true);
    try {
      const body = {
        name: form.get("name"),
        budget_minor: toMinor(form.get("budget")),
        cost_per_call_minor: toMinor(form.get("cost")),
        daily_capacity: Number(form.get("capacity")),
        start_date: form.get("start"),
        duration_days: Number(form.get("days")),
        time_zone: form.get("zone"),
        value_per_subscription_minor: toMinor(form.get("value")),
        charge_failed_calls: form.get("charge") === "on",
        retry_interval_days: Number(form.get("retry")),
        max_attempts: Number(form.get("attempts")),
      };
      const signature = JSON.stringify(body);
      if (submission.current?.signature !== signature)
        submission.current = { signature, key: crypto.randomUUID() };
      const result = await mutate<CampaignWire>(
        initial ? "/campaigns/" + initial.id : "/campaigns",
        body,
        initial ? "PATCH" : "POST",
        initial?.revision,
        submission.current.key,
      );
      router.push("/campaigns/" + result.id);
      router.refresh();
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Could not save this campaign.",
      );
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={save} className="panel campaign-form">
      <p className="muted">
        Money is in BDT. Financial forecasts are scenario estimates. Calling
        starts with a later activation step.
      </p>
      {initial?.importPreview && (
        <p className="notice">
          Saving settings discards the current unaccepted import preview.
        </p>
      )}
      <label>
        Campaign name
        <input
          name="name"
          required
          maxLength={120}
          defaultValue={initial?.name ?? ""}
        />
      </label>
      <div className="form-grid">
        <label>
          Total budget (BDT)
          <input
            name="budget"
            inputMode="decimal"
            required
            defaultValue={initial ? moneyInput(initial.budgetMinor) : "1000.00"}
          />
        </label>
        <label>
          Cost per call (BDT)
          <input
            name="cost"
            inputMode="decimal"
            required
            defaultValue={
              initial ? moneyInput(initial.costPerCallMinor) : "20.00"
            }
          />
        </label>
        <label>
          Daily capacity
          <input
            name="capacity"
            type="number"
            min="1"
            max="2147483647"
            step="1"
            required
            defaultValue={initial?.dailyCapacity ?? 50}
          />
        </label>
        <label>
          Start date
          <input
            name="start"
            type="date"
            required
            defaultValue={
              initial?.startDate ??
              new Intl.DateTimeFormat("en-CA", {
                timeZone: "Asia/Dhaka",
              }).format(new Date())
            }
          />
        </label>
        <label>
          Duration (calendar days)
          <input
            name="days"
            type="number"
            min="1"
            max="2147483647"
            step="1"
            required
            defaultValue={initial?.durationDays ?? 7}
          />
        </label>
        <label>
          Time zone
          <input
            name="zone"
            required
            defaultValue={initial?.timeZone ?? "Asia/Dhaka"}
          />
        </label>
        <label>
          Value per subscription (BDT)
          <input
            name="value"
            inputMode="decimal"
            required
            defaultValue={
              initial ? moneyInput(initial.valuePerSubscriptionMinor) : "500.00"
            }
          />
        </label>
        <label>
          Retry interval (days)
          <input
            name="retry"
            type="number"
            min="1"
            max="2147483647"
            step="1"
            required
            defaultValue={initial?.retryIntervalDays ?? 2}
          />
        </label>
        <label>
          Maximum total attempts
          <input
            name="attempts"
            type="number"
            min="1"
            max="2147483647"
            step="1"
            required
            defaultValue={initial?.maxAttempts ?? 3}
          />
        </label>
      </div>
      <label className="checkbox">
        <input
          name="charge"
          type="checkbox"
          defaultChecked={initial?.chargeFailedCalls ?? true}
        />{" "}
        Charge failed calls
      </label>
      <p role="status">{message}</p>
      <button className="primary" disabled={pending}>
        {pending ? "Saving…" : initial ? "Save settings" : "Create campaign"}
      </button>
    </form>
  );
}
