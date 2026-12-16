import base64, io, sys, tempfile, unittest
from pathlib import Path
from datetime import datetime
from openpyxl import Workbook
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from _isolation import isolate
import core
from excel_control_import import inspect_workbook, import_workbook

class ExcelControlImportTests(unittest.TestCase):
    def setUp(self):
        isolate(self)
        self.tmp=tempfile.TemporaryDirectory()
        self.db=core.connect(Path(self.tmp.name)/'test.db')
    def tearDown(self):
        self.db.close();self.tmp.cleanup()
    def workbook_b64(self):
        wb=Workbook()
        ws=wb.active;ws.title='Contab G.A.'
        ws.append(['CONTABILIDADE'])
        ws.append(['Aula','Assunto'])
        ws.append(['Aula 00','Conceitos e objetivos'])
        ws.append(['Aula 01','Patrimônio e equação'])
        cy=wb.create_sheet('CICLO')
        cy.append(['','','','',''])
        cy.append(['','','','tempo','Disciplinas','CICLO 1'])
        cy.append(['','','',2,'Contabilidade Geral',1])
        buff=io.BytesIO();wb.save(buff)
        return base64.b64encode(buff.getvalue()).decode()
    def test_preview_extracts_topics_and_cycle(self):
        result=inspect_workbook(self.workbook_b64())
        self.assertEqual(result['lesson_count'],2)
        self.assertEqual(result['cycle_entries'],1)
        self.assertEqual(result['subjects'][0]['subject'],'Contabilidade Geral')
    def test_import_is_additive_and_idempotent(self):
        blob=self.workbook_b64()
        result=import_workbook(self.db,blob,confirm=True)
        self.assertEqual(result['inserted_lessons'],2)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM topics').fetchone()[0],2)
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM study_cycle_definitions').fetchone()[0],1)
        again=import_workbook(self.db,blob,confirm=True)
        self.assertTrue(again['already_imported'])
        self.assertEqual(self.db.execute('SELECT COUNT(*) FROM topics').fetchone()[0],2)
    def test_vertical_cycle_sequence_imports_when_round_cells_are_blank(self):
        wb=Workbook();ws=wb.active;ws.title='CICLO'
        ws.append(['','','','','']);ws.append(['','','','tempo','Disciplinas','CICLO 1'])
        ws.append(['','','',2,'Contabilidade Geral',None])
        ws.append(['','','',1.5,'Auditoria',None])
        buff=io.BytesIO();wb.save(buff);blob=base64.b64encode(buff.getvalue()).decode()
        result=inspect_workbook(blob)
        self.assertEqual(result['cycle_entries'],2)
        self.assertEqual([x['subject'] for x in result['cycles']],['Contabilidade Geral','Auditoria'])
    def test_requires_confirmation(self):
        with self.assertRaises(ValueError):import_workbook(self.db,self.workbook_b64())
    def test_rejects_invalid_payload(self):
        with self.assertRaises(ValueError):inspect_workbook('not-base64')
if __name__=='__main__':unittest.main()
