# Incident Monitoring Dashboard

A full-stack enterprise IT incident monitoring platform for creating, monitoring, and analyzing incident tickets with real-time SLA tracking and interactive analytics.

![Dashboard](https://img.shields.io/badge/status-active-success) ![Python](https://img.shields.io/badge/python-3.8+-blue) ![Flask](https://img.shields.io/badge/flask-3.x-lightgrey)

---

## Features

- **Dashboard** — Summary cards (Total, Open, Resolved, SLA Breaches) with animated counters and interactive Plotly charts (by Priority, by Team, Trend over Time)
- **Incident Creation** — Form to submit new incident tickets with auto-generated Ticket ID and timestamp
- **Monitoring Table** — Filterable, searchable table with live SLA countdown timers, color-coded priority badges, and breach highlighting
- **SLA Monitoring** — Real-time countdown timers (P1 = 4h, P2 = 12h, P3 = 24h) with pulsing row alerts on breach
- **CRUD API** — RESTful endpoints to create, read, update, and delete incidents
- **Modern UI** — Dark theme with glassmorphism, gradient accents, sidebar navigation, responsive design, and micro-animations

---

## Tech Stack

| Layer     | Technology          |
|-----------|---------------------|
| Frontend  | HTML, CSS, JavaScript |
| Backend   | Python Flask        |
| Database  | SQLite              |
| Charts    | Plotly              |

---

## Project Structure

```
├── backend/
│   ├── app.py              # Flask application (API + static serving)
│   ├── requirements.txt    # Python dependencies
│   └── incidents.db        # SQLite database (auto-created)
├── frontend/
│   ├── index.html          # Single-page dashboard UI
│   ├── index.css           # Styles (dark theme, responsive)
│   └── app.js              # Client-side logic & SLA timers
└── README.md
```

---

## Setup Instructions

### Prerequisites

- Python 3.8 or higher
- pip

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 2. Run the Server

```bash
python app.py
```

The server starts at **http://localhost:5000**.

### 3. Open in Browser

Navigate to [http://localhost:5000](http://localhost:5000). The app automatically seeds 15 sample incidents on first load.

---

## API Endpoints

| Method   | Endpoint                      | Description             |
|----------|-------------------------------|-------------------------|
| `GET`    | `/api/incidents`              | List all incidents      |
| `POST`   | `/api/incidents`              | Create a new incident   |
| `PUT`    | `/api/incidents/<id>`         | Update an incident      |
| `DELETE` | `/api/incidents/<id>`         | Delete an incident      |
| `GET`    | `/api/stats`                  | Summary statistics      |
| `GET`    | `/api/charts/priority`        | Priority chart (Plotly)  |
| `GET`    | `/api/charts/team`            | Team chart (Plotly)      |
| `GET`    | `/api/charts/trend`           | Trend chart (Plotly)     |
| `POST`   | `/api/seed`                   | Seed sample data         |

---

## SLA Rules

| Priority | SLA Window | Color  |
|----------|-----------|--------|
| P1       | 4 hours   | 🔴 Red    |
| P2       | 12 hours  | 🟡 Yellow |
| P3       | 24 hours  | 🟢 Green  |

Breached SLA rows pulse with a red highlight in the monitoring table.
