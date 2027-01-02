# Development guide

Start with the [local quickstart](../README.md#local-development). Use a disposable PostgreSQL database for tests. Keep credentials, reset links, uploads, datasets and trained artifacts outside version control. The [CI workflow](../.github/workflows/ci.yml) pins the tool versions used for automated checks.

## Configuration

Use [backend/.env.example](../backend/.env.example) as the template for `backend/.env`. Start backend commands from `backend/` or use `uv run --directory backend` so that relative paths resolve correctly. In Windows PowerShell, use `npm.cmd` if the npm PowerShell wrapper is disabled.

| Setting | Behaviour |
|---|---|
| `DATABASE_URL` | PostgreSQL URI in the form `postgresql://USER:PASSWORD@127.0.0.1:5432/leadrank`. Create the database first. The migration role needs DDL privileges. |
| `APP_ORIGIN` | Use the exact browser origin. Mixing `localhost` and `127.0.0.1` can break session or origin checks. |
| `COOKIE_SECURE` | Defaults to true. Use false only for local HTTP. |
| `RESET_DELIVERY` | Defaults to `disabled`. The `local` adapter writes a message to the ignored `.local/mail/` directory. Treat the link as a credential and remove the message after use. |
| `MODEL_DIRECTORY` | Path to the versioned bundle for `scripts.serve_api`. The synthetic launcher generates its own fixture. |
| `LEADRANK_API_ORIGIN` | Optional frontend build setting. The [Next.js proxy](../frontend/next.config.ts) defaults to `http://127.0.0.1:8000`. Rebuild when changing it. |

For interactive development in `frontend/`, run `npm run dev -- --hostname 127.0.0.1 --port 3000` and open the configured browser origin. Use the production build and `npm run start` to exercise the query-redacting launcher. Use only synthetic accounts and anonymous sample files.

## Choose a model

| Purpose | Command from the repository root | Expected result |
|---|---|---|
| Explore the app or run browser checks | `uv run --directory backend --locked python -m scripts.serve_test_api` | Generated `synthetic-e2e-v1` model and fixture reports. No training or measured performance. |
| Run the evaluated model | `uv run --directory backend --locked python -m scripts.serve_api` | Loads the separately supplied `leadrank-v1` bundle with `MODEL_DIRECTORY=../artifacts/models/leadrank-v1`. |
| Check connectivity without scoring | `uv run --directory backend --locked python -m scripts.serve_api --allow-no-model` | Leave the model path unset. Sample generation and scoring are unavailable. |

Run only one API at a time on port 8000. A clone excludes the trained bundle, private data and release archives. For the evaluated model, check the [release digests](RELEASE_NOTES.md#compatibility-and-contents). The monitoring extension provides matching reference counts and documents. A version mismatch leaves the affected evidence unavailable.

To explore the research, start with the saved [notebooks](../ml/notebooks) and [data audit](DATA_QUALITY_REPORT.md#reproduce-the-development-audit). The [baseline](EXPERIMENT_REPORT.md#reproduce) and [model selection](MODEL_IMPROVEMENT_REPORT.md#frozen-candidate-and-reproduction) instructions use development partitions. The final evaluation is complete. Use its [published aggregates](MODEL_EVALUATION.md) and keep final labels out of notebooks, tests and repeat runs.

## Verify the application

From the repository root, run each Python suite in its own locked environment.

```sh
uv sync --locked --project shared
uv sync --locked --project ml
uv run --directory backend --locked ruff check ..
uv run --directory backend --locked ruff format --check ..
uv run --directory backend --locked python -m mypy
uv run --directory shared --locked python -m pytest
uv run --directory ml --locked python -m pytest
uv run --directory backend --locked python -m pytest
```

PostgreSQL tests create isolated schemas and require permission to create and drop them. Database tests can skip without a connection string. Avoid overlapping retention suites on the same database because maintenance locks are database-wide.

For frontend checks, stop manual services on ports 8000 and 3100. Keep PostgreSQL running with migrations applied. From `frontend/` run the following commands.

```sh
npm run lint
npm run format:check
npm run typecheck
npm run test:security
npm run build
npm exec -- playwright install chromium
npm run test:e2e
```

Playwright starts the synthetic API and serves the production build at `http://127.0.0.1:3100`. The test launcher overrides the browser origin and writes reset messages to a separate test outbox. Traces can contain session data. Keep traces private.

## Troubleshooting

| Symptom | Check |
|---|---|
| Home shows an unavailable API | Check `/api/v1/health` through the frontend, then verify the proxy destination and API process. |
| Health works but `/api/v1/ready` returns 503 | Check PostgreSQL connectivity, migrations and the required model. The current schema is `0006_release`. |
| The demo differs from the screenshots | Inspect the model version in the readiness response. The test fixture has different weights and evidence. |
| A session fails on local HTTP | Match the browser URL to `APP_ORIGIN`, check `COOKIE_SECURE` and restart the API after changing settings. |
| No email arrives | The default adapter sends nothing. Local recovery uses the file outbox. Provider delivery is a separate [release gate](RELEASE_NOTES.md#outstanding-gates). |

## Local release review

Use a dedicated test database with the evaluated bundle, the production frontend on port 3000 and API on port 8000. The native Windows load test measures the API listener process. Keep port 8101 free for isolated recovery. From `backend/` in PowerShell, run the following commands.

```powershell
$apiProcessId = (Get-NetTCPConnection -State Listen -LocalPort 8000).OwningProcess
uv run --locked python -m scripts.release_rehearsal --api-pid $apiProcessId
uv run --locked python -m scripts.release_package
```

Use a fresh `--output` directory under `.local/release/` for each subsequent package. Preserve the verified recovery pair. The scripts exercise synthetic workflows and produce aggregate receipts and checksums. See the [recovery procedure](RELEASE_NOTES.md#reproduction-and-recovery-target) for what the rehearsal covers.
