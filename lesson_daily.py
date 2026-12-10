"""Metas diárias por aula, calculadas localmente a partir de fatos registrados.

Não substitui o plano semanal existente, não inventa incidência ou domínio,
não cadastra horas/questões fictícias e não acessa serviços externos.
"""
from __future__ import annotations
from collections import defaultdict
from datetime import date, timedelta
from hashlib import sha256
from core import all_rows, get_days, norm, parse_day, REVIEW_DELAYS
from lesson_catalog import lessons

MIN_SAMPLE=15
LOW_ACCURACY=.70
THEORY_MIN=50
PRACTICE_MIN=30
REVIEW_MIN=20

def prepare(c):
    c.execute("""CREATE TABLE IF NOT EXISTS lesson_seen (
        lesson_id TEXT PRIMARY KEY, subject TEXT NOT NULL, lesson TEXT NOT NULL,
        topic TEXT NOT NULL, seen_on TEXT NOT NULL)""")

def catalog():
    rows=[]
    for i,r in enumerate(lessons()):
        ident=sha256((norm(r['disciplina'])+'\0'+norm(r['aula'])).encode()).hexdigest()[:24]
        rows.append(dict(id=ident,subject=r['disciplina'],lesson=r['aula'],
            topic=r['assunto'],record_topic=(r['aula']+' — '+r['assunto'])[:200],order=i))
    return rows

def _day(value=None):
    d=parse_day(value or date.today())
    if not d:raise ValueError('Data inválida.')
    return date.fromisoformat(d)

def _table(c,name):
    return c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(name,)).fetchone() is not None

def _aliases(rows):
    aliases=defaultdict(set)
    for r in rows:
        for topic in (r['record_topic'],r['topic']):
            aliases[(norm(r['subject']),norm(topic))].add(r['id'])
    # O mesmo assunto pode ocorrer em várias aulas. Não atribuir duas vezes.
    return {k:next(iter(v)) for k,v in aliases.items() if len(v)==1}

def _ident(row,aliases):
    return aliases.get((norm(row['subject']),norm(row['topic'])))

