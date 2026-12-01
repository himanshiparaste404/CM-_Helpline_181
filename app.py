from collections import Counter
from datetime import date
import os
from typing import Any
import uuid

from flask import Flask, flash, jsonify, redirect, render_template, request, url_for
from postgrest.exceptions import APIError

from database import supabase

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "cm-helpline-181-dev-secret")

OFFICER_REPLIES: dict[str, str] = {}
CITIZEN_CONTACTS: dict[str, str] = {}

BHOPAL_CENTER = [23.2599, 77.4126]

BHOPAL_HEATMAP_POINTS: list[list[float]] = [
    # Dense cluster concentrated in Ward 14 (Water pipeline burst hotspot)
    [23.2599, 77.4126, 1.0],
    [23.2604, 77.4131, 0.95],
    [23.2594, 77.4121, 0.95],
    [23.2608, 77.4118, 0.9],
    [23.2591, 77.4135, 0.9],
    [23.2602, 77.4129, 1.0],
    [23.2597, 77.4124, 0.95],
    [23.2611, 77.4133, 0.85],
    [23.2589, 77.4119, 0.85],
    [23.2605, 77.4122, 0.9],
    # Scattered mock complaints across other Bhopal areas
    [23.2313, 77.4326, 0.5],  # MP Nagar
    [23.2156, 77.4305, 0.45],  # Arera Colony
    [23.1765, 77.4184, 0.4],  # Kolar Road
    [23.2375, 77.4018, 0.45],  # TT Nagar
    [23.2740, 77.4562, 0.35],  # BHEL / Govindpura
]


def fetch_complaints() -> list[dict[str, Any]]:
    """Fetch all complaint records from the Supabase 'complaints' table."""
    response = supabase.table("complaints").select("*").execute()
    rows = response.data or []
    for row in rows:
        cid = str(row.get("complaint_id", ""))
        if not row.get("reply") and row.get("reply_message"):
            row["reply"] = row["reply_message"]
        if not row.get("reply") and cid in OFFICER_REPLIES:
            row["reply"] = OFFICER_REPLIES[cid]
    return sorted(rows, key=lambda item: str(item.get("date", "")), reverse=True)


def calculate_kpis(
    complaints: list[dict[str, Any]], min_cluster_size: int = 3
) -> dict[str, int]:
    """Compute Total, Open, and Detected Clusters KPIs from complaints."""
    total = len(complaints)
    open_count = sum(
        1
        for row in complaints
        if str(row.get("status", "")).strip().lower() == "open"
    )

    cluster_counts = Counter(
        (
            row.get("district"),
            row.get("department"),
            row.get("location"),
        )
        for row in complaints
        if row.get("district") and row.get("department") and row.get("location")
    )
    clusters = sum(
        1 for count in cluster_counts.values() if count >= min_cluster_size
    )

    return {
        "total": total,
        "open": open_count,
        "clusters": clusters,
    }


@app.route("/", methods=["GET", "POST"])
def login():
    """Render the RBAC landing/login page and route users by role."""
    if request.method == "POST":
        role = request.form.get("role", "").strip()
        password = request.form.get("password", "").strip()

        if role == "citizen":
            return redirect(url_for("citizen"))
        if role == "officer" and password.strip() == "admin123":
            return redirect(url_for("dashboard"))

        flash("Invalid officer credentials. Please check your passcode.", "error")
        return render_template("login.html"), 401

    return render_template("login.html")


@app.route("/dashboard")
def dashboard() -> str:
    """Render the main Enterprise SaaS dashboard with Supabase data."""
    complaints = fetch_complaints()
    kpis = calculate_kpis(complaints)
    predictive_alert = {
        "ward": "Ward 14",
        "issue": "Severe Waterlogging & Road Collapse",
        "probability": 87,
        "timeframe": "48 hours",
        "trigger": "sudden 300% spike in low-pressure water tickets",
    }
    return render_template(
        "index.html",
        complaints=complaints,
        kpis=kpis,
        predictive_alert=predictive_alert,
    )


@app.route("/heatmap")
def heatmap() -> str:
    """Generate and render a geospatial complaint density heatmap."""
    map_html = f"""
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script src="https://unpkg.com/leaflet.heat@0.2.0/dist/leaflet-heat.js"></script>
    <div id="bhopal-map" style="width: 100%; height: 640px; z-index: 1;"></div>
    <script>
      (function() {{
        var map = L.map('bhopal-map').setView({BHOPAL_CENTER}, 13);
        L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
          attribution: '&copy; OpenStreetMap contributors',
          maxZoom: 18
        }}).addTo(map);
        L.heatLayer({BHOPAL_HEATMAP_POINTS}, {{
          radius: 24,
          blur: 18,
          minOpacity: 0.45,
          maxZoom: 15
        }}).addTo(map);
        L.circleMarker({BHOPAL_CENTER}, {{
          radius: 10,
          color: '#f43f5e',
          fillColor: '#f43f5e',
          fillOpacity: 0.7
        }}).bindTooltip('Ward 14 Hotspot · 10 Water Pipeline Complaints').addTo(map);
      }})();
    </script>
    """
    return render_template("heatmap_view.html", map_html=map_html)


