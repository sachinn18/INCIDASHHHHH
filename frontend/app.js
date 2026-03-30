/* ================================================================
   Incident Monitoring Dashboard — Client-Side Logic
   ================================================================ */

const API = "";

// ── State ──
let allIncidents = [];
let slaIntervalId = null;

// ── DOM Refs ──
const $  = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

// ── Navigation ──
function navigateTo(section) {
    $$(".nav-link").forEach((l) => l.classList.remove("active"));
    $(`[data-section="${section}"]`).classList.add("active");
    $$(".content-section").forEach((s) => s.classList.remove("active"));
    $(`#section-${section}`).classList.add("active");

    const titles = { dashboard: "Dashboard", create: "Create Incident", incidents: "All Incidents" };
    $("#page-title").textContent = titles[section] || "Dashboard";

    if (section === "dashboard") loadDashboard();
    if (section === "incidents") loadIncidents();
}

$$(".nav-link").forEach((link) => {
    link.addEventListener("click", (e) => {
        e.preventDefault();
        navigateTo(link.dataset.section);
        // close mobile sidebar
        $("#sidebar").classList.remove("open");
    });
});

// Mobile menu toggle
$("#menu-toggle").addEventListener("click", () => {
    $("#sidebar").classList.toggle("open");
});

// ── Toast ──
function toast(message, type = "success") {
    const el = document.createElement("div");
    el.className = `toast toast-${type}`;
    el.textContent = message;
    $("#toast-container").appendChild(el);
    setTimeout(() => el.remove(), 3100);
}

// ── Clock ──
function updateClock() {
    const now = new Date();
    $("#topbar-time").textContent = now.toLocaleString("en-US", {
        weekday: "short", month: "short", day: "numeric",
        hour: "2-digit", minute: "2-digit", second: "2-digit",
    });
}
setInterval(updateClock, 1000);
updateClock();

// ================================================================
//  DASHBOARD
// ================================================================

async function loadDashboard() {
    try {
        const [statsRes, prioRes, teamRes, trendRes] = await Promise.all([
            fetch(`${API}/api/stats`),
            fetch(`${API}/api/charts/priority`),
            fetch(`${API}/api/charts/team`),
            fetch(`${API}/api/charts/trend`),
        ]);

        const stats = await statsRes.json();
        animateCounter("stat-total", stats.total);
        animateCounter("stat-open", stats.open);
        animateCounter("stat-resolved", stats.resolved);
        animateCounter("stat-breaches", stats.sla_breaches);

        const plotConfig = { responsive: true, displayModeBar: false };

        const prioData = await prioRes.json();
        Plotly.newPlot("chart-priority", prioData.data, prioData.layout, plotConfig);

        const teamData = await teamRes.json();
        Plotly.newPlot("chart-team", teamData.data, teamData.layout, plotConfig);

        const trendData = await trendRes.json();
        Plotly.newPlot("chart-trend", trendData.data, trendData.layout, plotConfig);
    } catch (err) {
        console.error("Dashboard load error:", err);
    }
}

function animateCounter(id, target) {
    const el = document.getElementById(id);
    const start = parseInt(el.textContent) || 0;
    const diff = target - start;
    if (diff === 0) { el.textContent = target; return; }
    const duration = 600;
    const stepTime = 30;
    const steps = Math.ceil(duration / stepTime);
    let current = start;
    let step = 0;
    const timer = setInterval(() => {
        step++;
        current = Math.round(start + diff * (step / steps));
        el.textContent = current;
        if (step >= steps) { el.textContent = target; clearInterval(timer); }
    }, stepTime);
}

// ================================================================
//  INCIDENTS TABLE
// ================================================================

async function loadIncidents() {
    try {
        const res = await fetch(`${API}/api/incidents`);
        allIncidents = await res.json();
        renderTable();
        startSLATimers();
    } catch (err) {
        console.error("Load incidents error:", err);
    }
}

function renderTable() {
    const searchTerm = ($("#search-input").value || "").toLowerCase();
    const filterPriority = $("#filter-priority").value;
    const filterStatus = $("#filter-status").value;

    let filtered = allIncidents.filter((inc) => {
        if (filterPriority && inc.priority !== filterPriority) return false;
        if (filterStatus && inc.status !== filterStatus) return false;
        if (searchTerm) {
            const haystack = `${inc.ticket_id} ${inc.title} ${inc.assigned_team}`.toLowerCase();
            if (!haystack.includes(searchTerm)) return false;
        }
        return true;
    });

    const tbody = $("#incidents-tbody");

    if (filtered.length === 0) {
        tbody.innerHTML = "";
        $("#empty-state").style.display = "block";
        $(".table-wrap").style.display = "none";
        return;
    }

    $("#empty-state").style.display = "none";
    $(".table-wrap").style.display = "block";

    tbody.innerHTML = filtered.map((inc) => {
        const breached = inc.sla && inc.sla.breached;
        const statusClass = inc.status.toLowerCase().replace(/\s+/g, "-");
        return `
        <tr class="${breached ? "sla-breached" : ""}" data-id="${inc.id}">
            <td><strong>${inc.ticket_id}</strong></td>
            <td>${escapeHtml(inc.title)}</td>
            <td><span class="priority-badge priority-${inc.priority}">● ${inc.priority}</span></td>
            <td>${escapeHtml(inc.assigned_team)}</td>
            <td><span class="status-badge status-${statusClass}">${inc.status}</span></td>
            <td><span class="sla-timer ${slaTimerClass(inc)}" data-remaining="${inc.sla?.remaining_seconds ?? 0}" data-status="${inc.status}">${formatSLA(inc)}</span></td>
            <td>${formatDate(inc.created_at)}</td>
            <td>
                <div class="action-btns">
                    <button class="btn btn-sm btn-edit" onclick="openEdit(${inc.id})" title="Edit">✎</button>
                    <button class="btn btn-sm btn-delete" onclick="deleteIncident(${inc.id})" title="Delete">✕</button>
                </div>
            </td>
        </tr>`;
    }).join("");
}

