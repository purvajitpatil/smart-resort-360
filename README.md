# Smart Resort 360

[![CI](https://github.com/purvajitpatil/smart-resort-360/actions/workflows/ci.yml/badge.svg)](https://github.com/purvajitpatil/smart-resort-360/actions/workflows/ci.yml)

**Resort operations platform with separate guest and staff web apps on one FastAPI backend.** Guests ask for things in chat; the backend decides the department, priority and deadline, escalates what is late, and remembers what each guest likes.

`Python` `FastAPI` `SQLAlchemy` `React 19` `TypeScript` `Tailwind CSS` `Docker`

Built for a Smart India Hackathon problem statement on hospitality and guest experience.

## Screenshots

**Guest app**

| Stay | Assistant | Requests | Preferences |
|---|---|---|---|
| ![Room, stay dates and what was prepared](screenshots/guest-home.png) | ![Assistant that turns a message into a request](screenshots/guest-assistant.png) | ![Requests with their deadlines](screenshots/guest-requests.png) | ![Learned preferences with confidence](screenshots/guest-preferences.png) |

**Staff dashboard**

![Staff dashboard](screenshots/staff-dashboard.png)

| Request board | Escalations |
|---|---|
| ![Request board](screenshots/staff-requests.png) | ![Escalations](screenshots/staff-escalations.png) |

| Revenue | Guest sentiment |
|---|---|
| ![Revenue](screenshots/staff-revenue.png) | ![Guest sentiment](screenshots/staff-sentiment.png) |

Screens show the demo resort data that comes with the project.

## Highlights

- **Request routing by type and time of day.** Between 23:00 and 06:00 hotel time everything goes to the duty desk, and a complaint that stops a guest sleeping gets a 15-minute deadline. The API can explain each routing decision.
- **Escalation ladder.** Overdue requests move from department to supervisor, duty manager and general manager, on a shorter ladder at night.
- **Guest memory.** Preferences are learned from repeated requests, with a [confidence](#how-sure-is-a-learned-preference) that grows each time. Guests can see, correct and delete them, one by one or all at once.
- **Explainable recommendations.** Places are ranked on six weighted factors (interest, popularity, rating, value, weather, local discovery), and the reasons are stored with each result.
- **Safe when many people act at once.** Two staff members cannot complete the same request twice, stock counts every completion, and simultaneous requests all get their own number.
- **63 API endpoints and 117 backend tests**, run in CI on SQLite and on PostgreSQL with at least 80% line coverage.

## How it works

```mermaid
flowchart LR
  G[Guest app<br/>React, :5173] -->|REST + JWT| A[FastAPI, :8000]
  S[Staff dashboard<br/>React, :5174] -->|REST + JWT| A
  A --> C[Concierge<br/>rules + tool calls]
  A --> E[Routing and escalation]
  A --> M[Guest memory]
  A --> R[Recommendations<br/>and trip planner]
  A --> D[(SQLite or PostgreSQL)]
```

The concierge is rule-based by default: it matches the message to an intent and runs a real tool, such as creating a request or planning a trip. With an OpenAI-compatible key it uses a language model to phrase the reply from the same tool results, and falls back to the rules if that fails.

### How sure is a learned preference?

`confidence = 1 - 0.55^n`, where *n* is the number of matching requests, with a maximum of 0.95.

| Matching requests | 1 | 2 | 3 | 4 | 5 or more |
|---|---|---|---|---|---|
| Confidence | 0.45 | 0.70 | 0.83 | 0.91 | 0.95 |

Each further request removes 45% of the remaining doubt. One request can be chance, so it is shown to staff as a suggestion. From 0.65, that is from two requests, it becomes a preparation step. The value 0.55 was chosen by hand for that behaviour and is not fitted to guest data. A preference that the guest states directly starts at 0.75, and a guess from similar guests never exceeds 0.34, so it cannot outrank something observed.

### Data model

The main tables; [all of them are listed here](docs/DATABASE.md).

```mermaid
erDiagram
  users ||--o| guest_profiles : "is a guest"
  users ||--o| staff : "is staff"
  hotels ||--o{ rooms : has
  guest_profiles ||--o{ stays : has
  rooms ||--o{ stays : hosts
  stays ||--o{ service_requests : raises
  staff ||--o{ service_requests : "is assigned"
  service_requests ||--|{ request_status_history : records
  guest_profiles ||--o{ guest_memories : "is remembered by"
  guest_profiles ||--o{ itineraries : plans
```

### Staff pages

| Staff page | What it does |
|---|---|
| Requests, Escalations | Work queue, deadlines, and an explanation of each routing decision |
| Guest memory, Segments | Preferences with confidence, and suggested preparation before check-in |
| Inventory | Stock used up by completed requests, with reorder flags |
| Pricing, Revenue | Rule-based room rates in which every factor is named |
| Schedule, Sentiment | Rota gaps against forecast occupancy, and guest ratings |

## Run it

You need Python 3.13 and Node.js 20 or later. No API key is required.

```bash
git clone https://github.com/purvajitpatil/smart-resort-360.git
cd smart-resort-360

# API
cd backend
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload                        # http://localhost:8000/docs

# in two more terminals, from the repository root
cd apps/guest-web && npm install && npm run dev          # http://localhost:5173
cd apps/staff-dashboard && npm install && npm run dev    # http://localhost:5174
```

The database is created and filled with sample data on the first start. Demo accounts, for local use only:

| Role | Email | Password |
|---|---|---|
| Guest | guest@smartresort360.demo | DemoGuest!2026 |
| Manager | manager@smartresort360.demo | DemoManager!2026 |

`docker compose up --build` is set up to run the same apps with PostgreSQL.

## Tests

```bash
cd backend && python -m pytest -q

# the same tests on PostgreSQL; the database is emptied
TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/scratch python -m pytest -q
```

`tests/test_concurrency.py` starts up to ten requests at the same moment, each on its own database connection.

## Project structure

```
backend/app/api          endpoints
backend/app/services     routing, memory, recommendations, planner, pricing, ...
backend/app/models       SQLAlchemy models
backend/tests            117 tests
apps/guest-web           guest app
apps/staff-dashboard     staff app
data/pois                places in Jaipur used by the planner
docs                     API, architecture, database, setup
```

## Limits

- Sample data covers one fictional hotel in Jaipur. Weather comes from seeded events.
- Payments and WhatsApp messages are not connected to real services.
- "Predictive maintenance", pricing and rota planning are transparent rules, not trained models.
- The Docker Compose stack has not been tested end to end; the API itself is tested on PostgreSQL 16.
- The web apps have no tests; CI checks their types and builds them.

More: [Architecture](docs/ARCHITECTURE.md) · [API](docs/API.md) · [Database](docs/DATABASE.md) · [Setup](docs/SETUP.md)