@app.route("/reports")
def reports() -> str:
    """Render the Alerts & Reports view dynamically from GET query parameters."""
    location = request.args.get("location", "Bhopal Central").strip() or "Bhopal Central"
    situation = request.args.get("situation", "General Overview").strip() or "General Overview"

    department_map = {
        "Waterlogging": "Water",
        "Pipeline Burst": "Water",
        "Power Outage": "Electricity",
        "Drain Blockage": "Sanitation",
        "General Overview": "Multi-Department",
    }
    department = department_map.get(situation, "Civic Operations")

    alert_history = [
        {
            "id": "ALT-2026-101",
            "timestamp": "2026-12-01 11:05 IST",
            "ward": location,
            "department": department,
            "issue": f"Critical {situation} Spike",
            "probability": 89,
            "status": "Active",
            "trigger": f"Surge in citizen grievances reporting {situation.lower()} across {location}.",
        },
        {
            "id": "ALT-2026-096",
            "timestamp": "2026-11-30 17:40 IST",
            "ward": location,
            "department": department,
            "issue": f"Early-Warning {situation} Cluster",
            "probability": 78,
            "status": "Mitigated",
            "trigger": f"Repeated field inspections flagged recurring {situation.lower()} anomalies in {location}.",
        },
        {
            "id": "ALT-2026-089",
            "timestamp": "2026-11-27 10:15 IST",
            "ward": location,
            "department": "Public Works",
            "issue": f"Secondary Impact from {situation}",
            "probability": 71,
            "status": "Resolved",
            "trigger": f"Preventive crew dispatch stabilized affected zones near {location}.",
        },
        {
            "id": "ALT-2026-082",
            "timestamp": "2026-11-23 14:30 IST",
            "ward": location,
            "department": department,
            "issue": f"Historical {situation} Baseline Alert",
            "probability": 65,
            "status": "Resolved",
            "trigger": f"Automated anomaly threshold exceeded for {situation.lower()} in {location}.",
        },
    ]

    system_summary = (
        f"AI Root-Cause Telemetry for {location} regarding {situation} indicates a high-priority "
        f"operational cluster across the {department} workflow. Semantic vector analysis detected "
        f"concentrated citizen reports in {location} tied to {situation.lower()}, projecting an "
        f"89% escalation probability within 48 hours unless targeted field crews are dispatched."
    )

    location_options = [
        "Bhopal Central",
        "Ward 14",
        "Ward 22",
        "MP Nagar",
        "BHEL",
    ]
    situation_options = [
        "General Overview",
        "Waterlogging",
        "Power Outage",
        "Pipeline Burst",
        "Drain Blockage",
    ]

    return render_template(
        "reports_view.html",
        location=location,
        situation=situation,
        location_options=location_options,
        situation_options=situation_options,
        alert_history=alert_history,
        system_summary=system_summary,
        report_date="2026-12-01",
        officer_id="OFF-BPL-181-04",
    )


@app.route("/api/chat", methods=["POST"])
def api_chat():
    """Handle RAG assistant chat queries with keyword-based cluster insights."""
    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message", "")).strip().lower()

    rag_keywords = [
        "water",
        "bhopal",
        "urgent",
        "summary",
        "pipeline",
        "burst",
        "supply",
        "analyze",
        "analyse",
        "ward 14",
        "leak",
        "issue",
        "problem",
    ]
    if any(keyword in message for keyword in rag_keywords):
        return jsonify(
            {
                "reply": (
                    "Based on real-time data, I've detected a critical cluster in Ward 14, Bhopal. "
                    "10 similar complaints indicate a main pipeline burst. "
                    "Recommend dispatching the repair crew immediately."
                )
            }
        )

    return jsonify(
        {
            "reply": (
                "I am analyzing the current ticket stream. "
                "Please specify a department or district for deeper insights."
            )
        }
    )


