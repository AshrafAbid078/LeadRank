# LeadRank interface specification

**Portfolio redesign proposal · documentation only.** The P10 local candidate is the baseline. The layouts, example English copy and demo landing change below are for review before implementation. The [approved scope](REQUIREMENTS.md), [business rules](BUSINESS_RULES.md) and [owner journeys](APPLICATION_FLOW.md) still govern behaviour.

## What a visitor should understand

> **Who should we call first?**
>
> A bank has more people on its list than its team can call. LeadRank puts likely subscribers near the top and helps the team plan calls within its budget.

Start with a decision a first-time visitor can make. Let a manager inspect the work behind it and an engineer check the evidence. Use one sample campaign throughout. The example below is proposed walkthrough copy, with synthetic inputs and scenario estimates.

| Visitor question | Short answer on screen | Optional detail |
|---|---|---|
| Who is first? | “Start with the highest-ranked lead. Select a lead to see why.” | How the model orders the original ranking and resolves ties. Daily lists also account for retries. |
| Does 35% mean this call will work? | “The model estimates a 35% chance of subscribing under past campaign conditions. It can be wrong.” | This rounded illustration makes no claim about the effect of calling. Show the actual returned estimate in the product, including the calibration warning. |
| What can we afford? | “We can plan up to four first calls over two days.” | Show the two limits in the [worked comparison](#one-example-that-explains-the-simulator). |
| What actually happened? | “One of two listed people has a final answer. That person subscribed.” | This is a separate owner-only reporting example. Label the sample and keep observed outcomes separate from estimates. |

### What gets in the way today

The review used the P10 frontend source and saved synthetic P7–P10 screens. These are design observations. No new user study or browser run has taken place.

| Current interface | Proposed change | What a reviewer should notice |
|---|---|---|
| Home shows account links and System status. Explore demo is on Sign in and opens Account. | Lead with a sample decision and one **Explore demo** action. Move healthy service status below the walkthrough. | A visitor can see what the app does and reach the ranking without registration. |
| Dashboard starts with filters and refresh. At 1440 px the first metrics sit well below the title. | Put work awaiting an answer and a recent campaign link first. Compact the UTC filter and refresh controls. | The first screen answers “What needs my attention?” |
| Lead detail uses same-direction magnitude bars for positive and negative contributions. | Draw signed bars around a shared zero with explicit direction and values. | A reader can see what raised and lowered this score without knowing SHAP. |
| The simulator places ten fields and explanatory text before the comparison. | After Compare, show a sentence and paired results together. Keep an **Edit inputs** link. | The reason a larger budget may leave reach unchanged is visible. |
| Mobile daily calls stacks three large balance panels before the list. At large text sizes navigation takes most of the screen. | Use compact labelled amounts, a menu and a visible next step. | The date and current work remain easy to find. |
| Model analytics presents published metrics as JSON and documents as preformatted text. | Lead with a labelled historical comparison, then readable evidence and optional technical detail. | A reader can explain the result and one limitation. |

## Portfolio walkthrough

**Proposed public home, desktop.** Use this as a layout sketch. The product preview is a labelled, non-interactive illustration using a synthetic fixture. Keep owner data out of the public page.

| Left, five columns | Right, seven columns |
|---|---|
| **LeadRank** · Campaign planning | **Sample campaign** · Synthetic preview |
| **Who should we call first?** | Show three rows from a verified sample ranking. Highlight the first row and connect it to one short reason in everyday language. |
| “Rank a contact list, understand each score and plan calls your team can afford.” | Below the rows, show **2 calls a day × 2 days → up to 4 people** with the assumptions from the example below. Label this as an example plan. |
| **Explore demo** · Sign in | “The demo uses sample data. Your changes won’t be saved.” |

Follow with three short, linked sections titled **Rank the list**, **Understand a score** and **Compare two plans**. End with a labelled synthetic image of the owner’s daily list, an explanation of what a registered account unlocks, **Create account** and a compact service check. If the service is unavailable, place a message and retry by the demo button. Keep the walkthrough readable offline from the API. At 360 px place the question, one sentence and action first, then reflow the illustration into a short list. Avoid shrinking a desktop screenshot into unreadable text.

**Proposed demo journey.** Home → Explore demo → Sample ranking → Lead detail → Compare plans → Model analytics. Keep sign-in and Account reachable. Preserve the existing registered sign-in destination during this pass. This change to the demo destination is a proposal. Existing tests currently expect Account.

1. Reuse the existing first-party session and demo action. Open the scored sample returned by the campaigns list. Never hard-code its ID. Returning demo visitors can resume. For an active registered session show **Open workspace** and preserve the owner session.
2. Keep **Synthetic demo · Changes won’t be saved** visible. Offer **Why this rank?** on a sample row, then **Compare plans** with the same source. Give visitors a way back to the exact row. If the sample is unavailable, offer retry and the static walkthrough.
3. Finish with **How well did the model rank leads?** Link to the existing model evidence. The demo has no live assignments or recorded outcomes. Keep its dashboard honest, with **No final outcomes** and a shortcut to the sample ranking. Demonstrate calling and pinned reports through clearly captioned owner screenshots made with synthetic records.

### One example that explains the simulator

Use the same scored sample with at least four eligible people. In the walkthrough, hold cost at BDT 20 per call, capacity at two calls a day, duration at two days and value at BDT 150 per subscription. The comparison changes only budget. All money below is a **scenario estimate**.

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

**Visual direction.** Use the ranked list itself as the identity. Three horizontal rows, a large rank numeral and a narrow teal marker on the selected row repeat in the home illustration, ranking and lead detail. On the public page, pair an ink background and large white question with a light sample table. Inside the app, use quieter surfaces and make the next decision the strongest element. Preserve space around a key number while keeping related rows close together. Avoid decorative statistics, stock imagery, auto-playing tours and charts without a data source.

Use a desktop sidebar with Dashboard, Campaigns, Simulator, Model analytics and Reports. Keep account controls and theme in the header. Inside a campaign show name, local date, state, model version and one primary action. Secondary navigation contains Overview, Ranking, Daily calls, Outcomes and Monitoring. Use a compact drawer below 768 px and keep the active campaign visible.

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

**Desktop workspace sketch.** A persistent sidebar occupies about 216 px above 1024 px. The remaining space uses a 12-column grid with a maximum content width of 1200 px. Collapse to a menu when labels or large text no longer fit. On small screens show page title, campaign context and a menu button in a compact header.

| Example view | Main area, eight columns | Supporting area, four columns |
|---|---|---|
| Owner dashboard | **Needs attention** with held assignments and conflicting histories, then recent campaigns in working order | Outcome coverage next to observed conversion, then labelled spending breakdown |
| Ranking | Search and compact rows with right-aligned values | Selected campaign context, short ordering explanation and **Compare plans** |
| Lead detail | Zero-centred signed bars with text values, strongest contributions first | Rank, estimated chance, model limits and return to ranking |
| Daily calls | Today's assignments and one clear outcome action per row | Balances and charge policy, then ledger and bulk tools |

At narrow widths, place essential context above the work and secondary detail after it. Use a stacked assignment with slot, ID and action visible together. In reports, keep the pinned date and export buttons with the same report ID. Never mix live and pinned numbers in a single chart. Use a zero-based magnitude chart for global mean absolute SHAP and reserve signed bars for individual leads.

## Proposed visual tokens

| Role | Light | Dark |
|---|---|---|
| Canvas | #F4F7FA | #0B1220 |
| Surface | #FFFFFF | #142033 |
| Primary text | #142238 | #F1F5F9 |
| Secondary text | #475569 | #CBD5E1 |
| Action surface | #075E54 | #5EEAD4 |
| Action text | #FFFFFF | #082F2D |
| Error text | #B42318 | #FDA29B |
| Focus ring | #1D4ED8 | #93C5FD |

Use system sans with tabular figures. Suggested type sizes are 28 px page heading, 20 px section, 16 px body and 14 px supporting labels. Use a 4 px spacing scale with 16–24 px section padding, 8 px control radius and 12 px panel radius. Reserve saturated colours for actions, focus and status. Verify effective contrast on actual surfaces before acceptance.

Use a 48–60 px public headline on wide screens and 32–36 px on narrow ones, with relative units that resize with text preferences. Keep body copy to roughly 60–70 characters per line. Use the existing ink and teal palette in both themes. Pair teal with slate for comparisons and use labels, signs and position to convey meaning. Use red for errors and destructive actions. Keep one filled primary action per task. Use short 150–200 ms transitions for selection and expanding details. Respect reduced motion and render the final values immediately.

## Shared components and states

Build from the existing Next.js components, CSS tokens and typed API adapter. Reuse the session guard, labelled tables, rate displays and current amount formatting. A shared header, status banner, comparison row, accessible chart and compact balance group cover the main changes. First test the design with the existing stack. No new service, UI library, model run or paid asset is assumed.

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

**Before coding**, review the [home layout and demo journey](#portfolio-walkthrough), the [two-budget example](#one-example-that-explains-the-simulator) and the [desktop and mobile hierarchy](#layout-and-hierarchy). The recommended first design review covers Home, Ranking and Lead detail together. This shows the promise, the product and its explanation before applying the style to every page.

**Comprehension check for a future prototype.** Give the prototype to a first-time visitor without explaining the model. Ask the questions below without coaching, record their answers in their own words and revise confusing labels. The times are design targets. There are no measured usability results yet.

| Ask | What a clear design enables |
|---|---|
| After five seconds on Home, what does LeadRank do and where would you start? | They describe picking whom to call within limits and find **Explore demo**. |
| In the first minute, which sample lead comes first and what helped its score? | They open a lead, identify one factor and understand that the score cannot guarantee a subscription. |
| Why do both budgets reach the same number of people? What would you change? | They identify four available slots and can try changing daily capacity. |
| In the reporting example, does 100% mean everyone subscribed? | They identify one final answer among two listed people and recognize the missing outcome. |
| Can the demo save a plan or place a phone call? | They understand that demo comparisons are temporary and LeadRank plans calls. The team places calls outside the app. |

**Browser evidence after implementation.** Extend [U01, U02, S02 and S04](TEST_PLAN.md#safety-experience-and-operations) and retain the [T11–T12 scenarios](TEST_PLAN.md#product-and-transaction-tests). Check 1440 × 900, 1024 × 768 and 360 × 800 in both themes, keyboard only, 200% browser zoom, enlarged text and reduced motion. Verify heading order, drawer focus and Escape, chart headings and text equivalents, contrast, long IDs, large BDT amounts and zero values. No document-wide horizontal scrolling. Keep controls at least 44 px high where practical.

Exercise the new demo path, registered account path, denied actions, unavailable model, no outcomes, empty results, stale comparison, failed export, uncertain save, expired campaign and revoked session. Update existing Playwright checks for the intentional landing change while retaining ownership, privacy, retry and download assertions. Review the cold-start message with a delayed response. Preserve a readable page when a chart cannot load.

**Portfolio material after implementation.** Capture one wide Home image, Ranking beside its lead explanation, a paired comparison and a mobile Daily calls view. Record a short captioned walkthrough from Home to the budget decision. Use synthetic inputs only, identify the owner-only example explicitly and keep account details out of frame. Link the [published evaluation](MODEL_EVALUATION.md) and [model card](MODEL_CARD.md) for a deeper review. A public deployment is unnecessary for local capture.
