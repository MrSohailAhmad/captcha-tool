"""SQLite storage for attempts, used verification tokens, and aggregate stats."""

import sqlite3
import threading
import time
from pathlib import Path

from app.config import get_settings

_lock = threading.Lock()


def _connect() -> sqlite3.Connection:
    path = Path(get_settings().database_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _lock, _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL,            -- 'solve' or 'verify'
                challenge_type TEXT,
                method TEXT,
                provider TEXT,
                outcome TEXT NOT NULL,         -- 'success' or 'failure'
                detail TEXT,
                confidence REAL,
                duration_ms REAL,
                cost_usd REAL DEFAULT 0,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS used_tokens (
                token_hash TEXT PRIMARY KEY,
                provider TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            """
        )


def record_attempt(
    kind: str,
    outcome: str,
    detail: str = "",
    challenge_type: str | None = None,
    method: str | None = None,
    provider: str | None = None,
    confidence: float | None = None,
    duration_ms: float | None = None,
    cost_usd: float = 0.0,
) -> None:
    with _lock, _connect() as conn:
        conn.execute(
            """INSERT INTO attempts (kind, challenge_type, method, provider, outcome, detail,
                                     confidence, duration_ms, cost_usd, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (kind, challenge_type, method, provider, outcome, detail,
             confidence, duration_ms, cost_usd, time.time()),
        )


def token_seen(token_hash: str) -> bool:
    with _lock, _connect() as conn:
        row = conn.execute("SELECT 1 FROM used_tokens WHERE token_hash = ?", (token_hash,)).fetchone()
        return row is not None


def mark_token_used(token_hash: str, provider: str) -> None:
    with _lock, _connect() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO used_tokens (token_hash, provider, created_at) VALUES (?, ?, ?)",
            (token_hash, provider, time.time()),
        )


def clear_used_tokens() -> None:
    """Forget previously verified tokens. Used before a demo form run, because the
    providers' test keys return a constant token that would otherwise look reused."""
    with _lock, _connect() as conn:
        conn.execute("DELETE FROM used_tokens")


def recent_attempts(limit: int = 25) -> list[dict]:
    with _lock, _connect() as conn:
        rows = conn.execute("SELECT * FROM attempts ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]


def aggregate() -> dict:
    with _lock, _connect() as conn:
        rows = [dict(r) for r in conn.execute("SELECT * FROM attempts").fetchall()]

    total = len(rows)
    success = sum(1 for r in rows if r["outcome"] == "success")
    durations = sorted(r["duration_ms"] for r in rows if r["duration_ms"] is not None)
    p95 = durations[min(len(durations) - 1, int(0.95 * len(durations)))] if durations else 0.0

    def group(field: str) -> dict:
        out: dict[str, dict] = {}
        for r in rows:
            key = r[field] or "n/a"
            g = out.setdefault(key, {"total": 0, "success": 0, "failure": 0})
            g["total"] += 1
            g["success" if r["outcome"] == "success" else "failure"] += 1
        return out

    return {
        "total": total,
        "success": success,
        "failure": total - success,
        "success_rate": round(success / total, 3) if total else 0.0,
        "avg_duration_ms": round(sum(durations) / len(durations), 1) if durations else 0.0,
        "p95_duration_ms": round(p95, 1),
        "total_cost_usd": round(sum(r["cost_usd"] or 0 for r in rows), 4),
        "by_challenge_type": group("challenge_type"),
        "by_method": group("method"),
        "by_provider": group("provider"),
    }