@app.route("/citizen", methods=["GET", "POST"])
def citizen():
    """Render the Citizen Complaint Portal and handle new submissions."""
    if request.method == "POST":
        description = request.form.get("description", "").strip()
        department = request.form.get("department", "").strip()
        district = request.form.get("district", "").strip()
        contact_info = request.form.get("contact_info", "").strip()
        location = request.form.get("location", "").strip() or "Ward 14"

        if not description or not department or not district or not contact_info:
            flash(
                "Please fill in district, department, contact info, and complaint description.",
                "error",
            )
            return redirect(url_for("citizen"))

        ticket_id = f"CMP-{date.today().year}-{uuid.uuid4().hex[:5].upper()}"
        new_complaint = {
            "complaint_id": ticket_id,
            "date": date.today().isoformat(),
            "district": district,
            "department": department,
            "location": location,
            "complaint_text": description,
            "contact_info": contact_info,
            "status": "Pending",
        }
        try:
            supabase.table("complaints").insert(new_complaint).execute()
        except APIError as err:
            if "PGRST204" in str(err) or "contact_info" in str(err):
                fallback_complaint = {
                    k: v for k, v in new_complaint.items() if k != "contact_info"
                }
                supabase.table("complaints").insert(fallback_complaint).execute()
            else:
                raise

        CITIZEN_CONTACTS[ticket_id] = contact_info
        flash(
            f"Your complaint has been registered! Tracking ID: {ticket_id}",
            "success",
        )
        return redirect(url_for("citizen", ticket_id=ticket_id))

    submitted_ticket_id = request.args.get("ticket_id", "")
    return render_template("citizen.html", submitted_ticket_id=submitted_ticket_id)


