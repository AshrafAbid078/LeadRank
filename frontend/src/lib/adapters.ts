export type Counts = {
  total: number;
  eligible: number;
  duplicate: number;
  invalid: number;
  restricted: number;
};

export type RatesWire = {
  subscribed: number;
  not_subscribed: number;
  final_customers: number;
  listed_customers: number;
  coverage: number | null;
  observed_conversion: number | null;
  coverage_reason: string | null;
  conversion_reason: string | null;
};
export function ratesFromWire(row: RatesWire) {
  return {
    subscribed: row.subscribed,
    notSubscribed: row.not_subscribed,
    finalCustomers: row.final_customers,
    listedCustomers: row.listed_customers,
    coverage: row.coverage,
    conversion: row.observed_conversion,
    coverageReason: row.coverage_reason,
    conversionReason: row.conversion_reason,
  };
}
export type BalancesWire = {
  budget_minor: string;
  reserved_minor: string;
  spent_minor: string;
  remaining_minor: string;
};
export function balancesFromWire(row: BalancesWire) {
  return {
    budget: row.budget_minor,
    reserved: row.reserved_minor,
    spent: row.spent_minor,
    remaining: row.remaining_minor,
  };
}
export type DashboardWire = {
  as_of: string;
  demo: boolean;
  cohort: string;
  campaigns: number;
  states: { state: string; count: number }[];
  balances: BalancesWire;
  rates: RatesWire;
  conflicting_final_customers: number;
  held_customers: number;
  recent_campaigns: {
    id: string;
    name: string;
    state: string;
    model_version: string | null;
    updated_at: string;
  }[];
};
export function dashboardFromWire(row: DashboardWire) {
  return {
    asOf: row.as_of,
    demo: row.demo,
    cohort: row.cohort,
    campaigns: row.campaigns,
    states: row.states,
    balances: balancesFromWire(row.balances),
    rates: ratesFromWire(row.rates),
    conflicts: row.conflicting_final_customers,
    heldCustomers: row.held_customers,
    recent: row.recent_campaigns.map((item) => ({
      id: item.id,
      name: item.name,
      state: item.state,
      modelVersion: item.model_version,
      updatedAt: item.updated_at,
    })),
  };
}
export type QualityWire = {
  available: boolean;
  reason?: string;
  rows_examined?: number;
  missing?: number;
  unknown?: number;
  unseen?: number;
  missing_rate?: number;
  unknown_rate?: number;
  missing_change?: number;
  unknown_change?: number;
  review_suggested?: boolean | null;
};
export type DriftWire = {
  field: string;
  edges: number[] | null;
  current_total: number;
  reference_total: number;
  total_variation: number | null;
  review_suggested: boolean | null;
  context: string;
  input_quality?: QualityWire;
  bins: {
    label: string;
    current_count: number;
    reference_count: number;
    current_share: number | null;
    reference_share: number | null;
  }[];
};
export function driftFromWire(row: DriftWire) {
  return {
    field: row.field,
    edges: row.edges,
    currentTotal: row.current_total,
    referenceTotal: row.reference_total,
    totalVariation: row.total_variation,
    reviewSuggested: row.review_suggested,
    context: row.context,
    quality: row.input_quality
      ? {
          available: row.input_quality.available,
          reason: row.input_quality.reason,
          rowsExamined: row.input_quality.rows_examined,
          missing: row.input_quality.missing,
          unknown: row.input_quality.unknown,
          unseen: row.input_quality.unseen,
          missingRate: row.input_quality.missing_rate,
          unknownRate: row.input_quality.unknown_rate,
          missingChange: row.input_quality.missing_change,
          unknownChange: row.input_quality.unknown_change,
          reviewSuggested: row.input_quality.review_suggested,
        }
      : null,
    bins: row.bins.map((item) => ({
      label: item.label,
      currentCount: item.current_count,
      referenceCount: item.reference_count,
      currentShare: item.current_share,
      referenceShare: item.reference_share,
    })),
  };
}
export type ReportWire = {
  report_id?: string;
  report_schema: string;
  as_of: string;
  campaign_id: string;
  campaign_revision: number;
  model_version: string;
  campaign_state: string;
  cohort: string;
  balances: BalancesWire;
  population: EstimatesWire;
  rates: RatesWire;
  forecast: {
    inputs: ScenarioInputWire;
    results: ScenarioResultWire;
    assumptions: string[];
  };
  import_counts: Counts | null;
  monitoring: {
    model_version: string;
    sample_size: number;
    reference_digest: string | null;
    available: boolean;
    reason?: string;
    measured_at: string;
    triage_note: string;
    features: DriftWire[];
    prediction: DriftWire | null;
  };
  interpretation: string[];
};
export function reportFromWire(row: ReportWire) {
  return {
    id: row.report_id ?? null,
    schema: row.report_schema,
    asOf: row.as_of,
    campaignId: row.campaign_id,
    revision: row.campaign_revision,
    modelVersion: row.model_version,
    state: row.campaign_state,
    cohort: row.cohort,
    balances: balancesFromWire(row.balances),
    population: estimatesFromWire(row.population),
    rates: ratesFromWire(row.rates),
    forecast: {
      inputs: scenarioInputsFromWire(row.forecast.inputs),
      results: scenarioResultFromWire(row.forecast.results),
      assumptions: row.forecast.assumptions,
    },
    importCounts: row.import_counts,
    monitoring: {
      modelVersion: row.monitoring.model_version,
      sampleSize: row.monitoring.sample_size,
      referenceDigest: row.monitoring.reference_digest,
      available: row.monitoring.available,
      reason: row.monitoring.reason,
      measuredAt: row.monitoring.measured_at,
      triageNote: row.monitoring.triage_note,
      features: row.monitoring.features.map(driftFromWire),
      prediction: row.monitoring.prediction
        ? driftFromWire(row.monitoring.prediction)
        : null,
    },
    interpretation: row.interpretation,
  };
}
export type Report = ReturnType<typeof reportFromWire>;
export type ReportListWire = {
  items: { id: string; created_at: string; model_version: string }[];
  next_after: string | null;
};
export function reportListFromWire(row: ReportListWire) {
  return {
    items: row.items.map((item) => ({
      id: item.id,
      createdAt: item.created_at,
      modelVersion: item.model_version,
    })),
    nextAfter: row.next_after,
  };
}
export type ModelOverviewWire = {
  model_version: string;
  fields: string[];
  documents: string[];
  limitations: string[];
  global_shap: {
    available: boolean;
    reason?: string;
    data?: {
      units: string;
      rows: number;
      background_rows: number;
      method: string;
      mean_absolute_shap: Record<string, number>;
      synthetic?: boolean;
    };
  };
  evaluation: { available: boolean; reason?: string; data?: unknown };
};

