# CivicAI

**AI-driven civic grievance management and automated escalation for smart ward governance**

Residents report civic issues with a description, a place and an optional photo. CivicAI sends each complaint to a department and an
officer, sets deadlines, escalates missed ones, and lets the resident confirm or reject the fix. It also predicts which complaints are
likely to run late and shows department heads where reporting or service differs between wards.

This is an academic prototype. It is not connected to any municipal service.

- [Research contribution](#research-contribution)
- [Features](#features)
- [Architecture](#architecture)
- [Installation](#installation)
- [Configuration](#configuration)
- [API](#api)
- [Model training and experiments](#model-training-and-experiments)
- [Testing](#testing)
- [Limitations](#limitations)
- [Future scope](#future-scope)

## Research contribution

Topic: *Equity-aware predictive grievance management using multimodal AI and adaptive escalation.*

The individual parts are known methods. The contribution is combining them in one working system and testing them on real complaints
under rules that prevent leakage, with results that include what did not work.

| Question | Finding (NYC 311, 2025: Queens / Brooklyn) |
|---|---|
| Can late complaints be predicted at submission? | Moderately. ROC-AUC 0.709 / 0.724, against 0.636 / 0.638 for a historical-rate lookup. |
| Is the proposed model better than plain gradient boosting? | Not consistently (0.698 / 0.731). Its probabilities are better calibrated: error 0.040 / 0.016, against 0.073 / 0.070. |
| Do early warnings serve all areas equally? | No. Recall differs by 6.0 / 6.5 points between poverty groups. Separate thresholds did **not** fix it. |
| Does the model help when staff check only a few complaints a day? | In Queens, yes; in Brooklyn, **no**. At 10 a day, 66% / 52% of its picks ran late, against 58% / 65% for the lookup. |
| Can a drop in reporting be told apart from a citywide change? | In New York, yes: false alarms fell from 24.5% / 21.7% to 7.5% / 7.1%. In Bengaluru, **only partly** (below). The drops were artificial. |
| Can repeat reports be predicted at closure? | ROC-AUC 0.759 / 0.733, but a simple lookup is nearly as good (0.753 / 0.727). |

These results are for New York. The reporting-drop method was repeated, unchanged, on 198 Bengaluru wards for each year from 2021 to 2025. It caught 33–52%
of weeks in which reports were halved, against about 99% in New York, and the citywide adjustment clearly lowered false alarms in two of the five years.
Bengaluru wards receive far fewer reports: a median of 7–21 a week, against more than 200 per New York district.

An alert redesigned for small wards, chosen on 2024 data and tested once on 2025, found 60% of halved wards within 4 weeks, against 47% for the earlier rule, with slightly fewer
alerts. It is slower in the first week, and the gain was smaller when only resident channels were counted ([report](research_results/small_wards/REPORT.md)).

| Document | Content |
|---|---|
| [PROJECT_AUDIT.md](PROJECT_AUDIT.md) | State of the original code, problems found, roadmap |
| [LITERATURE_REVIEW.md](LITERATURE_REVIEW.md) | Related work |
| [RESEARCH_GAP.md](RESEARCH_GAP.md) | Gaps, research questions, claims to avoid |
| [PROPOSED_METHODOLOGY.md](PROPOSED_METHODOLOGY.md) | Methods and formulas |
| [EXPERIMENTAL_DESIGN.md](EXPERIMENTAL_DESIGN.md) | Data, leakage rules, experiments, results, threats to validity |
| [research_results/](research_results/) | Tables and figures |

## Features

| Role | Can do |
|---|---|
| Citizen | Report with suggested category and wording, follow progress and deadlines, close or reopen after a fix, withdraw |
| Officer | Acknowledge, start and resolve assigned work, attach evidence, see the risk of running late and why |
| Department head | Assign and reassign, handle escalations, view analytics, map and ward equity for the department |
| Administrator | All departments, users, settings, audit log, risk model retraining |

How the automated parts work, and how far they go:

| Part | Method | Status |
|---|---|---|
| Category, severity, wording | Google Gemini in live mode; keyword rules in demo mode | Demo mode does not examine photos. Live accuracy has not been measured. |
| Duplicates | TF-IDF text similarity, distance and category | Working |
| Priority | Weighted score of five visible factors; repeat reports count distinct residents | Working |
| Risk of running late | Gradient boosting once there is enough history, otherwise the category's past rate | Working; the app model learns from the app's own data |
| Risk explanation | Exact Shapley values | Shown only when the gradient-boosting model is active |
| Escalation | Scheduler checks acknowledgement and resolution deadlines | Working |
| Ward equity | Late rate, resolution time and drops in reporting by ward | Working. After 48 weeks of history it uses the redesigned alert, which still missed 4 in 10 halved wards in tests. Before that, a weaker weekly rule |
| Evidence check | Image hash finds reused photos | Does **not** judge whether the repair was done |

## Architecture

```text
 Browser: React, TypeScript, Tailwind, Recharts, Leaflet
    │  REST + JWT
 FastAPI ── access rules ── services ── SQLAlchemy ── SQLite or PostgreSQL
    │                         ├─ ai, duplicate, priority, assignment
    │                         ├─ sla_risk, equity, evidence
    │                         └─ storage (local folder or Supabase)
    └─ APScheduler: deadlines, waiting complaints, model retraining

 ml/ (offline): NYC 311 download → features → models → evaluation → research_results/
```

```text
backend/app/     api, core, models, schemas, services, workers
backend/seed.py  demo data
frontend/src/    components, context, hooks, layouts, pages, services, utils
ml/              research pipeline
tests/           backend and ml
```

The offline research models and the app's risk model are separate. New York data is never used to score complaints in the app.

## Installation

You need Python 3.12, Node.js 18 or newer, and npm.

```bash
git clone https://github.com/46shahid/AI-Driven-Civic-Grievance-Management-and-Automated-Escalation-System-for-Smart-Ward-Governance1.git
cd AI-Driven-Civic-Grievance-Management-and-Automated-Escalation-System-for-Smart-Ward-Governance1

# Backend
cd backend
python -m venv venv
source venv/bin/activate            # Windows: .\venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env                # Windows: Copy-Item .env.example .env
python seed.py                      # optional demo data
uvicorn app.main:app --reload --port 8000
```

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. API documentation is at <http://localhost:8000/docs>.

Demo accounts, all with the password `Demo@123`. Do not load them on a public server.

| Role | Email |
|---|---|
| Citizen | citizen@civicai.demo |
| Officer | roads.officer@civicai.demo |
| Department head | roads.head@civicai.demo |
| Administrator | admin@civicai.demo |

`docker compose up --build` starts the same app with PostgreSQL. This configuration was reviewed but has not been run since the latest changes.

## Configuration

Set these in `backend/.env`. Never commit that file.

| Variable | Purpose | Default |
|---|---|---|
| `JWT_SECRET` | Signs logins. **Set a long random value.** | placeholder |
| `USE_SQLITE`, `SQLITE_PATH` | Use SQLite, and its file | `true`, `./civicai.db` |
| `DATABASE_URL` | PostgreSQL address when `USE_SQLITE=false` | local server |
| `AI_MODE` | `demo` or `live` | `demo` |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Needed for live mode | empty key |
| `STORAGE_PROVIDER`, `LOCAL_UPLOAD_DIR` | `local` or `supabase`, and the local folder | `local`, `../uploads` |
| `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `SUPABASE_BUCKET` | Supabase storage | empty |
| `CORS_ORIGINS` | Sites allowed to call the API | localhost |

Deadlines, duplicate limits, priority weights and the early-warning threshold start from `.env` or built-in values. An administrator
can change them under **System settings**. In live mode, complaint text and photos are sent to Google.

For the frontend, `VITE_API_BASE_URL` sets the API address of a build, and `VITE_PROXY_TARGET` sets where the development server sends API calls.

## API

Interactive documentation: `/docs`. Send `Authorization: Bearer <token>` with every call except register and login. Responses have the
form `{ "success", "message", "data" }`.

| Area | Endpoints |
|---|---|
| Accounts | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` |
| Complaints | `GET, POST /api/complaints`; `GET, PUT, DELETE /api/complaints/{id}` |
| Workflow, under `/api/complaints/{id}` | `POST /assign`, `/reassign`, `/acknowledge`, `/status`, `/resolve`, `/close`, `/reopen` |
| Details, under `/api/complaints/{id}` | `GET /assignment`, `/assignable-officers`, `/duplicates`, `/priority`, `/risk-explanation`, `/escalations`, `/resolution` |
| Assistance | `POST /api/ai/analyze-image`, `POST /api/ai/generate-complaint`, `POST /api/uploads/image` |
| Escalations | `GET /api/escalations`, `POST /api/escalations/{id}/acknowledge` |
| Dashboards | `GET /api/dashboard/{citizen,officer,department,admin}` |
| Analytics | `GET /api/analytics/{complaints,departments,status,priority,escalations,wards,locations,equity,sla-risk}`, `POST /api/analytics/sla-risk/retrain` |
| Notifications | `GET /api/notifications`, `POST /api/notifications/{id}/read` |
| Administration | `/api/admin/users`, `/api/admin/departments`, `/api/settings`, `GET /api/audit-logs` |

## Model training and experiments

**In the app.** The risk model trains at startup, every six hours, and when an administrator selects **Retrain model**. Until there is
enough finished work, it uses simpler estimates and says so.

**Research pipeline.** From the repository root:

```bash
pip install -r backend/requirements.txt -r requirements-ml.txt
python -m ml.download_nyc311 --borough QUEENS --out data/nyc311_queens.csv.gz
python -m ml.run_research --data data/nyc311_queens.csv.gz --out results/queens
```

Use `--borough BROOKLYN` for the second borough. `python -m ml.run_research --synthetic --out results/synthetic` checks that the pipeline
runs; its numbers are not results.

```bash
python -m ml.daily --features results/queens/features_<hash>.pkl --out results/queens   # daily review list
python -m ml.bengaluru --download --data data/bengaluru.csv.gz
python -m ml.bengaluru --data data/bengaluru.csv.gz --year 2025 --report --out results/bengaluru
python -m ml.small_wards --stage select && python -m ml.small_wards --stage test         # small-ward alert
```

The Bengaluru data was compiled by V. Mathew ([source](https://github.com/Vonter/bbmp-citizen-grievances)) under the Open Database License 1.0.

Method in short:

- Data is split by time. Features use only what was known when the complaint was made, and a label is used only once its outcome could be observed.
- The target is the 75th percentile of earlier resolution times for the complaint type. It is not an official deadline.
- Each model is compared with simple baselines. Reports cover precision, recall, F1, confusion matrices, calibration, ablation, fairness and SHAP.
- Semi-synthetic and synthetic experiments are labelled and kept separate from real results.

[EXPERIMENTAL_DESIGN.md](EXPERIMENTAL_DESIGN.md) has the full protocol. Use [research_results/](research_results/) in papers: the older
`results_queens/`, `results.zip` and `results_all.zip` contain a time-window error.

## Testing

```bash
pytest                              # 79 backend and ML tests, from the repository root
cd frontend && npm run build        # type check and production build
```

The interface was also checked in Chrome: every page for every role at 1440 pixels (light and dark), 768 (light) and 360 (dark), with
automated accessibility rules (axe), plus a full complaint lifecycle. Automated rules do not replace testing with assistive technology users.

## Limitations

- Prediction, fairness and duplicate results are from New York only. The public Bengaluru data has no closing date, so only the reporting-drop method could be
  tested on it. Demo wards are illustrative.
- A ward with few reports can go quiet without an alert. No alert does not mean that reporting is normal. The alert was tested with 198 wards; with only a few, one silent ward
  distorts the comparison with the others.
- There is no labelled photo set, so image classification and repair verification have not been evaluated.
- Counting distinct residents stops one person inflating a complaint. It does not stop one person with many accounts.
- A reporting drop is a prompt to check, not proof of under-reporting.
- PostgreSQL, Docker and live Gemini mode were not tested with the latest changes.
- There is no login rate limit, password reset or database migration tool yet. These are needed before public use.
- Maps load from OpenStreetMap, so they need an internet connection.

## Future scope

- A pilot with a municipal partner, using real ward boundaries and complaint history
- A consented, labelled photo set to evaluate image analysis and before-and-after repair checks
- Complaint entry by voice and in Indian languages
- A test of whether explanations improve officers' decisions
- SMS and email notifications
- Login rate limits, password reset and versioned database migrations
