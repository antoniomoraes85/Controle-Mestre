"""Validação e migração controlada de backups SQLite do CONTROLE MESTRE."""
from __future__ import annotations

import base64
import binascii
import os
import sqlite3
import tempfile
from pathlib import Path

MAX_DATABASE_BYTES = 40 * 1024 * 1024
REQUIRED_TABLES = {"subjects", "topics", "sessions", "questions", "reviews", "settings"}
COUNT_TABLES = ("subjects", "topics", "sessions", "questions", "reviews", "errors", "plans")


def _decode(encoded: str) -> bytes:
    if not isinstance(encoded, str) or not encoded:
        raise ValueError("Selecione um backup SQLite válido.")
    try:
        data = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError("O arquivo enviado não é um backup Base64 válido.")
    if not data or len(data) > MAX_DATABASE_BYTES:
        raise ValueError("O backup está vazio ou excede o limite de 40 MB.")
    return data


def _inspect_path(path: Path) -> dict:
    uri = f"file:{path.resolve().as_posix()}?mode=ro"
    source = sqlite3.connect(uri, uri=True, timeout=15)
    try:
        check = source.execute("PRAGMA quick_check").fetchone()
        if not check or check[0] != "ok":
            raise ValueError("O banco enviado não passou na verificação de integridade.")
        tables = {
            row[0] for row in source.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        missing = sorted(REQUIRED_TABLES - tables)
        if missing:
            raise ValueError("Backup incompatível. Tabelas ausentes: " + ", ".join(missing))
        counts = {}
        for table in COUNT_TABLES:
            if table in tables:
                counts[table] = int(source.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
        return {"valid": True, "bytes": path.stat().st_size, "tables": len(tables), "counts": counts}
    finally:
        source.close()


def inspect_database(encoded: str) -> dict:
    data = _decode(encoded)
    with tempfile.NamedTemporaryFile(prefix="cm-restore-preview-", suffix=".sqlite3", delete=False) as tmp:
        tmp.write(data)
        path = Path(tmp.name)
    try:
        return _inspect_path(path)
    finally:
        path.unlink(missing_ok=True)


def restore_database(destination: sqlite3.Connection, encoded: str, confirm: bool = False) -> dict:
    if confirm is not True:
        raise ValueError("Confirme explicitamente a substituição do banco.")
    data = _decode(encoded)
    with tempfile.NamedTemporaryFile(prefix="cm-restore-", suffix=".sqlite3", delete=False) as tmp:
        tmp.write(data)
        path = Path(tmp.name)
    try:
        report = _inspect_path(path)
        source = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True, timeout=30)
        try:
            source.backup(destination)
            destination.commit()
            check = destination.execute("PRAGMA quick_check").fetchone()
            if not check or check[0] != "ok":
                raise RuntimeError("O banco restaurado não passou na verificação final.")
        finally:
            source.close()
        return report
    finally:
        path.unlink(missing_ok=True)
