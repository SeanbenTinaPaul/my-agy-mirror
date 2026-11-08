#!/usr/bin/env python3
"""Antigravity Harness² Memory, Context-Mode FTS5 Engine, Ephemeral Hook, and Validator.

Designed for near-zero token overhead and zero background daemons/ports:
- `hook-pre` (PreInvocation): runs ONLY on invocationNum == 1, deduplicates per
  conversationId, and injects at most 2 matched lessons (<=320 chars / ~80 tokens)
  as a transient `ephemeralMessage` that auto-drops after the turn.
- `hook-post` (PostToolUse): 0 prompt tokens; logs tool errors to `friction.jsonl`,
  records a deterministic session state journal in `context.db` for post-`/compact`
  recovery (`ctx-resume`), and auto-indexes spilled `.system_generated/steps/*/output.txt`
  files (>4 KB) into SQLite FTS5 (`porter` + `trigram` with Reciprocal Rank Fusion).
- `recall` / `record` / `digest` / `validate`: CLI commands for `/harness2`.
- `ctx-index` / `ctx-search` / `ctx-exec` / `ctx-resume` / `ctx-stats` / `ctx-purge`:
  Serverless local Context-Mode (Option A) primitives backed by `E:\\harness2\\library\\context.db`.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import ipaddress
import json
import os
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

HARNESS2_ROOT = Path(r"E:\harness2") if Path(r"E:\harness2").is_dir() else Path(__file__).resolve().parent
if str(HARNESS2_ROOT) not in sys.path:
    sys.path.insert(0, str(HARNESS2_ROOT))

LIBRARY_DIR = HARNESS2_ROOT / "library"
INDEX_JSON = LIBRARY_DIR / "index.json"
INDEX_MD = LIBRARY_DIR / "INDEX.md"
FRICTION_JSONL = LIBRARY_DIR / "friction.jsonl"
SEEN_JSON = LIBRARY_DIR / "seen_sessions.json"
SCRIPTS_DIR = LIBRARY_DIR / "scripts"
CONTEXT_DB = LIBRARY_DIR / "context.db"

MAX_EPHEMERAL_CHARS = 320  # ~80 tokens hard cap
MAX_MATCHES = 2
MAX_FRICTION_LINES = 200
MAX_SEEN_CONVERSATIONS = 100

# Context-Mode (Option A) constants
MAX_CHUNK_BYTES = 4096
SNIPPET_MAX_BYTES = 800
STATE_BUDGET_BYTES = 2048
OUTPUT_CAP_BYTES = 2048
SPILL_AUTO_INDEX_MIN_BYTES = 4096
MAX_JOURNAL_ROWS = 500
MAX_SOURCES = 120
RRF_K = 60

_CONF_RANK = {"low": 1, "medium": 2, "high": 3}
_RANK_CONF = {1: "low", 2: "medium", 3: "high"}
_WORD_RE = re.compile(r"[a-z0-9_.\-]{2,}")


def _now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _tokens(text: str) -> set[str]:
    return set(_WORD_RE.findall((text or "").lower()))


def load_index(lib_dir: Path = LIBRARY_DIR) -> dict:
    p = lib_dir / "index.json"
    if not p.is_file():
        return {"version": 1, "entries": []}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("entries"), list):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"version": 1, "entries": []}


def save_index(data: dict, lib_dir: Path = LIBRARY_DIR) -> None:
    lib_dir.mkdir(parents=True, exist_ok=True)
    (lib_dir / "index.json").write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = [
        "# Harness² Persistent Experience Library (`E:\\harness2\\library`)",
        "",
        "| ID | Dim | Domain | Confidence | Hits | Cues | Lesson |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for e in data.get("entries", []):
        cues = ", ".join(e.get("cues", [])[:5])
        lesson = str(e.get("lesson", "")).replace("|", "\\|")
        if e.get("script"):
            lesson += f" (`{e['script']}`)"
        lines.append(
            f"| `{e.get('id')}` | {e.get('dim', 'INV')} | {e.get('domain', 'general')} "
            f"| {e.get('confidence', 'high')} | {e.get('hits', 1)} | {cues} | {lesson} |"
        )
    (lib_dir / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def match_entries(
    query: str,
    *,
    domain: str = "",
    exclude_ids: set[str] | None = None,
    top_k: int = MAX_MATCHES,
    lib_dir: Path = LIBRARY_DIR,
) -> list[dict]:
    q_toks = _tokens(query)
    q_low = (query or "").lower()
    if not q_toks:
        return []
    exclude = exclude_ids or set()
    scored: list[tuple[float, dict]] = []
    for e in load_index(lib_dir).get("entries", []):
        eid = e.get("id", "")
        if eid in exclude:
            continue
        cues = [str(c).lower() for c in e.get("cues", [])]
        cue_hits = sum(1 for c in cues if c in q_toks or (len(c) >= 4 and c in q_low))
        if cue_hits == 0:
            continue
        conf_w = _CONF_RANK.get(e.get("confidence", "medium"), 2) * 0.25
        dom_w = 0.5 if (domain and e.get("domain") == domain) else 0.0
        hit_w = min(int(e.get("hits", 1)), 10) * 0.05
        score = cue_hits + conf_w + dom_w + hit_w
        scored.append((score, e))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [e for _, e in scored[:top_k]]


def _tail_last_user_input(transcript_path: str | Path) -> str:
    """Read only the last ~32 KB of transcript.jsonl to extract the latest USER_INPUT fast."""
    p = Path(transcript_path)
    if not p.is_file():
        return ""
    try:
        size = p.stat().st_size
        with p.open("rb") as f:
            if size > 32768:
                f.seek(size - 32768)
            raw = f.read().decode("utf-8", errors="replace")
    except OSError:
        return ""
    for ln in reversed(raw.splitlines()):
        ln = ln.strip()
        if not ln.startswith("{") or '"USER_INPUT"' not in ln:
            continue
        try:
            obj = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("type") == "USER_INPUT":
            return str(obj.get("content") or "")
    return ""


def _load_seen(lib_dir: Path = LIBRARY_DIR) -> dict[str, list[str]]:
    p = lib_dir / "seen_sessions.json"
    if not p.is_file():
        return {}
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_seen(seen: dict[str, list[str]], lib_dir: Path = LIBRARY_DIR) -> None:
    lib_dir.mkdir(parents=True, exist_ok=True)
    if len(seen) > MAX_SEEN_CONVERSATIONS:
        keys = list(seen.keys())[-MAX_SEEN_CONVERSATIONS:]
        seen = {k: seen[k] for k in keys}
    try:
        (lib_dir / "seen_sessions.json").write_text(json.dumps(seen), encoding="utf-8")
    except OSError:
        pass


def handle_hook_pre(payload: dict, *, lib_dir: Path = LIBRARY_DIR) -> dict:
    """Throttled PreInvocation hook:
    1. Only runs on invocationNum == 1 (first model call of a turn).
    2. Never injects the same lesson twice in a conversationId.
    3. Hard caps output at MAX_EPHEMERAL_CHARS (~80 tokens).
    """
    if int(payload.get("invocationNum", 1)) != 1:
        return {}
    conv_id = str(payload.get("conversationId") or "default")
    t_path = payload.get("transcriptPath") or ""
    ws_paths = " ".join(str(x) for x in (payload.get("workspacePaths") or []))
    user_text = _tail_last_user_input(t_path) if t_path else ""
    query = f"{user_text} {ws_paths}".strip()
    if not query:
        return {}

    seen = _load_seen(lib_dir)
    already = set(seen.get(conv_id, []))
    hits = match_entries(query, exclude_ids=already, top_k=MAX_MATCHES, lib_dir=lib_dir)
    if not hits:
        return {}

    bullets: list[str] = []
    used_ids: list[str] = []
    header = "[Harness² Recall]"
    cur_len = len(header)
    for h in hits:
        item = f"• {h['lesson']}"
        if h.get("script"):
            item += f" (script: {h['script']})"
        if cur_len + len(item) + 1 > MAX_EPHEMERAL_CHARS:
            remain = MAX_EPHEMERAL_CHARS - cur_len - 4
            if remain > 30:
                bullets.append(item[:remain] + "...")
                used_ids.append(h["id"])
            break
        bullets.append(item)
        used_ids.append(h["id"])
        cur_len += len(item) + 1

    if not bullets:
        return {}

    seen[conv_id] = list(already | set(used_ids))
    _save_seen(seen, lib_dir)
    msg = header + " " + " ".join(bullets)
    return {"injectSteps": [{"ephemeralMessage": msg}]}


def _connect_db(lib_dir: Path = LIBRARY_DIR) -> tuple[sqlite3.Connection, bool]:
    """Open (and initialize if needed) the serverless SQLite FTS5 context database."""
    lib_dir.mkdir(parents=True, exist_ok=True)
    db_path = lib_dir / "context.db"
    con = sqlite3.connect(str(db_path), timeout=5.0)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute("PRAGMA busy_timeout=5000")
    con.execute("PRAGMA foreign_keys=ON")
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS sources (
            source_id INTEGER PRIMARY KEY AUTOINCREMENT,
            conv_id TEXT NOT NULL DEFAULT '',
            label TEXT NOT NULL,
            path TEXT NOT NULL DEFAULT '',
            byte_size INTEGER NOT NULL DEFAULT 0,
            sha256 TEXT NOT NULL,
            chunk_count INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """
    )
    con.execute("CREATE INDEX IF NOT EXISTS idx_sources_sha ON sources(sha256)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_sources_conv ON sources(conv_id)")
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS chunks (
            chunk_id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id INTEGER NOT NULL REFERENCES sources(source_id) ON DELETE CASCADE,
            seq INTEGER NOT NULL,
            heading TEXT NOT NULL DEFAULT '',
            content TEXT NOT NULL
        )
        """
    )
    con.execute("CREATE INDEX IF NOT EXISTS idx_chunks_source ON chunks(source_id)")
    con.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS chunks_porter
        USING fts5(heading, content, tokenize='porter unicode61')
        """
    )
    has_trigram = True
    try:
        con.execute(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS chunks_trigram
            USING fts5(heading, content, tokenize='trigram')
            """
        )
    except sqlite3.OperationalError:
        has_trigram = False

    con.execute(
        """
        CREATE TABLE IF NOT EXISTS journal (
            seq INTEGER PRIMARY KEY AUTOINCREMENT,
            conv_id TEXT NOT NULL,
            step_idx INTEGER NOT NULL DEFAULT 0,
            kind TEXT NOT NULL,
            summary TEXT NOT NULL,
            detail TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        )
        """
    )
    con.execute("CREATE INDEX IF NOT EXISTS idx_journal_conv ON journal(conv_id, seq)")
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS stats (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            raw_bytes INTEGER NOT NULL DEFAULT 0,
            returned_bytes INTEGER NOT NULL DEFAULT 0,
            calls INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    con.execute("INSERT OR IGNORE INTO stats(id, raw_bytes, returned_bytes, calls) VALUES (1, 0, 0, 0)")
    return con, has_trigram


def _record_stats(con: sqlite3.Connection, raw_bytes: int, returned_bytes: int) -> None:
    con.execute(
        "UPDATE stats SET raw_bytes = raw_bytes + ?, returned_bytes = returned_bytes + ?, calls = calls + 1 WHERE id = 1",
        (max(0, int(raw_bytes)), max(0, int(returned_bytes))),
    )


def _delete_source(con: sqlite3.Connection, source_id: int, has_trigram: bool) -> None:
    chunk_ids = [
        r[0] for r in con.execute("SELECT chunk_id FROM chunks WHERE source_id = ?", (source_id,)).fetchall()
    ]
    if chunk_ids:
        placeholders = ",".join("?" for _ in chunk_ids)
        con.execute(f"DELETE FROM chunks_porter WHERE rowid IN ({placeholders})", chunk_ids)
        if has_trigram:
            con.execute(f"DELETE FROM chunks_trigram WHERE rowid IN ({placeholders})", chunk_ids)
    con.execute("DELETE FROM chunks WHERE source_id = ?", (source_id,))
    con.execute("DELETE FROM sources WHERE source_id = ?", (source_id,))


def chunk_text(text: str, max_bytes: int = MAX_CHUNK_BYTES) -> list[tuple[str, str]]:
    """Split text into (heading, chunk_body) pairs of at most `max_bytes` UTF-8 bytes,
    keeping Markdown heading sections and fenced code blocks together when they fit.
    """
    if not text:
        return []
    lines = text.splitlines(keepends=True)
    chunks: list[tuple[str, str]] = []
    cur_heading = "root"
    buf: list[str] = []
    buf_bytes = 0
    in_fence = False

    def flush() -> None:
        nonlocal buf, buf_bytes
        if not buf:
            return
        body = "".join(buf).strip()
        if body:
            chunks.append((cur_heading, body))
        buf = []
        buf_bytes = 0

    for ln in lines:
        stripped = ln.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
        elif not in_fence and stripped.startswith("#"):
            flush()
            cur_heading = stripped.lstrip("#").strip()[:120] or cur_heading

        ln_bytes = len(ln.encode("utf-8", errors="replace"))
        if ln_bytes > max_bytes:
            flush()
            raw_b = ln.encode("utf-8", errors="replace")
            for i in range(0, len(raw_b), max_bytes):
                piece = raw_b[i : i + max_bytes].decode("utf-8", errors="ignore").strip()
                if piece:
                    chunks.append((cur_heading, piece))
            continue

        if buf_bytes + ln_bytes > max_bytes and buf:
            flush()
        buf.append(ln)
        buf_bytes += ln_bytes

    flush()
    return chunks


def ctx_index_text(
    text: str,
    *,
    label: str,
    path: str = "",
    conv_id: str = "",
    lib_dir: Path = LIBRARY_DIR,
) -> dict:
    """Index text into SQLite FTS5 (`chunks_porter` + `chunks_trigram`), deduplicating by sha256."""
    raw_bytes = len((text or "").encode("utf-8", errors="replace"))
    sha = hashlib.sha256((text or "").encode("utf-8", errors="replace")).hexdigest()
    con, has_trigram = _connect_db(lib_dir)
    try:
        with con:
            existing = con.execute(
                "SELECT source_id, label, byte_size, chunk_count FROM sources WHERE sha256 = ?",
                (sha,),
            ).fetchone()
            if existing is not None:
                sid = int(existing["source_id"])
                if conv_id:
                    con.execute("UPDATE sources SET conv_id = ? WHERE source_id = ?", (conv_id, sid))
                return {
                    "source_id": f"s{sid}",
                    "label": existing["label"],
                    "byte_size": int(existing["byte_size"]),
                    "chunks": int(existing["chunk_count"]),
                    "deduplicated": True,
                }

            pairs = chunk_text(text, max_bytes=MAX_CHUNK_BYTES)
            cur = con.execute(
                """
                INSERT INTO sources(conv_id, label, path, byte_size, sha256, chunk_count, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (conv_id, label, path, raw_bytes, sha, len(pairs), _now_iso()),
            )
            sid = int(cur.lastrowid)
            for seq, (heading, body) in enumerate(pairs, start=1):
                c_cur = con.execute(
                    "INSERT INTO chunks(source_id, seq, heading, content) VALUES (?, ?, ?, ?)",
                    (sid, seq, heading, body),
                )
                cid = int(c_cur.lastrowid)
                con.execute(
                    "INSERT INTO chunks_porter(rowid, heading, content) VALUES (?, ?, ?)",
                    (cid, heading, body),
                )
                if has_trigram:
                    con.execute(
                        "INSERT INTO chunks_trigram(rowid, heading, content) VALUES (?, ?, ?)",
                        (cid, heading, body),
                    )

            # Enforce rolling cap on indexed sources
            old_rows = con.execute(
                "SELECT source_id FROM sources ORDER BY source_id DESC LIMIT -1 OFFSET ?",
                (MAX_SOURCES,),
            ).fetchall()
            for r in old_rows:
                _delete_source(con, int(r["source_id"]), has_trigram)

            msg = f"Indexed {label}: {len(pairs)} chunk(s), {raw_bytes} B -> s{sid}"
            _record_stats(con, raw_bytes, len(msg.encode("utf-8")))
            return {
                "source_id": f"s{sid}",
                "label": label,
                "byte_size": raw_bytes,
                "chunks": len(pairs),
                "deduplicated": False,
            }
    finally:
        con.close()


def _safe_fetch_url(url: str, timeout: int = 15) -> str:
    """Fetch URL text while blocking loopback, private, and link-local addresses."""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError(f"Unsupported URL: {url}")
    for info in socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80)):
        ip_str = info[4][0]
        ip_obj = ipaddress.ip_address(ip_str)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
            raise ValueError(f"Refusing private/local address {ip_str} for {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "Harness2-ContextMode/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def ctx_index_source(
    target: str,
    *,
    label: str = "",
    conv_id: str = "",
    lib_dir: Path = LIBRARY_DIR,
) -> dict:
    """Index a local file path or HTTP(S) URL into context.db."""
    if target.startswith(("http://", "https://")):
        text = _safe_fetch_url(target)
        lbl = label or urllib.parse.urlparse(target).path.strip("/") or target
        return ctx_index_text(text, label=lbl[:120], path=target, conv_id=conv_id, lib_dir=lib_dir)
    p = Path(target)
    if not p.is_file():
        raise FileNotFoundError(f"File not found: {target}")
    text = p.read_text(encoding="utf-8", errors="replace")
    lbl = label or p.name
    return ctx_index_text(text, label=lbl, path=str(p.resolve()), conv_id=conv_id, lib_dir=lib_dir)


def _fts_porter_expr(query: str) -> str:
    toks = [re.sub(r'[^a-z0-9_]', '', t) for t in _tokens(query)]
    toks = [t for t in toks if len(t) >= 2]
    if not toks:
        return ""
    return " OR ".join(f'"{t}"' for t in toks[:12])


def _fts_trigram_expr(query: str) -> str:
    parts = [p.replace('"', "") for p in re.findall(r"[A-Za-z0-9_.\-/]{3,}", query)]
    if not parts:
        return ""
    return " OR ".join(f'"{p}"' for p in parts[:8])


def ctx_search(
    queries: list[str],
    *,
    conv_id: str = "",
    source_filter: str = "",
    top_k: int = 5,
    lib_dir: Path = LIBRARY_DIR,
) -> dict:
    """Search `chunks_porter` and `chunks_trigram` via BM25 and fuse via Reciprocal Rank Fusion."""
    con, has_trigram = _connect_db(lib_dir)
    try:
        results_by_query: dict[str, list[dict]] = {}
        for q in queries:
            q = (q or "").strip()
            if not q:
                continue
            rrf_scores: dict[int, float] = {}

            p_expr = _fts_porter_expr(q)
            if p_expr:
                try:
                    p_rows = con.execute(
                        "SELECT rowid FROM chunks_porter WHERE chunks_porter MATCH ? ORDER BY bm25(chunks_porter) LIMIT 30",
                        (p_expr,),
                    ).fetchall()
                    for rank, r in enumerate(p_rows, start=1):
                        cid = int(r[0])
                        rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (RRF_K + rank)
                except sqlite3.OperationalError:
                    pass

            if has_trigram:
                t_expr = _fts_trigram_expr(q)
                if t_expr:
                    try:
                        t_rows = con.execute(
                            "SELECT rowid FROM chunks_trigram WHERE chunks_trigram MATCH ? ORDER BY bm25(chunks_trigram) LIMIT 30",
                            (t_expr,),
                        ).fetchall()
                        for rank, r in enumerate(t_rows, start=1):
                            cid = int(r[0])
                            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + 1.0 / (RRF_K + rank)
                    except sqlite3.OperationalError:
                        pass

            # Fallback LIKE substring check if FTS returned nothing
            if not rrf_scores:
                like_rows = con.execute(
                    "SELECT chunk_id FROM chunks WHERE content LIKE ? LIMIT 15",
                    (f"%{q[:64]}%",),
                ).fetchall()
                for rank, r in enumerate(like_rows, start=1):
                    rrf_scores[int(r[0])] = 1.0 / (RRF_K + rank)

            if not rrf_scores:
                results_by_query[q] = []
                continue

            ranked_ids = sorted(rrf_scores.keys(), key=lambda k: rrf_scores[k], reverse=True)
            placeholders = ",".join("?" for _ in ranked_ids)
            rows = con.execute(
                f"""
                SELECT c.chunk_id, c.source_id, c.seq, c.heading, c.content,
                       s.label, s.conv_id, s.byte_size
                FROM chunks c
                JOIN sources s ON s.source_id = c.source_id
                WHERE c.chunk_id IN ({placeholders})
                """,
                ranked_ids,
            ).fetchall()
            row_map = {int(r["chunk_id"]): r for r in rows}

            hits: list[dict] = []
            for cid in ranked_ids:
                r = row_map.get(cid)
                if r is None:
                    continue
                if conv_id and r["conv_id"] and r["conv_id"] != conv_id:
                    continue
                if source_filter:
                    sf = source_filter.lower()
                    sid_tag = f"s{r['source_id']}"
                    if sf != sid_tag and sf not in str(r["label"]).lower():
                        continue
                raw_content = str(r["content"])
                encoded = raw_content.encode("utf-8", errors="replace")
                if len(encoded) > SNIPPET_MAX_BYTES:
                    snippet = encoded[:SNIPPET_MAX_BYTES].decode("utf-8", errors="ignore") + "…"
                else:
                    snippet = raw_content
                hits.append(
                    {
                        "source": f"s{r['source_id']}",
                        "label": r["label"],
                        "chunk": int(r["seq"]),
                        "heading": r["heading"],
                        "score": round(rrf_scores[cid], 5),
                        "snippet": snippet,
                    }
                )
                if len(hits) >= top_k:
                    break
            results_by_query[q] = hits

        out_json = json.dumps(results_by_query, ensure_ascii=False)
        with con:
            _record_stats(con, 0, len(out_json.encode("utf-8")))
        return {"results": results_by_query}
    finally:
        con.close()


def ctx_exec(
    *,
    cmd: str = "",
    code: str = "",
    queries: list[str] | None = None,
    label: str = "",
    conv_id: str = "",
    timeout: int = 120,
    lib_dir: Path = LIBRARY_DIR,
) -> dict:
    """Thinking-in-Code & Batch execution (`ctx_execute` / `ctx_batch`):
    Runs a command or Python snippet, indexes full output in `context.db` if >4 KB (or when
    `queries` are supplied), and returns only matching snippets or capped output (<=2 KB).
    """
    if not cmd and not code:
        raise ValueError("Provide either `--cmd` or `--code`.")
    run_args = [sys.executable, "-c", code] if code else cmd
    proc = subprocess.run(
        run_args,
        shell=bool(cmd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    combined = (proc.stdout or "") + (("\n[stderr]\n" + proc.stderr) if proc.stderr else "")
    raw_bytes = len(combined.encode("utf-8", errors="replace"))
    lbl = label or (cmd[:60] if cmd else "python-inline")

    idx_info: dict | None = None
    if raw_bytes >= SPILL_AUTO_INDEX_MIN_BYTES or (queries and combined.strip()):
        idx_info = ctx_index_text(combined, label=lbl, conv_id=conv_id, lib_dir=lib_dir)

    if queries and idx_info is not None:
        srch = ctx_search(
            queries,
            source_filter=idx_info["source_id"],
            top_k=4,
            lib_dir=lib_dir,
        )
        reply_str = json.dumps(srch["results"], ensure_ascii=False, indent=2)
        if len(reply_str.encode("utf-8")) > OUTPUT_CAP_BYTES:
            reply_str = reply_str.encode("utf-8")[:OUTPUT_CAP_BYTES].decode("utf-8", errors="ignore") + "\n…(truncated)"
        ret_bytes = len(reply_str.encode("utf-8"))
    else:
        enc = combined.encode("utf-8", errors="replace")
        if len(enc) > OUTPUT_CAP_BYTES:
            reply_str = enc[:OUTPUT_CAP_BYTES].decode("utf-8", errors="ignore") + f"\n…(+{len(enc) - OUTPUT_CAP_BYTES} B indexed)"
        else:
            reply_str = combined
        ret_bytes = len(reply_str.encode("utf-8"))
        if idx_info is None:
            con, _ = _connect_db(lib_dir)
            try:
                with con:
                    _record_stats(con, raw_bytes, ret_bytes)
            finally:
                con.close()

    saved_pct = round((1.0 - (ret_bytes / raw_bytes)) * 100.0, 1) if raw_bytes > ret_bytes else 0.0
    return {
        "exit_code": proc.returncode,
        "raw_bytes": raw_bytes,
        "returned_bytes": ret_bytes,
        "saved_pct": saved_pct,
        "source_id": idx_info["source_id"] if idx_info else None,
        "output": reply_str,
    }


def ctx_record_journal(
    *,
    conv_id: str,
    step_idx: int,
    kind: str,
    summary: str,
    detail: str = "",
    lib_dir: Path = LIBRARY_DIR,
) -> int:
    """Append a deterministic session event to `journal` in `context.db` for post-`/compact` resume."""
    con, _ = _connect_db(lib_dir)
    try:
        with con:
            cur = con.execute(
                """
                INSERT INTO journal(conv_id, step_idx, kind, summary, detail, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (conv_id or "default", int(step_idx), kind, summary[:200], detail[:4000], _now_iso()),
            )
            seq = int(cur.lastrowid)
            con.execute(
                "DELETE FROM journal WHERE seq NOT IN (SELECT seq FROM journal ORDER BY seq DESC LIMIT ?)",
                (MAX_JOURNAL_ROWS,),
            )
            return seq
    finally:
        con.close()


def ctx_resume(*, conv_id: str = "", seq: int = 0, lib_dir: Path = LIBRARY_DIR) -> str:
    """Return the compact post-compaction state snapshot (<=2,048 B) or a single journal row by `seq`."""
    con, _ = _connect_db(lib_dir)
    try:
        if seq > 0:
            row = con.execute(
                "SELECT seq, conv_id, step_idx, kind, summary, detail, created_at FROM journal WHERE seq = ?",
                (seq,),
            ).fetchone()
            if row is None:
                return f"<context_mode_row seq=\"{seq}\" status=\"not_found\" />"
            body = f"[{row['created_at']}] step={row['step_idx']} kind={row['kind']}: {row['summary']}\n{row['detail']}"
            enc = body.encode("utf-8", errors="replace")
            if len(enc) > STATE_BUDGET_BYTES:
                body = enc[:STATE_BUDGET_BYTES].decode("utf-8", errors="ignore") + "…"
            return body

        if not conv_id:
            latest = con.execute("SELECT conv_id FROM journal ORDER BY seq DESC LIMIT 1").fetchone()
            conv_id = str(latest["conv_id"]) if latest else "default"

        sources = con.execute(
            "SELECT source_id, label, byte_size, chunk_count FROM sources WHERE conv_id = ? ORDER BY source_id DESC LIMIT 10",
            (conv_id,),
        ).fetchall()
        j_rows = con.execute(
            "SELECT seq, step_idx, kind, summary, detail FROM journal WHERE conv_id = ? ORDER BY seq DESC LIMIT 15",
            (conv_id,),
        ).fetchall()
        upto = int(j_rows[0]["seq"]) if j_rows else 0

        lines = [f'<context_mode_state session="{conv_id}" upto="{upto}">']
        for s in sources:
            lines.append(f"source s{s['source_id']}: {s['label']} ({s['byte_size']} B, {s['chunk_count']} chunks)")
        for j in reversed(j_rows):
            ptr = f" [ctx-resume --seq {j['seq']}]" if j["detail"] else ""
            lines.append(f"#{j['seq']} [{j['kind']}] {j['summary']}{ptr}")
        lines.append(f'more: python E:\\harness2\\agy_memory.py ctx-search "<query>" --conv-id {conv_id}')
        lines.append("</context_mode_state>")

        block = "\n".join(lines)
        enc = block.encode("utf-8", errors="replace")
        if len(enc) > STATE_BUDGET_BYTES:
            trimmed = enc[: STATE_BUDGET_BYTES - 32].decode("utf-8", errors="ignore")
            block = trimmed + "\n</context_mode_state>"
        return block
    finally:
        con.close()


def ctx_stats(*, lib_dir: Path = LIBRARY_DIR) -> dict:
    """Return Context-Mode storage and token-saving metrics."""
    con, has_trigram = _connect_db(lib_dir)
    try:
        st = con.execute("SELECT raw_bytes, returned_bytes, calls FROM stats WHERE id = 1").fetchone()
        s_cnt = con.execute("SELECT COUNT(*), COALESCE(SUM(byte_size), 0) FROM sources").fetchone()
        c_cnt = con.execute("SELECT COUNT(*) FROM chunks").fetchone()
        j_cnt = con.execute("SELECT COUNT(*) FROM journal").fetchone()
        raw_b = int(st["raw_bytes"]) if st else 0
        ret_b = int(st["returned_bytes"]) if st else 0
        saved_b = max(0, raw_b - ret_b)
        saved_pct = round((saved_b / raw_b) * 100.0, 1) if raw_b > 0 else 0.0
        db_file = lib_dir / "context.db"
        db_size = db_file.stat().st_size if db_file.is_file() else 0
        return {
            "db_path": str(db_file),
            "db_file_bytes": db_size,
            "fts5_trigram": has_trigram,
            "calls": int(st["calls"]) if st else 0,
            "raw_bytes": raw_b,
            "returned_bytes": ret_b,
            "saved_bytes": saved_b,
            "saved_tokens_est": saved_b // 4,
            "saved_pct": saved_pct,
            "indexed_sources": int(s_cnt[0]),
            "indexed_bytes": int(s_cnt[1]),
            "indexed_chunks": int(c_cnt[0]),
            "journal_rows": int(j_cnt[0]),
        }
    finally:
        con.close()


def ctx_purge(*, conv_id: str = "", source: str = "", purge_all: bool = False, lib_dir: Path = LIBRARY_DIR) -> dict:
    """Delete indexed sources and/or journal entries from `context.db`."""
    con, has_trigram = _connect_db(lib_dir)
    try:
        deleted_sources = 0
        deleted_journal = 0
        with con:
            if purge_all:
                sids = [int(r[0]) for r in con.execute("SELECT source_id FROM sources").fetchall()]
                for sid in sids:
                    _delete_source(con, sid, has_trigram)
                deleted_sources = len(sids)
                deleted_journal = con.execute("DELETE FROM journal").rowcount
                con.execute("UPDATE stats SET raw_bytes = 0, returned_bytes = 0, calls = 0 WHERE id = 1")
            elif source:
                sf = source.strip()
                if sf.startswith("s") and sf[1:].isdigit():
                    sids = [int(sf[1:])]
                else:
                    sids = [
                        int(r[0])
                        for r in con.execute("SELECT source_id FROM sources WHERE label = ?", (sf,)).fetchall()
                    ]
                for sid in sids:
                    _delete_source(con, sid, has_trigram)
                deleted_sources = len(sids)
            elif conv_id:
                sids = [
                    int(r[0])
                    for r in con.execute("SELECT source_id FROM sources WHERE conv_id = ?", (conv_id,)).fetchall()
                ]
                for sid in sids:
                    _delete_source(con, sid, has_trigram)
                deleted_sources = len(sids)
                deleted_journal = con.execute("DELETE FROM journal WHERE conv_id = ?", (conv_id,)).rowcount
        return {"deleted_sources": deleted_sources, "deleted_journal_rows": deleted_journal}
    finally:
        con.close()


def _auto_index_spilled_outputs(payload: dict, *, lib_dir: Path = LIBRARY_DIR) -> None:
    """Detect Antigravity `.system_generated/steps/<N>/output.txt` spills and index them in `context.db`."""
    conv_id = str(payload.get("conversationId") or "")
    art_dir = payload.get("artifactDirectoryPath") or ""
    t_path = payload.get("transcriptPath") or ""
    base_dir: Path | None = None
    for cand_base in (
        Path(art_dir) / ".system_generated" / "steps" if art_dir else None,
        Path(art_dir).parent / ".system_generated" / "steps" if art_dir else None,
        Path(t_path).resolve().parent.parent / "steps" if t_path else None,
        Path.home() / ".gemini" / "antigravity-cli" / "brain" / conv_id / ".system_generated" / "steps" if conv_id else None,
        Path.home() / ".gemini" / "antigravity" / "brain" / conv_id / ".system_generated" / "steps" if conv_id else None,
    ):
        if cand_base is not None and cand_base.is_dir():
            base_dir = cand_base
            break
    if base_dir is None:
        return

    step_idx = payload.get("stepIdx")
    candidates: list[Path] = []
    if step_idx is not None:
        direct = base_dir / str(step_idx) / "output.txt"
        if direct.is_file():
            candidates.append(direct)
    if not candidates:
        try:
            step_dirs = sorted(
                (d for d in base_dir.iterdir() if d.is_dir() and d.name.isdigit()),
                key=lambda d: int(d.name),
                reverse=True,
            )[:3]
            for d in step_dirs:
                f = d / "output.txt"
                if f.is_file():
                    candidates.append(f)
        except OSError:
            return

    tc = payload.get("toolCall") or {}
    tname = tc.get("name") or "tool"
    for cand in candidates:
        try:
            if cand.stat().st_size < SPILL_AUTO_INDEX_MIN_BYTES:
                continue
            text = cand.read_text(encoding="utf-8", errors="replace")
            lbl = f"step-{cand.parent.name}-{tname}"
            ctx_index_text(text, label=lbl, path=str(cand), conv_id=conv_id, lib_dir=lib_dir)
        except OSError:
            continue


def handle_hook_post(payload: dict, *, lib_dir: Path = LIBRARY_DIR) -> dict:
    """Zero-token PostToolUse hook:
    1. Logs tool failures to `friction.jsonl`.
    2. Records deterministic session state to `context.db` (`journal` table) for post-`/compact` resume.
    3. Auto-indexes spilled `.system_generated/steps/*/output.txt` files (>4 KB) into SQLite FTS5.
    """
    conv_id = str(payload.get("conversationId") or "")
    step_idx = int(payload.get("stepIdx") or 0)
    tc = payload.get("toolCall") or {}
    tname = str(tc.get("name") or "unknown")
    targs = tc.get("args") or {}
    err = str(payload.get("error") or "").strip()

    # 1. Record compact journal row for post-compaction continuity
    try:
        if err:
            arg_preview = json.dumps(targs, ensure_ascii=False)[:180]
            ctx_record_journal(
                conv_id=conv_id,
                step_idx=step_idx,
                kind="error",
                summary=f"{tname} failed: {err[:120]}",
                detail=f"args={arg_preview}\nerror={err[:1500]}",
                lib_dir=lib_dir,
            )
        elif tname in ("edit_file", "write_file"):
            target_path = str(targs.get("Path") or "")
            ctx_record_journal(
                conv_id=conv_id,
                step_idx=step_idx,
                kind="edit",
                summary=f"{tname} {Path(target_path).name if target_path else ''}".strip(),
                detail=f"Path={target_path}",
                lib_dir=lib_dir,
            )
        elif tname == "run_command":
            cmd_line = str(targs.get("CommandLine") or "")
            summary = str(targs.get("toolSummary") or cmd_line[:80])
            ctx_record_journal(
                conv_id=conv_id,
                step_idx=step_idx,
                kind="cmd",
                summary=f"run_command: {summary}",
                detail=cmd_line[:1000],
                lib_dir=lib_dir,
            )
        elif tname == "call_mcp_tool":
            srv = str(targs.get("ServerName") or "")
            tl = str(targs.get("ToolName") or "")
            ctx_record_journal(
                conv_id=conv_id,
                step_idx=step_idx,
                kind="mcp",
                summary=f"mcp {srv}.{tl}",
                detail=json.dumps(targs.get("Arguments") or {}, ensure_ascii=False)[:600],
                lib_dir=lib_dir,
            )
    except Exception:
        pass

    # 2. Auto-index spilled large outputs (>4 KB) into FTS5
    try:
        _auto_index_spilled_outputs(payload, lib_dir=lib_dir)
    except Exception:
        pass

    # 3. Log tool errors to friction.jsonl
    if not err:
        return {}
    arg_str = json.dumps(targs, ensure_ascii=False)
    if len(arg_str) > 240:
        arg_str = arg_str[:240] + "..."
    rec = {
        "ts": _now_iso(),
        "conversationId": conv_id,
        "stepIdx": step_idx,
        "tool": tname,
        "args": arg_str,
        "error": err[:300],
    }
    lib_dir.mkdir(parents=True, exist_ok=True)
    f_path = lib_dir / "friction.jsonl"
    existing: list[str] = []
    if f_path.is_file():
        try:
            existing = f_path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            existing = []
    existing.append(json.dumps(rec, ensure_ascii=False))
    if len(existing) > MAX_FRICTION_LINES:
        existing = existing[-MAX_FRICTION_LINES:]
    try:
        f_path.write_text("\n".join(existing) + "\n", encoding="utf-8")
    except OSError:
        pass
    return {}


def record_entry(
    *,
    dim: str,
    domain: str,
    cues: list[str],
    lesson: str,
    evidence: str = "",
    confidence: str = "high",
    script_src: Path | None = None,
    entry_id: str = "",
    lib_dir: Path = LIBRARY_DIR,
) -> dict:
    """Deduplicate and record a lesson (+ optional verified helper script) into index.json."""
    lesson = lesson.strip()
    if not lesson or not cues:
        raise ValueError("Both non-empty `lesson` and `cues` are required.")
    norm_cues = sorted({c.strip().lower() for c in cues if c.strip()})
    data = load_index(lib_dir)
    entries = data.setdefault("entries", [])

    script_rel: str | None = None
    if script_src is not None:
        script_src = Path(script_src)
        code = script_src.read_text(encoding="utf-8")
        compile(code, str(script_src), "exec")
        dest_dir = lib_dir / "scripts"
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest = dest_dir / script_src.name
        dest.write_text(code, encoding="utf-8")
        script_rel = str(dest).replace("\\", "/")

    if not entry_id:
        digest = hashlib.sha256(lesson.lower().encode("utf-8")).hexdigest()[:8]
        entry_id = f"{dim.lower()}-{domain.lower()}-{digest}"

    for e in entries:
        if e.get("id") == entry_id or e.get("lesson", "").strip().lower() == lesson.lower():
            e["cues"] = sorted(set(e.get("cues", [])) | set(norm_cues))
            e["hits"] = int(e.get("hits", 1)) + 1
            cur_rank = _CONF_RANK.get(e.get("confidence", "medium"), 2)
            new_rank = max(cur_rank, min(cur_rank + 1, 3))
            e["confidence"] = _RANK_CONF[new_rank]
            if evidence:
                e["evidence"] = evidence
            if script_rel:
                e["script"] = script_rel
            e["updated_at"] = _now_iso()
            save_index(data, lib_dir)
            return e

    new_e = {
        "id": entry_id,
        "dim": dim.upper(),
        "domain": domain.lower(),
        "cues": norm_cues,
        "lesson": lesson,
        "evidence": evidence,
        "script": script_rel,
        "confidence": confidence if confidence in _CONF_RANK else "high",
        "hits": 1,
        "updated_at": _now_iso(),
    }
    entries.append(new_e)
    save_index(data, lib_dir)
    return new_e


def digest_friction(
    source: Path | None = None, *, conv_id: str = "", max_items: int = 12, lib_dir: Path = LIBRARY_DIR
) -> dict:
    """Return a compact (<400 token) summary of recent tool failures or a transcript.jsonl."""
    if source is not None and source.is_file() and source.name.endswith(".jsonl") and source.name != "friction.jsonl":
        from harness2.substrate.antigravity import render_agy_transcript

        rendered = render_agy_transcript(source, obs_trunc=220, max_chars=2400, args_trunc=160)
        err_lines = [
            ln for ln in rendered.splitlines() if "ERROR" in ln or "[USER]" in ln or "[ACTION]" in ln
        ]
        return {"source": str(source), "digest": "\n".join(err_lines[-max_items:])}

    f_path = source if (source and source.is_file()) else (lib_dir / "friction.jsonl")
    if not f_path.is_file():
        return {"source": str(f_path), "items": []}
    items: list[dict] = []
    for ln in f_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not ln.strip():
            continue
        try:
            obj = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if conv_id and obj.get("conversationId") != conv_id:
            continue
        items.append(obj)
    return {"source": str(f_path), "items": items[-max_items:]}


def validate_workspace(root: Path, *, diff_base: Path | None = None) -> tuple[bool, dict]:
    from harness2.core import tree as HT
    from harness2.substrate.antigravity import AGY_SURFACE

    rejected: list[str] = []
    h_tree = HT.read_tree(AGY_SURFACE, root, rejected=rejected)
    try:
        census = HT.validate(AGY_SURFACE, h_tree, allow_subagents=True)
        out: dict = {"ok": True, "census": census}
        if diff_base is not None and diff_base.is_dir():
            base_tree = HT.read_tree(AGY_SURFACE, diff_base)
            out["diff"] = HT.diff_summary(AGY_SURFACE, base_tree, h_tree)
        return True, out
    except ValueError as exc:
        return False, {"ok": False, "errors": [s.strip() for s in str(exc).split("|")]}


_KNOWN_CMDS = {
    "hook-pre",
    "hook-post",
    "recall",
    "record",
    "digest",
    "validate",
    "ctx-index",
    "ctx-search",
    "ctx-exec",
    "ctx-resume",
    "ctx-stats",
    "ctx-purge",
}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    # Backward-compatible shorthand: `validate_harness.py <workspace_path>`
    if argv and argv[0] not in _KNOWN_CMDS and not argv[0].startswith("-"):
        argv = ["validate"] + argv

    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("hook-pre", help="PreInvocation hook (stdin -> stdout JSON)")
    sub.add_parser("hook-post", help="PostToolUse hook (stdin -> stdout JSON)")

    p_rec = sub.add_parser("recall", help="Query persistent cue-indexed memory")
    p_rec.add_argument("query", help="Keywords or prompt text")
    p_rec.add_argument("--domain", default="")
    p_rec.add_argument("--top", type=int, default=3)

    p_add = sub.add_parser("record", help="Record or promote a deduplicated lesson")
    p_add.add_argument("--dim", default="INV", choices=["INV", "DOM", "inv", "dom"])
    p_add.add_argument("--domain", default="general")
    p_add.add_argument("--cues", required=True, help="Comma-separated trigger keywords")
    p_add.add_argument("--lesson", required=True, help="Concise 1-line actionable lesson")
    p_add.add_argument("--evidence", default="", help="Trajectory contrast / failure fixed")
    p_add.add_argument("--confidence", default="high", choices=["low", "medium", "high"])
    p_add.add_argument("--script", type=Path, default=None, help="Optional Python helper script to cache")
    p_add.add_argument("--id", default="")

    p_dig = sub.add_parser("digest", help="Compress friction log or session transcript")
    p_dig.add_argument("--source", type=Path, default=None)
    p_dig.add_argument("--conv-id", default="")
    p_dig.add_argument("--max-items", type=int, default=12)

    p_val = sub.add_parser("validate", help="Validate an Antigravity workspace harness")
    p_val.add_argument("workspace", type=Path)
    p_val.add_argument("--diff", type=Path, default=None, help="Compare against a base workspace")

    p_cidx = sub.add_parser("ctx-index", help="Index a file or URL into SQLite FTS5 context.db")
    p_cidx.add_argument("target", help="File path or HTTP(S) URL")
    p_cidx.add_argument("--label", default="")
    p_cidx.add_argument("--conv-id", default="")

    p_csrch = sub.add_parser("ctx-search", help="BM25 + Trigram RRF search over context.db")
    p_csrch.add_argument("queries", nargs="+", help="One or more search queries")
    p_csrch.add_argument("--conv-id", default="")
    p_csrch.add_argument("--source", default="", help="Filter by source_id (e.g. s1) or label substring")
    p_csrch.add_argument("--top", type=int, default=5)

    p_cexec = sub.add_parser("ctx-exec", help="Run a command or Python snippet off-context and return filtered snippets")
    p_cexec.add_argument("--cmd", default="", help="Shell command to execute")
    p_cexec.add_argument("--code", default="", help="Inline Python snippet to execute")
    p_cexec.add_argument("--query", action="append", default=[], help="Optional FTS5 query over command output (repeatable)")
    p_cexec.add_argument("--label", default="")
    p_cexec.add_argument("--conv-id", default="")
    p_cexec.add_argument("--timeout", type=int, default=120)

    p_cres = sub.add_parser("ctx-resume", help="Restore post-compaction session state block (<=2 KB) or journal seq")
    p_cres.add_argument("--conv-id", default="")
    p_cres.add_argument("--seq", type=int, default=0)

    sub.add_parser("ctx-stats", help="Show Context-Mode FTS5 storage and token savings")

    p_cpurge = sub.add_parser("ctx-purge", help="Purge indexed sources or journal rows from context.db")
    p_cpurge.add_argument("--conv-id", default="")
    p_cpurge.add_argument("--source", default="")
    p_cpurge.add_argument("--all", action="store_true", dest="purge_all")

    args = p.parse_args(argv)

    if args.cmd in {"hook-pre", "hook-post"}:
        try:
            raw = sys.stdin.read()
            payload = json.loads(raw) if raw.strip() else {}
            res = handle_hook_pre(payload) if args.cmd == "hook-pre" else handle_hook_post(payload)
        except Exception:
            res = {}
        sys.stdout.write(json.dumps(res, ensure_ascii=False) + "\n")
        return 0

    if args.cmd == "recall":
        hits = match_entries(args.query, domain=args.domain, top_k=args.top)
        print(json.dumps({"matches": hits}, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "record":
        cues = [c.strip() for c in args.cues.split(",") if c.strip()]
        entry = record_entry(
            dim=args.dim,
            domain=args.domain,
            cues=cues,
            lesson=args.lesson,
            evidence=args.evidence,
            confidence=args.confidence,
            script_src=args.script,
            entry_id=args.id,
        )
        print(json.dumps({"recorded": entry}, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "digest":
        print(json.dumps(digest_friction(args.source, conv_id=args.conv_id, max_items=args.max_items), indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "validate":
        ok, info = validate_workspace(args.workspace, diff_base=args.diff)
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0 if ok else 1

    if args.cmd == "ctx-index":
        info = ctx_index_source(args.target, label=args.label, conv_id=args.conv_id)
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "ctx-search":
        res = ctx_search(args.queries, conv_id=args.conv_id, source_filter=args.source, top_k=args.top)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "ctx-exec":
        res = ctx_exec(
            cmd=args.cmd,
            code=args.code,
            queries=args.query or None,
            label=args.label,
            conv_id=args.conv_id,
            timeout=args.timeout,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "ctx-resume":
        print(ctx_resume(conv_id=args.conv_id, seq=args.seq))
        return 0

    if args.cmd == "ctx-stats":
        print(json.dumps(ctx_stats(), indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "ctx-purge":
        print(
            json.dumps(
                ctx_purge(conv_id=args.conv_id, source=args.source, purge_all=args.purge_all),
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