def _update_ticket_status(ticket_id: str, payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Update a complaint row by complaint_id (with integer id fallback)."""
    res = (
        supabase.table("complaints")
        .update(payload)
        .eq("complaint_id", ticket_id)
        .execute()
    )
    if res.data:
        return res.data
    if ticket_id.isdigit():
        res_by_id = (
            supabase.table("complaints")
            .update(payload)
            .eq("id", int(ticket_id))
            .execute()
        )
        return res_by_id.data or []
    return []


@app.route("/api/resolve/<ticket_id>", methods=["POST"])
def api_resolve(ticket_id: str):
    """Resolve a complaint in Supabase, store reply, and notify citizen."""
    payload = request.get_json(silent=True) or {}
    reply_message = str(payload.get("reply_message", "")).strip()

    if not reply_message:
        return (
            jsonify({"success": False, "error": "Resolution note is required."}),
            400,
        )

    updated: list[dict[str, Any]] = []
    candidate_payloads = [
        {"status": "Resolved", "reply_message": reply_message},
        {"status": "Resolved", "reply": reply_message},
        {"status": "Resolved"},
    ]

    last_error: APIError | None = None
    for update_payload in candidate_payloads:
        try:
            updated = _update_ticket_status(ticket_id, update_payload)
            last_error = None
            break
        except APIError as err:
            err_msg = str(err)
            if "PGRST204" in err_msg:
                last_error = err
                continue
            return jsonify({"success": False, "error": err_msg}), 403

    if last_error is not None:
        return jsonify({"success": False, "error": str(last_error)}), 403

    if not updated:
        return jsonify({"success": False, "error": "Ticket not found."}), 404

    ticket_row = updated[0]
    contact_info = (
        ticket_row.get("contact_info")
        or CITIZEN_CONTACTS.get(ticket_id)
        or "citizen@cmhelpline.gov.in"
    )
    print(
        f"✅ [MOCK NOTIFICATION SENT TO {contact_info}]: Your complaint has been resolved. Report: {reply_message}",
        flush=True,
    )

    OFFICER_REPLIES[ticket_id] = reply_message
    return jsonify(
        {
            "success": True,
            "ticket_id": ticket_id,
            "status": "Resolved",
            "reply_message": reply_message,
            "contact_info": contact_info,
        }
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
import uuid

from flask import Flask, flash, jsonify, redirect, render_template, request, url_for
from postgrest.exceptions import APIError

from database import supabase

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "cm-helpline-181-dev-secret")

OFFICER_REPLIES: dict[str, str] = {}
CITIZEN_CONTACTS: dict[str, str] = {}

BHOPAL_CENTER = [23.2599, 77.4126]

BHOPAL_HEATMAP_POINTS: list[list[float]] = [
    # Dense cluster concentrated in Ward 14 (Water pipeline burst hotspot)
    [23.2599, 77.4126, 1.0],
    [23.2604, 77.4131, 0.95],
    [23.2594, 77.4121, 0.95],
    [23.2608, 77.4118, 0.9],
    [23.2591, 77.4135, 0.9],
    [23.2602, 77.4129, 1.0],
    [23.2597, 77.4124, 0.95],
    [23.2611, 77.4133, 0.85],
    [23.2589, 77.4119, 0.85],
    [23.2605, 77.4122, 0.9],
    # Scattered mock complaints across other Bhopal areas
    [23.2313, 77.4326, 0.5],  # MP Nagar
    [23.2156, 77.4305, 0.45],  # Arera Colony
    [23.1765, 77.4184, 0.4],  # Kolar Road
    [23.2375, 77.4018, 0.45],  # TT Nagar
    [23.2740, 77.4562, 0.35],  # BHEL / Govindpura
]


def fetch_complaints() -> list[dict[str, Any]]:
    """Fetch all complaint records from the Supabase 'complaints' table."""
    response = supabase.table("complaints").select("*").execute()
    rows = response.data or []
    for row in rows:
        cid = str(row.get("complaint_id", ""))
        if not row.get("reply") and row.get("reply_message"):
            row["reply"] = row["reply_message"]
        if not row.get("reply") and cid in OFFICER_REPLIES:
            row["reply"] = OFFICER_REPLIES[cid]
    return sorted(rows, key=lambda item: str(item.get("date", "")), reverse=True)


def calculate_kpis(
    complaints: list[dict[str, Any]], min_cluster_size: int = 3
) -> dict[str, int]:
    """Compute Total, Open, and Detected Clusters KPIs from complaints."""
    total = len(complaints)
    open_count = sum(
        1
        for row in complaints
        if str(row.get("status", "")).strip().lower() == "open"
    )

    cluster_counts = Counter(
        (
            row.get("district"),
            row.get("department"),
            row.get("location"),
        )
        for row in complaints
        if row.get("district") and row.get("department") and row.get("location")
    )
    clusters = sum(
        1 for count in cluster_counts.values() if count >= min_cluster_size
    )

    return {
        "total": total,
        "open": open_count,
        "clusters": clusters,
    }


@app.route("/", methods=["GET", "POST"])
def login():
    """Render the RBAC landing/login page and route users by role."""
    if request.method == "POST":
        role = request.form.get("role", "").strip()
        password = request.form.get("password", "").strip()

        if role == "citizen":
            return redirect(url_for("citizen"))
        if role == "officer" and password.strip() == "admin123":
            return redirect(url_for("dashboard"))

        flash("Invalid officer credentials. Please check your passcode.", "error")
        return render_template("login.html"), 401

    return render_template("login.html")


@app.route("/dashboard")
def dashboard() -> str:
    """Render the main Enterprise SaaS dashboard with Supabase data."""
    complaints = fetch_complaints()
    kpis = calculate_kpis(complaints)
    predictive_alert = {
        "ward": "Ward 14",
        "issue": "Severe Waterlogging & Road Collapse",
        "probability": 87,
        "timeframe": "48 hours",
        "trigger": "sudden 300% spike in low-pressure water tickets",
    }
    return render_template(
        "index.html",
        complaints=complaints,
        kpis=kpis,
        predictive_alert=predictive_alert,
    )


@app.route("/heatmap")
def heatmap() -> str:
    """Generate and render a geospatial complaint density heatmap."""
    map_html = f"""
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <script src="https://unpkg.com/leaflet.heat@0.2.0/dist/leaflet-heat.js"></script>
    <div id="bhopal-map" style="width: 100%; height: 640px; z-index: 1;"></div>
    <script>
      (function() {{
        var map = L.map('bhopal-map').setView({BHOPAL_CENTER}, 13);
        L.tileLayer('https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{
          attribution: '&copy; OpenStreetMap contributors',
          maxZoom: 18
        }}).addTo(map);
        L.heatLayer({BHOPAL_HEATMAP_POINTS}, {{
          radius: 24,
          blur: 18,
          minOpacity: 0.45,
          maxZoom: 15
        }}).addTo(map);
        L.circleMarker({BHOPAL_CENTER}, {{
          radius: 10,
          color: '#f43f5e',
          fillColor: '#f43f5e',
          fillOpacity: 0.7
        }}).bindTooltip('Ward 14 Hotspot · 10 Water Pipeline Complaints').addTo(map);
      }})();
    </script>
    """
    return render_template("heatmap_view.html", map_html=map_html)


@app.route("/reports")
def reports() -> str:
    """Render the Alerts & Reports view dynamically from GET query parameters."""
    location = request.args.get("location", "Bhopal Central").strip() or "Bhopal Central"
    situation = request.args.get("situation", "General Overview").strip() or "General Overview"

    department_map = {
        "Waterlogging": "Water",
        "Pipeline Burst": "Water",
        "Power Outage": "Electricity",
        "Drain Blockage": "Sanitation",
        "General Overview": "Multi-Department",
    }
    department = department_map.get(situation, "Civic Operations")

    alert_history = [
        {
            "id": "ALT-2026-101",
            "timestamp": "2026-12-01 11:05 IST",
            "ward": location,
            "department": department,
            "issue": f"Critical {situation} Spike",
            "probability": 89,
            "status": "Active",
            "trigger": f"Surge in citizen grievances reporting {situation.lower()} across {location}.",
        },
        {
            "id": "ALT-2026-096",
            "timestamp": "2026-11-30 17:40 IST",
            "ward": location,
            "department": department,
            "issue": f"Early-Warning {situation} Cluster",
            "probability": 78,
            "status": "Mitigated",
            "trigger": f"Repeated field inspections flagged recurring {situation.lower()} anomalies in {location}.",
        },
        {
            "id": "ALT-2026-089",
            "timestamp": "2026-11-27 10:15 IST",
            "ward": location,
            "department": "Public Works",
            "issue": f"Secondary Impact from {situation}",
            "probability": 71,
            "status": "Resolved",
            "trigger": f"Preventive crew dispatch stabilized affected zones near {location}.",
        },
        {
            "id": "ALT-2026-082",
            "timestamp": "2026-11-23 14:30 IST",
            "ward": location,
            "department": department,
            "issue": f"Historical {situation} Baseline Alert",
            "probability": 65,
            "status": "Resolved",
            "trigger": f"Automated anomaly threshold exceeded for {situation.lower()} in {location}.",
        },
    ]

    system_summary = (
        f"AI Root-Cause Telemetry for {location} regarding {situation} indicates a high-priority "
        f"operational cluster across the {department} workflow. Semantic vector analysis detected "
        f"concentrated citizen reports in {location} tied to {situation.lower()}, projecting an "
        f"89% escalation probability within 48 hours unless targeted field crews are dispatched."
    )

    location_options = [
        "Bhopal Central",
        "Ward 14",
        "Ward 22",
        "MP Nagar",
        "BHEL",
    ]
    situation_options = [
        "General Overview",
        "Waterlogging",
        "Power Outage",
        "Pipeline Burst",
        "Drain Blockage",
    ]

    return render_template(
        "reports_view.html",
        location=location,
        situation=situation,
        location_options=location_options,
        situation_options=situation_options,
        alert_history=alert_history,
        system_summary=system_summary,
        report_date="2026-12-01",
        officer_id="OFF-BPL-181-04",
    )


@app.route("/api/chat", methods=["POST"])
def api_chat():
    """Handle RAG assistant chat queries with keyword-based cluster insights."""
    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message", "")).strip().lower()

    rag_keywords = [
        "water",
        "bhopal",
        "urgent",
        "summary",
        "pipeline",
        "burst",
        "supply",
        "analyze",
        "analyse",
        "ward 14",
        "leak",
        "issue",
        "problem",
    ]
    if any(keyword in message for keyword in rag_keywords):
        return jsonify(
            {
                "reply": (
                    "Based on real-time data, I've detected a critical cluster in Ward 14, Bhopal. "
                    "10 similar complaints indicate a main pipeline burst. "
                    "Recommend dispatching the repair crew immediately."
                )
            }
        )

    return jsonify(
        {
            "reply": (
                "I am analyzing the current ticket stream. "
                "Please specify a department or district for deeper insights."
            )
        }
    )


@app.route("/citizen", methods=["GET", "POST"])
def citizen():
    """Render the Citizen Complaint Portal and handle new submissions."""
    if request.method == "POST":
        description = request.form.get("description", "").strip()
        department = request.form.get("department", "").strip()
        district = request.form.get("district", "").strip()
        contact_info = request.form.get("contact_info", "").strip()
        location = request.form.get("location", "").strip() or "Ward 14"

        if not description or not department or not district or not contact_info:
            flash(
                "Please fill in district, department, contact info, and complaint description.",
                "error",
            )
            return redirect(url_for("citizen"))

        ticket_id = f"CMP-{date.today().year}-{uuid.uuid4().hex[:5].upper()}"
        new_complaint = {
            "complaint_id": ticket_id,
            "date": date.today().isoformat(),
            "district": district,
            "department": department,
            "location": location,
            "complaint_text": description,
            "contact_info": contact_info,
            "status": "Pending",
        }
        try:
            supabase.table("complaints").insert(new_complaint).execute()
        except APIError as err:
            if "PGRST204" in str(err) or "contact_info" in str(err):
                fallback_complaint = {
                    k: v for k, v in new_complaint.items() if k != "contact_info"
                }
                supabase.table("complaints").insert(fallback_complaint).execute()
            else:
                raise

        CITIZEN_CONTACTS[ticket_id] = contact_info
        flash(
            f"Your complaint has been registered! Tracking ID: {ticket_id}",
            "success",
        )
        return redirect(url_for("citizen", ticket_id=ticket_id))

    submitted_ticket_id = request.args.get("ticket_id", "")
    return render_template("citizen.html", submitted_ticket_id=submitted_ticket_id)


def _update_ticket_status(ticket_id: str, payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Update a complaint row by complaint_id (with integer id fallback)."""
    res = (
        supabase.table("complaints")
        .update(payload)
        .eq("complaint_id", ticket_id)
        .execute()
    )
    if res.data:
        return res.data
    if ticket_id.isdigit():
        res_by_id = (
            supabase.table("complaints")
            .update(payload)
            .eq("id", int(ticket_id))
            .execute()
        )
        return res_by_id.data or []
    return []


