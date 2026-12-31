# Application journeys

D3 review · [lifecycle and formulas](BUSINESS_RULES.md) · [screen system](DESIGN.md). The primary user is an owner working with anonymous customer IDs. Access to phone numbers and calling is outside the app.

## First usable campaign

1. Sign up and sign in. A new dashboard explains the sample and offers **Create campaign**. A demo visitor enters a labelled sample workspace with no persistent edits.
2. Enter settings with visible defaults. Show local start, inclusive last day, cost and affordable calls. Save Draft before accepting a file. Inline errors preserve valid fields.
3. Download the versioned sample or select one CSV. Show file limits before selection. Preview totals, exclusions, warnings and row-level fixes. Allow a replacement while Draft. Disable acceptance if no valid records remain.
4. Confirm the eligible count. Validated now offers **Score leads** or **Return to draft**. If scoring fails, preserve the validated file and diagnostic reference. Never display partial ranks.
5. Scored shows ranked customers, probability and version. Export the full ranking, inspect a customer, compare scenarios or activate. Warn that returning to Draft discards ranking. Activation freezes settings.
6. On an eligible local day, preview capacity and remaining funds, then **Generate daily list**. Show the committed list and reserved amount. Reopening it never adds calls. Download the assignment CSV.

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

Reports separate observed subscriptions, outstanding unique customers, scenario estimates, coverage and drift. PDF and CSV use the same snapshot. Display undefined conversion as “No final outcomes”. An expired personal-data view explains retention and offers permitted aggregate results.

Forgot password always shows the same acknowledgement. Reset success returns to sign-in on all devices. If the session expires, clear private view data, redirect to sign-in and reload the intended view. Never replay a mutation automatically. Account deletion requires fresh authentication and explicit confirmation of permanent live-data removal.
