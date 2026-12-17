"""Use SQLite online backup. Refuse to overwrite an existing file."""

import sqlite3
import sys
from pathlib import Path

source, destination = map(Path, sys.argv[1:])
destination.touch(mode=0o600, exist_ok=False)
with (
    sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True) as db,
    sqlite3.connect(destination) as out,
):
    db.backup(out)
    if out.execute("pragma integrity_check").fetchone() != ("ok",):
        raise RuntimeError("Invalid backup")
print("Integrity check passed")
