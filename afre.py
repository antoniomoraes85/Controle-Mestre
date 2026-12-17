"""Plano por conteúdo sobre as tabelas de estudo existentes. Configuração pessoal no SQLite."""
from collections import defaultdict
from datetime import date, timedelta
import json
from core import all_rows
from excel_control_import import read_priorities

DELAYS = (1, 7, 28)


def config(c):
    row = c.execute("SELECT value FROM settings WHERE key='afre_rs'").fetchone()
    return json.loads(row[0]) if row else None


def configure(c, start, end, profile, transversal=90):
    """Cada linha do perfil contém disciplina, carga em minutos e diagnóstico."""
    if start > end or start.weekday() != 0 or sum(m for _, m, _ in profile) + transversal != 2520:
        raise ValueError("Confira o período e as 42 horas semanais.")
    names = {n for n, _, _ in profile}
    if len(names) != len(profile) or any(m <= 0 for _, m, _ in profile):
        raise ValueError("Confira as disciplinas e os minutos.")
    if not names <= {r[0] for r in c.execute("SELECT DISTINCT subject FROM topics")}:
        raise ValueError("Faltam aulas para o plano.")
    data = dict(start=start.isoformat(), end=end.isoformat(), profile=profile, transversal=transversal)
    with c:
        for key, value in [('afre_rs', json.dumps(data)), ('weekly_target_min', '2520')]:
            c.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, value))
        for i in range((end-start).days+1):
            day = start + timedelta(days=i)
            active = day.weekday() < 6
            c.execute("INSERT OR REPLACE INTO day_types(day,kind,cap_minutes) VALUES(?,?,?)",
                      (day.isoformat(), 'Livre forte' if active else 'Reset', 420 if active else 0))


def label(row):
    return f"#{row['id']} · {row['lesson']} — {row['topic']}"[:200].strip()


def complete(c, topic_id, today=None):
    day = today or date.today()
    cfg = config(c)
    with c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("SELECT * FROM topics WHERE id=?", (topic_id,)).fetchone()
        if not cfg or not row or row['subject'] not in {n for n, _, _ in cfg['profile']}:
            raise ValueError("Aula fora do plano.")
        if row['progress'] >= 100:
            return dict(created=False, reviews=0)
        c.execute("UPDATE topics SET progress=100 WHERE id=?", (topic_id,))
        count = 0
        for delay in DELAYS:
            due = (day+timedelta(days=delay)).isoformat()
            count += c.execute("""INSERT OR IGNORE INTO reviews
                (created_on,due_on,subject,topic,source,fingerprint)
                SELECT ?,?,?,?,'afre',? WHERE NOT EXISTS
                (SELECT 1 FROM reviews WHERE subject=? AND topic=? AND due_on=?)""",
                (day.isoformat(), due, row['subject'], label(row), f'afre:{topic_id}:{delay}',
                 row['subject'], label(row), due)).rowcount
        return dict(created=True, reviews=count)