function asRecord(value: unknown): Record<string, unknown> | undefined {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : undefined;
}

function publishedRankingSummary(data: unknown, version: string) {
  const evidence = asRecord(data);
  if (evidence?.version !== version || evidence.synthetic === true) return null;
  const model = asRecord(asRecord(evidence.models)?.frozen_model);
  const summary = asRecord(model?.primary_summary);
  const baseline = asRecord(evidence.random_permutations)?.expected_macro;
  const toRate = (value: unknown) =>
    typeof value === "number" && value >= 0 && value <= 1 ? value : null;
  const mean = toRate(summary?.mean);
  const min = toRate(summary?.min);
  const max = toRate(summary?.max);
  const random = toRate(baseline);
  const groups = summary?.groups;
  if (
    mean === null ||
    min === null ||
    max === null ||
    random === null ||
    typeof groups !== "number" ||
    !Number.isInteger(groups) ||
    groups <= 0 ||
    min > mean ||
    mean > max
  )
    return null;
  return { mean, min, max, random, groups };
}

export function modelOverviewFromWire(row: ModelOverviewWire) {
  const global = row.global_shap;
  return {
    modelVersion: row.model_version,
    fields: row.fields,
    documents: row.documents,
    limitations: row.limitations,
    globalShap: {
      available: global.available,
      reason: global.reason,
      units: global.data?.units,
      rows: global.data?.rows,
      backgroundRows: global.data?.background_rows,
      method: global.data?.method,
      synthetic: global.data?.synthetic ?? false,
      items: Object.entries(global.data?.mean_absolute_shap ?? {})
        .map(([label, value]) => ({ label, value }))
        .sort((a, b) => b.value - a.value),
    },
    evaluation: row.evaluation,
    rankingSummary: row.evaluation.available
      ? publishedRankingSummary(row.evaluation.data, row.model_version)
      : null,
    syntheticEvidence: asRecord(row.evaluation.data)?.synthetic === true,
  };
}
export type DocumentWire = {
  model_version: string;
  document: string;
  sha256: string;
  content: string;
};
export function documentFromWire(row: DocumentWire) {
  return {
    modelVersion: row.model_version,
    document: row.document,
    digest: row.sha256,
    content: row.content,
  };
}

