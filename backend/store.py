"""Deployment store: requests, status, approvals and audit trail (DBA owns this file).

SQLite for now. The rest of the code only uses the functions below, so it can be
swapped for another database later.
"""
import json
import sqlite3
from datetime import datetime

from config import DB_PATH

JSON_FIELDS = ("config_changes", "dependencies", "test_results", "readiness", "validation")
# Columns added after the first version; added automatically to older databases.
EXTRA_COLUMNS = {
    "deployments": ["deployment_summary TEXT", "readiness TEXT", "validation TEXT",
                    "component_type TEXT"],
    "events": ["detail TEXT"],
}


def _conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _now():
    return datetime.now().isoformat(timespec="seconds")


def init_db(reset=False):
    with _conn() as c:
        if reset:
            c.execute("DROP TABLE IF EXISTS deployments")
            c.execute("DROP TABLE IF EXISTS events")
        c.execute("""CREATE TABLE IF NOT EXISTS deployments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            app TEXT, version TEXT, from_env TEXT, to_env TEXT,
            config_changes TEXT, dependencies TEXT, test_results TEXT,
            status TEXT, risk_level TEXT, risk_summary TEXT,
            approver TEXT, approval_comment TEXT, report_path TEXT,
            created_at TEXT, updated_at TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            deployment_id INTEGER, ts TEXT, status TEXT, message TEXT, actor TEXT)""")
        for table, cols in EXTRA_COLUMNS.items():
            existing = {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}
            for col in cols:
                if col.split()[0] not in existing:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {col}")


def _row(r):
    if r is None:
        return None
    d = dict(r)
    for f in JSON_FIELDS:
        d[f] = json.loads(d[f]) if d.get(f) else None
    return d


def create_request(app, version, from_env, to_env, config_changes=None,
                   dependencies=None, test_results=None, component_type=None):
    now = _now()
    with _conn() as c:
        cur = c.execute(
            """INSERT INTO deployments (app, version, from_env, to_env, config_changes,
               dependencies, test_results, status, created_at, updated_at, component_type)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (app, version, from_env, to_env, json.dumps(config_changes or []),
             json.dumps(dependencies or []), json.dumps(test_results or {}),
             "REQUESTED", now, now, component_type))
        dep_id = cur.lastrowid
    add_event(dep_id, "REQUESTED", "Deployment requested", "Requester")
    return dep_id


def get(dep_id):
    with _conn() as c:
        return _row(c.execute("SELECT * FROM deployments WHERE id=?", (dep_id,)).fetchone())


def list_all():
    with _conn() as c:
        rows = c.execute("SELECT * FROM deployments ORDER BY id DESC").fetchall()
    return [_row(r) for r in rows]


def update(dep_id, **fields):
    for f in JSON_FIELDS:
        if f in fields:
            fields[f] = json.dumps(fields[f])
    fields["updated_at"] = _now()
    cols = ", ".join(f"{k}=?" for k in fields)
    with _conn() as c:
        c.execute(f"UPDATE deployments SET {cols} WHERE id=?", (*fields.values(), dep_id))


def add_event(dep_id, status, message, actor="system", detail=None):
    with _conn() as c:
        c.execute("INSERT INTO events (deployment_id, ts, status, message, actor, detail) "
                  "VALUES (?,?,?,?,?,?)",
                  (dep_id, _now(), status, message, actor,
                   json.dumps(detail) if detail is not None else None))


def get_events(dep_id):
    with _conn() as c:
        rows = c.execute("SELECT * FROM events WHERE deployment_id=? ORDER BY id", (dep_id,)).fetchall()
    events = []
    for r in rows:
        e = dict(r)
        e["detail"] = json.loads(e["detail"]) if e.get("detail") else None
        events.append(e)
    return events


def set_status(dep_id, status, message, actor="system", detail=None, **fields):
    update(dep_id, status=status, **fields)
    add_event(dep_id, status, message, actor, detail)
