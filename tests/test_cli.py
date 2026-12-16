"""
Tests for the technician CLI (python -m cli).

Strategy:
  - Token store tests use an isolated IT_MONITOR_HOME (tmp_path)
  - Command tests drive Click's CliRunner against the in-process
    Flask test client is NOT used (the CLI speaks HTTP), so we mock
    ApiClient.request/login to return canned API payloads.
    This keeps the suite fast and offline.
"""

import json

import pytest
from click.testing import CliRunner

from cli.main import cli
from cli import api_client
from cli.api_client import ApiClient, ApiError, save_tokens, load_tokens, clear_tokens


# ============================================================
# TOKEN STORE
# ============================================================

@pytest.fixture(autouse=True)
def isolated_token_home(tmp_path, monkeypatch):
    """Redirect the token store into a temp dir for every test."""
    monkeypatch.setattr(api_client, "TOKEN_DIR", tmp_path / ".it-monitor-pro")
    monkeypatch.setattr(api_client, "TOKEN_FILE", tmp_path / ".it-monitor-pro" / "token.json")
    return tmp_path


class TestTokenStore:

    def test_save_load_roundtrip(self, isolated_token_home):
        save_tokens("http://x:5000", "acc", "ref")
        data = load_tokens()
        assert data["base_url"] == "http://x:5000"
        assert data["access_token"] == "acc"
        assert data["refresh_token"] == "ref"

    def test_load_returns_none_when_missing(self, isolated_token_home):
        assert load_tokens() is None

    def test_clear_removes_file(self, isolated_token_home):
        save_tokens("http://x:5000", "acc", "ref")
        clear_tokens()
        assert load_tokens() is None

    def test_file_is_owner_readable_only(self, isolated_token_home):
        save_tokens("http://x:5000", "acc", "ref")
        mode = api_client.TOKEN_FILE.stat().st_mode & 0o777
        assert mode == 0o600

    def test_corrupt_file_returns_none(self, isolated_token_home):
        api_client.TOKEN_DIR.mkdir(parents=True, exist_ok=True)
        api_client.TOKEN_FILE.write_text("not json {")
        assert load_tokens() is None


# ============================================================
# API CLIENT ERRORS
# ============================================================

class TestApiClient:

    def test_error_message_from_json_body(self):
        class FakeRes:
            status_code = 403
            reason = "Forbidden"
            def json(self):
                return {"message": "This action requires admin privileges."}
        assert ApiClient._error_message(FakeRes()) == \
            "This action requires admin privileges."

    def test_error_message_falls_back_to_http(self):
        class FakeRes:
            status_code = 500
            reason = "Internal Server Error"
            def json(self):
                raise ValueError("no json")
        msg = ApiClient._error_message(FakeRes())
        assert "500" in msg and "Internal" in msg


# ============================================================
# COMMANDS (mocked transport)
# ============================================================

@pytest.fixture
def runner():
    return CliRunner()


@pytest.fixture
def logged_in(isolated_token_home):
    """Simulate an existing login session."""
    save_tokens("http://testserver", "access-token", "refresh-token")


@pytest.fixture
def fake_get(monkeypatch):
    """Patch ApiClient.get to return canned payloads keyed by path."""
    calls = {}

    def _get(self, path, params=None):
        calls.setdefault(path, []).append(params)
        return payload_for(path)

    monkeypatch.setattr(ApiClient, "get", _get)
    return calls


def payload_for(path):
    if path == "/api/v1/auth/me":
        return {"user": {
            "id": 1, "email": "t@x.com", "full_name": "Tech",
            "role": "support", "is_active": True,
        }}
    if path == "/api/v1/health":
        return {"status": "healthy", "service": "IT Monitor Pro", "version": "0.1.0"}
    if path == "/api/v1/metrics/cpu":
        return {
            "usage_percent": 42.0, "core_count_logical": 8,
            "frequency_mhz": 3200.0, "per_core_percent": [40, 44],
            "status": "OK",
        }
    if path == "/api/v1/incidents":
        return {
            "incidents": [{
                "id": 7, "title": "Mocked incident",
                "severity": "HIGH", "status": "OPEN",
                "category": "DISK", "created_at": "2026-12-10T08:00:00Z",
            }],
            "pagination": {"total": 1, "page": 1, "pages": 1},
        }
    if path == "/api/v1/incidents/7":
        return {"incident": {
            "id": 7, "title": "Mocked incident",
            "description": "A description long enough.",
            "severity": "HIGH", "status": "OPEN",
            "category": "DISK", "source": "MANUAL",
            "reported_by_id": 1, "assigned_to_id": None,
            "created_at": "2026-12-10T08:00:00", "resolved_at": None,
            "sla_minutes": 240, "sla_breached": False,
        }}
    if path == "/api/v1/alerts/rules":
        return {"count": 1, "rules": [{
            "name": "cpu_high_usage", "category": "CPU",
            "warning_threshold": 75.0, "critical_threshold": 90.0,
        }]}
    if path == "/api/v1/alerts/sla-breached":
        return {"count": 0, "incidents": []}
    raise AssertionError(f"Unexpected GET {path}")