@app.route("/api/resolve/<ticket_id>", methods=["POST"])
def api_resolve(ticket_id: str):
    """Resolve a complaint in Supabase, store reply, and notify citizen."""
    payload = request.get_json(silent=True) or {}
    reply_message = str(payload.get("reply_message", "")).strip()

    if not reply_message:
        return (
            jsonify({"success": False, "error": "Resolution note is required."}),
            400,
        )

    updated: list[dict[str, Any]] = []
    candidate_payloads = [
        {"status": "Resolved", "reply_message": reply_message},
        {"status": "Resolved", "reply": reply_message},
        {"status": "Resolved"},
    ]

    last_error: APIError | None = None
    for update_payload in candidate_payloads:
        try:
            updated = _update_ticket_status(ticket_id, update_payload)
            last_error = None
            break
        except APIError as err:
            err_msg = str(err)
            if "PGRST204" in err_msg:
                last_error = err
                continue
            return jsonify({"success": False, "error": err_msg}), 403

    if last_error is not None:
        return jsonify({"success": False, "error": str(last_error)}), 403

    if not updated:
        return jsonify({"success": False, "error": "Ticket not found."}), 404

    ticket_row = updated[0]
    contact_info = (
        ticket_row.get("contact_info")
        or CITIZEN_CONTACTS.get(ticket_id)
        or "citizen@cmhelpline.gov.in"
    )
    print(
        f"✅ [MOCK NOTIFICATION SENT TO {contact_info}]: Your complaint has been resolved. Report: {reply_message}",
        flush=True,
    )

    OFFICER_REPLIES[ticket_id] = reply_message
    return jsonify(
        {
            "success": True,
            "ticket_id": ticket_id,
            "status": "Resolved",
            "reply_message": reply_message,
            "contact_info": contact_info,
        }
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
from datetime import date
import os
from typing import Any
import uuid

from flask import Flask, flash, jsonify, redirect, render_template, request, url_for
import folium
from folium import plugins
from postgrest.exceptions import APIError

from database import supabase

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "cm-helpline-181-dev-secret")

