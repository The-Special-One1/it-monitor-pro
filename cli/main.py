"""
IT Monitor Pro — Technician CLI (Click + Rich).

Entry point: python -m cli
"""

from __future__ import annotations

import sys
from datetime import datetime

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from cli import __version__
from cli.api_client import ApiClient, ApiError, clear_tokens, load_tokens

console = Console()
err_console = Console(stderr=True, style="bold red")


# ============================================================
# HELPERS
# ============================================================

def _client() -> ApiClient:
    """Build an ApiClient, failing early with a friendly message."""
    data = load_tokens()
    if not data:
        err_console.print(
            "Not logged in. Run: [bold]python -m cli login[/bold]"
        )
        sys.exit(1)
    return ApiClient(token_data=data)


def _fail(exc: ApiError) -> None:
    err_console.print(f"API error: {exc}")
    sys.exit(exc.status_code if exc.status_code and exc.status_code < 64 else 1)


def _status_style(status: str) -> str:
    return {
        "OK": "green", "WARNING": "yellow", "CRITICAL": "red",
        "OPEN": "red", "IN_PROGRESS": "yellow",
        "RESOLVED": "green", "CLOSED": "dim",
    }.get(status, "white")


def _severity_style(sev: str) -> str:
    return {"LOW": "dim", "MEDIUM": "cyan", "HIGH": "yellow", "CRITICAL": "red"}.get(sev, "white")


def _age(created_at: str) -> str:
    """Format an ISO timestamp as a compact age ('3h', '2d')."""
    try:
        dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        minutes = int((datetime.now(dt.tzinfo) - dt).total_seconds() // 60)
    except (ValueError, TypeError):
        return "?"
    if minutes < 60:
        return f"{minutes}m"
    if minutes < 1440:
        return f"{minutes // 60}h"
    return f"{minutes // 1440}d"


# ============================================================
# ROOT GROUP
# ============================================================

@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, prog_name="it-monitor")
def cli():
    """IT Monitor Pro — technician command-line tool.

    Manage incidents, inspect metrics and trigger the alert engine
    straight from your terminal.
    """


# ============================================================
# AUTH
# ============================================================

@cli.command()
@click.option("--email", prompt=True, help="Account email.")
@click.option("--password", prompt=True, hide_input=True, confirmation_prompt=False,
              help="Account password.")
@click.option("--url", default=None, help="API base URL (default: env IT_MONITOR_URL).")
def login(email: str, password: str, url: str | None):
    """Authenticate against the API and store the token."""
    client = ApiClient(base_url=url, token_data={})
    try:
        user = client.login(email, password)
    except ApiError as exc:
        _fail(exc)
    console.print(
        f"[green]✔ Logged in[/green] as [bold]{user.get('full_name', email)}[/bold] "
        f"({user.get('role', '?')}) — token saved to ~/.it-monitor-pro/"
    )


@cli.command()
def logout():
    """Forget the stored token."""
    clear_tokens()
    console.print("[green]✔ Logged out.[/green] Token removed.")


@cli.command()
def whoami():
    """Show the current authenticated user."""
    client = _client()
    try:
        user = client.get("/api/v1/auth/me")["user"]
    except ApiError as exc:
        _fail(exc)
    table = Table(title="Current user", show_header=False)
    table.add_column("field", style="dim")
    table.add_column("value")
    table.add_row("ID", str(user["id"]))
    table.add_row("Email", user["email"])
    table.add_row("Name", user["full_name"])
    table.add_row("Role", user["role"])
    table.add_row("Active", "yes" if user["is_active"] else "no")
    console.print(table)


# ============================================================
# METRICS
# ============================================================

@cli.command()
@click.argument("section",
                type=click.Choice(["system", "cpu", "memory", "disk", "network", "health"]),
                default="system")
