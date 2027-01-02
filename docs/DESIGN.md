# LeadRank interface specification

LeadRank uses a charcoal and amber interface to guide a campaign manager from the ranked list to a budget decision. The [application flow](APPLICATION_FLOW.md) describes actions and recovery. The [verification record](TEST_PLAN.md#portfolio-frontend-evidence) covers the implemented screens.

## What a visitor should understand

> **Who should we call first?**
>
> A bank has more people on its list than its team can call. LeadRank puts likely subscribers near the top and helps the team plan calls within its budget.

Start with a decision a first-time visitor can make. Let a manager inspect the work behind it and an engineer check the evidence. Use one sample campaign throughout. The examples use synthetic inputs and scenario estimates.

| Visitor question | Short answer on screen | Optional detail |
|---|---|---|
| Who is first? | “Start with the highest-ranked lead. Select a lead to see why.” | How the model orders the original ranking and resolves ties. Daily lists also account for retries. |
| Does 35% mean this call will work? | “The model estimates a 35% chance of subscribing under past campaign conditions. It can be wrong.” | This rounded illustration makes no claim about the effect of calling. Show the actual returned estimate in the product, including the calibration warning. |
| What can we afford? | “We can plan up to four first calls over two days.” | Show the two limits in the [worked comparison](#one-example-that-explains-the-simulator). |
| What actually happened? | “One of two listed people has a final answer. That person subscribed.” | This is a separate owner-only reporting example. Label the sample and keep observed outcomes separate from estimates. |

## Portfolio walkthrough

The [public home page](images/home.png) pairs the main question and **Explore demo** action with a labelled illustration of three synthetic leads. The preview works independently of the API. A service check appears below the product explanation. On a narrow screen the question and action precede the illustration.

1. **Explore demo** opens a scored sample returned by the API. The browser reuses a first-party demo session. With an existing registered session, the same entry opens Dashboard and preserves the account.
2. Select a ranked lead to inspect the [signed score contributions](images/lead-detail.png). Returning to the same ranking restores the selected row and search.
3. Open **Compare plans** to compare reach and cost on one ranking. [The comparison](images/simulator.png) keeps the original assumptions visible. Demo visitors can run comparisons without saving them.
4. **Model analytics** presents historical results and limitations for the matching version. Demo activity creates no observed outcomes. Daily assignments and pinned reports require an owner account.

### One example that explains the simulator

Use the 20-lead synthetic campaign. In the walkthrough, hold cost at BDT 20 per call, capacity at two calls a day, duration at two days and value at BDT 150 per subscription. The comparison changes only budget. All money below is a **scenario estimate**.

| What changes? | Plan A | Plan B |
|---|---:|---:|
| Budget | BDT 100 | BDT 200 |
| Calls the budget could cover | 5 | 10 |
| Available call slots | 4 | 4 |
| People reachable at most | 4 | 4 |
| Estimated calling cost | BDT 80 | BDT 80 |
| Unused budget | BDT 20 | BDT 120 |

**“Both plans reach up to four people. Your team has four call slots. More budget alone won’t add a slot.”** Follow with **Try three calls a day**. A visitor who changes both plans to three calls a day and compares again should see upper bounds of five and six. Explain that retries can use slots. Keep expected subscriptions and net value tied to the server result for that ranking. These fixed numbers belong only to the example. Show the capacity explanation in a live result only when supported by the returned data.

## Plain English and evidence

Use a question as the section title, put the answer or action first, then show the underlying numbers. Keep material limitations visible beside the result. Put formulas, versions, full tables and diagnostic identifiers in accessible **How this works** or **Technical details** sections. Define terms where readers first meet them. Never require hovering to read a definition.

| Where | Suggested visible copy | Detail available on request |
|---|---|---|
| Upload | “These rows won’t be called. Review the reasons before continuing.” | Show excluded counts by reason, row and column fixes, and the accepted count. Keep rejected values private. |
| Ranking | **Estimated chance of subscribing** · “Two rounded percentages can look equal. The model uses the full score to order them.” | Exact customer ID search, raw score, tie order and model version |
| Lead detail | **What raised or lowered this score?** · “Days since last contact raised this score.” | Match the direction to the returned contribution. Never infer a general rule from one lead. Show baseline, raw log-odds, SHAP values and model version. |
| Daily calls | **Reserved** · “Money set aside for calls still waiting for an outcome.” | Show remaining and spent beside it. Explain what settling or releasing the selected call does. |
| Outcomes | **Not contacted** · “No call was made. This frees the reserved amount.” | Distinguish it from an attempted call with no response. Show the signed charge change before confirming a correction. |
| Simulator | **Expected subscriptions** · “This is an average estimate. An individual campaign can end with a different whole number.” | Unique reach, assumptions, unused budget and saved version. Separate forecasts from recorded outcomes. |
| Reports | **How complete are the results?** · “1 of 2 listed people has a final answer (50% coverage).” | In this synthetic example, “1 of 1 with a final answer subscribed (100% observed conversion).” Keep both denominators together. A missing denominator gets its reason, never a fabricated 0%. |
| Monitoring | **Has the input mix changed?** · “This campaign has a different mix of leads from the reference sample.” | Use this sentence only for an observed difference. Show the two distributions, counts and reference version. A review flag alone cannot establish an accuracy drop. |

**Model evidence example.** For the verified `leadrank-v1` [published result](MODEL_EVALUATION.md#final-cohort-and-primary-result), show **“Among the first 100 leads, how many subscribed?”** Place two labelled bars on the same 0–100 scale. The model averaged **53.50** subscribers per 100 and random selection would be expected to average **38.08**. Explain that this uses six historical groups of 1,000 leads. Show the 11–72 model range and the weaker-than-random first group. Call the metric *Precision@100* in the detail view. Keep the expected random baseline distinct from the seeded run. Explain that probability estimates ran low and performance on Bangladeshi customers is unverified. Never frame this as extra subscriptions caused by calling. Use only compatible published values. For a fixture or missing version, show its own label or unavailable reason.

## Layout and hierarchy

**Visual direction.** Use the ranked list itself as the identity. Three horizontal rows, a large rank numeral and a narrow amber marker on the selected row repeat in the home illustration, ranking and lead detail. On the public page, pair a charcoal background and large white question with a light sample table. Inside the app, use quieter surfaces and make the next decision the strongest element. Preserve space around a key number while keeping related rows close together. Avoid decorative statistics, stock imagery, auto-playing tours and charts without a data source.

Use a desktop sidebar with Dashboard, Campaigns, Simulator, Model analytics and Reports. Keep account controls and theme in the header. Inside a campaign show name, local date, state, model version and one primary action. Secondary navigation contains Overview, Ranking, Daily calls, Outcomes and Monitoring. Use a compact menu below 1024 px and keep the active campaign visible.

| Surface | First content | Following detail |
|---|---|---|
| Dashboard | Active count, held assignments, conflicts and recent campaigns | UTC creation filter, date scope, balances and outcome rates with counts. Hide irrelevant filters in demo |
| Campaigns | Name, state, next permitted step | Local schedule, capacity, budget, include archived and pagination |
| Campaign setup | Settings, upload, review steps | Local dates, sample download and row fixes |
| Overview | Campaign state, local date, balance breakdown and permitted action | Observed, pending, released and unlisted groups, conflict warnings, closure reason |
| Ranking | Search, rank, linked ID, estimated probability with a 0–100% bar | Raw score and version. Restore search, scroll and focus after returning from the existing detail page |
| Lead detail | Rank, estimate and signed feature chart | Plain-language feature names next to their values, raw units and unavailable explanation recovery |
| Daily calls and Outcomes | List date, balance strip, pending count, generation or open list | Slot versus original rank, retry, outcome editor, history, correction, bulk progress, CSV and ledger |
| Simulator | Side-by-side inputs, then paired reach and cost | Compare each metric across A/B on one row, including on mobile. Edit invalidates old results. Keep saved snapshots separate |
| Model analytics | Model version, scope and evaluation status | Batch variation, calibration, SHAP scale, data quality and limitations |
| Reports | Date, cohort and coverage | Drift, conversion, estimated and observed sections, downloads |
| Sign in, signup, recovery and account | One labelled form, short help and primary action | Keep reset acknowledgement neutral. Separate account deletion from everyday actions and retain confirmation |

The desktop workspace has a 216 px navigation rail and a main content area up to 1200 px wide. At 1023 px and below the rail gives way to a keyboard-accessible menu. Escape closes it and restores focus to the opener.

At narrow widths, place essential context above the work and secondary detail after it. Use a stacked assignment with slot, ID and action visible together. In reports, keep the pinned date and export buttons with the same report ID. Never mix live and pinned numbers in a single chart. Use a zero-based magnitude chart for global mean absolute SHAP and reserve signed bars for individual leads.

## Visual tokens

The [global stylesheet](../frontend/src/app/globals.css) defines the Charcoal + Amber palette. The workspace and account pages remember the light or dark preference in the browser. Home uses a charcoal hero above the light product overview.

| Role | Light | Dark |
|---|---|---|
| Home hero and sidebar | #1D222B | #1D222B |
| Canvas | #F7F5EF | #161B23 |
| Surface | #FFFDF8 | #222832 |
| Subtle highlight | #F5ECDC | #302B25 |
| Divider | #E6DED0 | #424A57 |
| Primary text | #222731 | #FFF9EE |
| Secondary text | #5D6069 | #C8CBD4 |
| Action surface | #F4B64E | #F4B64E |
| Action text | #251D10 | #251D10 |
| Amber accent text | #86540B | #F4B64E |
| Score-lowering chart bars | #2C658E | #9AC7F1 |
| Error text | #B42318 | #FDA29B |
| Focus ring | #27618E | #9AC7F1 |

Use system sans with tabular figures. Suggested type sizes are 28 px page heading, 20 px section, 16 px body and 14 px supporting labels. Use a 4 px spacing scale with 16–24 px section padding, 8 px control radius and 12 px panel radius. Reserve saturated colours for actions, focus and status. Verify effective contrast on actual surfaces before acceptance.

Use a 48–60 px public headline on wide screens and 32–36 px on narrow ones, with relative units that resize with text preferences. Keep body copy to roughly 60–70 characters per line. Use amber for the primary action and selected items, and slate blue for the comparison baseline. In score explanations, use amber for contributions that raise the score and blue for contributions that lower it. Use labels, signs and position to convey meaning. Use red for errors and destructive actions. Keep one filled primary action per task. Use short 150–200 ms transitions for selection and expanding details. Respect reduced motion and render the final values immediately.

## Shared components and states

The [shared components](../frontend/src/components) use a common session guard, CSS tokens and [typed response adapters](../frontend/src/lib/adapters.ts). The API supplies all authoritative balances, scores and permissions.

| Area | Existing component or source | Data dependency and failure behaviour |
|---|---|---|
| Public and session | `app/page.tsx`, `system-status`, `auth-form`, `workspace-session`, `navigation` | Readiness, session, demo and campaigns list. Keep unready setup distinct from an outage. Clear private views on expiry, including Back navigation |
| Workspace and scoring | `dashboard`, `campaign-list`, `campaign-form`, `campaign-workspace` | Dashboard, settings, import preview, acceptance, scoring and ranking. Preserve valid input on rejection. Distinguish an empty account, empty date range and no ID match |
| Explanation and plans | `score-explanation`, `scenario-comparison` | Lead detail/explanation, simulate and saved scenarios. If the explanation is unavailable, preserve the rank. If the source is stale, require a fresh comparison |
| Calling | `daily-calls`, `calling-estimates` | Daily list, outcomes, revisions, bulk continuation and ledger. Show a next date or reason for no work. Review conflicts against current values before resubmitting |
| Evidence | `chart`, `model-metrics`, `reports-workspace`, `report-view` | Models, versioned documents, monitoring and snapshots. Keep the unavailable reason. Render verified text safely. Keep CSV/PDF linked to the selected snapshot |

Follow the [existing API](SYSTEM_ARCHITECTURE.md#http-api) and [expiry responses](DATA_CONTRACT.md#p10-expiry-and-recovery-responses). Derive display labels in the client adapter. Use server results for money, ranking, estimates and permissions. Show a confirmed result only after the server responds. For an uncertain write, offer reconciliation and an explicit safe retry with the same key. A stale revision needs review. An expired campaign should offer saved scenarios. A restricted visitor needs a permitted alternative such as **View sample ranking**.

## Interaction checks

- Use real labels, landmarks, table headings, skip navigation and keyboard-operable controls. Preserve visible focus and return it to the opener when a dialog closes. Provide a text equivalent for charts. Never encode state by colour alone.
- At 360 px collapse cards to one column. Keep rank, ID and action available. Allow labelled table scrolling or expandable detail. Check 200% zoom without losing controls.
- Render zero distinctly from unknown. Show calibrated percentage at a consistent precision and disclose that raw order breaks displayed ties. Each monetary group carries “scenario estimate”. Show denominators for rates.
- Loading preserves structure and announces status. For a cold service explain the wait. Empty states offer the next safe action. Errors include a recovery path and request reference. Disable duplicate actions while pending and reconcile uncertain results with the server.
- For deletion, completion and correction, show consequences and current totals before confirmation. Demo restrictions need an explanation and server enforcement. Do not populate charts with invented history.

## How to review the redesign

Review the [home layout and demo journey](#portfolio-walkthrough), the [two-budget example](#one-example-that-explains-the-simulator) and the [desktop and mobile hierarchy](#layout-and-hierarchy). Start with Home, Ranking and Lead detail together to see the product promise, the ranking and its explanation.

**Usability study protocol.** Give the application to a first-time visitor without explaining the model. Ask the questions below without coaching, record their answers in their own words and revise confusing labels. The times are design targets. There are no measured usability results yet.

| Ask | What a clear design enables |
|---|---|
| After five seconds on Home, what does LeadRank do and where would you start? | They describe picking whom to call within limits and find **Explore demo**. |
| In the first minute, which sample lead comes first and what helped its score? | They open a lead, identify one factor and understand that the score cannot guarantee a subscription. |
| Why do both budgets reach the same number of people? What would you change? | They identify four available slots and can try changing daily capacity. |
| In the reporting example, does 100% mean everyone subscribed? | They identify one final answer among two listed people and recognize the missing outcome. |
| Can the demo save a plan or place a phone call? | They understand that demo comparisons are temporary and LeadRank plans calls. The team places calls outside the app. |

**Regression checks.** The [browser suite](../frontend/e2e) covers the demo and owner journeys, denied actions, small screens, enlarged text, failed requests and retries. For manual review, check both themes, reduced motion, keyboard focus, chart alternatives, long IDs, large balances and zero values. The [test plan](TEST_PLAN.md#portfolio-frontend-evidence) records the actual viewport and browser coverage.
