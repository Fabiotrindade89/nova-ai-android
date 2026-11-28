"""NOVA Android native prototype v0.2.

Offline-only persistence and task classification. This is NOT a language model
and does not access the existing Termux installation or call any API.
"""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys

import nova_intelligence as intel

MAX_MESSAGE_CHARS = 2000
MAX_NOTE_CHARS = 400
MAX_NOTES = 40
VISIBLE_MESSAGES = 80
DB_FILE = "nova_android_local_v02.sqlite3"


def _connection(files_dir):
    """Refuse to use a directory other than the app's Android HOME."""
    if not isinstance(files_dir, str):
        raise ValueError("Diretório inválido.")
    root = Path(files_dir).resolve(strict=True)
    home = Path(os.environ["HOME"]).resolve(strict=True)
    if root != home or not root.is_dir():
        raise ValueError("Armazenamento fora da aplicação bloqueado.")
    db = sqlite3.connect(str(root / DB_FILE), timeout=3)
    db.execute("PRAGMA busy_timeout=3000")
    db.execute(
        "CREATE TABLE IF NOT EXISTS local_messages ("
        "id INTEGER PRIMARY KEY, body TEXT NOT NULL, kind TEXT NOT NULL,"
        "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    db.execute(
        "CREATE TABLE IF NOT EXISTS local_notes ("
        "id INTEGER PRIMARY KEY, body TEXT NOT NULL UNIQUE,"
        "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
    )
    db.commit()
    return db


def _state(con):
    total_messages = con.execute(
        "SELECT COUNT(*) FROM local_messages"
    ).fetchone()[0]
    total_notes = con.execute(
        "SELECT COUNT(*) FROM local_notes"
    ).fetchone()[0]
    recent = con.execute(
        "SELECT id,body,kind,created_at FROM local_messages "
        "ORDER BY id DESC LIMIT ?", (VISIBLE_MESSAGES,)
    ).fetchall()
    notes = con.execute(
        "SELECT id,body,created_at FROM local_notes ORDER BY id DESC LIMIT ?",
        (MAX_NOTES,)
    ).fetchall()
    payload = {
        "status": "ok",
        "phase": "offline_native_chat_v02",
        "model_inference_enabled": False,
        "model_inference_available": True,
        "user_approval_required": True,
        "free_model_only": True,
        "research_enabled": False,
        "paid_calls": 0,
        "external_network_per_user_approval_only": True,
        "has_termux_access": False,
        "history_count": total_messages,
        "history_has_older": total_messages > len(recent),
        "note_count": total_notes,
        "messages": [
            {"id": row[0], "text": row[1], "kind": row[2],
             "at_utc": row[3]}
            for row in reversed(recent)
        ],
        "notes": [
            {"id": row[0], "text": row[1], "at_utc": row[2]}
            for row in notes
        ],
    }
    return json.dumps(payload, ensure_ascii=False)


def load_state(files_dir):
    with closing(_connection(files_dir)) as con:
        return _state(con)


def save_message(files_dir, text):
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= MAX_MESSAGE_CHARS:
        raise ValueError("A mensagem deve ter entre 1 e 2000 caracteres.")
    message = text.strip()
    # The real NOVA's deterministic task classifier. Not an LLM response.
    plan = intel.plan(message, research=True)
    kind = plan.get("kind", "geral")
    if kind not in ("geral", "programacao", "documentos", "investigacao"):
        kind = "geral"
    with closing(_connection(files_dir)) as con:
        con.execute(
            "INSERT INTO local_messages(body,kind) VALUES (?,?)",
            (message,kind)
        )
        con.commit()
        return _state(con)



def save_assistant_reply(files_dir, text):
    """Persist one verified textual response; never persists a provider key."""
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 5000:
        raise ValueError("Resposta do modelo inválida ou demasiado extensa.")
    with closing(_connection(files_dir)) as con:
        con.execute(
            "INSERT INTO local_messages(body,kind) VALUES (?,?)",
            (text.strip(), "resposta_ia_gratis")
        )
        con.commit()
        return _state(con)


def add_note(files_dir, text):
    if not isinstance(text, str) or not 2 <= len(text.strip()) <= MAX_NOTE_CHARS:
        raise ValueError("A nota deve ter entre 2 e 400 caracteres.")
    text = text.strip()
    with closing(_connection(files_dir)) as con:
        count = con.execute("SELECT COUNT(*) FROM local_notes").fetchone()[0]
        if count >= MAX_NOTES:
            raise ValueError("Limite de 40 notas atingido. Apaga uma antes.")
        con.execute(
            "INSERT OR IGNORE INTO local_notes(body) VALUES (?)",
            (text,)
        )
        con.commit()
        return _state(con)


def delete_note(files_dir, note_id):
    if isinstance(note_id, bool) or not isinstance(note_id, int) or note_id < 1:
        raise ValueError("Identificador de nota inválido.")
    with closing(_connection(files_dir)) as con:
        con.execute("DELETE FROM local_notes WHERE id=?", (note_id,))
        con.commit()
        return _state(con)


def diagnostic(files_dir):
    with closing(_connection(files_dir)) as con:
        count = con.execute("SELECT COUNT(*) FROM local_messages").fetchone()[0]
        notes = con.execute("SELECT COUNT(*) FROM local_notes").fetchone()[0]
    return json.dumps({
        "result": "PASS",
        "phase": "offline_native_chat_v02",
        "python": ".".join(map(str, sys.version_info[:3])),
        "sqlite": sqlite3.sqlite_version,
        "messages_saved": count,
        "notes_saved": notes,
        "storage": "private_android_app",
        "termux_required": False,
        "internet_permission": True,
        "remote_inference": False,
        "remote_inference_available": True,
        "model_free_only": True,
        "real_nova_data_loaded": False,
    }, ensure_ascii=False, indent=2)