def metrics(section: str):
    """Show system metrics (SECTION = system|cpu|memory|disk|network|health)."""
    client = _client()
    try:
        data = client.get(f"/api/v1/metrics/{section}")
    except ApiError as exc:
        _fail(exc)

    if section == "health":
        color = _status_style(data["overall_status"])
        console.print(Panel(
            f"[{color} bold]{data['overall_status']}[/{color} bold]\n"
            + "  ".join(
                f"{k}: [{_status_style(v)}]{v}[/{_status_style(v)}]"
                for k, v in data["subsystems"].items()
            ),
            title="System health", expand=False,
        ))
        return

    if section in ("system", "cpu"):
        cpu = data["cpu"] if section == "system" else data
        color = _status_style(cpu.get("status", "OK"))
        console.print(
            f"[bold]CPU[/bold]  [{color}]{cpu['usage_percent']}%[/{color}] "
            f"· {cpu['core_count_logical']} cores"
            + (f" · {cpu['frequency_mhz']} MHz" if cpu.get("frequency_mhz") else "")
        )
        if section == "system":
            console.print("       per-core: " + " ".join(
                f"[{_status_style('WARNING' if c >= 75 else 'OK')}]{c:.0f}%[/{_status_style('WARNING' if c >= 75 else 'OK')}]"
                for c in cpu["per_core_percent"]
            ))

    if section in ("system", "memory"):
        mem = data["memory"] if section == "system" else data
        color = _status_style(mem.get("status", "OK"))
        ram = mem["ram"]
        console.print(
            f"[bold]RAM[/bold]  [{color}]{ram['usage_percent']}%[/{color}] "
            f"· {ram['used_gb']}/{ram['total_gb']} GB used "
            f"(swap {mem['swap']['usage_percent']}%)"
        )

    if section in ("system", "disk"):
        disk = data["disk"] if section == "system" else data
        color = _status_style(disk.get("status", "OK"))
        console.print(f"[bold]DISK[/bold] [{color}]worst {disk['worst_usage_percent']}%[/{color}]")
        table = Table(show_header=True, header_style="bold", box=None, padding=(0, 2))
        table.add_column("Mountpoint")
        table.add_column("Device")
        table.add_column("Used", justify="right")
        table.add_column("Free", justify="right")
        table.add_column("%", justify="right")
        for p in disk["partitions"]:
            pct = p["usage_percent"]
            st = "red" if pct >= 90 else "yellow" if pct >= 80 else "green"
            table.add_row(
                p["mountpoint"], p["device"],
                f"{p['used_gb']} GB", f"{p['free_gb']} GB",
                f"[{st}]{pct}%[/{st}]",
            )
        console.print(table)

    if section in ("system", "network"):
        net = data["network"] if section == "system" else data
        console.print(
            f"[bold]NET[/bold]   ↑ {net['bytes_sent_mb']} MB  ↓ {net['bytes_recv_mb']} MB"
            f"  · errors {net['errors_in']}/{net['errors_out']}"
            + ("  [red]⚠[/red]" if net["errors_in"] or net["errors_out"] else "")
        )


# ============================================================
# INCIDENTS
# ============================================================

@cli.group()
def incidents():
    """List, show, create and update incidents."""


@incidents.command("list")
@click.option("--status", type=click.Choice(
    ["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"]), default=None)
@click.option("--severity", type=click.Choice(
    ["LOW", "MEDIUM", "HIGH", "CRITICAL"]), default=None)
@click.option("--limit", default=20, show_default=True, help="Max rows (1-100).")
def incidents_list(status: str | None, severity: str | None, limit: int):
    """List incidents with optional filters."""
    client = _client()
    params = {"per_page": min(max(limit, 1), 100)}
    if status:
        params["status"] = status
    if severity:
        params["severity"] = severity
    try:
        data = client.get("/api/v1/incidents", params=params)
    except ApiError as exc:
        _fail(exc)

    rows = data["incidents"]
    if not rows:
        console.print("[dim]No incidents match.[/dim]")
        return

    table = Table(title=f"Incidents ({data['pagination']['total']} total)")
    table.add_column("ID", justify="right")
    table.add_column("Title", overflow="fold")
    table.add_column("Severity")
    table.add_column("Status")
    table.add_column("Category")
    table.add_column("Age", justify="right")
    for inc in rows:
        table.add_row(
            str(inc["id"]), inc["title"],
            f"[{_severity_style(inc['severity'])}]{inc['severity']}[/{_severity_style(inc['severity'])}]",
            f"[{_status_style(inc['status'])}]{inc['status']}[/{_status_style(inc['status'])}]",
            inc["category"], _age(inc["created_at"]),
        )
    console.print(table)


@incidents.command("show")
@click.argument("incident_id", type=int)
def incidents_show(incident_id: int):
    """Show full details of one incident."""
    client = _client()
    try:
        inc = client.get(f"/api/v1/incidents/{incident_id}")["incident"]
    except ApiError as exc:
        _fail(exc)

    sev, st = inc["severity"], inc["status"]
    body = (
        f"[{_severity_style(sev)} bold]{sev}[/{_severity_style(sev)} bold]"
        f" · [{_status_style(st)}]{st}[/{_status_style(st)}]"
        f" · {inc['category']} · via {inc['source']}\n\n"
        f"{inc['description']}\n\n"
        f"[dim]Reported by user #{inc['reported_by_id']}[/dim]"
        + (f" · assigned to #{inc['assigned_to_id']}" if inc["assigned_to_id"] else "")
        + f"\n[dim]Created {inc['created_at']}[/dim]"
        + (f" · resolved {inc['resolved_at']}" if inc["resolved_at"] else "")
        + f"\n[dim]SLA: {inc['sla_minutes'] or '—'} min"
        + (" · [red]BREACHED[/red]" if inc["sla_breached"] else "") + "[/dim]"
    )
    console.print(Panel(body, title=f"Incident #{inc['id']} — {inc['title']}"))