def report(c,today=None):
    prepare(c)
    ref=_day(today); now=ref.isoformat()
    rows=catalog(); by_id={r['id']:r for r in rows}; aliases=_aliases(rows)
    seen={r['lesson_id']:r['seen_on'] for r in all_rows(c,'SELECT * FROM lesson_seen WHERE seen_on<=?',(now,))}
    for r in rows:
        r.update(seen_on=seen.get(r['id']),minutes=0,questions=0,correct=0,
            accuracy=None,last_questions=None,pending_reviews=0,completed_reviews=0,due_reviews=0)
    for q in all_rows(c,"SELECT subject,topic,SUM(total) AS n,SUM(correct) AS good,MAX(day) AS lastday FROM questions WHERE day<=? GROUP BY subject,topic",(now,)):
        r=by_id.get(_ident(q,aliases))
        if not r:continue
        r['questions']+=int(q['n'] or 0);r['correct']+=int(q['good'] or 0)
        r['last_questions']=max(r['last_questions'] or '',q['lastday'])
    for s in all_rows(c,"SELECT subject,topic,SUM(minutes) AS n FROM sessions WHERE day<=? GROUP BY subject,topic",(now,)):
        r=by_id.get(_ident(s,aliases))
        if r:r['minutes']+=int(s['n'] or 0)
    due=[]
    for rev in all_rows(c,"SELECT id,subject,topic,due_on,status,fingerprint FROM reviews WHERE created_on<=? ORDER BY due_on,id",(now,)):
        fp=rev.get('fingerprint') or ''
        ident=fp.split(':')[1] if fp.startswith('lesson-daily:') and len(fp.split(':'))==3 else _ident(rev,aliases)
        r=by_id.get(ident)
        if not r:continue
        if rev['status']=='Concluída':r['completed_reviews']+=1
        elif rev['status']=='Pendente':
            r['pending_reviews']+=1
            if rev['due_on']<=now:
                r['due_reviews']+=1;due.append((r,rev))
    for r in rows:
        if r['questions']:r['accuracy']=r['correct']/r['questions']
    week=ref-timedelta(days=ref.weekday()); end=week+timedelta(days=6)
    day=next(d for d in get_days(c,week) if d['day']==now)
    def actual(a,b):
        return int(c.execute("SELECT COALESCE(SUM(minutes),0) FROM sessions WHERE day BETWEEN ? AND ?",(a,b)).fetchone()[0])
    def reserved(a,b):
        n=int(c.execute("SELECT COALESCE(SUM(target_minutes),0) FROM plans WHERE status='Pendente' AND day BETWEEN ? AND ?",(a,b)).fetchone()[0])
        if _table(c,'fiscal_tasks'):
            n+=int(c.execute("SELECT COALESCE(SUM(minutes),0) FROM fiscal_tasks WHERE status='Pendente' AND day BETWEEN ? AND ?",(a,b)).fetchone()[0])
        return n
    target=int(c.execute("SELECT value FROM settings WHERE key='weekly_target_min'").fetchone()[0])
    available=max(0,min(int(day['cap_minutes'])-actual(now,now)-reserved(now,now),
        target-actual(week.isoformat(),now)-reserved(now,end.isoformat())))
    weights={r['name']:r['weight'] for r in all_rows(c,'SELECT name,weight FROM subjects')}
    recommendations=[]; used=set(); left=available
    def suggest(r,method,minutes,reason,qty=0,review_id=None):
        nonlocal left
        if r['id'] in used or left<minutes:return
        recommendations.append(dict(lesson_id=r['id'],subject=r['subject'],lesson=r['lesson'],
            topic=r['topic'],record_topic=r['record_topic'],method=method,minutes=minutes,
            target_questions=qty,reason=reason,review_id=review_id))
        left-=minutes;used.add(r['id'])
    # 1. Revisões devidas, sem deixar duas revisões da mesma aula no mesmo dia.
    for r,rev in due:
        suggest(r,'Revisão',REVIEW_MIN,'Prazo: '+rev['due_on'],review_id=rev['id'])
    # 2. Fixação ou reforço baseado na amostra real de questões.
    practice=[r for r in rows if r['seen_on'] and r['last_questions']!=now and
        (r['questions']<MIN_SAMPLE or (r['accuracy'] is not None and r['accuracy']<LOW_ACCURACY))]
    practice.sort(key=lambda r:(r['accuracy'] if r['accuracy'] is not None else -1,
        -weights.get(r['subject'],1),r['order']))
    for r in practice:
        suggest(r,'Questões',PRACTICE_MIN,
            'Amostra inferior a 15' if r['questions']<MIN_SAMPLE else 'Acertos abaixo de 70%',15)
    # 3. Uma nova aula por disciplina, respeitando a sequência do catálogo.
    first={}
    for r in rows:
        if not r['seen_on']:first.setdefault(r['subject'],r)
    for r in sorted(first.values(),key=lambda r:(-weights.get(r['subject'],1),r['order'])):
        suggest(r,'Teoria',THEORY_MIN,'Próxima aula ainda sem confirmação')
    return dict(day=now,day_kind=day['kind'],available_minutes=available,
        planned_minutes=available-left,unallocated_minutes=left,
        total_lessons=len(rows),seen_lessons=sum(bool(r['seen_on']) for r in rows),
        due_reviews=len(due),recommendations=recommendations,lessons=rows)

def mark_seen(c,lesson_id,seen_on=None):
    """Confirma teoria vista, sem creditar tempo; cria D+1/7/15/30 uma vez."""
    r=next((x for x in catalog() if x['id']==lesson_id),None)
    if not r:raise ValueError('Aula não encontrada no catálogo.')
    d=_day(seen_on)
    if d>date.today():raise ValueError('Data de estudo futura.')
    prepare(c)
    try:
        c.execute('BEGIN IMMEDIATE')
        cur=c.execute('INSERT OR IGNORE INTO lesson_seen VALUES(?,?,?,?,?)',
            (r['id'],r['subject'],r['lesson'],r['topic'],d.isoformat()))
        if not cur.rowcount:
            c.commit();return {'ok':True,'created':False,'reviews_created':0}
        # Preservar revisões anteriores inequivocamente ligadas à aula.
        aliases=_aliases(catalog())
        existing=all_rows(c,"SELECT subject,topic,due_on FROM reviews WHERE due_on>=?",(d.isoformat(),))
        occupied={e['due_on'] for e in existing if _ident(e,aliases)==r['id']}
        n=0
        for delay in REVIEW_DELAYS:
            due=(d+timedelta(days=delay)).isoformat()
            if due in occupied:continue
            n+=c.execute("""INSERT OR IGNORE INTO reviews
                (created_on,due_on,subject,topic,status,source,fingerprint)
                VALUES(?,?,?,?,?,?,?)""",(d.isoformat(),due,r['subject'],r['record_topic'],
                    'Pendente','lesson-daily',f"lesson-daily:{r['id']}:{delay}")).rowcount
        c.commit();return {'ok':True,'created':True,'reviews_created':n}
    except Exception:
        c.rollback();raise