class TestAuthCommands:

    def test_help(self, runner):
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "login" in result.output
        assert "incidents" in result.output

    def test_whoami_requires_login(self, runner, isolated_token_home):
        result = runner.invoke(cli, ["whoami"])
        assert result.exit_code == 1
        assert "Not logged in" in result.output

    def test_whoami_shows_user(self, runner, logged_in, fake_get):
        result = runner.invoke(cli, ["whoami"])
        assert result.exit_code == 0
        assert "t@x.com" in result.output
        assert "support" in result.output

    def test_logout_clears_token(self, runner, logged_in):
        result = runner.invoke(cli, ["logout"])
        assert result.exit_code == 0
        assert load_tokens() is None

    def test_login_success(self, runner, isolated_token_home, monkeypatch):
        def _login(self, email, password):
            save_tokens(self.base_url, "new-access", "new-refresh")
            return {"id": 1, "full_name": "Tech", "role": "admin"}

        monkeypatch.setattr(ApiClient, "login", _login)
        result = runner.invoke(
            cli, ["login", "--email", "a@b.c", "--password", "x"]
        )
        assert result.exit_code == 0
        assert "Logged in" in result.output
        assert load_tokens() is not None
        assert load_tokens()["access_token"] == "new-access"


class TestMetricsCommands:

    def test_cpu_metrics(self, runner, logged_in, fake_get):
        result = runner.invoke(cli, ["metrics", "cpu"])
        assert result.exit_code == 0
        assert "42.0%" in result.output
        assert "8 cores" in result.output

    def test_health(self, runner, logged_in, fake_get):
        result = runner.invoke(cli, ["health"])
        assert result.exit_code == 0
        assert "healthy" in result.output

    def test_invalid_section_rejected(self, runner):
        result = runner.invoke(cli, ["metrics", "gpu"])
        assert result.exit_code != 0


class TestIncidentCommands:

    def test_list(self, runner, logged_in, fake_get):
        result = runner.invoke(cli, ["incidents", "list"])
        assert result.exit_code == 0
        assert "Mocked incident" in result.output
        assert "HIGH" in result.output

    def test_list_passes_filters(self, runner, logged_in, fake_get):
        result = runner.invoke(
            cli, ["incidents", "list", "--status", "OPEN", "--severity", "HIGH"]
        )
        assert result.exit_code == 0
        params = fake_get["/api/v1/incidents"][0]
        assert params["status"] == "OPEN"
        assert params["severity"] == "HIGH"

    def test_show(self, runner, logged_in, fake_get):
        result = runner.invoke(cli, ["incidents", "show", "7"])
        assert result.exit_code == 0
        assert "Mocked incident" in result.output

    def test_update_requires_a_field(self, runner, logged_in, fake_get):
        result = runner.invoke(cli, ["incidents", "update", "7"])
        assert result.exit_code == 2
        assert "Nothing to update" in result.output

    def test_update_status(self, runner, logged_in, monkeypatch):
        seen = {}

        def _patch(self, path, payload):
            seen.update(path=path, payload=payload)
            return {"incident": {"status": "RESOLVED"}}

        monkeypatch.setattr(ApiClient, "patch", _patch)
        result = runner.invoke(
            cli, ["incidents", "update", "7", "--status", "RESOLVED"]
        )
        assert result.exit_code == 0
        assert seen["payload"] == {"status": "RESOLVED"}
        assert "RESOLVED" in result.output

    def test_create(self, runner, logged_in, monkeypatch):
        def _post(self, path, payload=None):
            assert path == "/api/v1/incidents"
            return {"incident": {"id": 99, "sla_minutes": 1440}}

        monkeypatch.setattr(ApiClient, "post", _post)
        result = runner.invoke(
            cli,
            ["incidents", "create",
             "--title", "A title here", "--description", "A description here.",
             "--severity", "LOW", "--category", "CPU"],
        )
        assert result.exit_code == 0
        assert "#99" in result.output


class TestAlertCommands:

    def test_rules(self, runner, logged_in, fake_get):
        result = runner.invoke(cli, ["alerts", "rules"])
        assert result.exit_code == 0
        assert "cpu_high_usage" in result.output

    def test_sla_empty(self, runner, logged_in, fake_get):
        result = runner.invoke(cli, ["alerts", "sla"])
        assert result.exit_code == 0
        assert "No SLA breaches" in result.output

    def test_run(self, runner, logged_in, monkeypatch):
        def _post(self, path, payload=None):
            assert path == "/api/v1/alerts/run"
            return {"result": {"summary": {
                "created_count": 2, "suppressed_count": 1,
                "resolved_count": 0,
            }}}

        monkeypatch.setattr(ApiClient, "post", _post)
        result = runner.invoke(cli, ["alerts", "run"])
        assert result.exit_code == 0
        assert "created: 2" in result.output
        assert "suppressed: 1" in result.output


class TestApiErrors:

    def test_api_error_exits_with_status(self, runner, logged_in, monkeypatch, capsys):
        def _get(self, path, params=None):
            raise ApiError("This action requires admin privileges.", status_code=403)

        monkeypatch.setattr(ApiClient, "get", _get)
        result = runner.invoke(cli, ["whoami"])
        # Click's CliRunner captures stderr separately; check both.
        output = result.output + (result.stderr or "")
        assert "admin privileges" in output
        assert result.exit_code != 0