@incidents.command("create")
@click.option("--title", prompt=True, help="Short summary (5-200 chars).")
@click.option("--description", prompt=True, help="What happened (10+ chars).")
@click.option("--severity", type=click.Choice(["LOW", "MEDIUM", "HIGH", "CRITICAL"]),
              default="MEDIUM", show_default=True)
@click.option("--category", type=click.Choice(
    ["CPU", "MEMORY", "DISK", "NETWORK", "APPLICATION", "OTHER"]),
    default="OTHER", show_default=True)
def incidents_create(title: str, description: str, severity: str, category: str):
    """Create a new incident."""
    client = _client()
    try:
        data = client.post("/api/v1/incidents", {
            "title": title,
            "description": description,
            "severity": severity,
            "category": category,
        })
    except ApiError as exc:
        _fail(exc)
    inc = data["incident"]
    console.print(
        f"[green]✔ Incident #{inc['id']} created[/green] "
        f"(SLA {inc['sla_minutes']} min)"
    )


@incidents.command("update")
@click.argument("incident_id", type=int)
@click.option("--status", type=click.Choice(
    ["OPEN", "IN_PROGRESS", "RESOLVED", "CLOSED"]), default=None)
@click.option("--assign", "assign_to", type=int, default=None,
              help="User ID to assign to.")
def incidents_update(incident_id: int, status: str | None, assign_to: int | None):
    """Change the status and/or assignee of an incident."""
    payload = {}
    if status:
        payload["status"] = status
    if assign_to is not None:
        payload["assigned_to_id"] = assign_to
    if not payload:
        err_console.print("Nothing to update: pass --status and/or --assign.")
        sys.exit(2)

    client = _client()
    try:
        data = client.patch(f"/api/v1/incidents/{incident_id}", payload)
    except ApiError as exc:
        _fail(exc)
    console.print(
        f"[green]✔ Incident #{incident_id} updated[/green] "
        f"→ {data['incident']['status']}"
    )


# ============================================================
# ALERTS
# ============================================================

@cli.group()
def alerts():
    """Trigger the alert engine and inspect SLA state."""


@alerts.command("run")
def alerts_run():
    """Run one alerting evaluation cycle (admin only)."""
    client = _client()
    try:
        data = client.post("/api/v1/alerts/run")
    except ApiError as exc:
        _fail(exc)
    r = data["result"]
    s = r.get("summary", {})
    console.print(
        "[green]✔ Engine cycle completed[/green]\n"
        f"  created: [bold]{s.get('created_count', 0)}[/bold]  "
        f"suppressed: [bold]{s.get('suppressed_count', 0)}[/bold]  "
        f"resolved: [bold]{s.get('resolved_count', 0)}[/bold]"
    )


@alerts.command("sla")
def alerts_sla():
    """List incidents that breached their SLA."""
    client = _client()
    try:
        data = client.get("/api/v1/alerts/sla-breached")
    except ApiError as exc:
        _fail(exc)

    if not data["incidents"]:
        console.print("[green]✔ No SLA breaches.[/green]")
        return
    table = Table(title=f"SLA breached ({data['count']})")
    table.add_column("ID", justify="right")
    table.add_column("Title", overflow="fold")
    table.add_column("Severity")
    table.add_column("Status")
    table.add_column("Age", justify="right")
    for inc in data["incidents"]:
        sev = inc["severity"]
        table.add_row(
            str(inc["id"]), inc["title"],
            f"[{_severity_style(sev)}]{sev}[/{_severity_style(sev)}]",
            inc["status"], _age(inc["created_at"]),
        )
    console.print(table)


@alerts.command("rules")
def alerts_rules():
    """Show active alert rules and their thresholds."""
    client = _client()
    try:
        data = client.get("/api/v1/alerts/rules")
    except ApiError as exc:
        _fail(exc)
    table = Table(title=f"Active rules ({data['count']})")
    table.add_column("Rule")
    table.add_column("Category")
    table.add_column("Warning ≥")
    table.add_column("Critical ≥")
    for rule in data["rules"]:
        table.add_row(
            rule["name"], rule["category"],
            str(rule.get("warning_threshold", "—")),
            str(rule.get("critical_threshold", rule.get("error_threshold", "—"))),
        )
    console.print(table)


# ============================================================
# HEALTH
# ============================================================

@cli.command()
def health():
    """Ping the API liveness endpoint (no auth needed)."""
    from cli.api_client import DEFAULT_BASE_URL, load_tokens
    data = load_tokens()
    base = (data or {}).get("base_url") or DEFAULT_BASE_URL
    client = ApiClient(base_url=base, token_data=data or {})
    try:
        result = client.get("/api/v1/health")
    except ApiError as exc:
        _fail(exc)
    console.print(
        f"[green]✔ {result['status']}[/green] — {result['service']} "
        f"v{result['version']} @ {base}"
    )


if __name__ == "__main__":
    cli()
