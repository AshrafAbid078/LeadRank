# LeadRank

**Local campaigns, ranked CSV export, accounts and final model evaluation · 17 documents · 10 project skills**

LeadRank is a portfolio application for prioritizing anonymous bank marketing leads and planning daily calls within budget and capacity. [Project status and next task](docs/PROJECT_PLAN.md#task-sequence) · [Open decisions](docs/DECISIONS.md) · [Skills](#skill-catalogue)

## Local development

Use Git, Python 3.12 with uv, and Node.js 24 with npm 12. Run these commands from the repository root in PowerShell. Python projects have separate environments and lockfiles.

~~~powershell
uv sync --locked --project backend
uv sync --locked --project ml
uv sync --locked --project shared
Push-Location frontend
npm.cmd ci
npm.cmd exec -- playwright install chromium
Pop-Location
~~~

Set `DATABASE_URL` in `backend/.env` to a local PostgreSQL connection string. Use the example file in that folder as a starting point. On the Windows development machine with the project-local cluster, the database listens on `127.0.0.1:55432` and `backend/.env` is already configured. From the repository root, start or stop that cluster as needed.

~~~powershell
$pg = ".\.local\postgres\node_modules\@embedded-postgres\windows-x64\native\bin\pg_ctl.exe"
& $pg -D .local/postgres/data -l .local/postgres/server.log -o "-h 127.0.0.1 -p 55432" -w start
# Stop it when finished
& $pg -D .local/postgres/data -m fast -w stop
~~~

Apply the current local schema with `uv run --directory backend --locked python -m alembic upgrade head`. P5 creates accounts, server sessions, reset tokens and audit events. For local HTTP, set `COOKIE_SECURE=false` and `APP_ORIGIN=http://127.0.0.1:3000` in `backend/.env`. The checked-in example defaults to secure cookies.

Run `uv run --locked python -m uvicorn app.main:app` from `backend/` in one terminal. Use `npm.cmd run dev` from `frontend/` in another, then open [the local home page](http://127.0.0.1:3000). Its **System status** panel checks PostgreSQL through the Next.js proxy and FastAPI. Accounts and the P6 campaign workflow are available. Files ending in `.example` describe future work and do not execute.

After signing up, open [Campaigns](http://127.0.0.1:3000/campaigns), choose **New campaign** and save its settings. Download the current synthetic sample, upload it, review exclusions, acknowledge the counts and accept eligible leads. Open Overview, score leads, then view Ranking and download the ranked CSV. Draft settings can be edited. Duplication copies settings only. Returning to Draft discards the import and ranking. The demo workspace offers a read-only synthetic ranking. Activation, daily calling, budget settlement and daily CSV follow in P7.

For local password recovery, set `RESET_DELIVERY=local` and restart the API. Open the latest matching JSON message inside the ignored `.local/mail/` directory in an editor, then open its `reset_url` in the browser. Treat these files as credentials and remove them after use. The URL fragment is cleared when the reset form opens. Local delivery writes files and sends no email.

The optional HTTPS Resend adapter requires `RESET_DELIVERY=resend`, `RESEND_API_KEY`, `RESET_SENDER`, `RESET_OWNER_EMAIL`, an HTTPS `APP_ORIGIN` and secure cookies. It sends only to the configured project owner under A6. Real provider delivery has not been exercised. Until delivery is configured, the form still gives its neutral acknowledgement. General delivery remains blocked until the domain and policy are reviewed.

Run `uv run --locked python -m pytest` separately in `backend/`, `ml/` and `shared/`. Run `uv run --project backend --locked ruff check .` and `uv run --project backend --locked ruff format --check .` from the root. Run `uv run --directory backend --locked python -m mypy` for backend types. From `frontend/`, run `npm.cmd run lint`, `npm.cmd run format:check`, `npm.cmd run typecheck`, `npm.cmd run build` and `npm.cmd run test:e2e` in order. For Playwright, start PostgreSQL, apply migrations and free port 8000 first. Playwright starts its own API on port 8000 and serves the production build on port 3100. Authentication Pytest cases create and destroy random isolated PostgreSQL schemas. They skip when no database URL is supplied and fail when a configured database is unreachable.

The local P4 release is in `artifacts/models/leadrank-v1/`. Set `MODEL_DIRECTORY=../artifacts/models/leadrank-v1` in `backend/.env` to load it when starting the API from `backend/`. P6 sample generation and scoring require this bundle. They return 503 when no model is configured. The JSON model uses the shared package and its manifest verifies the version and model digest. Browser tests generate an explicitly synthetic fixture and need no training data or final labels. Inspect the [model card](docs/MODEL_CARD.md) before using its probabilities in scenarios.

## রিভিউ শুরু করুন

১. [সিদ্ধান্তের তালিকা](docs/DECISIONS.md) থেকে D01–D13 দেখুন। এগুলো প্রস্তাব। মতামত দেওয়ার সময় সিদ্ধান্তের নম্বর ব্যবহার করতে পারেন।

২. [বাজেটের হিসাব](docs/BUSINESS_RULES.md#settlement-and-correction), [রিট্রাইয়ের তারিখ](docs/BUSINESS_RULES.md#calendar-check) আর [সিমুলেটরের উদাহরণ](docs/BUSINESS_RULES.md#estimates) মিলিয়ে দেখুন। এরপর [মডেল নির্বাচন](docs/ML_DESIGN.md#evaluation-and-freeze) ও [টেস্ট প্ল্যান](docs/TEST_PLAN.md) দেখুন।

৩. কোনো নিয়ম বদলাতে হলে নিচের তালিকা থেকে মূল নথি বেছে নিন। স্কিলগুলো ওই নিয়ম খুঁজে প্রয়োগ করতে সাহায্য করবে। পরীক্ষার ফল পাওয়া গেলে [নির্ধারিত ধাপে](docs/ML_DESIGN.md#evidence-by-phase) রিপোর্ট তৈরি হবে।

## Review map

| Question | Where to look or edit |
|---|---|
| What is approved? | [Requirements](docs/REQUIREMENTS.md) · scope, numbered requirements and acceptance criteria |
| What happens next? | [Project plan](docs/PROJECT_PLAN.md) · dependencies, task sequence, gates and status |
| What needs a decision? | [Decisions](docs/DECISIONS.md) · proposed defaults, alternatives and [open risks](docs/DECISIONS.md#open-risks) |
| What enters and leaves the app? | [Data contract](docs/DATA_CONTRACT.md) · validation, samples, exports and [field dictionary](docs/DATA_CONTRACT.md#field-dictionary) |
| What did the source audit find? | [P1 data quality](docs/DATA_QUALITY_REPORT.md) · verified source, ordered split, class rates, missing values and leakage |
| How can I explore the P1 findings? | [P1 Jupyter notebook](ml/notebooks/p1_data_audit.ipynb) · walkthrough with charts and exercises |
| How do the first models compare? | [P2 experiment report](docs/EXPERIMENT_REPORT.md) · [P2 Jupyter notebook](ml/notebooks/p2_baselines.ipynb) |
| Which candidate will enter final evaluation? | [P3 model improvement report](docs/MODEL_IMPROVEMENT_REPORT.md) · [P3 Jupyter notebook](ml/notebooks/p3_model_improvement.ipynb) |
| How did the frozen model perform on later rows? | [Final evaluation](docs/MODEL_EVALUATION.md) · [Model card](docs/MODEL_CARD.md) · [P4 notebook](ml/notebooks/p4_final_evaluation.ipynb) |
| How is the model selected and assessed? | [ML design](docs/ML_DESIGN.md) · training, [evaluation](docs/ML_DESIGN.md#ranking-unit), [group review](docs/ML_DESIGN.md#group-review), [monitoring](docs/ML_DESIGN.md#monitoring) and limits |
| Which actions are valid and how are totals calculated? | [Business rules](docs/BUSINESS_RULES.md) · ranking, lifecycle, calls, outcomes and scenarios |
| How will the system enforce those rules? | [Architecture](docs/SYSTEM_ARCHITECTURE.md) · [database](docs/SYSTEM_ARCHITECTURE.md#database), [API](docs/SYSTEM_ARCHITECTURE.md#http-api), [security](docs/SYSTEM_ARCHITECTURE.md#security) and [deployment](docs/SYSTEM_ARCHITECTURE.md#deployment) |
| What will the user do? | [Application flow](docs/APPLICATION_FLOW.md) · user journeys and recovery |
| What will the interface look like? | [Design](docs/DESIGN.md) · visual tokens, components and accessibility |
| What evidence is required? | [Test plan](docs/TEST_PLAN.md) · requirement coverage and release checks |
| How should an agent work? | [Agent guide](AGENTS.md) · source precedence, conventions, [task brief](AGENTS.md#reusable-task-brief) and handoff |

## Skill catalogue

Choose by the main output requested. For example, an outcome calculation belongs to the domain skill, its database transaction to backend engineering, and a two-request race test to testing and security. Each file links to the relevant contract. These instructions are local to this project. Automatic discovery depends on the agent.

| Skill | Use for |
|---|---|
| [ml-data-audit](.agents/skills/ml-data-audit/SKILL.md) | Source, split, provenance or leakage review |
| [ml-feature-engineering](.agents/skills/ml-feature-engineering/SKILL.md) | Feature pipeline, variants or training and serving parity |
| [ml-experimentation](.agents/skills/ml-experimentation/SKILL.md) | Backtesting, model search and experiment records |
| [ml-evaluation](.agents/skills/ml-evaluation/SKILL.md) | Ranking metrics, calibration, group sensitivity or final evidence |
| [ml-model-serving](.agents/skills/ml-model-serving/SKILL.md) | Bundle, inference, SHAP or drift checks |
| [backend-engineering](.agents/skills/backend-engineering/SKILL.md) | FastAPI, PostgreSQL, files, migrations or deployment design |
| [frontend-engineering](.agents/skills/frontend-engineering/SKILL.md) | Next.js screens, components, responsiveness and accessibility |
| [leadrank-business-logic](.agents/skills/leadrank-business-logic/SKILL.md) | Lifecycle, rank, retries, budget, outcomes and scenarios |
| [testing-and-security](.agents/skills/testing-and-security/SKILL.md) | Test strategy, account isolation, CI, performance or release checks |
| [code-review](.agents/skills/code-review/SKILL.md) | Read-only review, debugging or requirement traceability |

## Design history

The initial review package was consolidated before coding. The approved requirements remain unchanged. The plan incorporates the backlog, and the agent guide incorporates the build brief. Source definitions live in the data contract. Report protocols live in the ML design until empirical results are available. No software release or model result is implied.
