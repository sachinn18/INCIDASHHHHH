"""
Incident Monitoring Dashboard — Flask Backend
"""

import os
import sqlite3
import json
import uuid
import random
from datetime import datetime, timedelta

from flask import Flask, request, jsonify, send_from_directory
import plotly
import plotly.graph_objects as go

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, "..", "frontend")
DB_PATH = os.path.join(BASE_DIR, "incidents.db")

app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")

# ---------------------------------------------------------------------------
# SLA limits (in hours)
# ---------------------------------------------------------------------------
SLA_LIMITS = {"P1": 4, "P2": 12, "P3": 24}

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS incidents (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_id     TEXT    UNIQUE NOT NULL,
            title         TEXT    NOT NULL,
            description   TEXT    DEFAULT '',
            priority      TEXT    NOT NULL CHECK(priority IN ('P1','P2','P3')),
            assigned_team TEXT    NOT NULL,
            status        TEXT    NOT NULL CHECK(status IN ('Open','In Progress','Resolved')),
            created_at    TEXT    NOT NULL
        )
    """)
    conn.commit()
    conn.close()


init_db()

# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

def generate_ticket_id():
    return "INC-" + uuid.uuid4().hex[:8].upper()


def row_to_dict(row):
    return dict(row)


def compute_sla(priority, created_at_str, status):
    """Return dict with sla_hours, elapsed_seconds, remaining_seconds, breached."""
    sla_hours = SLA_LIMITS.get(priority, 24)
    created_at = datetime.fromisoformat(created_at_str)
    now = datetime.utcnow()
    elapsed = (now - created_at).total_seconds()
    sla_seconds = sla_hours * 3600
    remaining = sla_seconds - elapsed
    breached = remaining <= 0 and status != "Resolved"
    return {
        "sla_hours": sla_hours,
        "elapsed_seconds": elapsed,
        "remaining_seconds": max(remaining, 0),
        "breached": breached,
    }

# ---------------------------------------------------------------------------
# Serve frontend
# ---------------------------------------------------------------------------

@app.route("/")
def serve_index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/<path:path>")
def serve_static(path):
    return send_from_directory(FRONTEND_DIR, path)

# ---------------------------------------------------------------------------
# CRUD API
# ---------------------------------------------------------------------------

@app.route("/api/incidents", methods=["GET"])
def get_incidents():
    conn = get_db()
    rows = conn.execute("SELECT * FROM incidents ORDER BY created_at DESC").fetchall()
    conn.close()
    incidents = []
    for r in rows:
        d = row_to_dict(r)
        d["sla"] = compute_sla(d["priority"], d["created_at"], d["status"])
        incidents.append(d)
    return jsonify(incidents)


@app.route("/api/incidents", methods=["POST"])
def create_incident():
    data = request.get_json(force=True)
    ticket_id = generate_ticket_id()
    created_at = datetime.utcnow().isoformat()
    conn = get_db()
    conn.execute(
        """INSERT INTO incidents (ticket_id, title, description, priority, assigned_team, status, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            ticket_id,
            data.get("title", "Untitled"),
            data.get("description", ""),
            data.get("priority", "P3"),
            data.get("assigned_team", "Unassigned"),
            data.get("status", "Open"),
            created_at,
        ),
    )
    conn.commit()
    row = conn.execute("SELECT * FROM incidents WHERE ticket_id = ?", (ticket_id,)).fetchone()
    conn.close()
    d = row_to_dict(row)
    d["sla"] = compute_sla(d["priority"], d["created_at"], d["status"])
    return jsonify(d), 201


@app.route("/api/incidents/<int:incident_id>", methods=["PUT"])
def update_incident(incident_id):
    data = request.get_json(force=True)
    conn = get_db()
    fields = []
    values = []
    for col in ("title", "description", "priority", "assigned_team", "status"):
        if col in data:
            fields.append(f"{col} = ?")
            values.append(data[col])
    if not fields:
        return jsonify({"error": "No fields to update"}), 400
    values.append(incident_id)
    conn.execute(f"UPDATE incidents SET {', '.join(fields)} WHERE id = ?", values)
    conn.commit()
    row = conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone()
    conn.close()
    if row is None:
        return jsonify({"error": "Not found"}), 404
    d = row_to_dict(row)
    d["sla"] = compute_sla(d["priority"], d["created_at"], d["status"])
    return jsonify(d)


@app.route("/api/incidents/<int:incident_id>", methods=["DELETE"])
def delete_incident(incident_id):
    conn = get_db()
    conn.execute("DELETE FROM incidents WHERE id = ?", (incident_id,))
    conn.commit()
    conn.close()
    return jsonify({"message": "Deleted"}), 200

# ---------------------------------------------------------------------------
# Stats API
# ---------------------------------------------------------------------------

@app.route("/api/stats", methods=["GET"])
def get_stats():
    conn = get_db()
    total = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
    open_count = conn.execute("SELECT COUNT(*) FROM incidents WHERE status IN ('Open','In Progress')").fetchone()[0]
    resolved = conn.execute("SELECT COUNT(*) FROM incidents WHERE status = 'Resolved'").fetchone()[0]

    # SLA breaches
    rows = conn.execute("SELECT priority, created_at, status FROM incidents WHERE status != 'Resolved'").fetchall()
    conn.close()
    breaches = sum(1 for r in rows if compute_sla(r["priority"], r["created_at"], r["status"])["breached"])

    return jsonify({
        "total": total,
        "open": open_count,
        "resolved": resolved,
        "sla_breaches": breaches,
    })

