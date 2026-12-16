import base64
import io
import sys
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _isolation import isolate
import core
from excel_control_import import inspect_workbook, import_workbook, read_priorities


class ExcelControlImportTests(unittest.TestCase):
    def setUp(self):
        isolate(self)
        self.tmp = tempfile.TemporaryDirectory()
        self.db = core.connect(Path(self.tmp.name) / "test.db")

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def workbook_b64(self, explicit_cycle_marks=False):
        wb = Workbook()

        # Estrutura real das abas do titular: o rótulo Teoria fica na linha
        # anterior ao cabeçalho Aula/Assunto e o status fica após Assunto.
        contab = wb.active
        contab.title = "Contab G.A."
        contab["D4"] = "Teoria"
        contab["B5"] = "Aula"
        contab["C5"] = "Assunto"
        contab["B6"] = "Aula 00"
        contab["C6"] = "Conceitos e objetivos"
        contab["D6"] = "OK"
        contab["B7"] = "Aula 01"
        contab["C7"] = "Patrimônio e equação"

        # Outra posição de colunas, como nas abas de RLM e Direito Tributário.
        trib = wb.create_sheet("Dir. Trib")
        trib["E1"] = "Teoria"
        trib["C2"] = "Aula"
        trib["D2"] = "Assunto"
        trib["C3"] = "Aula 00"
        trib["D3"] = "Conceito de tributo"
        trib["E3"] = "ok"

        ciclo = wb.create_sheet("CICLO")
        ciclo.append(["", "", "", "tempo", "Disciplinas", "CICLO 1", "CICLO 2"])
        if explicit_cycle_marks:
            ciclo.append(["", "", "", 2, "Língua Portuguesa", "X", None])
            ciclo.append(["", "", "", 1.5, "Reforma Tributária (LC nº 227/2026)", None, None])
        else:
            ciclo.append(["", "", "", 2, "Língua Portuguesa", None, None])
            ciclo.append(["", "", "", 1.5, "Reforma Tributária (LC nº 227/2026)", None, None])

        prioridades = wb.create_sheet("PRIORIDADES")
        prioridades.append(["", "", "1º — CONTABILIDADE GERAL E AVANÇADA ⭐⭐⭐⭐⭐"])
        prioridades.append(["", "", "Ranking", "Aula/PDF", "Prioridade"])
        prioridades.append(["", "", 1, "Aula 02 — Partidas dobradas", "ESSENCIAL"])
        prioridades.append(["", "", "2º — TI ⭐⭐⭐"])
        prioridades.append(["", "", "Ranking", "Aula", "Prioridade"])
        prioridades.append(["", "", 1, "Banco de dados", "MUITO IMPORTANTE"])

        buff = io.BytesIO()
        wb.save(buff)
        return base64.b64encode(buff.getvalue()).decode("ascii")

    def test_preview_extracts_lessons_progress_cycles_and_priorities(self):
        report = inspect_workbook(self.workbook_b64())
        self.assertEqual(report["lesson_count"], 3)
        self.assertEqual(report["completed_lessons"], 2)
        self.assertEqual(report["cycle_entries"], 2)
        self.assertEqual(report["priority_count"], 2)
        self.assertEqual(report["subjects"][0]["subject"], "Contabilidade Geral")
        self.assertEqual(report["cycles"][0]["subject"], "Português")
        self.assertEqual(report["cycles"][1]["subject"], "Reforma Tributária — LC 227")

    def test_import_is_additive_and_idempotent(self):
        blob = self.workbook_b64()
        result = import_workbook(self.db, blob, confirm=True, filename="Controle SEFAZ.xlsm")
        self.assertEqual(result["inserted_lessons"], 3)
        self.assertEqual(result["inserted_cycle_rows"], 2)
        self.assertEqual(result["inserted_priorities"], 2)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM topics").fetchone()[0], 3)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM study_cycle_definitions").fetchone()[0], 1)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM study_cycle_segments").fetchone()[0], 2)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM excel_control_priorities").fetchone()[0], 2)
        again = import_workbook(self.db, blob, confirm=True)
        self.assertTrue(again["already_imported"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM topics").fetchone()[0], 2)
        self.assertEqual(len(read_priorities(self.db)["items"]), 2)

    def test_explicit_cycle_marks_are_respected(self):
        report = inspect_workbook(self.workbook_b64(explicit_cycle_marks=True))
        self.assertEqual(report["cycle_entries"], 1)
        self.assertEqual(report["cycles"][0]["round"], 1)
        self.assertEqual(report["cycles"][0]["subject"], "Português")

    def test_cycle_fallback_preserves_vertical_sequence_when_rounds_are_blank(self):
        report = inspect_workbook(self.workbook_b64())
        self.assertEqual(
            [item["subject"] for item in report["cycles"]],
            ["Português", "Reforma Tributária — LC 227"],
        )
        self.assertTrue(any("sequência vertical" in warning for warning in report["warnings"]))

    def test_requires_confirmation(self):
        with self.assertRaises(ValueError):
            import_workbook(self.db, self.workbook_b64())

    def test_rejects_invalid_payload(self):
        with self.assertRaises(ValueError):
            inspect_workbook("not-base64")


if __name__ == "__main__":
    unittest.main()