export type EstimatesWire = {
  as_of: string;
  campaign_state: string;
  model_version: string;
  eligible_customers: number;
  ever_listed_customers: number;
  observed_subscriptions: number;
  observed_negative_customers: number;
  pending_customers: number;
  released_uncontacted_customers: number;
  unlisted_customers: number;
  exhausted_or_blocked_unlabeled_customers: number;
  conflicting_final_customers: number;
  final_customers_with_holds: number;
  expected_pending_subscriptions: string;
  unlisted_forecast: ScenarioResultWire;
  assumptions: string[];
};
export function estimatesFromWire(row: EstimatesWire) {
  return {
    asOf: row.as_of,
    state: row.campaign_state,
    modelVersion: row.model_version,
    conflicts: row.conflicting_final_customers,
    finalHolds: row.final_customers_with_holds,
    expectedPendingSubscriptions: row.expected_pending_subscriptions,
    unlistedForecast: scenarioResultFromWire(row.unlisted_forecast),
    assumptions: row.assumptions,
    populations: [
      ["Eligible unique customers", row.eligible_customers],
      ["Ever listed unique customers", row.ever_listed_customers],
      ["Observed subscriptions", row.observed_subscriptions],
      ["Observed negative customers", row.observed_negative_customers],
      ["Pending unique customers", row.pending_customers],
      ["Released uncontacted customers", row.released_uncontacted_customers],
      ["Unlisted customers", row.unlisted_customers],
      [
        "Exhausted or blocked unlabeled customers",
        row.exhausted_or_blocked_unlabeled_customers,
      ],
    ] as [string, number][],
  };
}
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
  local_date?: string;
  completion_reason?: string | null;
  completed_at?: string | null;
  activated_at?: string | null;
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
    localDate: wire.local_date ?? wire.start_date,
    completionReason: wire.completion_reason ?? null,
    completedAt: wire.completed_at ?? null,
    activatedAt: wire.activated_at ?? null,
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

