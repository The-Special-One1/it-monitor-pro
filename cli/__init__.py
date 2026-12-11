"""
IT Monitor Pro — Technician CLI
================================

Command-line tool for IT support technicians to interact with the
REST API without a browser.

Usage:
    python -m cli --help
    python -m cli login
    python -m cli metrics
    python -m cli incidents list --status OPEN
    python -m cli alerts run

Authentication:
    `login` stores the JWT access token in ~/.it-monitor-pro/token.json
    (chmod 600). All other commands read it automatically and refresh
    it when expired (using the stored refresh token).
"""

__version__ = "0.1.0"
