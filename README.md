# SlotSync — ML-Driven Queue Prediction & Adaptive Scheduling System

Full-stack prototype for Indian government offices built with **React + Vite + Tailwind CSS + TypeScript**, **FastAPI + WebSockets + JWT**, **MongoDB (`motor`)**, and **Scikit-learn (`GradientBoostingRegressor`)**.

## Project Structure

```text
.
├── docker-compose.yml            # Draft local MongoDB container config
├── backend/
│   ├── .env.example              # Draft environment template
│   ├── requirements.txt          # Python 3.12 dependencies
│   ├── pytest.ini
│   ├── scripts/seed.py           # Idempotent Indian govt seed data
│   ├── app/                      # FastAPI app, services, ML engine, WS manager
│   └── tests/                    # Unit + pytest-asyncio integration tests
└── frontend/
    ├── .env.example              # Draft Vite env template
    ├── package.json
    └── src/                      # Citizen, Officer & Admin React app
```

## Quick Start (Local Development)

### 1. Start MongoDB (requires approval before modifying local Docker/DB state)
```bash
docker compose up -d
```

### 2. Backend Setup (Python 3.12)
```bash
cd backend
cp .env.example .env
# Edit .env and replace JWT_SECRET with:
#   python3 -c "import secrets; print(secrets.token_urlsafe(48))"
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Seed departments, services, locations (Kakinada + Vijayawada), demo users, officers & Scenario 3 bookings
python scripts/seed.py

# Start FastAPI server (auto-trains wait_time_model.pkl on first startup if missing)
uvicorn app.main:app --reload --port 8000
```

> **Offline / No-MongoDB Demo Option:** Set `STORAGE_MODE=memory` explicitly in `backend/.env` to run against `mongomock-motor` in-memory storage (default `STORAGE_MODE=mongodb` intentionally fails closed when MongoDB is unreachable).

### 3. Frontend Setup (Node 20+)
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open **http://localhost:5173** (Vite proxies `/api`, `/health`, `/metrics`, and `/ws` to `http://127.0.0.1:8000`).

---

## Demo Accounts (Seeded by `scripts/seed.py`)

All demo accounts share the password **`Password@123`**:

| Role | Identifier | Notes |
| :--- | :--- | :--- |
| Citizen (Standard) | `9876543210` | Ravi Kumar · Age 28 · Tier 3 |
| Citizen (Senior 60+) | `9876543211` | Lakshmi Devi · Age 68 · Tier 2 |
| Citizen (Diff. Abled) | `9876543212` | Suresh Babu · Tier 1 |
| Officer 1 (RTO Ctr 1) | `EMP_RTO_101` | Kakinada RTO · Approved |
| Officer 2 (RTO Ctr 2) | `EMP_RTO_102` | Kakinada RTO · Approved — mark **Absent** to demo Scenario 3 |
| Officer (Pending) | `EMP_RTO_901` | Needs Admin approval before login |
| Admin | `admin@slotsync.gov.in` | Approvals, KPIs, Services, ML Lab, Audit Logs |

---

## Key Architecture & Scenarios Covered

1. **Race-Condition Priority Queue (Non-Degrading):** `PriorityBookingCoordinator` (`backend/app/services/priority_queue.py`) coalesces simultaneous requests per slot and drains them ordered by `(priorityTier ASC, requestTimestamp ASC, seq ASC)`. Once confirmed, a booking's `queuePosition` is never degraded by later bookings.
2. **Pooled Service Dispatch & Dynamic Queue Shifting:** Officers claim tokens atomically across their assigned service pool (`Call Next`), update rolling processing duration on `Complete`, and enforce a 5-minute grace period on `No-Show` (dev override toggleable via `ALLOW_GRACE_OVERRIDE`). All remaining citizens update live over WebSockets (`QUEUE_SHIFTED`, `TOKEN_CALLED`, `YOUR_TURN`).
3. **Officer Absence & Adaptive Rescheduling:** Marking `absent` drops capacity ($C'_k = 15 \times \text{activeOfficersCount}$), marks excess last-booked tokens as `reschedule_required`, runs $k^* = \arg\min_k [\hat{y}(X_k) + \alpha \cdot |t_k - t_{\text{pref}}|]$ with virtual fill distribution, and pushes `OFFICER_ABSENT_RESCHEDULE` with a **1-Tap Accept Suggested Slot** button.
4. **Observability & Auditability:** Structured JSON logs with `X-Request-ID`, secret redaction, `/health/live`, `/health/ready`, `/metrics`, and MongoDB `audit_logs`.

## Running Tests & Checks
docker compose up -d
cd backend && cp .env.example .env && .venv/bin/python scripts/seed.py
.venv/bin/uvicorn app.main:app --reload --port 8000
# In a second terminal:
cd frontend && cp .env.example .env && npm run dev


```bash
# Backend unit + async integration tests (16 tests using isolated mongomock-motor)
cd backend && .venv/bin/pytest -v

# Frontend TypeScript check + production build
cd frontend && npm run build
```
