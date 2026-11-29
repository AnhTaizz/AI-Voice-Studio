import json
import sqlite3
from dataclasses import asdict
from pathlib import Path

from .contracts import Capabilities, Model, Voice


class Registry:
    """One connection per operation; immutable revisions with explicit favorite updates."""

    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            if db.execute("PRAGMA user_version").fetchone()[0] not in (0, 1, 2, 3):
                raise ValueError("Unsupported database schema; back up and migrate explicitly")
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS models(id TEXT PRIMARY KEY, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS voices(id TEXT PRIMARY KEY, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS jobs(
                    id TEXT PRIMARY KEY, status TEXT NOT NULL, request TEXT NOT NULL,
                    result TEXT, error TEXT,
                    created_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')));
            """)
            db.execute("BEGIN IMMEDIATE")
            columns = {row[1] for row in db.execute("PRAGMA table_info(jobs)")}
            additions = {
                "attempts": "INTEGER NOT NULL DEFAULT 0",
                "max_attempts": "INTEGER NOT NULL DEFAULT 3",
                "owner": "TEXT",
                "claim_token": "TEXT",
                "identity": "TEXT",
                "cache_key": "TEXT",
            }
            for name, kind in additions.items():
                if name not in columns:
                    db.execute(f"ALTER TABLE jobs ADD COLUMN {name} {kind}")
            if "attempts" not in columns:
                db.execute("UPDATE jobs SET attempts=1 WHERE status != 'pending'")
            db.execute("""CREATE TABLE IF NOT EXISTS attempts(
                job_id TEXT NOT NULL, number INTEGER NOT NULL, token TEXT NOT NULL,
                status TEXT NOT NULL, error TEXT, started_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
                PRIMARY KEY(job_id,number))""")
            db.execute(
                "CREATE TABLE IF NOT EXISTS voice_discovery(id TEXT PRIMARY KEY, payload TEXT NOT NULL)"
            )
            db.execute("""CREATE TABLE IF NOT EXISTS voice_reviews(
                id TEXT PRIMARY KEY,voice_id TEXT NOT NULL,payload TEXT NOT NULL,
                created_at TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')))""")
            db.execute("CREATE INDEX IF NOT EXISTS reviews_voice ON voice_reviews(voice_id,created_at)")
            db.execute("""CREATE TABLE IF NOT EXISTS voice_previews(
                fingerprint TEXT PRIMARY KEY,voice_id TEXT NOT NULL,job_id TEXT NOT NULL)""")
            db.execute(
                "CREATE TABLE IF NOT EXISTS engine_validation(model_id TEXT PRIMARY KEY,payload TEXT NOT NULL)"
            )
            db.execute("PRAGMA user_version=3")

    def connect(self):
        return sqlite3.connect(self.path, timeout=30)

    def _insert(self, table, item):
        payload = json.dumps(asdict(item), ensure_ascii=False, sort_keys=True)
        with self.connect() as db:
            row = db.execute(f"SELECT payload FROM {table} WHERE id=?", (item.id,)).fetchone()
            if row and row[0] != payload:
                raise ValueError(f"Immutable registry record {item.id} already exists; use a new ID/version")
            db.execute(f"INSERT OR IGNORE INTO {table}(id,payload) VALUES(?,?)", (item.id, payload))

    def add_model(self, item: Model):
        self._insert("models", item)

    def add_voice(self, item: Voice):
        model = self.model(item.model_id)
        if model.revision != item.model_revision:
            raise ValueError("Voice must reference the registered model revision")
        # Favorite is mutable metadata; preserve it across idempotent initialization.
        try:
            old = self.voice(item.id)
        except KeyError:
            old = None
        if old:
            from dataclasses import replace

            item = replace(item, favorite=old.favorite)
        self._insert("voices", item)

    def _get(self, table, key):
        with self.connect() as db:
            row = db.execute(f"SELECT payload FROM {table} WHERE id=?", (key,)).fetchone()
        if row is None:
            raise KeyError(f"Unknown {table} ID: {key}")
        return json.loads(row[0])

    def model(self, key):
        data = self._get("models", key)
        cap = data.pop("capabilities")
        for field in ("languages", "devices", "audio_formats"):
            cap[field] = tuple(cap[field])
        return Model(**data, capabilities=Capabilities(**cap))

    def voice(self, key):
        return Voice(**self._get("voices", key))

    def voices(self, query="", favorites=False):
        with self.connect() as db:
            data = [
                Voice(**json.loads(row[0])) for row in db.execute("SELECT payload FROM voices ORDER BY id")
            ]
        return [
            v
            for v in data
            if query.casefold() in f"{v.name} {v.style} {v.language}".casefold()
            and (not favorites or v.favorite)
        ]

    def models(self):
        with self.connect() as db:
            keys = [row[0] for row in db.execute("SELECT id FROM models ORDER BY id")]
        return [self.model(key) for key in keys]

    def discovery(self, voice_id):
        with self.connect() as db:
            row = db.execute("SELECT payload FROM voice_discovery WHERE id=?", (voice_id,)).fetchone()
        return json.loads(row[0]) if row else {}

    def reviews(self, voice_id):
        self.voice(voice_id)
        with self.connect() as db:
            rows = db.execute(
                "SELECT id,payload,created_at FROM voice_reviews WHERE voice_id=? ORDER BY created_at DESC,rowid DESC",
                (voice_id,),
            ).fetchall()
        return [{"id": row[0], **json.loads(row[1]), "created_at": row[2]} for row in rows]

    def add_review(self, key, voice_id, payload):
        self.voice(voice_id)
        with self.connect() as db:
            db.execute(
                "INSERT INTO voice_reviews(id,voice_id,payload) VALUES(?,?,?)",
                (key, voice_id, json.dumps(payload, ensure_ascii=False)),
            )

    def preview(self, fingerprint):
        with self.connect() as db:
            row = db.execute(
                "SELECT job_id FROM voice_previews WHERE fingerprint=?", (fingerprint,)
            ).fetchone()
        return row[0] if row else None

    def record_preview(self, voice_id, fingerprint, job_id):
        with self.connect() as db:
            db.execute(
                "INSERT INTO voice_previews VALUES(?,?,?) ON CONFLICT(fingerprint) DO UPDATE SET job_id=excluded.job_id",
                (fingerprint, voice_id, job_id),
            )

    def engine_validation(self, model_id):
        with self.connect() as db:
            row = db.execute("SELECT payload FROM engine_validation WHERE model_id=?", (model_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def record_engine_validation(self, model_id, payload):
        with self.connect() as db:
            db.execute(
                "INSERT INTO engine_validation VALUES(?,?) ON CONFLICT(model_id) DO UPDATE SET payload=excluded.payload",
                (model_id, json.dumps(payload, ensure_ascii=False)),
            )

    def set_favorite(self, key, favorite: bool):
        data = asdict(self.voice(key))
        data["favorite"] = bool(favorite)
        with self.connect() as db:
            db.execute(
                "UPDATE voices SET payload=? WHERE id=?",
                (json.dumps(data, ensure_ascii=False, sort_keys=True), key),
            )

    def create_job(self, key, request, *, identity=None, cache_key=None, max_attempts=3):
        if not 1 <= max_attempts <= 3:
            raise ValueError("max_attempts must be 1..3 (no automatic retries)")
        payload = asdict(request)
        if payload.get("execution") is None:
            payload.pop("execution", None)  # Keep legacy local readers compatible.
        with self.connect() as db:
            db.execute(
                "INSERT INTO jobs(id,status,request,identity,cache_key,max_attempts) VALUES(?, 'pending', ?,?,?,?)",
                (
                    key,
                    json.dumps(payload, ensure_ascii=False),
                    json.dumps(identity),
                    cache_key,
                    max_attempts,
                ),
            )

    def job(self, key):
        with self.connect() as db:
            cursor = db.execute("SELECT * FROM jobs WHERE id=?", (key,))
            row = cursor.fetchone()
            if row is None:
                raise KeyError(f"Unknown job: {key}")
            data = dict(zip((c[0] for c in cursor.description), row))
        for field in ("request", "result", "owner", "identity"):
            data[field] = json.loads(data[field]) if data[field] else None
        return data

    def jobs(self):
        with self.connect() as db:
            keys = [row[0] for row in db.execute("SELECT id FROM jobs ORDER BY created_at,id")]
        return [self.job(key) for key in keys]

    def claim_job(self, key, owner, token):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            status, count, limit = db.execute(
                "SELECT status,attempts,max_attempts FROM jobs WHERE id=?", (key,)
            ).fetchone()
            if status not in ("pending", "failed", "interrupted"):
                raise RuntimeError(f"Job cannot run from {status}")
            if count >= limit:
                raise RuntimeError(f"Retry limit exhausted ({limit} total attempts); human review required")
            number = count + 1
            db.execute(
                "UPDATE jobs SET status='running',attempts=?,owner=?,claim_token=?,error=NULL WHERE id=?",
                (number, json.dumps(owner), token, key),
            )
            db.execute(
                "INSERT INTO attempts(job_id,number,token,status) VALUES(?,?,?,'running')",
                (key, number, token),
            )
        return number

    def bind_job_identity(self, key, identity, cache_key):
        with self.connect() as db:
            db.execute(
                "UPDATE jobs SET identity=?,cache_key=? WHERE id=? AND cache_key IS NULL",
                (json.dumps(identity), cache_key, key),
            )
            if db.execute("SELECT cache_key FROM jobs WHERE id=?", (key,)).fetchone()[0] != cache_key:
                raise ValueError("Pinned job identity changed")

    def finish_job(self, key, token, *, result=None, error=None):
        status = "succeeded" if result is not None else "failed"
        with self.connect() as db:
            changed = db.execute(
                """UPDATE jobs SET status=?,result=?,error=?,owner=NULL,claim_token=NULL
                WHERE id=? AND status='running' AND claim_token=?""",
                (status, json.dumps(result), error, key, token),
            ).rowcount
            if changed != 1:
                raise RuntimeError("Job claim was lost; refusing duplicate completion")
            db.execute(
                "UPDATE attempts SET status=?,error=? WHERE job_id=? AND token=?", (status, error, key, token)
            )

    def interrupt_job(self, key, reason):
        with self.connect() as db:
            db.execute(
                "UPDATE jobs SET status='interrupted',error=?,owner=NULL,claim_token=NULL WHERE id=?",
                (reason, key),
            )
            db.execute(
                "UPDATE attempts SET status='interrupted',error=? WHERE job_id=? AND status='running'",
                (reason, key),
            )

    def reconcile_success(self, key, result):
        with self.connect() as db:
            db.execute(
                "UPDATE jobs SET status='succeeded',result=?,error=NULL,owner=NULL,claim_token=NULL WHERE id=?",
                (json.dumps(result), key),
            )
            db.execute(
                "UPDATE attempts SET status='succeeded',error=NULL WHERE job_id=? AND number=(SELECT attempts FROM jobs WHERE id=?)",
                (key, key),
            )

    def record_discovery(self, voice_id, payload):
        self.voice(voice_id)
        with self.connect() as db:
            db.execute(
                "INSERT INTO voice_discovery(id,payload) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
                (voice_id, json.dumps(payload, ensure_ascii=False)),
            )

    def transition(self, key, before, after, *, result=None, error=None):
        allowed = {("pending", "running"), ("running", "succeeded"), ("running", "failed")}
        if (before, after) not in allowed:
            raise ValueError("Illegal job transition")
        with self.connect() as db:
            updated = db.execute(
                "UPDATE jobs SET status=?,result=?,error=? WHERE id=? AND status=?",
                (after, json.dumps(result, ensure_ascii=False), error, key, before),
            ).rowcount
            if updated != 1:
                raise ValueError("Job transition conflict")
