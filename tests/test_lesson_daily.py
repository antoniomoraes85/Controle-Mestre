"""Regras do novo painel, com dados sintéticos e banco temporário."""
import tempfile
import unittest
from pathlib import Path
from datetime import date,timedelta
from unittest.mock import patch
import core, lesson_daily, lesson_catalog

class LessonDailyTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.c=core.connect(Path(self.tmp.name)/'test.db')
        self.today=date.today()
        self.rows=[
            dict(disciplina='Direito Tributário',aula='Aula 00',assunto='Tema A'),
            dict(disciplina='Direito Tributário',aula='Aula 01',assunto='Tema B'),
            dict(disciplina='Português',aula='Aula 00',assunto='Tema A'),
        ]
        self.p=patch.object(lesson_daily,'lessons',return_value=self.rows);self.p.start()
        core.save_day(self.c,self.today,'Livre forte',360)
    def tearDown(self):
        self.p.stop();self.c.close();self.tmp.cleanup()
    def test_confirmation_idempotent_and_no_hours(self):
        r=lesson_daily.catalog()[0]
        self.assertEqual(lesson_daily.mark_seen(self.c,r['id'])['reviews_created'],4)
        self.assertFalse(lesson_daily.mark_seen(self.c,r['id'])['created'])
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM reviews').fetchone()[0],4)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM sessions').fetchone()[0],0)
        self.assertEqual(lesson_daily.report(self.c)['seen_lessons'],1)
    def test_review_priority_and_question_counts(self):
        r=lesson_daily.catalog()[0]
        lesson_daily.mark_seen(self.c,r['id'],self.today-timedelta(days=2))
        core.add_questions(self.c,self.today,r['subject'],r['record_topic'],20,12)
        rep=lesson_daily.report(self.c)
        self.assertEqual(rep['recommendations'][0]['method'],'Revisão')
        self.assertEqual(rep['lessons'][0]['questions'],20)
        self.assertEqual(rep['lessons'][0]['accuracy'],.6)
        self.assertEqual(rep['lessons'][2]['questions'],0)
    def test_cap_and_existing_plans(self):
        core.save_day(self.c,self.today,'Plantão',120)
        core.add_session(self.c,self.today,'Português','Tema A','Teoria',90,'Plantão')
        self.c.execute("""INSERT INTO plans(day,subject,topic,method,target_minutes,target_questions,priority,rationale,batch)
            VALUES(?,?,?,?,?,?,?,?,?)""",(self.today.isoformat(),'Português','Outra','Revisão',30,0,1,'fixture','test'))
        self.c.commit()
        rep=lesson_daily.report(self.c)
        self.assertEqual(rep['available_minutes'],0)
        self.assertEqual(rep['recommendations'],[])
    def test_ambiguous_topic_not_attributed_twice(self):
        self.rows.append(dict(disciplina='Direito Tributário',aula='Aula 02',assunto='Tema A'))
        core.add_questions(self.c,self.today,'Direito Tributário','Tema A',10,8)
        self.assertEqual(sum(r['questions'] for r in lesson_daily.report(self.c)['lessons']),0)
    def test_new_catalog_subject_preserves_old(self):
        root=Path(self.tmp.name)
        primary=root/'aulas_primeiro_ciclo.csv'; extra=root/'aulas_sefaz_rs.csv'
        primary.write_text('disciplina;aula;assunto\nDireito Tributário;Aula 00;Original\n',encoding='utf8')
        extra.write_text('disciplina;aula;assunto\nDireito Tributário;Aula 00;Alternativo\nPortuguês;Aula 01;Tema novo\n',encoding='utf8')
        with patch.object(lesson_catalog,'CATALOG_FILE',primary):
            result=lesson_catalog.lessons()
        self.assertEqual(len(result),2)
        self.assertEqual(result[0]['assunto'],'Original')
        self.assertEqual(result[1]['disciplina'],'Português')
