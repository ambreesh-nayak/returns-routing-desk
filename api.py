"""Loopback-only HTTP API and SQLite tier for synthetic evidence."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
import re
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from policy import FIELDS, INTRO, TITLE, InvalidEvidence, decide

LIMIT = 4096
MAX_ROWS = 500
DB = Path(os.environ.get("LAB_DB", "var/evidence.sqlite3"))
DATABASE_URL = os.getenv("LAB_DATABASE_URL")
TRUST_PROXY = os.getenv("LAB_TRUST_PROXY") == "1"
BIND = os.getenv("LAB_BIND_HOST", "127.0.0.1")
def connect():
    if DATABASE_URL:
        import psycopg
        return psycopg.connect(DATABASE_URL, connect_timeout=3)
    return sqlite3.connect(DB, timeout=3)

def initialize():
    if DATABASE_URL:
        return  # SQL migrations are applied separately by the owner.
    if BIND not in {"127.0.0.1","localhost"}:
        raise RuntimeError("Externally bound API instances require a shared PostgreSQL URL.")
    os.umask(0o077)
    DB.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(connect()) as db, db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("""CREATE TABLE IF NOT EXISTS evidence (
            id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT NOT NULL,
            inputs TEXT NOT NULL, outcome TEXT NOT NULL, explanation TEXT NOT NULL
        )""")

def is_db_error(exc):
    if DATABASE_URL:
        import psycopg
        return isinstance(exc, psycopg.Error)
    return isinstance(exc, sqlite3.Error)

class API(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send_json(self, status, data):
        blob = json.dumps(data, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(blob)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(blob)

    def allowed(self):
        if TRUST_PROXY:
            if self.path == "/health" or self.command == "GET" and self.headers.get("X-Lab-Web-Host"):
                return True
            try:
                origin = urlsplit(self.headers.get("Origin", ""))
                if origin.scheme in {"https","http"} and origin.netloc and origin.netloc == self.headers.get("X-Lab-Web-Host"):
                    return True
            except ValueError:
                pass
        elif self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}" and not self.headers.get("Origin"):
            return True
        self.send_json(403, {"error": "Only the installed same-origin web tier may reach this API."})
        return False

    def do_GET(self):
        if not self.allowed():
            return
        if self.path == "/health":
            try:
                with closing(connect()) as db, db:
                    db.execute("SELECT id FROM evidence LIMIT 1")
                self.send_json(200, {"ready": True})
            except Exception as exc:
                if not is_db_error(exc): raise
                self.send_json(503, {"ready": False})
        elif self.path == "/api/config":
            self.send_json(200, {"title": TITLE, "intro": INTRO, "fields": FIELDS})
        elif self.path == "/api/records":
            try:
                with closing(connect()) as db, db:
                    rows = db.execute("SELECT id,created,inputs,outcome,explanation FROM evidence ORDER BY id DESC LIMIT 50").fetchall()
                self.send_json(200, [{"id": r[0], "created": r[1], "inputs": json.loads(r[2]), "outcome": r[3], "explanation": r[4]} for r in rows])
            except Exception as exc:
                if not is_db_error(exc): raise
                self.send_json(503, {"error": "Evidence store unavailable."})
        else:
            self.send_json(404, {"error": "Unknown route."})

    def do_POST(self):
        self.close_connection = True
        if not self.allowed():
            return
        if self.path != "/api/records":
            self.send_json(404, {"error": "Unknown route."})
            return
        if self.headers.get("Transfer-Encoding") or len(self.headers.get_all("Content-Length", [])) != 1:
            self.send_json(400, {"error": "A single Content-Length is required."})
            return
        count = self.headers.get("Content-Length", "")
        if not re.fullmatch(r"[0-9]{1,10}", count) or int(count) < 1:
            self.send_json(400, {"error": "Invalid request size."})
            return
        if int(count) > LIMIT:
            self.send_json(413, {"error": "Request too large."})
            return
        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"error": "Send application/json."})
            return
        try:
            raw = self.rfile.read(int(count))
            record = json.loads(raw)
            if not isinstance(record, dict):
                raise InvalidEvidence("Expected an object.")
            if any(k not in {f["name"] for f in FIELDS} for k in record):
                raise InvalidEvidence("Unknown input field.")
            with closing(connect()) as db, db:
                if DATABASE_URL:
                    db.execute("SET LOCAL lock_timeout = '2s'")
                    db.execute("SELECT pg_advisory_xact_lock(525583120)")
                else:
                    db.execute("BEGIN IMMEDIATE")
                if db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0] >= MAX_ROWS:
                    self.send_json(409, {"error": "Lab evidence capacity reached."})
                    return
                history = [(json.loads(inputs), status) for inputs,status in db.execute("SELECT inputs,outcome FROM evidence ORDER BY id")]
                outcome, explanation = decide(record, history)
                now = datetime.now(timezone.utc).isoformat(timespec="seconds")
                sql = "INSERT INTO evidence(created,inputs,outcome,explanation) VALUES (?,?,?,?) RETURNING id"
                if DATABASE_URL:
                    sql = sql.replace("?", "%s")
                item = db.execute(sql, (now, json.dumps(record, allow_nan=False), outcome, explanation)).fetchone()[0]
            self.send_json(201, {"id": item, "outcome": outcome, "explanation": explanation})
        except (UnicodeError, ValueError) as exc:
            self.send_json(422, {"error": str(exc) if isinstance(exc, InvalidEvidence) else "Invalid evidence JSON."})
        except Exception as exc:
            if not is_db_error(exc): raise
            self.send_json(503, {"error": "Evidence store unavailable."})

    def setup(self):
        super().setup()
        self.connection.settimeout(5)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8081)
    args = parser.parse_args()
    initialize()
    ThreadingHTTPServer((BIND, args.port), API).serve_forever()
