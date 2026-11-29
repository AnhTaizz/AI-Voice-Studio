"""Additive versioned JSON extension to the existing workspace, preserving legacy records."""

import json
import sqlite3

from .resources import exclusive_lock, preflight


class QualityStore:
    def __init__(self, workspace):
        self.w = workspace
        with exclusive_lock(workspace.settings.assets / "locks/quality-extension.lock"):
            with workspace.connect() as db:
                exists = db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='studio_quality_state'"
                ).fetchone()
                if not exists:
                    preflight(workspace.settings, 4 * 1024**2)
                    with sqlite3.connect(str(workspace.path) + ".quality-v1.backup") as backup:
                        db.backup(backup)
                    db.execute(
                        "CREATE TABLE studio_quality_state(key TEXT PRIMARY KEY,payload TEXT NOT NULL)"
                    )
                    db.execute("INSERT INTO studio_quality_state VALUES(?,?)", ("schema", '{"version":1}'))
                else:
                    row = db.execute("SELECT payload FROM studio_quality_state WHERE key='schema'").fetchone()
                    if not row or json.loads(row[0]).get("version") != 1:
                        raise ValueError("Unknown quality extension schema; explicit migration required")

    def get(self, namespace, key):
        with self.w.connect() as db:
            row = db.execute(
                "SELECT payload FROM studio_quality_state WHERE key=?", (namespace + ":" + key,)
            ).fetchone()
        if not row:
            raise KeyError(key)
        return json.loads(row[0])

    def list(self, namespace):
        with self.w.connect() as db:
            return [
                json.loads(r[0])
                for r in db.execute(
                    "SELECT payload FROM studio_quality_state WHERE key LIKE ? ORDER BY rowid DESC",
                    (namespace + ":%",),
                )
            ]

    def put(self, namespace, key, payload):
        encoded = json.dumps(payload, ensure_ascii=False)
        if len(encoded.encode()) > 4 * 1024**2:
            raise ValueError("Quality record exceeds bounded storage")
        preflight(self.w.settings, len(encoded.encode()) * 2)
        with self.w.connect() as db:
            db.execute(
                "INSERT INTO studio_quality_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET payload=excluded.payload",
                (namespace + ":" + key, encoded),
            )
        return payload