def calendar(cfg):
    start, end = map(date.fromisoformat, (cfg['start'], cfg['end']))
    for i in range((end-start).days+1):
        day = start + timedelta(days=i)
        yield dict(day=day.isoformat(), cycle=min(4, 1+i//30),
                   minutes=420 if day.weekday() < 6 else 0)


def report(c, today):
    cfg = config(c)
    if not cfg:
        return None
    days = list(calendar(cfg))
    now = today.isoformat()
    ref = min(max(now, cfg['start']), cfg['end'])
    monday = (date.fromisoformat(ref)-timedelta(days=date.fromisoformat(ref).weekday())).isoformat()
    recent = (today-timedelta(days=20)).isoformat()
    groups = {n:dict(name=n, goal=m, level=level, minutes=0, total=0, correct=0,
                     due=0, lessons=[], priorities=[], last=None) for n,m,level in cfg['profile']}
    topics = {}
    for r in all_rows(c, "SELECT id,subject,lesson,topic,progress FROM topics ORDER BY id"):
        if r['subject'] in groups:
            r.update(record=label(r), minutes=0, total=0, correct=0)
            groups[r['subject']]['lessons'].append(r)
            topics[(r['subject'],r['record'])] = r
    for p in read_priorities(c)['items']:
        if p['subject'] in groups:
            groups[p['subject']]['priorities'].append(p['item'])
    minutes = defaultdict(int)
    for r in all_rows(c, """SELECT day,subject,topic,SUM(minutes) AS m FROM sessions
            WHERE day BETWEEN ? AND ? GROUP BY day,subject,topic""", (cfg['start'], min(now,cfg['end']))):
        g = groups.get(r['subject'])
        if g:
            minutes[r['day']] += r['m']
            if r['day'] >= monday:
                g['minutes'] += r['m']
            g['last'] = max(g['last'] or '', r['day'])
        t = topics.get((r['subject'],r['topic']))
        if t:
            t['minutes'] += r['m']
    for r in all_rows(c, """SELECT day,subject,topic,total,correct FROM questions
                            WHERE day BETWEEN ? AND ?""", (cfg['start'],min(now,cfg['end']))):
        g = groups.get(r['subject'])
        t = topics.get((r['subject'],r['topic']))
        for obj in (g if r['day'] >= recent else None, t):
            if obj:
                obj['total'] += r['total']
                obj['correct'] += r['correct']
    pending = all_rows(c, """SELECT id,due_on,subject,topic FROM reviews
        WHERE status='Pendente' AND due_on<=? ORDER BY due_on,id""", (now,))
    due = [r for r in pending if r['subject'] in groups]
    for r in due:
        groups[r['subject']]['due'] += 1
    factors = {'Zero':4, 'Básico':3, 'Intermediário':2, 'Avançado':0}
    for g in groups.values():
        lessons = g['lessons']
        g['done'] = sum(t['progress']>=100 for t in lessons)
        opened = [t for t in lessons if t['progress']<100]
        rate = g['correct']/g['total'] if g['total'] >= 30 else None
        # Retomar uma aula iniciada antes de abrir outra da mesma disciplina.
        chosen = next((t for t in opened if t['minutes']), next(iter(opened), None))
        g['next'] = chosen['id'] if chosen else None
        g['reason'] = ('Amostra inferior a 30 questões' if rate is None else
                       'Reforçar erros' if rate < .75 else 'Manter a prática')
        deficit = max(0, g['goal']-g['minutes'])/60
        gap = min(6, (today-date.fromisoformat(g['last'])).days) if g['last'] else 6
        g['score'] = round(2*deficit + factors.get(g['level'],3) + min(5,g['due'])
                           + (2 if rate is None else 10*(1-rate)) + gap
                           + (1 if g['priorities'] else 0), 1)
    ranking = sorted(groups.values(), key=lambda g: -g['score'])
    # Previsão em pares. A cada dia a distribuição é refeita com a execução real.
    used = defaultdict(int)
    # Conservar o par do dia após salvar o primeiro bloco de estudo.
    recorded = defaultdict(list)
    for row in all_rows(c, '''SELECT day, subject FROM sessions WHERE day BETWEEN ? AND ?
                             GROUP BY day, subject ORDER BY day, SUM(minutes) DESC''',
                        (cfg['start'],min(now,cfg['end']))):
        if row['subject'] in groups:
            recorded[row['day']].append(row['subject'])
    for d in days:
        d['actual'] = minutes[d['day']]
        d['pair'] = []

        if d['day'] == ref:
            used.clear()
        if d['minutes']:
            choices = sorted((g for g in ranking if g['next']),
                             key=lambda g: (g['name'] not in recorded[d['day']][:2],
                                            used[g['name']]*300/(90+g['goal'])-g['score']/10))
            for g in choices[:2]:
                d['pair'].append(g['next'])
                used[g['name']] += 1
    history = dict(sessions=0,total=0,correct=0)
    if c.execute("SELECT 1 FROM sqlite_master WHERE name='excel_control_imports'").fetchone():
        history['sessions'] = c.execute("SELECT COALESCE(SUM(session_rows),0) FROM excel_control_imports").fetchone()[0]
        history['total'], history['correct'] = c.execute("""SELECT COALESCE(SUM(total),0),
            COALESCE(SUM(correct),0) FROM excel_control_question_history""").fetchone()
    return dict(transversal=cfg['transversal'],start=cfg['start'], end=cfg['end'], days=days, selected=ref,
                groups=ranking, due=due, previous=history, minutes=sum(minutes.values()),
                goal=sum(d['minutes'] for d in days), count=len(topics),
                done=sum(g['done'] for g in ranking))
