# Working in LeadRank

Follow the current task in the project plan and the owner's instructions. Deployment, production migration, final holdout access and commits follow the owner's direction.

## Choose the right source

1. Start with the owner's current request. [REQUIREMENTS](docs/REQUIREMENTS.md) is the approved baseline. [DECISIONS](docs/DECISIONS.md) records open proposals. Flag any scope change instead of silently treating it as approved.
2. Locate the task in [PROJECT_PLAN](docs/PROJECT_PLAN.md#task-sequence) and use the [review map](README.md#review-map) to read the relevant contract section. Load the skill matching the main deliverable. Add another only for a distinct second task. No need to read every skill.
3. For a review, report findings and evidence without editing. For an authorized change, preserve unrelated work, update the responsible document and check affected [test IDs](docs/TEST_PLAN.md). The owner reviews and commits under the current plan.

## Keep one definition per rule

Business behaviour belongs in [BUSINESS_RULES](docs/BUSINESS_RULES.md). Use links and requirement IDs in other documents. API and database sections describe representation and enforcement. UI documents describe what users see. Tests use independent worked examples. Skills explain how to check a rule and must not redefine it.

When a rule changes, trace its requirement, decision, definition, task and test. Update only affected contracts and examples. Check link targets, units, UI labels and error recovery. Keep the decision history and flag any unverified consequence. Do not turn synthetic examples into measurements.

## Engineering conventions

- Keep training and serving dependencies separate. Share versioned schemas and transformations. Keep final labels outside routine CI and development. [ML design](docs/ML_DESIGN.md) governs access.
- Use typed Python and snake_case wire fields, strict TypeScript and one explicit client adapter for camelCase. Keep domain calculations independent of routes, persistence and UI.
- Follow [the architecture](docs/SYSTEM_ARCHITECTURE.md) for units, locking and authorization. Use parameterized database operations, reviewed migrations, bounded reads, stable error codes and a controllable clock.
- Keep credentials, reset links, raw uploads and customer rows out of logs, prompts, commits and reports. Test with synthetic data. Record actual versions, observed results, omissions and regressions.
- Pin dependencies. At P0 choose compatible lint, formatting and type checks per runtime. Use Pytest and Playwright as specified. A local result proves only what ran locally.

## Reusable task brief

> Handle **{task ID}** within **{scope}** in **{plan, implement or review}** mode. Read the applicable requirement IDs, decisions, owning section and tests. Explain the change, failure cases and evidence needed. Respect the owner's current checkpoint. For planning, stop after the proposal. For implementation, make the smallest coherent change and verify both success and rejection paths. For review, report prioritized findings with location, impact and a focused test. Identify any decision still needed.

## Handoff

Report task ID, decision status, files changed, actual checks, unverified gates, final-label access and next action. Keep phase status in the plan. When there is a release, record version, schema and model compatibility, behaviour changes, evidence and rollback target with its release notes. Do not create empty reports ahead of evidence.
