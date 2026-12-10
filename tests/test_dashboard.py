"""
Integration tests for the web dashboard (session-authenticated UI).

Covers:
  - Login page rendering
  - Auth guards (anonymous -> redirect to login)
  - Form login / logout lifecycle
  - Dashboard + incidents pages for authenticated users
  - Session-protected JSON metrics endpoint
  - Static assets (CSS + vendored Chart.js)
"""

import pytest


# ============================================================
# HELPERS
# ============================================================

def _login(client, email="tester@itmonitor.com", password="TestPass1!", follow=False):
    """POST the dashboard login form and return the response."""
    return client.post(
        "/dashboard/login",
        data={"email": email, "password": password},
        follow_redirects=follow,
    )


# ============================================================
# LOGIN PAGE
# ============================================================

class TestLoginPage:

    def test_login_page_renders(self, client):
        response = client.get("/dashboard/login")
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert "Sign in" in html
        assert 'name="email"' in html
        assert 'name="password"' in html

    def test_login_page_shows_error_on_bad_credentials(self, client, test_user):
        response = _login(client, password="WrongPass1!")
        assert response.status_code == 200
        assert "Invalid email or password" in response.get_data(as_text=True)

    def test_login_rejects_inactive_account(self, client, db_session, test_user):
        test_user.is_active = False
        db_session.commit()
        response = _login(client)
        assert response.status_code == 200
        assert "deactivated" in response.get_data(as_text=True)

    def test_successful_login_redirects_to_dashboard(self, client, test_user):
        response = _login(client, follow=False)
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/dashboard/")

    def test_login_respects_safe_next_param(self, client, test_user):
        response = client.post(
            "/dashboard/login?next=/dashboard/incidents",
            data={"email": "tester@itmonitor.com", "password": "TestPass1!"},
        )
        assert response.status_code == 302
        assert response.headers["Location"] == "/dashboard/incidents"

    def test_login_blocks_open_redirect(self, client, test_user):
        response = client.post(
            "/dashboard/login?next=https://evil.example",
            data={"email": "tester@itmonitor.com", "password": "TestPass1!"},
        )
        assert response.status_code == 302
        assert "evil.example" not in response.headers["Location"]


# ============================================================
# AUTH GUARDS
# ============================================================

class TestAuthGuards:

    @pytest.mark.parametrize("path", [
        "/dashboard",
        "/dashboard/",
        "/dashboard/incidents",
        "/dashboard/api/metrics",
    ])
    def test_anonymous_is_redirected_to_login(self, client, path):
        response = client.get(path)
        assert response.status_code == 302
        assert "/dashboard/login" in response.headers["Location"]

    def test_logout_destroys_session(self, client, test_user):
        _login(client, follow=True)
        client.get("/dashboard/logout")
        response = client.get("/dashboard")
        assert response.status_code == 302
        assert "/dashboard/login" in response.headers["Location"]


# ============================================================
# DASHBOARD PAGE
# ============================================================

class TestDashboardPage:

    def test_dashboard_renders_for_authed_user(self, client, test_user):
        _login(client, follow=True)
        response = client.get("/dashboard")
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert "System overview" in html
        assert "Open incidents" in html
        assert "cpuChart" in html          # Chart.js canvas present
        assert "memChart" in html
        assert "diskChart" in html

    def test_dashboard_shows_incident_kpis(self, client, test_user):
        _login(client, follow=True)
        # seed one open incident through the API
        headers = _api_headers(client)
        client.post(
            "/api/v1/incidents",
            json={
                "title": "KPI test incident",
                "description": "Checking that KPI cards update correctly.",
                "severity": "CRITICAL",
            },
            headers=headers,
        )
        response = client.get("/dashboard")
        html = response.get_data(as_text=True)
        assert "KPI test incident" in html

    def test_dashboard_recent_incidents_empty_state(self, client, test_user):
        _login(client, follow=True)
        response = client.get("/dashboard")
        assert "No incidents yet" in response.get_data(as_text=True)


def _api_headers(client):
    """Log in via the REST API and return Bearer headers."""
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "tester@itmonitor.com", "password": "TestPass1!"},
    )
    return {"Authorization": f"Bearer {res.get_json()['access_token']}"}


# ============================================================
# INCIDENTS PAGE
# ============================================================

class TestIncidentsPage:

    def test_incidents_page_renders(self, client, test_user):
        _login(client, follow=True)
        response = client.get("/dashboard/incidents")
        assert response.status_code == 200
        assert "Incidents" in response.get_data(as_text=True)

    def test_incidents_page_respects_filters(self, client, test_user):
        _login(client, follow=True)
        headers = _api_headers(client)
        client.post(
            "/api/v1/incidents",
            json={
                "title": "Filtered incident here",
                "description": "This incident should appear under HIGH filter.",
                "severity": "HIGH",
            },
            headers=headers,
        )
        # filter matches
        html = client.get(
            "/dashboard/incidents?severity=HIGH"
        ).get_data(as_text=True)
        assert "Filtered incident here" in html

        # filter excludes
        html = client.get(
            "/dashboard/incidents?severity=LOW"
        ).get_data(as_text=True)
        assert "Filtered incident here" not in html

    def test_invalid_filter_value_is_ignored(self, client, test_user):
        _login(client, follow=True)
        response = client.get("/dashboard/incidents?status=NOT_A_STATUS")
        assert response.status_code == 200


# ============================================================
# JSON METRICS ENDPOINT
# ============================================================

class TestDashboardApi:

    def test_requires_session(self, client):
        response = client.get("/dashboard/api/metrics")
        assert response.status_code == 302

    def test_returns_snapshot_for_authed_user(self, client, test_user):
        _login(client, follow=True)
        response = client.get("/dashboard/api/metrics")
        assert response.status_code == 200
        data = response.get_json()
        for key in ("timestamp", "hostname", "cpu", "memory", "disk", "network"):
            assert key in data


# ============================================================
# STATIC ASSETS
# ============================================================

class TestStaticAssets:

    def test_css_is_served(self, client):
        response = client.get("/dashboard/assets/css/dashboard.css")
        assert response.status_code == 200
        assert b"--bg" in response.data

    def test_chartjs_is_vendored(self, client):
        response = client.get("/dashboard/assets/vendor/chart.umd.min.js")
        assert response.status_code == 200
        assert b"Chart.js" in response.data[:200]
