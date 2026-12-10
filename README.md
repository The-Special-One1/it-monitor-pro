# 🖥️ IT Monitor Pro

> Production-ready **IT monitoring & incident management** system with REST API, JWT authentication, real-time system metrics, SLA-based escalation, web dashboard, and technician CLI.

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.0+-000000.svg?logo=flask)](https://flask.palletsprojects.com/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0+-red.svg)](https://www.sqlalchemy.org/)
[![JWT](https://img.shields.io/badge/Auth-JWT-yellow.svg)](https://jwt.io/)
[![Tests](https://img.shields.io/badge/Tests-120%20passed-success.svg)](#-testing)
[![Coverage](https://img.shields.io/badge/Coverage-85%25-brightgreen.svg)](#-testing)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## 📋 Overview

**IT Monitor Pro** is a back-end service designed for IT operations teams that need to:

- 🔍 **Monitor** infrastructure in real time (CPU, memory, disk, network)
- 🚨 **Detect** anomalies using configurable thresholds
- 🎫 **Track** incidents with SLA-based escalation rules
- 🔐 **Secure** all operations behind JWT authentication
- 📊 **Expose** everything through a clean RESTful API
- 🖥️ **Visualise** it all in a web dashboard (Flask + Chart.js)
- 🛠️ **Operate** from a terminal with the technician CLI

Built with industry-standard tools (Flask, SQLAlchemy, psutil, Marshmallow) following best practices: Application Factory pattern, Blueprint-based modularity, global error handlers, OWASP-aware authentication.

---

## 🎯 Key Features

| Feature | Status | Description |
|---------|--------|-------------|
| 🔐 JWT Authentication | ✅ | Access + refresh tokens, bcrypt password hashing |
| 👥 User management | ✅ | Register, login, role-based (admin/support/user) |
| 📡 System metrics | ✅ | CPU, memory, disk, network via `psutil` |
| 🚦 Threshold-based status | ✅ | Auto-classification: OK / WARNING / CRITICAL |
| 🌐 RESTful API | ✅ | Versioned endpoints under `/api/v1/` |
| 🗄️ Incidents database | ✅ | Full CRUD, filters, pagination, soft-delete, RBAC |
| 🚨 Alert engine | ✅ | 4 rules, idempotent auto-incident creation, auto-resolve |
| 📈 SLA escalation API | ✅ | SLA breach queries + default SLA per severity |
| 🖥️ Web dashboard | ✅ | Live charts (Chart.js, vendored), session login, incident KPIs |
| 🛠️ Technician CLI | ✅ | Click + Rich: metrics, incidents, alert engine from the terminal |
| 📮 Postman collection | ✅ | Auth + metrics + incidents + alerts, auto token management |
| 🧪 Unit testing | ✅ | 120 tests, 85% coverage (dashboard module at 95%) |
| 🐳 Docker deployment | 🔜 | Planned (Phase 3) |
| 📜 Structured logging | 🔜 | Planned (Phase 3) |
| 🔄 CI/CD pipeline | 🔜 | Planned (Phase 3) |

---

## 🏗️ Architecture

```text
+------------------------------------------------------------------+
|                        IT Monitor Pro                             |
+------------------------------------------------------------------+
|                                                                    |
|  +------------+ +------------+ +------------+ +--------------+    |
|  |  Auth API  | | Metrics API| |Incidents API| | Alerts API   |    |
|  |  /auth/*   | | /metrics/* | | /incidents/*| | /alerts/*    |    |
|  +-----+------+ +-----+------+ +-----+------+ +------+-------+    |
|        |              |              |                |            |
|  +-----v--------------v--------------v----------------v-------+    |
|  |           Flask Application Factory                        |    |
|  |   (JWT manager · Error handlers · Blueprints · Sessions)  |    |
|  +-----+---------------------+-------------------+-----------+    |
|        |                     |                   |                |
|  +-----v------+   +----------v---------+   +------v-------+      |
|  |  Models    |   |     Services       |   |    Web UI    |      |
|  | User,      |   | SystemMonitor      |   | /dashboard/* |      |
|  | Incident   |   | AlertEngine+Rules  |   | Jinja+Chart  |      |
|  +-----+------+   +----------+---------+   +--------------+      |
|        |                     |                                   |
|  +-----v------+       +------v------+      +--------------+      |
|  | SQLAlchemy |       |   psutil    |      |  CLI (click) |      |
|  |  (SQLite)  |       | (OS calls)  |      |  python -m   |      |
|  +------------+       +-------------+      |  cli         |      |
|                                            +--------------+      |
+------------------------------------------------------------------+
```

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- Linux / WSL2 / macOS (Windows native should work but is untested)
- `pip` and `venv`

### 1. Clone and set up

```bash
git clone https://github.com/The-Special-One1/it-monitor-pro.git
cd it-monitor-pro

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env with your secrets (JWT_SECRET_KEY, etc.)
```

### 3. Run the server

```bash
flask --app app.py run --debug
```

Server starts at `http://127.0.0.1:5000`. The SQLite database is created
automatically in `instance/dev.db` on first run.

### 4. Verify it's working

```bash
curl http://127.0.0.1:5000/
```

You should get a JSON response with available endpoints.

### 5. Open the web dashboard

Visit **`http://127.0.0.1:5000/dashboard`** and sign in with the account
you created (see below). You'll see live CPU/memory/disk charts, network
I/O, incident KPIs and the most recent incidents.

---

## 🔐 Authentication Flow

### Register a new user (admin example)

```bash
curl -X POST http://127.0.0.1:5000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@itmonitor.com",
    "password": "StrongPass1",
    "full_name": "Admin User",
    "role": "admin"
  }'
```

### Login and obtain JWT tokens

```bash
curl -X POST http://127.0.0.1:5000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@itmonitor.com","password":"StrongPass1"}'
```

Response:

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "Bearer",
  "user": { "id": 1, "email": "admin@itmonitor.com", "role": "admin" }
}
```

### Call a protected endpoint

```bash
TOKEN="eyJhbGciOiJIUzI1NiIs..."

curl -H "Authorization: Bearer $TOKEN" \
  http://127.0.0.1:5000/api/v1/metrics/system
```

---

## 📡 API Endpoints

### Public

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | API discovery |
| `GET` | `/api/v1/health` | Service liveness check |
| `GET` | `/api/v1/health/db` | Readiness check (DB reachable?) |
| `POST` | `/api/v1/auth/register` | Create a new user |
| `POST` | `/api/v1/auth/login` | Obtain access + refresh tokens |

### Protected (require `Authorization: Bearer <token>`)

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/v1/auth/me` | Get current user profile |
| `POST` | `/api/v1/auth/refresh` | Get a new access token |
| `GET` | `/api/v1/metrics/health` | Aggregated subsystems status |
| `GET` | `/api/v1/metrics/system` | Full snapshot (CPU + RAM + disk + net) |
| `GET` | `/api/v1/metrics/cpu` | CPU usage + frequency + cores |
| `GET` | `/api/v1/metrics/memory` | RAM + swap usage |
| `GET` | `/api/v1/metrics/disk` | Per-partition disk usage |
| `GET` | `/api/v1/metrics/network` | Network I/O counters |

### Incidents (JWT required)

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/incidents` | Create incident (SLA auto-applied) |
| `GET` | `/api/v1/incidents` | List + filter (`status`, `severity`, `category`, `source`, `page`, `per_page`) |
| `GET` | `/api/v1/incidents/<id>` | Get one incident |
| `PATCH` | `/api/v1/incidents/<id>` | Update (assign, change status, …) |
| `DELETE` | `/api/v1/incidents/<id>` | Soft delete (admin only) |

### Alerts (JWT required; `run` needs admin)

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/alerts/run` | Trigger one alert-engine cycle (admin) |
| `GET` | `/api/v1/alerts/sla-breached` | List incidents past their SLA |
| `GET` | `/api/v1/alerts/rules` | Introspect active rules + thresholds |

### Web dashboard (session cookie, browser)

| Method | Path | Description |
|--------|------|-------------|
| `GET/POST` | `/dashboard/login` | Form login |
| `GET` | `/dashboard/logout` | Destroy session |
| `GET` | `/dashboard` | Overview: live charts + incident KPIs |
| `GET` | `/dashboard/incidents` | Filterable incidents table |
| `GET` | `/dashboard/api/metrics` | JSON snapshot polled by the charts |

---

## 🖥️ Web Dashboard

Server-rendered with **Jinja2 templates** and **Chart.js** (vendored locally —
no external CDN, works offline):

- **Session-based auth** — signed cookie, separate from API JWTs; open-redirect
  guarded `?next=` handling
- **Live charts** — CPU & memory line history, per-partition disk bars,
  refreshed every 5 s from `/dashboard/api/metrics`
- **Incident KPIs** — open, in-progress, critical, SLA-breached, resolved today
- **Incidents table** — filter by status/severity, SLA-breach highlighting,
  pagination
- **Dark ops theme** — dense, keyboard-friendly, no framework

```bash
# after starting the server:
open http://127.0.0.1:5000/dashboard   # or just browse there
```

---

## 🛠️ Technician CLI

`python -m cli` gives technicians a Rich-powered terminal interface to the
same API (login tokens stored in `~/.it-monitor-pro/token.json`, chmod 600,
auto-refreshed when expired):

```bash
python -m cli --help

# auth
python -m cli login --email admin@itmonitor.com        # prompts for password
python -m cli whoami
python -m cli logout

# metrics
python -m cli metrics                # full snapshot
python -m cli metrics cpu            # system|cpu|memory|disk|network|health
python -m cli health                 # API liveness (no auth)

# incidents
python -m cli incidents list --status OPEN --severity CRITICAL
python -m cli incidents show 1
python -m cli incidents create --title "Mail server disk full" \
    --description "Exchange disk at 92% usage" --severity HIGH --category DISK
python -m cli incidents update 1 --status IN_PROGRESS --assign 2

# alerting (admin)
python -m cli alerts run
python -m cli alerts sla
python -m cli alerts rules
```

Configuration via environment variables:

| Variable | Default | Purpose |
|----------|---------|---------|
| `IT_MONITOR_URL` | `http://127.0.0.1:5000` | API base URL |
| `IT_MONITOR_HOME` | `~/.it-monitor-pro` | Token store directory |

---

## 📮 Postman Collection

A ready-to-use Postman Collection is included.

1. Import both files from the [`postman/`](postman/) folder:
   - `IT-Monitor-Pro.postman_collection.json`
   - `IT-Monitor-Pro.postman_environment.json`
2. Select the **`IT Monitor Pro - Local`** environment.
3. Run **`Authentication / Login (auto-save token)`** — the access token is saved automatically.
4. All other requests work immediately.

Folders: **Discovery · Authentication · Monitoring · Incidents · Alerts**.

---

## 🧪 Testing

The project uses **pytest** with **pytest-cov** for coverage reporting.

### Run all tests

```bash
pytest -v
```

### Run with coverage

```bash
pytest --cov=app --cov-report=term-missing
```

### Current test stats

```text
collected 120 items

tests/test_system_monitor.py ....   [pass]
tests/test_incidents_api.py .....   [pass]
tests/test_alerting.py ........     [pass]
tests/test_dashboard.py .......     [pass]
tests/test_cli.py .............     [pass]

======================= 120 passed in ~39s ========================

Name                             Stmts   Miss  Cover
-----------------------------------------------------
app/web/routes.py                   81      4    95%
app/services/alerting/engine.py     71      1    99%
app/api/alerts.py                   39      0   100%
app/api/incidents.py                97      8    92%
app/services/system_monitor.py      55      4    93%
TOTAL                              943    140    85%
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.10+ |
| Web framework | Flask 3.0 (Application Factory + Blueprints) |
| ORM | SQLAlchemy 2.0 |
| Database | SQLite (dev) · PostgreSQL (planned for prod) |
| Authentication | Flask-JWT-Extended + bcrypt · sessions for the dashboard |
| Validation | Marshmallow |
| System metrics | psutil |
| Frontend | Jinja2 · Chart.js 4 (vendored) · hand-written CSS |
| CLI | Click · Rich |
| Testing | pytest · pytest-cov · pytest-flask |
| Logging | structlog (planned) |
| Containers | Docker · docker-compose (planned) |
| API Testing | Postman Collection (included) |

---

## 📂 Project Structure

```text
it-monitor-pro/
├── app/
│   ├── __init__.py           # Application Factory
│   ├── config.py             # Dev / Test / Prod configs
│   ├── extensions.py         # SQLAlchemy, JWT, CORS init
│   ├── api/                  # Blueprints (REST endpoints)
│   │   ├── health.py
│   │   ├── auth.py
│   │   ├── metrics.py
│   │   ├── incidents.py
│   │   ├── alerts.py
│   │   └── schemas.py
│   ├── models/               # SQLAlchemy ORM models
│   │   ├── user.py
│   │   └── incident.py
│   ├── services/             # Business logic
│   │   ├── system_monitor.py
│   │   └── alerting/         # Rule engine + SLA helpers
│   │       ├── engine.py
│   │       └── rules.py
│   ├── web/                  # Server-rendered dashboard
│   │   ├── routes.py         # /dashboard/* blueprint (session auth)
│   │   ├── templates/        # base, login, dashboard, incidents
│   │   └── static/           # CSS + vendored Chart.js
│   └── utils/
│       └── security.py
├── cli/                      # Technician CLI (python -m cli)
│   ├── main.py               # Click commands (Rich output)
│   └── api_client.py         # HTTP client + token store
├── tests/                    # pytest test suite (120 tests)
│   ├── conftest.py
│   ├── test_system_monitor.py
│   ├── test_incidents_api.py
│   ├── test_alerting.py
│   ├── test_dashboard.py
│   └── test_cli.py
├── postman/                  # Postman collection + env
├── docker/                   # Dockerfile + compose (planned)
├── docs/screenshots/         # Documentation assets
├── app.py                    # Entrypoint
├── requirements.txt
├── .env.example
└── README.md
```

---

## 🗺️ Roadmap

### Phase 1 — Foundation ✅
- [x] Flask scaffold + Application Factory
- [x] JWT authentication + user management
- [x] System monitoring service (CPU/RAM/disk/network)
- [x] Unit tests with coverage
- [x] Postman collection
- [x] Incidents database (model + REST API)

### Phase 2 — Core ✅
- [x] Alert rule engine + SLA-based escalation API
- [x] Incidents management REST API
- [x] Web dashboard (Flask templates + Chart.js)
- [x] Technician CLI tool

### Phase 3 — Polish (next)
- [ ] Structured logging (structlog)
- [ ] Docker + docker-compose
- [ ] CI/CD pipeline (GitHub Actions)
- [ ] PostgreSQL for production
- [ ] Refresh-token rotation / revocation list

---

## 🔒 Security Notes

- Passwords are hashed with **bcrypt** (cost factor 12)
- JWT tokens use HS256 with a secret loaded from environment variables
  (≥ 32 bytes enforced by RFC 7518; tests use a dedicated key)
- Login responses return a **generic** `"Invalid email or password"` to prevent **user enumeration** attacks (OWASP)
- All sensitive endpoints require `Authorization: Bearer <token>`
- Dashboard login accepts only **local** `?next=` paths (open-redirect guard)
- CLI tokens are stored in `~/.it-monitor-pro/token.json` with `chmod 600`
- `.env` file is git-ignored — secrets never leave the machine

---

## 👤 Author

**Santo António Arcanjo**

- 🌍 Maputo, Mozambique
- 💼 LinkedIn: www.linkedin.com/in/santo-antónio-b8053b348
- 🐙 [GitHub](https://github.com/The-Special-One1)

Built as a portfolio project demonstrating production-grade backend skills for IT Support / Backend Developer roles.

---

## 📄 License

This project is licensed under the **MIT License** — see [LICENSE](LICENSE) for details.
