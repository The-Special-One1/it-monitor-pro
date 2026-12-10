"""
Web Dashboard Blueprint
=======================

Server-rendered monitoring dashboard (Flask templates + Chart.js).

Pages:
    GET  /dashboard/login              -> Login form (public)
    POST /dashboard/login              -> Authenticate (form, session cookie)
    GET  /dashboard/logout             -> Destroy session
    GET  /dashboard                    -> Overview: live metrics + incident KPIs
    GET  /dashboard/incidents          -> Incidents table (filterable)
    GET  /dashboard/api/metrics        -> JSON snapshot (session-protected, polled by JS)

Why sessions here instead of JWT?
    The REST API is stateless and consumed by machines (JWT + Bearer).
    The dashboard is a browser UI: a signed session cookie is the
    idiomatic choice and keeps tokens out of JavaScript land.
"""

from datetime import datetime

from flask import (
    Blueprint, render_template, request, redirect,
    url_for, session, jsonify, abort,
)

from app.extensions import db
from app.models.user import User
from app.models.incident import (
    Incident, IncidentStatus, IncidentSeverity,
)
from app.services.system_monitor import SystemMonitor

# template_folder / static_folder resolve relative to this package.
# NOTE: static_url_path must NOT be "/static" — the application factory
# already binds /static to the (empty) app-level folder, which would
# shadow this blueprint's assets and cause 404s.
web_bp = Blueprint(
    "web",
    __name__,
    template_folder="templates",
    static_folder="static",
    static_url_path="/dashboard/assets",
)

# Stateless, thread-safe — same pattern as the metrics API
_monitor = SystemMonitor()


# ============================================================
# AUTH HELPERS
# ============================================================

def _current_user():
    """Return the logged-in User for this session, or None."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    user = db.session.get(User, user_id)
    if not user or not user.is_active:
        session.clear()
        return None
    return user


def login_required(view):
    """Decorator: redirect anonymous visitors to the login page."""
    from functools import wraps

    @wraps(view)
    def wrapper(*args, **kwargs):
        if _current_user() is None:
            return redirect(url_for("web.login", next=request.path))
        return view(*args, **kwargs)

    return wrapper


# ============================================================
# LOGIN / LOGOUT
# ============================================================

@web_bp.route("/dashboard/login", methods=["GET", "POST"])
def login():
    """Form-based login for the web dashboard."""
    error = None

    if request.method == "POST":
        email = (request.form.get("email") or "").lower().strip()
        password = request.form.get("password") or ""

        user = User.find_by_email(email)
        if not user or not user.check_password(password):
            error = "Invalid email or password."
        elif not user.is_active:
            error = "Account is deactivated. Contact your administrator."
        else:
            session.clear()
            session["user_id"] = user.id
            session["user_name"] = user.full_name
            session["user_role"] = user.role
            session.permanent = True

            # Honour ?next= only for local paths (open-redirect guard)
            next_url = request.args.get("next") or ""
            if not next_url.startswith("/") or next_url.startswith("//"):
                next_url = url_for("web.dashboard")
            return redirect(next_url)

    if _current_user():
        return redirect(url_for("web.dashboard"))

    return render_template("login.html", error=error)


@web_bp.route("/dashboard/logout")
def logout():
    """Destroy the session and return to the login page."""
    session.clear()
    return redirect(url_for("web.login"))


# ============================================================
# OVERVIEW
# ============================================================

@web_bp.route("/dashboard")
@web_bp.route("/dashboard/")
@login_required
def dashboard():
    """Main dashboard: live system metrics + incident KPIs."""
    user = _current_user()
    snapshot = _monitor.get_snapshot()

    # Incident KPIs (single aggregated query set)
    active_statuses = (IncidentStatus.OPEN, IncidentStatus.IN_PROGRESS)
    base = Incident.query.filter(
        Incident.is_deleted.is_(False),
        Incident.status.in_(active_statuses),
    )
    kpis = {
        "open": base.filter(Incident.status == IncidentStatus.OPEN).count(),
        "in_progress": base.filter(Incident.status == IncidentStatus.IN_PROGRESS).count(),
        "critical": base.filter(Incident.severity == IncidentSeverity.CRITICAL).count(),
        "sla_breached": sum(1 for i in base.all() if i.is_sla_breached()),
        "resolved_today": Incident.query.filter(
            Incident.is_deleted.is_(False),
            Incident.status == IncidentStatus.RESOLVED,
            Incident.resolved_at >= datetime.utcnow().replace(
                hour=0, minute=0, second=0, microsecond=0
            ),
        ).count(),
    }

    recent = (
        Incident.query.filter_by(is_deleted=False)
        .order_by(Incident.created_at.desc())
        .limit(8)
        .all()
    )

    return render_template(
        "dashboard.html",
        user=user,
        snapshot=snapshot,
        kpis=kpis,
        recent=recent,
        now=datetime.utcnow,
    )


# ============================================================
# INCIDENTS PAGE
# ============================================================

@web_bp.route("/dashboard/incidents")
@login_required
def incidents():
    """Incidents table with status/severity filters + pagination."""
    user = _current_user()

    status_arg = request.args.get("status", "")
    severity_arg = request.args.get("severity", "")
    page = max(request.args.get("page", 1, type=int), 1)

    query = Incident.query.filter_by(is_deleted=False)

    if status_arg in {s.value for s in IncidentStatus}:
        query = query.filter(Incident.status == IncidentStatus(status_arg))
    if severity_arg in {s.value for s in IncidentSeverity}:
        query = query.filter(Incident.severity == IncidentSeverity(severity_arg))

    pagination = (
        query.order_by(Incident.created_at.desc())
        .paginate(page=page, per_page=15, error_out=False)
    )

    return render_template(
        "incidents.html",
        user=user,
        incidents=pagination.items,
        pagination=pagination,
        status_filter=status_arg,
        severity_filter=severity_arg,
        statuses=[s.value for s in IncidentStatus],
        severities=[s.value for s in IncidentSeverity],
        now=datetime.utcnow,
    )


# ============================================================
# JSON API (session-protected, consumed by dashboard.js)
# ============================================================

@web_bp.route("/dashboard/api/metrics")
@login_required
def api_metrics():
    """Live metric snapshot polled by the dashboard charts."""
    return jsonify(_monitor.get_snapshot())
