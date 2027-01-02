# LeadRank

**Which leads should a bank call first, and how many calls can it afford?**

LeadRank ranks anonymous leads by their estimated likelihood of subscribing to a term deposit. Campaign managers can inspect a score, compare budgets and turn a ranking into a daily call list. The team makes calls outside the app and records the outcomes in LeadRank.

[Run locally](#local-development) · [Model evaluation](docs/MODEL_EVALUATION.md) · [Architecture](docs/SYSTEM_ARCHITECTURE.md) · [Documentation](#review-map)

![LeadRank home page showing a synthetic ranking and a two-day call plan](docs/images/home.png)

## From a CSV to a call plan

1. **Review the list.** Upload anonymous IDs and pre-call features. Inspect duplicate, invalid and do-not-contact rows before accepting the eligible leads.
2. **Understand the ranking.** Open a lead to see which inputs raised or lowered the score. Each ranking keeps its model version.
3. **Compare budgets.** At BDT 20 per call, a BDT 100 budget covers five calls. With two calls a day over two days, only four slots are available. Doubling the budget still leaves four slots. Increasing daily capacity to three lets the two plans reach up to five and six people respectively.
4. **Run the campaign.** Generate a daily list, reserve funds and record or correct outcomes. The ledger records charges and refunds. Retrying a successful request cannot charge the same call twice.
5. **Check results.** Review coverage alongside conversion, inspect changes in the input distribution and export CSV and PDF from one report snapshot.

<details>
<summary>Inspect a score and compare two plans</summary>

The screenshots use synthetic leads scored by `leadrank-v1`. In the first image, the signed bars explain the raw score in log-odds. The percentage comes from a separate calibration step.

![Lead detail showing positive and negative contributions to the model score](docs/images/lead-detail.png)

The simulator compares the same ranking under two budgets. These estimates assume one call per person. Retries can reduce unique reach.

![Budget comparison showing five versus six reachable leads at three calls per day](docs/images/simulator.png)

</details>

## How well does the model rank leads?

On six consecutive groups of 1,000 historical leads, the model placed **321 recorded subscribers in the top 600 slots**. Random selection would have placed 228.5 there on average.

| Historical evaluation | Result |
|---|---:|
| Mean Precision@100 | 53.50% |
| Expected Precision@100 under random selection | 38.08% |
| Difference | +15.42 percentage points |
| Precision@100 across individual groups | 11% to 72% |

**The ranking and the probabilities tell different stories.** Across all 6,179 final records, the mean predicted probability was 13.31%, while 38.45% subscribed. Financial forecasts are scenario estimates. The model describes historical associations and cannot establish the effect of a call.

The selected model uses logistic regression, eight pre-call inputs and sigmoid calibration. The [UCI Bank Marketing dataset](https://doi.org/10.24432/C5K306) covers Portuguese campaigns from 2008 to 2010 (Moro, Rita and Cortez, CC BY 4.0). Performance in Bangladesh remains unverified. See the [model card](docs/MODEL_CARD.md), [batch results](docs/MODEL_EVALUATION.md) and [group analysis](docs/MODEL_IMPROVEMENT_REPORT.md#group-sensitivity).

## Architecture

| Directory | Responsibility |
|---|---|
| [frontend](frontend) | Next.js, React and TypeScript. Same-origin API proxy, workspace and Playwright journeys |
| [backend](backend) | FastAPI, PostgreSQL and Alembic. Sessions, ownership, campaign transactions and model serving |
| [shared](shared) | Versioned feature transformations, ranking, explanations and monitoring shared by training and serving |
| [ml](ml) | Offline experiments, ordered evaluation, calibration and model packaging |
| [docs](docs) | Product contracts, technical decisions, measured results and release checks |

PostgreSQL serializes competing campaign updates. The API loads a versioned JSON model and verifies the matching evidence before displaying it. Training runs separately from the web application.

## Local development

Use Python 3.12, uv, Node.js 24, npm 12 and a dedicated PostgreSQL database. The commands below start the app with a **synthetic test model**. This path needs no training data. Its scores differ from the historical model shown above.

From the repository root, install the dependencies and copy the settings template once. These examples use a POSIX shell. In PowerShell, replace the copy step with `if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }`.

```sh
uv sync --locked --project backend
npm --prefix frontend ci
cp -n backend/.env.example backend/.env
```

In `backend/.env`, set `DATABASE_URL` to your local PostgreSQL connection string and `COOKIE_SECURE=false` for local HTTP. Keep `APP_ORIGIN=http://127.0.0.1:3000`. Use a database role that can create the schema objects.

Run migrations and start the synthetic API in the first terminal.

```sh
uv run --directory backend --locked python -m alembic upgrade head
uv run --directory backend --locked python -m scripts.serve_test_api
```

In a second terminal, from the repository root, start the frontend.

```sh
npm --prefix frontend run build
npm --prefix frontend run start -- --hostname 127.0.0.1 --port 3000
```

Open [LeadRank locally](http://127.0.0.1:3000) and choose **Explore demo**. To try the daily workflow, sign up locally, create a campaign and download its synthetic sample CSV. [Setup, model options and troubleshooting](docs/DEVELOPMENT.md) cover the verified bundle and test commands.

## Review map

| Topic | Documentation |
|---|---|
| Product | [Requirements](docs/REQUIREMENTS.md) · [Application flow](docs/APPLICATION_FLOW.md) · [Design](docs/DESIGN.md) |
| Implementation | [Architecture and API](docs/SYSTEM_ARCHITECTURE.md#http-api) · [Business rules](docs/BUSINESS_RULES.md) · [File and prediction contracts](docs/DATA_CONTRACT.md) |
| ML methodology | [ML design](docs/ML_DESIGN.md) · [Data quality](docs/DATA_QUALITY_REPORT.md) · [Baselines](docs/EXPERIMENT_REPORT.md) · [Model selection](docs/MODEL_IMPROVEMENT_REPORT.md) |
| Jupyter notebooks | [Data audit](ml/notebooks/p1_data_audit.ipynb) · [Baselines](ml/notebooks/p2_baselines.ipynb) · [Selection](ml/notebooks/p3_model_improvement.ipynb) · [Evaluation](ml/notebooks/p4_final_evaluation.ipynb) |
| Verification | [Development guide](docs/DEVELOPMENT.md) · [Test plan and evidence](docs/TEST_PLAN.md) · [CI workflow](.github/workflows/ci.yml) |
| Release | [Project status](docs/PROJECT_PLAN.md) · [Decision records](docs/DECISIONS.md) · [Release notes](docs/RELEASE_NOTES.md) |

**Release status** · Local candidate `0.1.0-rc.1`. Hosted deployment and real password-reset email delivery remain unverified.