function slaTimerClass(inc) {
    if (inc.status === "Resolved") return "resolved";
    if (!inc.sla) return "ok";
    if (inc.sla.breached) return "critical";
    const pct = inc.sla.remaining_seconds / (inc.sla.sla_hours * 3600);
    if (pct < 0.25) return "critical";
    if (pct < 0.5) return "warning";
    return "ok";
}

function formatSLA(inc) {
    if (inc.status === "Resolved") return "Resolved";
    if (!inc.sla) return "—";
    if (inc.sla.breached) return "BREACHED";
    return formatSeconds(inc.sla.remaining_seconds);
}

function formatSeconds(totalSec) {
    const h = Math.floor(totalSec / 3600);
    const m = Math.floor((totalSec % 3600) / 60);
    const s = Math.floor(totalSec % 60);
    return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

function formatDate(iso) {
    const d = new Date(iso + "Z");
    return d.toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

function escapeHtml(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
}

// ── Live SLA countdown ──
function startSLATimers() {
    if (slaIntervalId) clearInterval(slaIntervalId);
    slaIntervalId = setInterval(() => {
        $$(".sla-timer").forEach((el) => {
            const status = el.dataset.status;
            if (status === "Resolved") return;
            let remaining = parseFloat(el.dataset.remaining);
            if (remaining <= 0) {
                el.textContent = "BREACHED";
                el.className = "sla-timer critical";
                // mark row
                const row = el.closest("tr");
                if (row && !row.classList.contains("sla-breached")) {
                    row.classList.add("sla-breached");
                }
                return;
            }
            remaining -= 1;
            el.dataset.remaining = remaining;
            el.textContent = formatSeconds(remaining);

            // Update class based on threshold (rough estimate using remaining)
            const totalSla = remaining; // we'll just keep updating class
            if (remaining < 900) { // < 15 min
                el.className = "sla-timer critical";
            } else if (remaining < 3600) { // < 1 hr
                el.className = "sla-timer warning";
            }
        });
    }, 1000);
}

// ── Filters / Search ──
$("#search-input").addEventListener("input", renderTable);
$("#filter-priority").addEventListener("change", renderTable);
$("#filter-status").addEventListener("change", renderTable);

// ================================================================
//  CREATE INCIDENT
// ================================================================

$("#incident-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {
        title: $("#inc-title").value.trim(),
        description: $("#inc-desc").value.trim(),
        priority: $("#inc-priority").value,
        assigned_team: $("#inc-team").value,
        status: $("#inc-status").value,
    };

    if (!payload.title) { toast("Title is required", "error"); return; }

    try {
        const res = await fetch(`${API}/api/incidents`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        if (!res.ok) throw new Error("Failed to create");
        const created = await res.json();
        toast(`Incident ${created.ticket_id} created`, "success");
        e.target.reset();
        // Refresh if on table
        navigateTo("incidents");
    } catch (err) {
        toast("Error creating incident", "error");
        console.error(err);
    }
});

// ================================================================
//  EDIT / DELETE
// ================================================================

function openEdit(id) {
    const inc = allIncidents.find((i) => i.id === id);
    if (!inc) return;
    $("#edit-id").value = id;
    $("#edit-status").value = inc.status;
    $("#edit-priority").value = inc.priority;
    $("#edit-team").value = inc.assigned_team;
    $("#edit-modal").classList.add("show");
}

function closeModal() {
    $("#edit-modal").classList.remove("show");
}

$("#modal-close").addEventListener("click", closeModal);
$("#btn-cancel-edit").addEventListener("click", closeModal);

$("#edit-modal").addEventListener("click", (e) => {
    if (e.target === $("#edit-modal")) closeModal();
});

$("#edit-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = $("#edit-id").value;
    const payload = {
        status: $("#edit-status").value,
        priority: $("#edit-priority").value,
        assigned_team: $("#edit-team").value,
    };

    try {
        const res = await fetch(`${API}/api/incidents/${id}`, {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload),
        });
        if (!res.ok) throw new Error("Update failed");
        toast("Incident updated", "success");
        closeModal();
        loadIncidents();
    } catch (err) {
        toast("Error updating incident", "error");
        console.error(err);
    }
});

async function deleteIncident(id) {
    if (!confirm("Delete this incident?")) return;
    try {
        const res = await fetch(`${API}/api/incidents/${id}`, { method: "DELETE" });
        if (!res.ok) throw new Error("Delete failed");
        toast("Incident deleted", "info");
        loadIncidents();
    } catch (err) {
        toast("Error deleting incident", "error");
        console.error(err);
    }
}

// ================================================================
//  SEED + INIT
// ================================================================

async function seedIfEmpty() {
    try {
        const statsRes = await fetch(`${API}/api/stats`);
        const stats = await statsRes.json();
        if (stats.total === 0) {
            await fetch(`${API}/api/seed`, { method: "POST" });
        }
    } catch (err) {
        console.warn("Seed check failed:", err);
    }
}

// Boot
(async () => {
    await seedIfEmpty();
    loadDashboard();
})();
