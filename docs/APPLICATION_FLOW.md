# Application journeys

A campaign owner works with anonymous IDs. LeadRank plans calls and records results. The team contacts customers outside the application. See [campaign rules](BUSINESS_RULES.md) and [interface design](DESIGN.md).

## First usable campaign

1. Sign up or sign in. From Account, open **Campaigns** and select **New campaign**. To preview a read-only workspace, use the [demo](#portfolio-demo) instead.
2. Enter settings with visible defaults. Show local start, inclusive last day, cost and affordable calls. Save Draft before accepting a file. Inline errors preserve valid fields.
3. Download the versioned sample or select one CSV. Show file limits before selection. Preview totals, exclusions, warnings and row-level fixes. Allow a replacement while Draft. Disable acceptance if no valid records remain.
4. Confirm the eligible count. Validated now offers **Score leads** or **Return to draft**. If scoring fails, preserve the validated file and diagnostic reference. Never display partial ranks.
5. Scored shows ranked customers, probability and version. Export the full ranking, inspect a customer, compare scenarios or activate. Warn that returning to Draft discards ranking. Activation freezes settings.
6. On an eligible local day, preview capacity and remaining funds, then **Generate daily list**. Show the committed list and reserved amount. Reopening it never adds calls. Download the assignment CSV.

## Portfolio demo

Choose **Explore demo** from Home or Sign in. The browser uses the first-party demo session and opens the scored synthetic campaign returned by the campaigns endpoint. If a registered session already exists, the same action opens its Dashboard and retains that session. Sign-in and signup still land on Account.

Select a lead to see which inputs raised or lowered its score. **Back to ranking** restores the submitted search and selected row when the same ranking revision is still available. The selection stays in memory within the current session. Open **Simulator** to compare the worked example from the [design](DESIGN.md#one-example-that-explains-the-simulator). Change the inputs and run another comparison to see updated estimates. Demo sessions cannot save a plan, create live assignments or pin a report. Model analytics shows the available evidence for the loaded version.

## Operational journeys

| Situation | User sees | Recovery or next step |
|---|---|---|
| Before start | Local start date and unavailable generation | Open on or after start |
| No work today | Pending holds, next retry or exhausted reason | Resolve outcomes or return on the due day |
| Individual outcome | Attempt, occurrence date, charge and next eligibility | Confirm and refresh ledger. Duplicate submission shows unchanged |
| Bulk outcome | Sample format, accepted/unchanged/rejected totals | Correct only rejected rows and preserve attempt IDs |
| Correction | Previous and proposed result, signed charge difference | Confirm current revision or resolve a conflict |
| Paused | Fixed end date, preserved reservations | Continue outcomes, resume or complete |
| Completed | Reason and unresolved holds | Record remaining results or release, then archive |
| Archived | Hidden by default, read-only details | Include archived in filters or duplicate settings |

## Analysis and account care

Lead detail shows score influences in declared units and an explicit unavailable state for a retired version. Simulator changes never edit the campaign. Compare two scenarios with their assumptions, version and snapshot time visible. Demo changes disappear on exit. Saved owner snapshots can be reopened after source retention expires, with recalculation disabled.

Choose an anonymous ID in Ranking to open Lead detail. Reload retries a failed read without a mutation. Open Simulator from the campaign or workspace navigation, choose a scored source, enter plans A/B and compare. Changing either plan discards the previous live comparison. Saving uses the exact calculated inputs and source version; a stale source requires recalculation. After an uncertain save, refresh the saved list before retrying. Load a saved scenario to read its original inputs, time, model and aggregate results even when the source was removed. Explicit confirmation permits permanent snapshot deletion. Demo sessions can compare synthetic plans and read synthetic explanations, with save controls absent and saves rejected by the API.

Campaign Overview separates observed outcomes, pending expectations, released uncontacted and unlisted customers. Contradictory final histories and final customers with remaining holds show review warnings under [D08](DECISIONS.md#decision-register). Refresh calling estimates after entering outcomes elsewhere. Simulation remains an original-ranking planning forecast; these actual calling populations do not silently replace its input cohort.

Reports separate observed subscriptions, outstanding unique customers, scenario estimates, coverage and drift. PDF and CSV use the same snapshot. Display undefined conversion as “No final outcomes”. An expired personal-data view explains retention and offers permitted aggregate results.

Forgot password returns the same acknowledgement regardless of account existence. A successful reset revokes existing sessions and prompts the user to sign in again. An expired session clears private views and redirects to sign-in. Never replay a mutation automatically. Account deletion requires fresh authentication and explicit confirmation of permanent live-data removal.

## Dashboard and pinned reports

Open Dashboard for owner totals, explicit creation-date filters, rate denominators and recent campaigns. Model analytics exposes verified global influences and the published model card, data-quality and experiment documents. A missing historical model/document shows unavailable instead of substituting another version.

Open Monitoring and reports from a scored campaign or choose a campaign on Reports. Live analytics reflects current outcomes. Create a pinned report before downloading CSV/PDF; both download links use its immutable ID. Refresh live analytics after a correction, or reopen the historical report to retain its original values. The report ID is kept in the URL so reload resumes that snapshot. A dropped creation response can be reconciled through the history list or an explicit retry with the same key. Returning a campaign to Draft disables live calculation but preserves access to its existing reports. Campaign deletion removes those reports; saved scenarios follow their separate retention rule. Demo can read the synthetic dashboard and model evidence, with persistent campaign reports denied by the server.
