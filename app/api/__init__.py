"""
API package
===========

REST blueprints for the IT Monitor Pro API:

- health   -> liveness / readiness probes
- auth     -> register, login, refresh, me
- metrics  -> system metrics (CPU, RAM, disk, network)
- incidents-> incident management CRUD
- alerts   -> alert engine triggers, SLA breaches, rules

Each blueprint lives in its own module and is registered by the
application factory (see app/__init__.py).
"""
