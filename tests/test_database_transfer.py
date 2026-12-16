"""Testes da validação e restauração de backups SQLite."""
import base64
import tempfile
import unittest
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import core
from database_transfer import inspect_database, restore_database


class DatabaseTransferTests(unittest.TestCase):
    def test_preview_and_restore_valid_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            source_path = Path(tmp) / "source.sqlite3"
            destination_path = Path(tmp) / "destination.sqlite3"

            source = core.connect(source_path)
            source.execute(
                "INSERT INTO sessions(day,subject,topic,method,minutes,day_type,notes,source) "
                "VALUES('2026-12-01','Direito Tributário','CTN','Questões',45,'Livre forte','','test')"
            )
            source.commit()
            source.close()

            destination = core.connect(destination_path)
            destination.execute(
                "INSERT INTO sessions(day,subject,topic,method,minutes,day_type,notes,source) "
                "VALUES('2026-12-02','Contabilidade Geral','Ativo','Teoria',30,'Livre forte','','test')"
            )
            destination.commit()
            destination.close()

            # Use SQLite Backup API to create a consistent copy.
            import sqlite3
            snapshot_path = Path(tmp) / "snapshot.sqlite3"
            src = sqlite3.connect(f"file:{source_path.as_posix()}?mode=ro", uri=True)
            dst = sqlite3.connect(snapshot_path)
            try:
                src.backup(dst)
            finally:
                src.close()
                dst.close()
            encoded = base64.b64encode(snapshot_path.read_bytes()).decode("ascii")

            preview = inspect_database(encoded)
            self.assertTrue(preview["valid"])
            self.assertEqual(preview["counts"]["sessions"], 1)

            destination = core.connect(destination_path)
            report = restore_database(destination, encoded, confirm=True)
            self.assertEqual(report["counts"]["sessions"], 1)
            self.assertEqual(
                tuple(destination.execute("SELECT subject,minutes FROM sessions").fetchone()),
                ("Direito Tributário", 45),
            )
            destination.close()

    def test_restore_requires_explicit_confirmation(self):
        with self.assertRaises(ValueError):
            restore_database(None, "not-used", confirm=False)

    def test_rejects_non_sqlite_payload(self):
        encoded = base64.b64encode(b"not a sqlite database").decode("ascii")
        with self.assertRaises(Exception):
            inspect_database(encoded)


if __name__ == "__main__":
    unittest.main()