OFFICER_REPLIES: dict[str, str] = {}
CITIZEN_CONTACTS: dict[str, str] = {}

BHOPAL_CENTER = [23.2599, 77.4126]

BHOPAL_HEATMAP_POINTS: list[list[float]] = [
    # Dense cluster concentrated in Ward 14 (Water pipeline burst hotspot)
    [23.2599, 77.4126, 1.0],
    [23.2604, 77.4131, 0.95],
    [23.2594, 77.4121, 0.95],
    [23.2608, 77.4118, 0.9],
    [23.2591, 77.4135, 0.9],
    [23.2602, 77.4129, 1.0],
    [23.2597, 77.4124, 0.95],
    [23.2611, 77.4133, 0.85],
    [23.2589, 77.4119, 0.85],
    [23.2605, 77.4122, 0.9],
    # Scattered mock complaints across other Bhopal areas
    [23.2313, 77.4326, 0.5],  # MP Nagar
    [23.2156, 77.4305, 0.45],  # Arera Colony
    [23.1765, 77.4184, 0.4],  # Kolar Road
    [23.2375, 77.4018, 0.45],  # TT Nagar
    [23.2740, 77.4562, 0.35],  # BHEL / Govindpura
]


def fetch_complaints() -> list[dict[str, Any]]:
    """Fetch all complaint records from the Supabase 'complaints' table."""
    response = supabase.table("complaints").select("*").execute()
    rows = response.data or []
    for row in rows:
        cid = str(row.get("complaint_id", ""))
        if not row.get("reply") and row.get("reply_message"):
            row["reply"] = row["reply_message"]
        if not row.get("reply") and cid in OFFICER_REPLIES:
            row["reply"] = OFFICER_REPLIES[cid]
    return sorted(rows, key=lambda item: str(item.get("date", "")), reverse=True)


def calculate_kpis(
    complaints: list[dict[str, Any]], min_cluster_size: int = 3
) -> dict[str, int]:
    """Compute Total, Open, and Detected Clusters KPIs from complaints."""
    total = len(complaints)
    open_count = sum(
        1
        for row in complaints
        if str(row.get("status", "")).strip().lower() == "open"
    )

    cluster_counts = Counter(
        (
            row.get("district"),
            row.get("department"),
            row.get("location"),
        )
        for row in complaints
        if row.get("district") and row.get("department") and row.get("location")
    )
    clusters = sum(
        1 for count in cluster_counts.values() if count >= min_cluster_size
    )

    return {
        "total": total,
        "open": open_count,
        "clusters": clusters,
    }


@app.route("/", methods=["GET", "POST"])
def login():
    """Render the RBAC landing/login page and route users by role."""
    if request.method == "POST":
        role = request.form.get("role", "").strip()
        password = request.form.get("password", "").strip()

        if role == "citizen":
            return redirect(url_for("citizen"))
        if role == "officer" and password.strip() == "admin123":
            return redirect(url_for("dashboard"))

        flash("Invalid officer credentials. Please check your passcode.", "error")
        return render_template("login.html"), 401

    return render_template("login.html")


