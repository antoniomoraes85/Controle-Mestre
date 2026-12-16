"""Importação segura de estrutura de planilhas de controle de estudos (.xlsx/.xlsm).

Lê somente metadados de aulas e definição de ciclos. Não executa macros,
não importa fórmulas como resultados e não substitui registros históricos.
"""
from __future__ import annotations
import base64, hashlib, io, re
from datetime import datetime, timedelta, time
from openpyxl import load_workbook
from core import norm

MAX_BYTES = 12 * 1024 * 1024
SUBJECT_ALIASES = {
    'Contab G.A.':'Contabilidade Geral', 'Contab. Custos':'Contabilidade de Custos',
    'An. Contab':'Análise das Demonstrações Contábeis', 'Dir. Trib':'Direito Tributário',
    'Ref Trib. 132-214':'Reforma Tributária — EC 132 e LC 214',
    'Ref Trib. 227 - 2026':'Reforma Tributária — LC 227',
    'Leg. Trib. 1':'Legislação Tributária RS I', 'Leg. Trib. 2':'Legislação Tributária RS II',
    'Audit. Contab.':'Auditoria', 'Dir. Adm':'Direito Administrativo',
    'Dir. Const':'Direito Constitucional', 'Dir. Civil':'Direito Civil',
    'Dir. Empr':'Direito Empresarial', 'Port':'Português',
    'Tec Info':'Tecnologia da Informação', 'RLM':'RLM', 'Penal':'Direito Penal',
}
def _has_marker(value):
    if value is None or value=='':return False
    if isinstance(value,timedelta):return value.total_seconds()>0
    if isinstance(value,time):return bool(value.hour or value.minute or value.second)
    if isinstance(value,(int,float)):return value>0
    return bool(str(value).strip())

def _b64(value):
    if not isinstance(value,str) or not value: raise ValueError('Arquivo Excel ausente.')
    try: raw=base64.b64decode(value,validate=True)
    except Exception: raise ValueError('Arquivo Excel em base64 inválido.') from None
    if len(raw)>MAX_BYTES: raise ValueError('O arquivo excede o limite de 12 MB.')
    if not raw.startswith(b'PK'): raise ValueError('O arquivo não parece ser XLSX/XLSM válido.')
    return raw

def _sheet_catalog(ws, subject):
    rows=list(ws.iter_rows(values_only=True))
    header=None
    for i,row in enumerate(rows[:12]):
        cells=[norm(v) for v in row]
        if any(v in ('aula','numero aula','n aula') for v in cells) and any('assunto' in v or 'conteudo' in v for v in cells):
            header=(i,cells);break
    if not header:return []
    i,cells=header
    lesson_col=next((j for j,v in enumerate(cells) if v in ('aula','numero aula','n aula')),None)
    topic_col=next((j for j,v in enumerate(cells) if 'assunto' in v or 'conteudo' in v),None)
    if lesson_col is None or topic_col is None:return []
    found=[]
    started=False
    for row in rows[i+1:]:
        lesson=row[lesson_col] if lesson_col<len(row) else None
        topic=row[topic_col] if topic_col<len(row) else None
        # A primeira linha vazia encerra a tabela principal; blocos posteriores
        # (revisões, ciclos e resumos) não devem duplicar as aulas.
        if not lesson and not topic:
            if started:break
            continue
        if not lesson or not topic:continue
        lesson=str(lesson).strip();topic=str(topic).strip()
        if not re.match(r'^(aula|módulo|modulo)\\s',lesson,re.I):continue
        if len(topic)>1500:continue
        found.append({'subject':subject,'lesson':lesson,'topic':topic})
        started=True
    return found

