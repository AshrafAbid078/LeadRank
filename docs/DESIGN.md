# LeadRank interface specification

D4 draft · desktop and narrow-screen layouts · [journeys](APPLICATION_FLOW.md). The daily decision should be readable before opening a chart. Lead with how many calls are possible, which money is held and what needs attention.

## Layout and hierarchy

Use a desktop sidebar with Dashboard, Campaigns, Simulator, Model analytics and Reports. Keep account controls and theme in the header. Inside a campaign show name, local date, state, model version and one primary action. Secondary navigation contains Overview, Ranking, Daily calls, Outcomes and Monitoring. Use a compact drawer below 768 px and keep the active campaign visible.

| Surface | First content | Following detail |
|---|---|---|
| Dashboard | Active campaigns and pending outcomes | Capacity, recent changes and links to resume work |
| Campaign setup | Settings, upload, review steps | Local dates, sample download and row fixes |
| Overview | Remaining, reserved, spent and affordable calls | Ledger explanation, progress and closure reason |
| Ranking | Searchable table sorted by rank | ID, displayed probability, eligibility and explanation drawer |
| Daily calls | Date, due retries and held amount | Stable slot, outcome selector, bulk actions and export |
| Simulator | Inputs beside upper-bound reach | Side-by-side unique expectations and labelled scenario amounts |
| Model analytics | Model version, scope and evaluation status | Batch variation, calibration, SHAP scale, data quality and limitations |
| Reports | Date, cohort and coverage | Drift, conversion, estimated and observed sections, downloads |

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

## Interaction checks

- Use real labels, landmarks, table headings, skip navigation and keyboard-operable controls. Preserve visible focus and return it to the opener when a dialog closes. Provide a text equivalent for charts. Never encode state by colour alone.
- At 360 px collapse cards to one column. Keep rank, ID and action available. Allow labelled table scrolling or expandable detail. Check 200% zoom without losing controls.
- Render zero distinctly from unknown. Show calibrated percentage at a consistent precision and disclose that raw order breaks displayed ties. Each monetary group carries “scenario estimate”. Show denominators for rates.
- Loading preserves structure and announces status. For a cold service explain the wait. Empty states offer the next safe action. Errors include a recovery path and request reference. Disable duplicate actions while pending and reconcile uncertain results with the server.
- For deletion, completion and correction, show consequences and current totals before confirmation. Demo restrictions need an explanation and server enforcement. Do not populate charts with invented history.