@app.route("/dashboard")
def dashboard() -> str:
    """Render the main Enterprise SaaS dashboard with Supabase data."""
    complaints = fetch_complaints()
    kpis = calculate_kpis(complaints)
    predictive_alert = {
        "ward": "Ward 14",
        "issue": "Severe Waterlogging & Road Collapse",
        "probability": 87,
        "timeframe": "48 hours",
        "trigger": "sudden 300% spike in low-pressure water tickets",
    }
    return render_template(
        "index.html",
        complaints=complaints,
        kpis=kpis,
        predictive_alert=predictive_alert,
    )


@app.route("/heatmap")
def heatmap() -> str:
    """Generate and render a Folium geospatial complaint density heatmap."""
    bhopal_map = folium.Map(
        location=BHOPAL_CENTER,
        zoom_start=13,
        tiles="OpenStreetMap",
        width="100%",
        height="640px",
    )

    plugins.HeatMap(
        BHOPAL_HEATMAP_POINTS,
        radius=24,
        blur=18,
        min_opacity=0.45,
        max_zoom=15,
    ).add_to(bhopal_map)

    folium.CircleMarker(
        location=BHOPAL_CENTER,
        radius=10,
        color="#f43f5e",
        fill=True,
        fill_color="#f43f5e",
        fill_opacity=0.7,
        tooltip="Ward 14 Hotspot · 10 Water Pipeline Complaints",
    ).add_to(bhopal_map)

    map_html = bhopal_map.get_root().render()
    return render_template("heatmap_view.html", map_html=map_html)


@app.route("/reports")
def reports() -> str:
    """Render the Alerts & Reports view dynamically from GET query parameters."""
    location = request.args.get("location", "Bhopal Central").strip() or "Bhopal Central"
    situation = request.args.get("situation", "General Overview").strip() or "General Overview"

    department_map = {
        "Waterlogging": "Water",
        "Pipeline Burst": "Water",
        "Power Outage": "Electricity",
        "Drain Blockage": "Sanitation",
        "General Overview": "Multi-Department",
    }
    department = department_map.get(situation, "Civic Operations")

    alert_history = [
        {
            "id": "ALT-2026-101",
            "timestamp": "2026-12-01 11:05 IST",
            "ward": location,
            "department": department,
            "issue": f"Critical {situation} Spike",
            "probability": 89,
            "status": "Active",
            "trigger": f"Surge in citizen grievances reporting {situation.lower()} across {location}.",
        },
        {
            "id": "ALT-2026-096",
            "timestamp": "2026-11-30 17:40 IST",
            "ward": location,
            "department": department,
            "issue": f"Early-Warning {situation} Cluster",
            "probability": 78,
            "status": "Mitigated",
            "trigger": f"Repeated field inspections flagged recurring {situation.lower()} anomalies in {location}.",
        },
        {
            "id": "ALT-2026-089",
            "timestamp": "2026-11-27 10:15 IST",
            "ward": location,
            "department": "Public Works",
            "issue": f"Secondary Impact from {situation}",
            "probability": 71,
            "status": "Resolved",
            "trigger": f"Preventive crew dispatch stabilized affected zones near {location}.",
        },
        {
            "id": "ALT-2026-082",
            "timestamp": "2026-11-23 14:30 IST",
            "ward": location,
            "department": department,
            "issue": f"Historical {situation} Baseline Alert",
            "probability": 65,
            "status": "Resolved",
            "trigger": f"Automated anomaly threshold exceeded for {situation.lower()} in {location}.",
        },
    ]

    system_summary = (
        f"AI Root-Cause Telemetry for {location} regarding {situation} indicates a high-priority "
        f"operational cluster across the {department} workflow. Semantic vector analysis detected "
        f"concentrated citizen reports in {location} tied to {situation.lower()}, projecting an "
        f"89% escalation probability within 48 hours unless targeted field crews are dispatched."
    )

    location_options = [
        "Bhopal Central",
        "Ward 14",
        "Ward 22",
        "MP Nagar",
        "BHEL",
    ]
    situation_options = [
        "General Overview",
        "Waterlogging",
        "Power Outage",
        "Pipeline Burst",
        "Drain Blockage",
    ]

    return render_template(
        "reports_view.html",
        location=location,
        situation=situation,
        location_options=location_options,
        situation_options=situation_options,
        alert_history=alert_history,
        system_summary=system_summary,
        report_date="2026-12-01",
        officer_id="OFF-BPL-181-04",
    )


