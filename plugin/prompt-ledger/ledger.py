"""Local-only ledger. No Hermes imports, transcript reads, or network access."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sqlite3
from datetime import datetime, timezone

SCHEMA = """CREATE TABLE IF NOT EXISTS turns (
 id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, turn_id TEXT NOT NULL,
 captured_at TEXT NOT NULL, prompt TEXT NOT NULL, metadata TEXT NOT NULL,
 UNIQUE(session_id, turn_id))"""


def sanitize(text: str) -> str:
    """Best effort only; never a guarantee that arbitrary secrets are detected."""
    text = re.sub(r"-----BEGIN [^-]*PRIVATE KEY-----[\s\S]*?-----END [^-]*PRIVATE KEY-----", "[REDACTED PRIVATE KEY]", text)
    text = re.sub(r"(?i)\b(?:sk-[a-z0-9_-]{12,}|gh[pousr]_[a-z0-9_]{12,}|github_pat_[a-z0-9_]{12,}|AKIA[A-Z0-9]{16})\b", "[REDACTED TOKEN]", text)
    text = re.sub(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]+=*", "Bearer [REDACTED]", text)
    text = re.sub(r"(?i)(\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|password|passwd|secret|authorization)\b\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)", r"\1[REDACTED]", text)
    return text


def user_text(value) -> str | None:
    if isinstance(value, str):
        return value if value.strip() else None
    if isinstance(value, list):
        # Only explicit text blocks; never serialize arbitrary objects or media.
        parts = [p['text'] for p in value if isinstance(p, dict)
                 and p.get('type') in ('text', 'input_text') and isinstance(p.get('text'), str)]
        text = '\n'.join(parts)
        return text if text.strip() else None
    return None


def _check_path(path: Path) -> None:
    for component in (path, *path.parents):
        if component.is_symlink():
            raise ValueError('Symlinked ledger paths are not supported')
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError('Ledger must be a regular, unlinked file')


def connect(path: Path, *, write: bool = False):
    path = Path(path).absolute()
    _check_path(path)
    if write:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(path.parent, 0o700)
        fd = os.open(path, os.O_CREAT | os.O_RDWR | getattr(os, 'O_NOFOLLOW', 0), 0o600)
        os.fchmod(fd, 0o600)
        os.close(fd)
        db = sqlite3.connect(str(path), timeout=5)
        # DELETE journals stay within the private directory; no persistent WAL sidecars.
        db.execute('PRAGMA journal_mode=DELETE')
        db.execute(SCHEMA)
        db.commit()
    else:
        db = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=5)
    db.row_factory = sqlite3.Row
    return db


def append(path: Path, *, session_id: str, turn_id: str, prompt: str, metadata: dict) -> bool:
    if not session_id or not turn_id or not prompt.strip():
        return False
    captured = datetime.now(timezone.utc).isoformat(timespec='microseconds')
    db = connect(path, write=True)
    try:
        with db:
            cur = db.execute('INSERT OR IGNORE INTO turns(session_id,turn_id,captured_at,prompt,metadata) VALUES (?,?,?,?,?)',
                             (session_id, turn_id, captured, prompt, json.dumps(metadata, ensure_ascii=False)))
            return cur.rowcount == 1
    finally:
        db.close()


def search(path: Path, query: str = '', *, session: str | None = None,
           model: str | None = None, project: str | None = None,
           since: str | None = None, limit: int = 20) -> list[dict]:
    if not 1 <= limit <= 1000:
        raise ValueError('limit must be between 1 and 1000')
    if since:
        dt = datetime.fromisoformat(since.replace('Z', '+00:00'))
        if dt.tzinfo is None:
            raise ValueError('since needs a timezone')
        since = dt.astimezone(timezone.utc).isoformat(timespec='microseconds')
    if not Path(path).exists():
        return []
    clauses, args = ['instr(lower(prompt), lower(?)) > 0'], [query]
    for key, value in [('session_id', session), ("json_extract(metadata, '$.model.value')", model),
                       ("json_extract(metadata, '$.project.value')", project), ('captured_at', since)]:
        if value is not None:
            clauses.append(key + (' >= ?' if key == 'captured_at' else ' = ?'))
            args.append(value)
    db = connect(path)
    try:
        rows = db.execute('SELECT * FROM turns WHERE ' + ' AND '.join(clauses) + ' ORDER BY id DESC LIMIT ?', args + [limit]).fetchall()
        return [{**dict(row), 'metadata': json.loads(row['metadata'])} for row in rows]
    finally:
        db.close()
