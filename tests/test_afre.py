import json
import os
import tempfile
import threading
import unittest
from datetime import date, timedelta
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch

import afre
import core
import mobile
from openpyxl import Workbook
from excel_control_import import _sheet_catalog


class AfreTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / 'sample.db'
        self.c = core.connect(self.db)
        self.addCleanup(self.c.close)
        self.start = date(2026, 12, 21)
        for s in ['Português','RLM','Auditoria']:
            core.save_topic(self.c,s,'Tema','Aula 01')
        afre.configure(self.c,self.start,date(2027,4,20),
                       [(s,810,'Zero') for s in ['Português','RLM','Auditoria']])

    def test_plan(self):
        r = afre.report(self.c,self.start)
        self.assertEqual((len(r['days']),r['goal']), (121,728*60))
        self.assertEqual([sum(d['cycle']==i for d in r['days']) for i in range(1,5)], [30,30,30,31])
        self.assertEqual(sum(d['minutes'] for d in r['days'][:7]), 42*60)
        for d in r['days']:
            self.assertEqual(len(set(d['pair'])), 2 if d['minutes'] else 0)

    def test_completion_idempotent(self):
        self.assertEqual(afre.complete(self.c,1,self.start)['reviews'],3)
        self.assertFalse(afre.complete(self.c,1,self.start)['created'])
        self.assertEqual([r[0] for r in self.c.execute('SELECT due_on FROM reviews ORDER BY due_on')],
                         ['2026-12-22','2026-12-28','2027-01-18'])
        self.assertEqual(len(afre.report(self.c,self.start+timedelta(days=7))['due']),2)
        self.assertEqual(afre.report(self.c,self.start)['minutes'],0)

    def test_ranking_and_time(self):
        r = afre.report(self.c,self.start)
        g = r['groups'][-1]
        t = g['lessons'][0]
        core.add_questions(self.c,self.start,g['name'],t['record'],40,10)
        updated = afre.report(self.c,self.start)
        self.assertEqual(updated['groups'][0]['name'],g['name'])
        self.assertEqual(updated['groups'][0]['lessons'][0]['total'],40)
        core.add_session(self.c,self.start,g['name'],t['record'],'Teoria',90)
        self.assertEqual(afre.report(self.c,self.start)['minutes'],90)
        core.add_session(self.c,self.start-timedelta(days=1),g['name'],'','Teoria',60)
        self.assertEqual(afre.report(self.c,self.start)['minutes'],90)

    def test_sections(self):
        sheet=Workbook().active
        for row in [('Aula','Assunto'),('Aula 01','A'),(None,None),('MATEMÁTICA',None),
                    ('Aula 01','B'),(None,None),('MATEMÁTICA FINANCEIRA',None),('Aula 02','C')]:
            sheet.append(row)
        self.assertEqual([x['subject'] for x in _sheet_catalog(sheet,'RLM')],
                         ['RLM','RLM','Matemática Financeira'])

    def test_private_mobile_shared_db(self):
        host='sample.private.ts.net'
        import secrets
        password=secrets.token_urlsafe(20)
        with patch.object(core,'DB_PATH',self.db), patch.dict(os.environ,dict(
                CM_REQUIRE_AUTH='1', CM_AUTH_PASSWORD=password, CM_COOKIE_SECURE='1',
                CM_AUTH_USERNAME='estudo')):
            with mobile.mobile_server(host) as server:
                threading.Thread(target=server.serve_forever,daemon=True).start()
                try:
                    cookies={}
                    def call(endpoint, data=None, csrf=False):
                        h={'Host':host+':8443','Content-Type':'application/json',
                           'Origin':'https://'+host+':8443',
                           'Cookie':'; '.join(k+'='+v for k,v in cookies.items())}
                        if csrf:
                            h['X-CM-CSRF']=cookies['cm_csrf']
                        conn=HTTPConnection(*server.server_address,timeout=8)
                        try:
                            conn.request('POST' if data else 'GET','/api/'+endpoint,
                                         json.dumps(data) if data else None,headers=h)
                            resp=conn.getresponse()
                            for key,value in resp.getheaders():
                                if key.lower()=='set-cookie':
                                    self.assertIn('Secure',value)
                                    k,v=value.split(';')[0].split('=',1)
                                    cookies[k]=v
                            return resp.status,json.loads(resp.read())
                        finally:
                            conn.close()
                    self.assertEqual(call('overview')[0],401)
                    self.assertEqual(call('auth/login',dict(username='estudo',password=password))[0],200)
                    self.assertEqual(call('afre/complete',{'id':1})[0],403)
                    self.assertEqual(call('afre/complete',{'id':1},True)[0],200)
                    self.assertEqual(afre.report(self.c,date.today())['done'],1)
                finally:
                    server.shutdown()
                    mobile.web_auth.reset_for_tests()
