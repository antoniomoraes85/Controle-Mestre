import base64
import io
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch
from pathlib import Path

from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from _isolation import isolate
import core
import curriculum_insights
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
        contab["G5"] = "CICLO 1"
        contab["B6"] = "Aula 00"
        contab["C6"] = "Conceitos e objetivos"
        contab["D6"] = "OK"
        contab["G6"] = 7
        contab["B7"] = "Aula 01"
        contab["C7"] = "Patrimônio e equação"

        # Outra posição de colunas, como nas abas de RLM e Direito Tributário.
        trib = wb.create_sheet("Dir. Trib")
        trib["E1"] = "Teoria"
        trib["C2"] = "Aula"
        trib["D2"] = "Assunto"
        trib["H2"] = "CICLO 1"
        trib["C3"] = "Aula 00"
        trib["D3"] = "Conceito de tributo"
        trib["E3"] = "ok"
        trib["H3"] = 8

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

        tempos = wb.create_sheet("Registro_Tempos")
        tempos.append(["Inicio","Fim","Disciplina","Ciclo","Tempo da sessao","Celula","Situacao"])
        tempos.append([datetime(2026,11,4,8,0),datetime(2026,11,4,9,0),"Contabilidade Geral","CICLO 1",timedelta(minutes=60),"G6","ENCERRADO"])
        tempos.append([datetime(2026,11,4,9,0),datetime(2026,11,4,9,2),"Contabilidade Geral","CICLO 1",timedelta(minutes=2),"G6","PAUSADO"])
        tempos.append([datetime(2026,11,4,9,2),datetime(2026,11,4,9,2),"Contabilidade Geral","CICLO 1",timedelta(0),"G6","ZERADO"])

        buff = io.BytesIO()
        wb.save(buff)
        return base64.b64encode(buff.getvalue()).decode("ascii")

    def test_preview_extracts_lessons_progress_cycles_and_priorities(self):
        report = inspect_workbook(self.workbook_b64())
        self.assertEqual(report["lesson_count"], 3)
        self.assertEqual(report["completed_lessons"], 2)
        self.assertEqual(report["cycle_entries"], 2)
        self.assertEqual(report["priority_count"], 2)
        self.assertEqual(report["question_count"], 2)
        self.assertEqual(report["question_total"], 20)
        self.assertEqual(report["question_correct"], 15)
        self.assertEqual(report["session_count"], 1)
        self.assertEqual(report["session_minutes"], 60)
        self.assertEqual(report["session_skipped"], 2)
        self.assertEqual(report["subjects"][0]["subject"], "Contabilidade Geral")
        self.assertEqual(report["cycles"][0]["subject"], "Português")
        self.assertEqual(report["cycles"][1]["subject"], "Reforma Tributária — LC 227")

    def test_import_is_additive_and_idempotent(self):
        blob = self.workbook_b64()
        result = import_workbook(self.db, blob, confirm=True, filename="Controle SEFAZ.xlsm")
        self.assertEqual(result["inserted_lessons"], 3)
        self.assertEqual(result["inserted_cycle_rows"], 2)
        self.assertEqual(result["inserted_priorities"], 2)
        self.assertEqual(result["inserted_question_attempts"], 2)
        self.assertEqual(result["inserted_sessions"], 1)
        self.assertEqual(result["inserted_session_minutes"], 60)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM topics").fetchone()[0], 3)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM study_cycle_definitions").fetchone()[0], 1)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM study_cycle_segments").fetchone()[0], 2)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM excel_control_priorities").fetchone()[0], 2)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM excel_control_question_history").fetchone()[0], 2)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0], 1)
        session=self.db.execute("SELECT day,minutes,cycle,method,day_type FROM sessions").fetchone()
        self.assertEqual(tuple(session),("2026-11-04",60,1,"Não informado","Não informado"))
        self.assertEqual(self.db.execute("SELECT SUM(total),SUM(correct) FROM excel_control_question_history").fetchone()[0:2], (20,15))
        metrics=core.subject_metrics(self.db)
        contab=next(item for item in metrics if item["disciplina"]=="Contabilidade Geral")
        self.assertEqual(contab["questoes"],10)
        self.assertEqual(contab["acertos"],7)
        self.assertEqual(contab["questoes_historicas_excel"],10)
        self.assertEqual(contab["horas"],1.0)
        with patch.object(curriculum_insights,"catalog_lessons",return_value=[]):
            curriculum=curriculum_insights.report(self.db)
        contab_topic=next(
            topic for subject in curriculum["subjects"] if subject["subject"]=="Contabilidade Geral"
            for topic in subject["topics"] if topic["topic"]=="Conceitos e objetivos"
        )
        self.assertEqual(contab_topic["total_questions"],10)
        self.assertEqual(contab_topic["correct_questions"],7)
        self.assertEqual(contab_topic["excel_question_total"],10)
        again = import_workbook(self.db, blob, confirm=True)
        self.assertTrue(again["already_imported"])
        self.assertEqual(again["inserted_question_attempts"],0)
        self.assertEqual(again["inserted_sessions"],0)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM topics").fetchone()[0], 3)
        self.assertEqual(len(read_priorities(self.db)["items"]), 2)


    def test_completed_marker_updates_existing_progress_without_reducing_it(self):
        self.db.execute(
            """INSERT INTO topics(subject,topic,lesson,progress,incidence,source)
               VALUES(?,?,?,?,?,?)""",
            ("Contabilidade Geral","Conceitos e objetivos","Aula 00",25,1,"manual"),
        )
        self.db.commit()
        result=import_workbook(self.db,self.workbook_b64(),confirm=True)
        self.assertEqual(result["inserted_lessons"],2)
        self.assertEqual(result["updated_progress"],1)
        row=self.db.execute(
            """SELECT progress,source FROM topics
               WHERE subject=? AND topic=? AND lesson=?""",
            ("Contabilidade Geral","Conceitos e objetivos","Aula 00"),
        ).fetchone()
        self.assertEqual(row["progress"],100)
        self.assertEqual(row["source"],"manual")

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


    def test_real_sheet_family_extracts_225_lesson_rows(self):
        counts = {
            "Contab G.A.":33, "Contab. Custos":8, "An. Contab":5,
            "Dir. Trib":23, "Ref Trib. 132-214":15, "Ref Trib. 227 - 2026":8,
            "Leg. Trib. 1":10, "Leg. Trib. 2":4, "Audit. Contab.":16,
            "Dir. Adm":15, "Dir. Const":18, "Dir. Civil":16, "Dir. Empr":13,
            "Port":10, "Tec Info":13, "RLM":9, "Penal":9,
        }
        wb=Workbook()
        first=True
        for name,count in counts.items():
            ws=wb.active if first else wb.create_sheet(name)
            ws.title=name
            first=False
            ws["D4"]="Teoria";ws["B5"]="Aula";ws["C5"]="Assunto"
            for n in range(count):
                row=6+n
                ws.cell(row,2).value=f"Aula {n:02d}"
                ws.cell(row,3).value=f"Assunto {name} {n:02d}"
                if n==0:ws.cell(row,4).value="OK"
        wb.create_sheet("CICLO")
        wb.create_sheet("PRIORIDADES")
        buff=io.BytesIO();wb.save(buff)
        payload=base64.b64encode(buff.getvalue()).decode("ascii")
        report=inspect_workbook(payload)
        self.assertEqual(report["lesson_count"],225)
        self.assertEqual(report["completed_lessons"],17)
        self.assertEqual(len(report["subject_summary"]),17)

    def test_time_columns_do_not_filter_the_plan_or_include_the_summary(self):
        wb = Workbook()
        ws = wb.active
        ws.title = "CICLO"
        ws.append(["tempo", "Disciplinas", "CICLO 1"])
        ws.append([2, "Dir Const", timedelta(minutes=45)])
        ws.append([1, "Tec Info"])
        ws.append([3, None, timedelta(minutes=45)])
        ws.append([1, "Dir Adm", "OK"])
        for name in ("DADM", "Dir. Adm"):
            sheet = wb.create_sheet(name)
            sheet.append([None, None, "Teoria"])
            sheet.append(["Aula", "Assunto"])
            sheet.append(["Aula 01", name, "OK"])
        sheet.sheet_state = "hidden"
        buff = io.BytesIO()
        wb.save(buff)
        result = inspect_workbook(base64.b64encode(buff.getvalue()).decode())
        self.assertEqual([x["subject"] for x in result["cycles"]],
                         ["Direito Constitucional", "Tecnologia da Informação"])
        self.assertEqual([x["topic"] for x in result["subjects"]], ["DADM"])

    def test_resaved_workbook_ignores_previous_study_and_accepts_new_session(self):
        from openpyxl import load_workbook
        payload = self.workbook_b64()
        import_workbook(self.db, payload, True)
        wb = load_workbook(io.BytesIO(base64.b64decode(payload)))
        wb["Registro_Tempos"].append([datetime(2026,11,6,9),datetime(2026,11,6,10),
            "Dir Penal","CICLO 1",timedelta(hours=1),"F5","ENCERRADO"])
        buff = io.BytesIO()
        wb.save(buff)
        result = import_workbook(self.db, base64.b64encode(buff.getvalue()).decode(), True)
        self.assertEqual(result["inserted_sessions"], 1)
        self.assertEqual(result["inserted_cycle_rows"], 0)
        self.assertEqual(result["question_total"], 0)
        self.assertEqual(result["question_correct"], 0)

    def test_requires_confirmation(self):
        with self.assertRaises(ValueError):
            import_workbook(self.db, self.workbook_b64())

    def test_rejects_invalid_payload(self):
        with self.assertRaises(ValueError):
            inspect_workbook("not-base64")


if __name__ == "__main__":
    unittest.main()
