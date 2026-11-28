"""NOVA Android isolated Python/SQLite proof. No project data or network."""
import json
import os
import sqlite3
import sys
from pathlib import Path


def diagnose(files_dir):
    # Only the sandbox path passed by our own native Activity is used.
    # It is the Android application's private /files directory.
    root = Path(files_dir).resolve(strict=True)
    expected = Path(os.environ["HOME"]).resolve(strict=True)
    if root != expected:
        raise ValueError("Android storage directory mismatch")
    db = root / "nova_android_proof.sqlite3"
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE IF NOT EXISTS checks "
                    "(id INTEGER PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
        con.execute("INSERT INTO checks DEFAULT VALUES")
        con.commit()
        count = con.execute("SELECT COUNT(*) FROM checks").fetchone()[0]
    return json.dumps({
        "result": "PASS",
        "python": ".".join(map(str, sys.version_info[:3])),
        "sqlite": sqlite3.sqlite_version,
        "storage": "private_android_app",
        "run_count_persistent": count,
        "termux_required": False,
        "network_calls": 0,
        "remote_inference": False,
        "real_nova_data_loaded": False,
    }, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    raise SystemExit("This module is for the isolated Android proof only.")