@app.route("/api/chat", methods=["POST"])
def api_chat():
    """Handle RAG assistant chat queries with keyword-based cluster insights."""
    payload = request.get_json(silent=True) or {}
    message = str(payload.get("message", "")).strip().lower()

    rag_keywords = [
        "water",
        "bhopal",
        "urgent",
        "summary",
        "pipeline",
        "burst",
        "supply",
        "analyze",
        "analyse",
        "ward 14",
        "leak",
        "issue",
        "problem",
    ]
    if any(keyword in message for keyword in rag_keywords):
        return jsonify(
            {
                "reply": (
                    "Based on real-time data, I've detected a critical cluster in Ward 14, Bhopal. "
                    "10 similar complaints indicate a main pipeline burst. "
                    "Recommend dispatching the repair crew immediately."
                )
            }
        )

    return jsonify(
        {
            "reply": (
                "I am analyzing the current ticket stream. "
                "Please specify a department or district for deeper insights."
            )
        }
    )


@app.route("/citizen", methods=["GET", "POST"])
def citizen():
    """Render the Citizen Complaint Portal and handle new submissions."""
    if request.method == "POST":
        description = request.form.get("description", "").strip()
        department = request.form.get("department", "").strip()
        district = request.form.get("district", "").strip()
        contact_info = request.form.get("contact_info", "").strip()
        location = request.form.get("location", "").strip() or "Ward 14"

        if not description or not department or not district or not contact_info:
            flash(
                "Please fill in district, department, contact info, and complaint description.",
                "error",
            )
            return redirect(url_for("citizen"))

        ticket_id = f"CMP-{date.today().year}-{uuid.uuid4().hex[:5].upper()}"
        new_complaint = {
            "complaint_id": ticket_id,
            "date": date.today().isoformat(),
            "district": district,
            "department": department,
            "location": location,
            "complaint_text": description,
            "contact_info": contact_info,
            "status": "Pending",
        }
        try:
            supabase.table("complaints").insert(new_complaint).execute()
        except APIError as err:
            if "PGRST204" in str(err) or "contact_info" in str(err):
                fallback_complaint = {
                    k: v for k, v in new_complaint.items() if k != "contact_info"
                }
                supabase.table("complaints").insert(fallback_complaint).execute()
            else:
                raise

        CITIZEN_CONTACTS[ticket_id] = contact_info
        flash(
            f"Your complaint has been registered! Tracking ID: {ticket_id}",
            "success",
        )
        return redirect(url_for("citizen", ticket_id=ticket_id))

    submitted_ticket_id = request.args.get("ticket_id", "")
    return render_template("citizen.html", submitted_ticket_id=submitted_ticket_id)


def _update_ticket_status(ticket_id: str, payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Update a complaint row by complaint_id (with integer id fallback)."""
    res = (
        supabase.table("complaints")
        .update(payload)
        .eq("complaint_id", ticket_id)
        .execute()
    )
    if res.data:
        return res.data
    if ticket_id.isdigit():
        res_by_id = (
            supabase.table("complaints")
            .update(payload)
            .eq("id", int(ticket_id))
            .execute()
        )
        return res_by_id.data or []
    return []


@app.route("/api/resolve/<ticket_id>", methods=["POST"])
def api_resolve(ticket_id: str):
    """Resolve a complaint in Supabase, store reply, and notify citizen."""
    payload = request.get_json(silent=True) or {}
    reply_message = str(payload.get("reply_message", "")).strip()

    if not reply_message:
        return (
            jsonify({"success": False, "error": "Resolution note is required."}),
            400,
        )

    updated: list[dict[str, Any]] = []
    candidate_payloads = [
        {"status": "Resolved", "reply_message": reply_message},
        {"status": "Resolved", "reply": reply_message},
        {"status": "Resolved"},
    ]

    last_error: APIError | None = None
    for update_payload in candidate_payloads:
        try:
            updated = _update_ticket_status(ticket_id, update_payload)
            last_error = None
            break
        except APIError as err:
            err_msg = str(err)
            if "PGRST204" in err_msg:
                last_error = err
                continue
            return jsonify({"success": False, "error": err_msg}), 403

    if last_error is not None:
        return jsonify({"success": False, "error": str(last_error)}), 403

    if not updated:
        return jsonify({"success": False, "error": "Ticket not found."}), 404

    ticket_row = updated[0]
    contact_info = (
        ticket_row.get("contact_info")
        or CITIZEN_CONTACTS.get(ticket_id)
        or "citizen@cmhelpline.gov.in"
    )
    print(
        f"✅ [MOCK NOTIFICATION SENT TO {contact_info}]: Your complaint has been resolved. Report: {reply_message}",
        flush=True,
    )

    OFFICER_REPLIES[ticket_id] = reply_message
    return jsonify(
        {
            "success": True,
            "ticket_id": ticket_id,
            "status": "Resolved",
            "reply_message": reply_message,
            "contact_info": contact_info,
        }
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