export function money(minor: number | string | bigint): string {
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

export type ScenarioInputWire = {
  budget_minor: number;
  cost_per_call_minor: number;
  daily_capacity: number;
  duration_days: number;
  value_per_subscription_minor: number;
};
export type ScenarioResultWire = {
  eligible_customers: number;
  reachable_customers: number;
  expected_subscriptions: string;
  calling_cost_minor: string;
  gross_value_minor: string;
  net_value_minor: string;
  unused_budget_minor: string;
};
export type ScenarioWire = {
  id: string;
  campaign_id: string | null;
  name: string;
  created_at: string;
  model_version: string;
  ranking_revision: number;
  inputs: ScenarioInputWire;
  results: ScenarioResultWire;
};
export type ComparisonWire = {
  as_of: string;
  model_version: string;
  ranking_revision: number;
  assumptions: string[];
  items: { inputs: ScenarioInputWire; results: ScenarioResultWire }[];
};
export function scenarioResultFromWire(row: ScenarioResultWire) {
  return {
    eligibleCustomers: row.eligible_customers,
    reachableCustomers: row.reachable_customers,
    expectedSubscriptions: row.expected_subscriptions,
    callingCostMinor: row.calling_cost_minor,
    grossValueMinor: row.gross_value_minor,
    netValueMinor: row.net_value_minor,
    unusedBudgetMinor: row.unused_budget_minor,
  };
}
export function scenarioInputsFromWire(row: ScenarioInputWire) {
  return {
    budget: moneyInput(row.budget_minor),
    cost: moneyInput(row.cost_per_call_minor),
    capacity: String(row.daily_capacity),
    days: String(row.duration_days),
    value: moneyInput(row.value_per_subscription_minor),
  };
}
export type ScenarioForm = ReturnType<typeof scenarioInputsFromWire>;
export function scenarioInputsToWire(form: ScenarioForm): ScenarioInputWire {
  return {
    budget_minor: toMinor(form.budget),
    cost_per_call_minor: toMinor(form.cost),
    daily_capacity: Number(form.capacity),
    duration_days: Number(form.days),
    value_per_subscription_minor: toMinor(form.value),
  };
}
export function comparisonFromWire(row: ComparisonWire) {
  return {
    asOf: row.as_of,
    modelVersion: row.model_version,
    rankingRevision: row.ranking_revision,
    assumptions: row.assumptions,
    items: row.items.map((item) => ({
      form: scenarioInputsFromWire(item.inputs),
      result: scenarioResultFromWire(item.results),
    })),
  };
}
export function scenarioFromWire(row: ScenarioWire) {
  return {
    id: row.id,
    campaignId: row.campaign_id,
    name: row.name,
    createdAt: row.created_at,
    modelVersion: row.model_version,
    rankingRevision: row.ranking_revision,
    form: scenarioInputsFromWire(row.inputs),
    result: scenarioResultFromWire(row.results),
  };
}
export type Scenario = ReturnType<typeof scenarioFromWire>;
export type ExplanationWire = {
  available: boolean;
  model_version: string;
  reason?: string;
  base_value?: number;
  raw_score?: number;
  contributions?: Record<string, number>;
  units?: string;
  interpretation?: string;
};
export type LeadWire = RankingWire & {
  features: Record<string, string | number | null>;
  used_attempts: number | null;
  terminal: boolean | null;
  history_warning: boolean | null;
  explanation: ExplanationWire;
};
export function leadFromWire(row: LeadWire) {
  const e = row.explanation;
  return {
    ...rankingFromWire(row),
    features: row.features,
    usedAttempts: row.used_attempts ?? 0,
    terminal: row.terminal ?? false,
    historyWarning: row.history_warning ?? false,
    explanation: {
      available: e.available,
      modelVersion: e.model_version,
      reason: e.reason,
      baseValue: e.base_value,
      rawScore: e.raw_score,
      contributions: Object.entries(e.contributions ?? {}).sort(
        (a, b) => Math.abs(b[1]) - Math.abs(a[1]),
      ),
      units: e.units,
      interpretation: e.interpretation,
    },
  };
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

export type OutcomeCode =
  | "subscribed"
  | "not_subscribed"
  | "no_response"
  | "call_failed"
  | "not_contacted";
export type AttemptWire = {
  id: string;
  customer_id: string;
  listed_on: string;
  attempt_sequence: number;
  revision: number;
  slot: number;
  status: "pending" | "settled";
  outcome: OutcomeCode | null;
  occurred_on: string | null;
  charge_minor: number;
  rank: number;
  used_attempts: number;
  terminal: boolean;
  history_warning: boolean;
};
export function attemptFromWire(row: AttemptWire) {
  return {
    id: row.id,
    customerId: row.customer_id,
    listedOn: row.listed_on,
    sequence: row.attempt_sequence,
    slot: row.slot,
    revision: row.revision,
    status: row.status,
    outcome: row.outcome,
    occurredOn: row.occurred_on,
    chargeMinor: row.charge_minor,
    rank: row.rank,
    usedAttempts: row.used_attempts,
    terminal: row.terminal,
    historyWarning: row.history_warning,
  };
}
export type Attempt = ReturnType<typeof attemptFromWire>;
export type DailyWire = {
  campaign: CampaignWire;
  list: {
    id: string;
    local_date: string;
    total: number;
    pending: number;
  } | null;
  items: AttemptWire[];
  server_date: string;
  next_due: string | null;
  reason: string | null;
  next_cursor: string | null;
};
export function dailyFromWire(wire: DailyWire) {
  return {
    campaign: campaignFromWire(wire.campaign),
    list: wire.list
      ? {
          id: wire.list.id,
          localDate: wire.list.local_date,
          total: wire.list.total,
          pending: wire.list.pending,
        }
      : null,
    items: wire.items.map(attemptFromWire),
    serverDate: wire.server_date,
    nextDue: wire.next_due,
    reason: wire.reason,
    nextCursor: wire.next_cursor,
  };
}
export type Daily = ReturnType<typeof dailyFromWire>;
export type LedgerWire = {
  campaign: CampaignWire;
  reconciled: boolean;
  ledger_reserved_minor: number;
  ledger_spent_minor: number;
  pending_holds_minor: number;
  next_cursor: string | null;
  items: {
    id: number;
    attempt_id: string;
    revision: number;
    kind: string;
    reserved_delta_minor: number;
    spent_delta_minor: number;
    created_at: string;
  }[];
};
export function ledgerFromWire(wire: LedgerWire) {
  return {
    reconciled: wire.reconciled,
    nextCursor: wire.next_cursor,
    items: wire.items.map((row) => ({
      id: row.id,
      attemptId: row.attempt_id,
      revision: row.revision,
      kind: row.kind,
      reservedDelta: row.reserved_delta_minor,
      spentDelta: row.spent_delta_minor,
      createdAt: row.created_at,
    })),
  };
}
export type Ledger = ReturnType<typeof ledgerFromWire>;
export type BulkWire = {
  id: string;
  counts: {
    total: number;
    accepted: number;
    unchanged: number;
    rejected: number;
    pending: number;
  };
  next_pending_record: number | null;
  complete: boolean;
  next_cursor: string | null;
  items: {
    record_number: number;
    status: string;
    result: {
      code?: string;
      detail?: string;
      revision?: number;
      charge_minor?: number;
    } | null;
  }[];
};
export function bulkFromWire(wire: BulkWire) {
  return {
    id: wire.id,
    counts: wire.counts,
    nextPendingRecord: wire.next_pending_record,
    complete: wire.complete,
    nextCursor: wire.next_cursor,
    items: wire.items.map((row) => ({
      recordNumber: row.record_number,
      status: row.status,
      code: row.result?.code,
      detail: row.result?.detail,
      revision: row.result?.revision,
      chargeMinor: row.result?.charge_minor,
    })),
  };
}
export type Bulk = ReturnType<typeof bulkFromWire>;
export type HistoryWire = {
  items: {
    revision: number;
    outcome: string;
    occurred_on: string;
    charge_minor: number;
    changed_at: string;
  }[];
  next_revision: number | null;
};
export function historyFromWire(wire: HistoryWire) {
  return {
    nextRevision: wire.next_revision,
    items: wire.items.map((row) => ({
      revision: row.revision,
      outcome: row.outcome,
      occurredOn: row.occurred_on,
      chargeMinor: row.charge_minor,
      changedAt: row.changed_at,
    })),
  };
}
