export type Counts = {
  total: number;
  eligible: number;
  duplicate: number;
  invalid: number;
  restricted: number;
};
export type PreviewWire = {
  id?: string;
  counts: Counts;
  warnings?: string[];
  accepted: boolean;
  expires_at?: string | null;
  schema_id: string;
};
export type CampaignWire = {
  id: string;
  name: string;
  state: string;
  revision: number;
  demo: boolean;
  budget_minor: number;
  cost_per_call_minor: number;
  daily_capacity: number;
  start_date: string;
  duration_days: number;
  time_zone: string;
  value_per_subscription_minor: number;
  charge_failed_calls: boolean;
  retry_interval_days: number;
  max_attempts: number;
  remaining_minor: number;
  reserved_minor: number;
  spent_minor: number;
  end_date_exclusive: string;
  model_version: string | null;
  import_preview?: PreviewWire | null;
  allowed_actions: string[];
};
export function campaignFromWire(wire: CampaignWire) {
  return {
    id: wire.id,
    name: wire.name,
    state: wire.state,
    revision: wire.revision,
    demo: wire.demo,
    budgetMinor: wire.budget_minor,
    costPerCallMinor: wire.cost_per_call_minor,
    dailyCapacity: wire.daily_capacity,
    startDate: wire.start_date,
    durationDays: wire.duration_days,
    timeZone: wire.time_zone,
    valuePerSubscriptionMinor: wire.value_per_subscription_minor,
    chargeFailedCalls: wire.charge_failed_calls,
    retryIntervalDays: wire.retry_interval_days,
    maxAttempts: wire.max_attempts,
    remainingMinor: wire.remaining_minor,
    reservedMinor: wire.reserved_minor,
    spentMinor: wire.spent_minor,
    endDateExclusive: wire.end_date_exclusive,
    modelVersion: wire.model_version,
    importPreview: wire.import_preview
      ? {
          id: wire.import_preview.id,
          counts: wire.import_preview.counts,
          warnings: wire.import_preview.warnings,
          accepted: wire.import_preview.accepted,
          expiresAt: wire.import_preview.expires_at,
          schemaId: wire.import_preview.schema_id,
        }
      : null,
    allowedActions: wire.allowed_actions,
  };
}
export type Campaign = ReturnType<typeof campaignFromWire>;
export type RankingWire = {
  lead_id: string;
  customer_id: string;
  rank: number;
  raw_score: number;
  probability: number;
  model_version: string;
};
export function rankingFromWire(row: RankingWire) {
  return {
    leadId: row.lead_id,
    customerId: row.customer_id,
    rank: row.rank,
    rawScore: row.raw_score,
    probability: row.probability,
    modelVersion: row.model_version,
  };
}
export type Ranking = ReturnType<typeof rankingFromWire>;
export type Page<T> = { items: T[]; next_cursor: string | null };
export type DiagnosticWire = {
  id: number;
  record_number: number;
  column_name: string;
  code: string;
  hint: string;
};
export function diagnosticFromWire(wire: DiagnosticWire) {
  return {
    id: wire.id,
    recordNumber: wire.record_number,
    columnName: wire.column_name,
    code: wire.code,
    hint: wire.hint,
  };
}
export type Diagnostic = ReturnType<typeof diagnosticFromWire>;

export function money(minor: number): string {
  const amount = BigInt(minor);
  const fraction = (amount < BigInt(0) ? -amount : amount) % BigInt(100);
  const whole = amount / BigInt(100);
  const formatted = new Intl.NumberFormat("en-BD", {
    style: "currency",
    currency: "BDT",
  })
    .formatToParts(whole)
    .map((part) =>
      part.type === "fraction"
        ? fraction.toString().padStart(2, "0")
        : part.value,
    )
    .join("");
  return amount < BigInt(0) && whole === BigInt(0)
    ? "-" + formatted
    : formatted;
}
export function moneyInput(minor: number): string {
  const amount = BigInt(minor);
  return (
    (amount / BigInt(100)).toString() +
    "." +
    (amount % BigInt(100)).toString().padStart(2, "0")
  );
}
export function toMinor(value: FormDataEntryValue | null): number {
  const text = String(value ?? "").trim();
  if (!/^[0-9]+(?:\.[0-9]{1,2})?$/.test(text))
    throw new Error(
      "Use a nonnegative money amount with at most two decimal places.",
    );
  const [whole, fraction = ""] = text.split(".");
  const minor = BigInt(whole) * BigInt(100) + BigInt(fraction.padEnd(2, "0"));
  if (minor > BigInt(Number.MAX_SAFE_INTEGER))
    throw new Error("This money amount is too large.");
  return Number(minor);
}