# ---------------------------------------------------------------------------
# Chart APIs (Plotly JSON)
# ---------------------------------------------------------------------------

@app.route("/api/charts/priority", methods=["GET"])
def chart_priority():
    conn = get_db()
    rows = conn.execute("SELECT priority, COUNT(*) as cnt FROM incidents GROUP BY priority ORDER BY priority").fetchall()
    conn.close()
    labels = [r["priority"] for r in rows]
    values = [r["cnt"] for r in rows]
    colors = {"P1": "#ef4444", "P2": "#f59e0b", "P3": "#22c55e"}
    bar_colors = [colors.get(l, "#6366f1") for l in labels]
    fig = go.Figure(go.Bar(x=labels, y=values, marker_color=bar_colors, text=values, textposition="auto"))
    fig.update_layout(
        title=None,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#e2e8f0", family="Inter, sans-serif"),
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.06)"),
        margin=dict(l=40, r=20, t=20, b=40),
        bargap=0.35,
    )
    return jsonify(json.loads(fig.to_json()))


@app.route("/api/charts/team", methods=["GET"])
def chart_team():
    conn = get_db()
    rows = conn.execute("SELECT assigned_team, COUNT(*) as cnt FROM incidents GROUP BY assigned_team ORDER BY cnt DESC").fetchall()
    conn.close()
    labels = [r["assigned_team"] for r in rows]
    values = [r["cnt"] for r in rows]
    palette = ["#6366f1", "#8b5cf6", "#a78bfa", "#c4b5fd", "#818cf8", "#4f46e5"]
    bar_colors = [palette[i % len(palette)] for i in range(len(labels))]
    fig = go.Figure(go.Bar(x=labels, y=values, marker_color=bar_colors, text=values, textposition="auto"))
    fig.update_layout(
        title=None,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#e2e8f0", family="Inter, sans-serif"),
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.06)"),
        margin=dict(l=40, r=20, t=20, b=40),
        bargap=0.35,
    )
    return jsonify(json.loads(fig.to_json()))


@app.route("/api/charts/trend", methods=["GET"])
def chart_trend():
    conn = get_db()
    rows = conn.execute("""
        SELECT DATE(created_at) as day, COUNT(*) as cnt
        FROM incidents
        GROUP BY DATE(created_at)
        ORDER BY day
    """).fetchall()
    conn.close()
    labels = [r["day"] for r in rows]
    values = [r["cnt"] for r in rows]
    fig = go.Figure(go.Scatter(
        x=labels, y=values, mode="lines+markers",
        line=dict(color="#818cf8", width=3),
        marker=dict(size=8, color="#6366f1"),
        fill="tozeroy",
        fillcolor="rgba(99,102,241,0.15)",
    ))
    fig.update_layout(
        title=None,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#e2e8f0", family="Inter, sans-serif"),
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.06)"),
        margin=dict(l=40, r=20, t=20, b=40),
    )
    return jsonify(json.loads(fig.to_json()))

# ---------------------------------------------------------------------------
# Seed sample data
# ---------------------------------------------------------------------------

SAMPLE_TEAMS = ["Network Ops", "Cloud Infra", "Security", "DevOps", "Database"]
SAMPLE_TITLES = [
    "Server CPU utilization above 95%",
    "Database replication lag detected",
    "Firewall rule misconfiguration",
    "SSL certificate expiring soon",
    "Kubernetes pod crash loop",
    "DNS resolution failures",
    "Load balancer health check failing",
    "Disk space critical on prod-db-01",
    "Memory leak in auth service",
    "API gateway 5xx spike detected",
    "Redis cluster node unreachable",
    "CDN cache purge failure",
    "VPN tunnel down between DC1-DC2",
    "Elasticsearch index corrupted",
    "CI/CD pipeline timeout errors",
]


@app.route("/api/seed", methods=["POST"])
def seed_data():
    conn = get_db()
    existing = conn.execute("SELECT COUNT(*) FROM incidents").fetchone()[0]
    if existing > 0:
        conn.close()
        return jsonify({"message": "Data already exists", "count": existing})

    now = datetime.utcnow()
    for i, title in enumerate(SAMPLE_TITLES):
        priority = random.choice(["P1", "P2", "P3"])
        team = random.choice(SAMPLE_TEAMS)
        status = random.choices(["Open", "In Progress", "Resolved"], weights=[4, 3, 3])[0]
        created_at = (now - timedelta(hours=random.randint(1, 72))).isoformat()
        ticket_id = generate_ticket_id()
        conn.execute(
            """INSERT INTO incidents (ticket_id, title, description, priority, assigned_team, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (ticket_id, title, f"Auto-generated sample incident #{i+1}", priority, team, status, created_at),
        )
    conn.commit()
    conn.close()
    return jsonify({"message": "Seeded", "count": len(SAMPLE_TITLES)}), 201


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False,
    )