def inspect_workbook(blob_b64):
    raw=_b64(blob_b64)
    try: wb=load_workbook(io.BytesIO(raw),read_only=True,data_only=True,keep_vba=False)
    except Exception as exc: raise ValueError('Não foi possível ler a planilha: '+str(exc)[:180]) from None
    subjects=[];cycles=[];warnings=[]
    try:
        for sheet in wb.sheetnames:
            if sheet in SUBJECT_ALIASES:
                items=_sheet_catalog(wb[sheet],SUBJECT_ALIASES[sheet])
                if items:subjects.extend(items)
                else:warnings.append(f'{sheet}: cabeçalho de aulas/assuntos não reconhecido.')
        if 'CICLO' in wb.sheetnames:
            ws=wb['CICLO']
            sequence=[]
            for row in ws.iter_rows(min_row=3,max_row=48,values_only=True):
                # D = duração em horas; E = disciplina; F:O = rodadas 1:10.
                if len(row)<5 or not row[4]:continue
                subject=str(row[4]).strip()
                try: hours=float(row[3] or 0)
                except (TypeError,ValueError):hours=0
                if hours<=0:continue
                sequence.append({'round':1,'subject':subject,'hours':hours})
                for idx in range(10):
                    col=5+idx
                    value=row[col] if col<len(row) else None
                    if not _has_marker(value):continue
                    cycles.append({'round':idx+1,'subject':subject,'hours':hours})
            # Planilhas antigas registravam a sequência no próprio eixo vertical
            # e deixavam F:O vazias. Nesse caso, importar a sequência como ciclo 1.
            if not cycles:cycles=sequence
        if not subjects:warnings.append('Nenhuma aula foi extraída das abas de disciplinas.')
        if not cycles:warnings.append('Nenhuma alocação de ciclo foi identificada.')
        return {'filename':'workbook','sha256':hashlib.sha256(raw).hexdigest(),
                'sheets':wb.sheetnames,'subjects':subjects,'cycles':cycles,
                'lesson_count':len(subjects),'cycle_entries':len(cycles),
                'warnings':warnings}
    finally:wb.close()

def import_workbook(c, blob_b64, confirm=False):
    if confirm is not True:raise ValueError('Confirmação explícita obrigatória.')
    report=inspect_workbook(blob_b64)
    digest=report['sha256']
    c.execute("""CREATE TABLE IF NOT EXISTS excel_control_imports(
      id INTEGER PRIMARY KEY, digest TEXT NOT NULL UNIQUE, imported_at TEXT NOT NULL,
      lesson_rows INTEGER NOT NULL, cycle_rows INTEGER NOT NULL, filename TEXT NOT NULL)""")
    if c.execute('SELECT 1 FROM excel_control_imports WHERE digest=?',(digest,)).fetchone():
        return {'already_imported':True,'inserted_lessons':0,'inserted_cycle_rows':0,'report':report}
    from cycle_planner import prepare as cycle_prepare, create as cycle_create, add_segment
    cycle_prepare(c)
    inserted=0
    try:
        c.execute('BEGIN IMMEDIATE')
        for item in report['subjects']:
            cur=c.execute('''INSERT OR IGNORE INTO topics(subject,topic,lesson,progress,incidence,source)
                VALUES(?,?,?,0,1,'excel-control-import')''',
                (item['subject'],item['topic'],item['lesson']))
            inserted+=cur.rowcount
        cycle_ids={}
        for item in report['cycles']:
            round_no=item['round']
            if round_no not in cycle_ids:
                title=f"Ciclo importado da planilha — rodada {round_no}"
                cur=c.execute("""INSERT INTO study_cycle_definitions(title,kind,parent_id,round_number,created_at)
                    VALUES(?,'Ciclo',NULL,1,?)""",(title,datetime.now().astimezone().isoformat(timespec='seconds')))
                cycle_ids[round_no]=cur.lastrowid
            subject=item['subject']
            # Workbook stores hours. Cycle planner stores 30-minute blocks.
            blocks=max(1,min(12,int(round(item['hours']*2))))
            position=c.execute('SELECT COALESCE(MAX(position),0)+1 FROM study_cycle_segments WHERE cycle_id=?',
                               (cycle_ids[round_no],)).fetchone()[0]
            c.execute('''INSERT INTO study_cycle_segments(cycle_id,position,subject,topic,method,blocks)
                VALUES(?,?,?,?,?,?)''',(cycle_ids[round_no],position,subject,'','Teoria',blocks))
        c.execute('INSERT INTO excel_control_imports(digest,imported_at,lesson_rows,cycle_rows,filename) VALUES(?,?,?,?,?)',
                  (digest,datetime.now().astimezone().isoformat(timespec='seconds'),inserted,len(report['cycles']),'Controle SEFAZ .xlsm'))
        c.commit()
    except Exception:
        c.rollback();raise
    return {'already_imported':False,'inserted_lessons':inserted,
            'inserted_cycle_rows':len(report['cycles']),'report':report}
