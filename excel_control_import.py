"""Importação segura de catálogos, ciclos e prioridades de planilhas Excel.

Lê metadados com openpyxl. Não executa macros, não importa resultados de fórmulas
nem converte registros de teste do cronômetro em horas de estudo.
"""
from __future__ import annotations

import base64
import hashlib
import io
import math
import re
from datetime import date, datetime, timedelta, time

from openpyxl import load_workbook

from core import DEFAULT_SUBJECTS, norm

MAX_BYTES = 12 * 1024 * 1024

SUBJECT_ALIASES = {
    "DADM": "Direito Administrativo",
    "Contab G.A.": "Contabilidade Geral",
    "Contab. Custos": "Contabilidade de Custos",
    "An. Contab": "Análise das Demonstrações Contábeis",
    "Dir. Trib": "Direito Tributário",
    "Ref Trib. 132-214": "Reforma Tributária — EC 132 e LC 214",
    "Ref Trib. 227 - 2026": "Reforma Tributária — LC 227",
    "Leg. Trib. 1": "Legislação Tributária RS I",
    "Leg. Trib. 2": "Legislação Tributária RS II",
    "Audit. Contab.": "Auditoria",
    "Dir. Adm": "Direito Administrativo",
    "Dir. Const": "Direito Constitucional",
    "Dir. Civil": "Direito Civil",
    "Dir. Empr": "Direito Empresarial",
    "Port": "Português",
    "Tec Info": "Tecnologia da Informação",
    "RLM": "RLM",
    "Penal": "Direito Penal",
}

CYCLE_SUBJECT_ALIASES = {
    **SUBJECT_ALIASES,
    "Dir Penal": "Direito Penal",
    "Ref Trib (EC 132 e LC 214)": "Reforma Tributária — EC 132 e LC 214",
    "Reforma Tributária (EC nº 132 e LC nº 214)": "Reforma Tributária — EC 132 e LC 214",
    "Ref Trib (LC 227)": "Reforma Tributária — LC 227",
    "Língua Portuguesa": "Português",
    "Direito Tributário I": "Direito Tributário",
    "Direito Tributário": "Direito Tributário",
    "Direito Civil": "Direito Civil",
    "Direito Empresarial": "Direito Empresarial",
    "Direito Penal": "Direito Penal",
    "Direito Constitucional": "Direito Constitucional",
    "Direito Administrativo": "Direito Administrativo",
    "Contabilidade Geral": "Contabilidade Geral",
    "Contabilidade de Custos": "Contabilidade de Custos",
    "Análise das Demonstrações Contábeis": "Análise das Demonstrações Contábeis",
    "Auditoria": "Auditoria",
    "Auditoria Contábil/Fiscal RS": "Auditoria",
    "Legislação Tributária RS 1": "Legislação Tributária RS I",
    "Legislação Tributária RS 1 RS": "Legislação Tributária RS I",
    "Legislação Tributária RS 2": "Legislação Tributária RS II",
    "Legislação Tributária RS 2 RS": "Legislação Tributária RS II",
    "Reforma Tributária (EC nº 132/2023 e LC nº 214/2025)": "Reforma Tributária — EC 132 e LC 214",
    "Reforma Tributária (LC nº 227/2026)": "Reforma Tributária — LC 227",
    "Ref Trib (EC nº 132/2023 e LC nº 214/2025)": "Reforma Tributária — EC 132 e LC 214",
    "Ref Trib (LC nº 227/2026)": "Reforma Tributária — LC 227",
    "Tecnologias da Informação": "Tecnologia da Informação",
    "Tecnologia da Informação": "Tecnologia da Informação",
    "Raciocínio Crítico, Lógico e Estatística": "RLM",
}

_CANONICAL_SUBJECTS = {norm(name): name for name, _, _ in DEFAULT_SUBJECTS}
_CYCLE_ALIASES = {norm(alias): canonical for alias, canonical in CYCLE_SUBJECT_ALIASES.items()}


def _has_marker(value):
    if value is None or value == "":
        return False
    if isinstance(value, timedelta):
        return value.total_seconds() > 0
    if isinstance(value, time):
        return bool(value.hour or value.minute or value.second)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value > 0
    return bool(norm(value)) and norm(value) not in ("0", "nao", "false")


def _b64(value):
    if not isinstance(value, str) or not value:
        raise ValueError("Arquivo Excel ausente.")
    try:
        raw = base64.b64decode(value, validate=True)
    except Exception:
        raise ValueError("Arquivo Excel em base64 inválido.") from None
    if len(raw) > MAX_BYTES:
        raise ValueError("O arquivo excede o limite de 12 MB.")
    if not raw.startswith(b"PK"):
        raise ValueError("O arquivo não parece ser XLSX/XLSM válido.")
    return raw


def _progress(value):
    """Converte somente marcações explícitas de conclusão; fórmulas não contam."""
    if value is None or isinstance(value, str) and value.startswith("="):
        return 0.0
    if isinstance(value, bool):
        return 100.0 if value else 0.0
    if isinstance(value, (int, float)):
        number = float(value)
        if 0 < number <= 1:
            return number * 100
        if 1 < number <= 100:
            return number
        return 0.0
    label = norm(value)
    if label in {"ok", "x", "sim", "feito", "feita", "concluido", "concluida",
                 "finalizado", "finalizada", "estudado", "estudada"}:
        return 100.0
    match = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*%", str(value).strip())
    if match:
        return max(0.0, min(100.0, float(match.group(1).replace(",", "."))))
    return 0.0


def _hours(value):
    if isinstance(value, timedelta):
        return value.total_seconds() / 3600
    if isinstance(value, time):
        return value.hour + value.minute / 60 + value.second / 3600
    if isinstance(value, bool) or value is None:
        return 0.0
    try:
        return float(str(value).strip().replace(",", "."))
    except (TypeError, ValueError):
        return 0.0


def _canonical_cycle_subject(value):
    key = norm(value)
    return _CYCLE_ALIASES.get(key) or _CANONICAL_SUBJECTS.get(key)


def _sheet_catalog(ws, subject):
    rows = list(ws.iter_rows(values_only=True))
    header_index = None
    lesson_col = topic_col = None

    for index, row in enumerate(rows[:20]):
        cells = [norm(value) for value in row]
        lesson = next((j for j, value in enumerate(cells)
                       if value in {"aula", "numero aula", "n aula", "numero da aula"}), None)
        topic = next((j for j, value in enumerate(cells)
                      if "assunto" in value or "conteudo" in value), None)
        if lesson is not None and topic is not None:
            header_index, lesson_col, topic_col = index, lesson, topic
            break

    if header_index is None:
        return []

    # Nas planilhas do titular, a coluna imediatamente após Assunto é o status
    # de teoria. A confirmação vem do rótulo Teoria/Status na linha superior.
    status_col = topic_col + 1
    status_header = ""
    if header_index > 0 and status_col < len(rows[header_index - 1]):
        status_header = norm(rows[header_index - 1][status_col])
    if not any(token in status_header for token in ("teoria", "status", "visto", "estudado")):
        status_col = None

    cycle_cols = []
    for col, value in enumerate(rows[header_index]):
        match = re.fullmatch(r"ciclo\s*(\d+)", norm(value))
        if match:
            cycle_cols.append((col, int(match.group(1))))

    found = []
    current_subject = subject
    for row in rows[header_index + 1:]:
        lesson = row[lesson_col] if lesson_col < len(row) else None
        topic = row[topic_col] if topic_col < len(row) else None
        if not lesson and not topic:
            if found and subject != "RLM":
                break
            continue
        if subject == "RLM" and norm(lesson) == "matematica financeira":
            current_subject = "Matemática Financeira"
        if not lesson or not topic:
            continue

        lesson = str(lesson).strip()
        topic = str(topic).strip()
        if not re.match(r"^(aula|módulo|modulo)\s", lesson, re.IGNORECASE):
            continue
        if len(topic) > 1500:
            continue

        raw_status = row[status_col] if status_col is not None and status_col < len(row) else None
        attempts = []
        for col, cycle_number in cycle_cols:
            value = row[col] if col < len(row) else None
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                score = float(value)
                if 0 <= score <= 10 and score.is_integer():
                    attempts.append({"cycle_number": cycle_number, "score": int(score)})
        found.append({
            "subject": current_subject,
            "lesson": lesson,
            "topic": topic,
            "progress": _progress(raw_status),
            "status": str(raw_status).strip() if raw_status not in (None, "") else "",
            "question_attempts": attempts,
        })
    return found


def _parse_datetime(value):
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, time.min)
    if isinstance(value, str):
        raw = value.strip()
        for parser in (datetime.fromisoformat,):
            try:
                return parser(raw)
            except ValueError:
                pass
        for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(raw, fmt)
            except ValueError:
                pass
    return None


def _duration_seconds(value):
    if isinstance(value, timedelta):
        return value.total_seconds()
    if isinstance(value, time):
        return value.hour * 3600 + value.minute * 60 + value.second
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value) * 86400 if 0 <= value < 1 else float(value)
    return 0.0


def _time_catalog(ws, warnings):
    rows = list(ws.iter_rows(values_only=True))
    header_index = None
    columns = {}
    for index, row in enumerate(rows[:20]):
        cells = [norm(value) for value in row]
        required = ("inicio", "fim", "disciplina", "tempo da sessao", "situacao")
        if all(name in cells for name in required):
            header_index = index
            columns = {name: cells.index(name) for name in required}
            cycle_col = next((j for j, value in enumerate(cells) if value == "ciclo"), None)
            break
    if header_index is None:
        warnings.append("A aba Registro_Tempos existe, mas seus cabeçalhos não foram reconhecidos.")
        return [], 0

    sessions = []
    skipped = 0
    for row_index, row in enumerate(rows[header_index + 1:], start=header_index + 2):
        start_value = row[columns["inicio"]] if columns["inicio"] < len(row) else None
        duration_value = row[columns["tempo da sessao"]] if columns["tempo da sessao"] < len(row) else None
        status_value = row[columns["situacao"]] if columns["situacao"] < len(row) else None
        if start_value is None and duration_value is None and status_value is None:
            continue
        start = _parse_datetime(start_value)
        seconds = _duration_seconds(duration_value)
        status = norm(status_value)
        raw_subject = row[columns["disciplina"]] if columns["disciplina"] < len(row) else None
        subject = _canonical_cycle_subject(raw_subject)
        if not start or seconds < 300 or status not in {"pausado", "encerrado"} or not subject:
            skipped += 1
            continue
        cycle_number = None
        if cycle_col is not None and cycle_col < len(row):
            match = re.search(r"ciclo\s*(\d+)", norm(row[cycle_col]))
            if match and int(match.group(1)) in range(1, 11):
                cycle_number = int(match.group(1))
        sessions.append({
            "day": start.date().isoformat(),
            "started_at": start.isoformat(timespec="seconds"),
            "subject": subject,
            "minutes": max(1, int(round(seconds / 60))),
            "cycle": cycle_number,
            "status": str(status_value).strip().upper(),
            "source_row": row_index,
            "duration_seconds": seconds,
        })
    if sessions or skipped:
        warnings.append("Registro_Tempos: importam-se apenas sessões PAUSADO/ENCERRADO com pelo menos 5 minutos. Linhas zeradas, curtas ou sem data/disciplina são excluídas. Como o Excel não registra método nem tipo de dia, ambos ficam 'Não informado'.")
    return sessions, skipped


def _priority_subject(section_title):
    cleaned = re.sub(r"^\s*\d+\s*[º°o]?\s*[—–-]\s*", "", str(section_title or ""))
    key = norm(cleaned)
    if key == "ti" or key.startswith("ti "):
        return "Tecnologia da Informação"
    rules = (
        ("contabilidade geral", "Contabilidade Geral"),
        ("legislacao tributaria", "Legislação Tributária RS I"),
        ("auditoria", "Auditoria"),
        ("direito tributario", "Direito Tributário"),
        ("reforma tributaria", "Reforma Tributária — EC 132 e LC 214"),
        ("direito administrativo", "Direito Administrativo"),
        ("direito constitucional", "Direito Constitucional"),
        ("tecnologia da informacao", "Tecnologia da Informação"),
        ("direito empresarial", "Direito Empresarial"),
        ("direito civil", "Direito Civil"),
        ("portugues", "Português"),
        ("rlm matematica", "RLM"),
        ("raciocinio logico", "RLM"),
    )
    for token, subject in rules:
        if token in key:
            return subject
    return None


def _priority_catalog(ws):
    rows = list(ws.iter_rows(values_only=True))
    output = []
    section_title = ""
    subject = None
    subject_rank = None
    item_order = 0

    for row in rows:
        section = row[2] if len(row) > 2 else None
        if isinstance(section, str) and re.match(r"^\s*\d+\s*[º°o]?\s*[—–-]", section):
            section_title = section.strip()
            match = re.match(r"^\s*(\d+)", section_title)
            subject_rank = int(match.group(1)) if match else None
            subject = _priority_subject(section_title)
            item_order = 0
            continue

        item = row[3] if len(row) > 3 else None
        if not subject or not isinstance(item, str) or not item.strip():
            continue
        if norm(item) in {"aula", "aula pdf"}:
            continue

        item_order += 1
        raw_rank = row[2] if len(row) > 2 else None
        try:
            item_rank = int(raw_rank) if raw_rank is not None else item_order
        except (TypeError, ValueError):
            item_rank = item_order
        label = row[4] if len(row) > 4 else None
        output.append({
            "subject": subject,
            "subject_rank": subject_rank or 99,
            "section_title": section_title,
            "item_rank": item_rank,
            "item": item.strip(),
            "priority_label": str(label).strip().upper() if label not in (None, "") else "",
        })
    return output


def _cycle_catalog(ws, warnings):
    rows = list(ws.iter_rows(values_only=True))
    header_index = None
    time_col = subject_col = None
    round_cols = []

    for index, row in enumerate(rows[:20]):
        cells = [norm(value) for value in row]
        if "tempo" in cells and "disciplinas" in cells:
            header_index = index
            time_col = cells.index("tempo")
            subject_col = cells.index("disciplinas")
            for col, value in enumerate(cells):
                match = re.fullmatch(r"ciclo\s*(\d+)", value)
                if match:
                    round_cols.append((col, int(match.group(1))))
            break

    if header_index is None:
        return []

    sequence = []
    marked = []
    elapsed_times = False
    unknown = set()
    for row in rows[header_index + 1:]:
        if subject_col >= len(row) or time_col >= len(row):
            continue
        raw_subject = row[subject_col]
        hours = _hours(row[time_col])
        # A linha de total encerra o plano. A tabela abaixo resume aulas.
        if sequence and ((not raw_subject and hours > 0) or
                         norm(raw_subject) in {"total", "fim", "total geral"}):
            break
        if not raw_subject or hours <= 0:
            continue
        subject = _canonical_cycle_subject(raw_subject)
        if not subject:
            unknown.add(str(raw_subject).strip())
            continue
        base = {"subject": subject, "source_subject": str(raw_subject).strip(), "hours": hours}
        sequence.append(base)
        for col, round_no in round_cols:
            value = row[col] if col < len(row) else None
            if isinstance(value, (time, timedelta)):
                elapsed_times = True
            elif _has_marker(value):
                marked.append({"round": round_no, **base})

    if unknown:
        warnings.append("Disciplinas do ciclo sem correspondência e não importadas: " +
                        ", ".join(sorted(unknown)))
    if elapsed_times:
        warnings.append("Os tempos nas colunas CICLO representam execução. O plano usa a sequência completa uma vez. Apenas Registro_Tempos alimenta o histórico.")
        return [{"round": 1, **item} for item in sequence]
    if marked:
        return marked
    if sequence:
        warnings.append("As colunas CICLO 1–10 estavam sem marcações; foi importada a sequência vertical da aba CICLO como um único ciclo.")
        return [{"round": 1, **item} for item in sequence]
    return []


def inspect_workbook(blob_b64, filename="workbook"):
    raw = _b64(blob_b64)
    try:
        wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=True, keep_vba=False)
    except Exception as exc:
        raise ValueError("Não foi possível ler a planilha: " + str(exc)[:180]) from None

    subjects = []
    cycles = []
    priorities = []
    sessions = []
    session_skipped = 0
    warnings = []
    try:
        visible = {SUBJECT_ALIASES[name] for name in wb.sheetnames
                   if name in SUBJECT_ALIASES and wb[name].sheet_state == "visible"}
        for sheet in wb.sheetnames:
            if sheet in SUBJECT_ALIASES:
                if wb[sheet].sheet_state != "visible" and SUBJECT_ALIASES[sheet] in visible:
                    warnings.append(f"{sheet}: aba oculta ignorada em favor da disciplina visível.")
                    continue
                items = _sheet_catalog(wb[sheet], SUBJECT_ALIASES[sheet])
                if items:
                    subjects.extend(items)
                else:
                    warnings.append(f"{sheet}: cabeçalho de aulas/assuntos não reconhecido.")

        if "CICLO" in wb.sheetnames:
            cycles = _cycle_catalog(wb["CICLO"], warnings)
        else:
            warnings.append("A aba CICLO não foi encontrada.")

        if "PRIORIDADES" in wb.sheetnames:
            priorities = _priority_catalog(wb["PRIORIDADES"])
        else:
            warnings.append("A aba PRIORIDADES não foi encontrada.")

        if "Registro_Tempos" in wb.sheetnames:
            sessions, session_skipped = _time_catalog(wb["Registro_Tempos"], warnings)

        if not subjects:
            warnings.append("Nenhuma aula foi extraída das abas de disciplinas.")
        if not cycles:
            warnings.append("Nenhuma alocação de ciclo foi identificada.")
        else:
            warnings.append("A planilha informa disciplina e duração, mas não a modalidade de estudo; as etapas importadas recebem Teoria como padrão e podem ser editadas depois.")
        if not priorities:
            warnings.append("Nenhuma prioridade manual foi identificada.")

        summary = {}
        for item in subjects:
            key = item["subject"]
            summary.setdefault(key, {"subject": key, "lessons": 0, "completed": 0})
            summary[key]["lessons"] += 1
            summary[key]["completed"] += int(item["progress"] >= 100)

        cycle_summary = {}
        for item in cycles:
            key = item["round"]
            cycle_summary.setdefault(key, {"round": key, "entries": 0, "hours": 0.0})
            cycle_summary[key]["entries"] += 1
            cycle_summary[key]["hours"] += item["hours"]

        session_summary = {}
        for item in sessions:
            key = item["subject"]
            session_summary.setdefault(key, {"subject": key, "sessions": 0, "minutes": 0})
            session_summary[key]["sessions"] += 1
            session_summary[key]["minutes"] += item["minutes"]

        question_attempts = []
        question_summary = {}
        for lesson_item in subjects:
            for attempt in lesson_item.get("question_attempts", []):
                record = {
                    "subject": lesson_item["subject"],
                    "lesson": lesson_item["lesson"],
                    "topic": lesson_item["topic"],
                    "cycle_number": attempt["cycle_number"],
                    "total": 10,
                    "correct": attempt["score"],
                }
                question_attempts.append(record)
                key = record["subject"]
                question_summary.setdefault(key, {
                    "subject": key, "attempts": 0, "total": 0, "correct": 0
                })
                question_summary[key]["attempts"] += 1
                question_summary[key]["total"] += 10
                question_summary[key]["correct"] += attempt["score"]

        for item in question_summary.values():
            item["rate"] = item["correct"] / item["total"] if item["total"] else None

        if question_attempts:
            warnings.append("As notas registradas nas colunas CICLO são importadas como lotes históricos de 10 questões por assunto, sem data. Entram no rendimento acumulado por assunto, mas não nas métricas diárias, semanais ou mensais.")
        warnings.append("Totais e rendimentos calculados por fórmulas no Excel não são importados como fatos. O CONTROLE MESTRE recalculará os indicadores a partir dos registros brutos importados.")

        safe_filename = str(filename or "workbook").replace("\\", "/").split("/")[-1][:180]
        return {
            "filename": safe_filename,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "sheets": wb.sheetnames,
            "subjects": subjects,
            "cycles": cycles,
            "priorities": priorities,
            "question_attempts": question_attempts,
            "question_summary": sorted(question_summary.values(), key=lambda x: x["subject"]),
            "question_count": len(question_attempts),
            "question_total": len(question_attempts) * 10,
            "question_correct": sum(item["correct"] for item in question_attempts),
            "question_rate": (sum(item["correct"] for item in question_attempts) / (len(question_attempts) * 10) if question_attempts else None),
            "sessions": sessions,
            "session_summary": sorted(session_summary.values(), key=lambda x: x["subject"]),
            "session_count": len(sessions),
            "session_minutes": sum(item["minutes"] for item in sessions),
            "session_skipped": session_skipped,
            "subject_summary": sorted(summary.values(), key=lambda x: x["subject"]),
            "cycle_summary": [cycle_summary[key] for key in sorted(cycle_summary)],
            "lesson_count": len(subjects),
            "completed_lessons": sum(item["progress"] >= 100 for item in subjects),
            "cycle_entries": len(cycles),
            "cycle_rounds": len(cycle_summary),
            "priority_count": len(priorities),
            "warnings": warnings,
        }
    finally:
        wb.close()


def _prepare_import_tables(c):
    c.execute("""CREATE TABLE IF NOT EXISTS excel_control_imports(
      id INTEGER PRIMARY KEY, digest TEXT NOT NULL UNIQUE, imported_at TEXT NOT NULL,
      lesson_rows INTEGER NOT NULL, cycle_rows INTEGER NOT NULL, filename TEXT NOT NULL,
      question_rows INTEGER NOT NULL DEFAULT 0, session_rows INTEGER NOT NULL DEFAULT 0)""")
    columns = {row[1] for row in c.execute("PRAGMA table_info(excel_control_imports)")}
    if "question_rows" not in columns:
        c.execute("ALTER TABLE excel_control_imports ADD COLUMN question_rows INTEGER NOT NULL DEFAULT 0")
    if "session_rows" not in columns:
        c.execute("ALTER TABLE excel_control_imports ADD COLUMN session_rows INTEGER NOT NULL DEFAULT 0")
    c.execute("""CREATE TABLE IF NOT EXISTS excel_control_priorities(
      id INTEGER PRIMARY KEY, digest TEXT NOT NULL, subject TEXT NOT NULL,
      subject_rank INTEGER NOT NULL, section_title TEXT NOT NULL,
      item_rank INTEGER NOT NULL, item TEXT NOT NULL, priority_label TEXT NOT NULL DEFAULT '',
      created_at TEXT NOT NULL,
      UNIQUE(digest, subject, item_rank, item))""")
    c.execute("""CREATE TABLE IF NOT EXISTS excel_control_question_history(
      id INTEGER PRIMARY KEY, digest TEXT NOT NULL, subject TEXT NOT NULL,
      lesson TEXT NOT NULL, topic TEXT NOT NULL, cycle_number INTEGER NOT NULL,
      total INTEGER NOT NULL, correct INTEGER NOT NULL, created_at TEXT NOT NULL,
      UNIQUE(digest, subject, lesson, topic, cycle_number))""")


def import_workbook(c, blob_b64, confirm=False, filename="Controle Excel"):
    if confirm is not True:
        raise ValueError("Confirmação explícita obrigatória.")

    report = inspect_workbook(blob_b64, filename=filename)
    digest = report["sha256"]
    _prepare_import_tables(c)
    existing = c.execute(
        "SELECT id,question_rows FROM excel_control_imports WHERE digest=?", (digest,)
    ).fetchone()
    already_imported = existing is not None

    from cycle_planner import prepare as cycle_prepare
    cycle_prepare(c)

    inserted_lessons = 0
    updated_progress = 0
    inserted_cycles = 0
    inserted_priorities = 0
    inserted_question_attempts = 0
    inserted_correct = 0
    inserted_sessions = 0
    inserted_session_minutes = 0
    now = datetime.now().astimezone().isoformat(timespec="seconds")

    try:
        c.execute("BEGIN IMMEDIATE")

        for item in report["subjects"]:
            cur = c.execute(
                """INSERT OR IGNORE INTO topics(subject,topic,lesson,progress,incidence,source)
                   VALUES(?,?,?,?,1,'excel-control-import')""",
                (item["subject"], item["topic"], item["lesson"], item["progress"]),
            )
            inserted_lessons += cur.rowcount
            if not cur.rowcount and item["progress"] > 0:
                changed = c.execute(
                    """UPDATE topics
                       SET progress=MAX(COALESCE(progress,0),?),
                           source=CASE WHEN COALESCE(source,'')='' THEN 'excel-control-import' ELSE source END
                       WHERE subject=? AND topic=? AND lesson=?
                         AND COALESCE(progress,0) < ?""",
                    (item["progress"], item["subject"], item["topic"], item["lesson"], item["progress"]),
                )
                updated_progress += changed.rowcount

        # Uma importação anterior pode já ter criado os ciclos. Não os duplica
        # ao sincronizar posteriormente o histórico de questões ou prioridades.
        c.execute("""CREATE TABLE IF NOT EXISTS excel_cycle_plans(
            signature TEXT PRIMARY KEY, digest TEXT NOT NULL)""")
        plan = [(x["round"], x["subject"], max(1, round(x["hours"]*2))) for x in report["cycles"]]
        signature = hashlib.sha256(repr(plan).encode()).hexdigest()
        new_plan = c.execute("INSERT OR IGNORE INTO excel_cycle_plans VALUES(?,?)",
                             (signature, digest)).rowcount
        if new_plan and not already_imported:
            cycle_ids = {}
            for item in report["cycles"]:
                round_no = int(item["round"])
                if round_no not in cycle_ids:
                    title = f"Ciclo importado da planilha — CICLO {round_no}"
                    cur = c.execute(
                        """INSERT INTO study_cycle_definitions(title,kind,parent_id,round_number,created_at)
                           VALUES(?,'Ciclo',NULL,1,?)""",
                        (title, now),
                    )
                    cycle_ids[round_no] = cur.lastrowid

                total_blocks = max(1, int(round(item["hours"] * 2)))
                position = c.execute(
                    "SELECT COALESCE(MAX(position),0)+1 FROM study_cycle_segments WHERE cycle_id=?",
                    (cycle_ids[round_no],),
                ).fetchone()[0]
                part = 1
                parts = math.ceil(total_blocks / 12)
                while total_blocks > 0:
                    blocks = min(12, total_blocks)
                    topic = "" if parts == 1 else f"Parte {part}/{parts} — duração importada do Excel"
                    c.execute(
                        """INSERT INTO study_cycle_segments(cycle_id,position,subject,topic,method,blocks)
                           VALUES(?,?,?,?,?,?)""",
                        (cycle_ids[round_no], position, item["subject"], topic, "Teoria", blocks),
                    )
                    inserted_cycles += 1
                    total_blocks -= blocks
                    position += 1
                    part += 1

        for item in report["priorities"]:
            cur = c.execute(
                """INSERT OR IGNORE INTO excel_control_priorities
                   (digest,subject,subject_rank,section_title,item_rank,item,priority_label,created_at)
                   VALUES(?,?,?,?,?,?,?,?)""",
                (digest, item["subject"], item["subject_rank"], item["section_title"],
                 item["item_rank"], item["item"], item["priority_label"], now),
            )
            inserted_priorities += cur.rowcount

        for item in report["question_attempts"]:
            previous = c.execute("""SELECT correct FROM excel_control_question_history
                WHERE subject=? AND lesson=? AND topic=? AND cycle_number=? LIMIT 1""",
                (item["subject"], item["lesson"], item["topic"], item["cycle_number"])).fetchone()
            if previous:
                if previous[0] != item["correct"]:
                    raise ValueError(f"Nota divergente em {item['subject']}, {item['lesson']}, ciclo {item['cycle_number']}. Confira a planilha. Nenhuma alteração foi salva.")
                continue
            cur = c.execute(
                """INSERT OR IGNORE INTO excel_control_question_history
                   (digest,subject,lesson,topic,cycle_number,total,correct,created_at)
                   VALUES(?,?,?,?,?,10,?,?)""",
                (digest, item["subject"], item["lesson"], item["topic"],
                 item["cycle_number"], item["correct"], now),
            )
            inserted_question_attempts += cur.rowcount
            inserted_correct += item["correct"] * cur.rowcount

        # O hash do arquivo muda a cada salvamento. Reconheça também
        # impressões antigas quando o registro continua na linha de origem.
        digests = [row[0] for row in c.execute("SELECT digest FROM excel_control_imports")]
        for item in report["sessions"]:
            legacy = (hashlib.sha256(
                f"{old}:session:{item['source_row']}:{item['started_at']}".encode()
            ).hexdigest() for old in digests)
            if any(c.execute("SELECT 1 FROM sessions WHERE fingerprint=?", (key,)).fetchone()
                   for key in legacy):
                continue
            fingerprint = hashlib.sha256(
                f"excel-session:{item['subject']}:{item['started_at']}".encode()
            ).hexdigest()
            notes = (
                f"Importado de Registro_Tempos, linha {item['source_row']}; "
                f"situação original: {item['status']}; duração original: "
                f"{int(item['duration_seconds'])} segundos. Método e tipo de dia não informados no Excel."
            )
            cur = c.execute(
                """INSERT OR IGNORE INTO sessions
                   (day,subject,topic,method,minutes,day_type,notes,source,fingerprint,cycle)
                   VALUES(?,?,'','Não informado',?,'Não informado',?,'excel-control-import',?,?)""",
                (item["day"], item["subject"], item["minutes"], notes, fingerprint, item["cycle"]),
            )
            inserted_sessions += cur.rowcount
            if cur.rowcount:
                inserted_session_minutes += item["minutes"]

        if already_imported:
            c.execute(
                """UPDATE excel_control_imports
                   SET question_rows=?,session_rows=session_rows+?
                   WHERE digest=?""",
                (c.execute(
                    "SELECT COUNT(*) FROM excel_control_question_history WHERE digest=?", (digest,)
                ).fetchone()[0], inserted_sessions, digest),
            )
        else:
            c.execute(
                """INSERT INTO excel_control_imports
                   (digest,imported_at,lesson_rows,cycle_rows,filename,question_rows,session_rows)
                   VALUES(?,?,?,?,?,?,?)""",
                (digest, now, inserted_lessons, inserted_cycles, report["filename"],
                 inserted_question_attempts, inserted_sessions),
            )
        c.commit()
    except Exception:
        c.rollback()
        raise

    synchronized = bool(updated_progress or inserted_priorities or inserted_question_attempts or inserted_sessions)
    return {
        "already_imported": already_imported,
        "synchronized": synchronized,
        "inserted_lessons": inserted_lessons,
        "updated_progress": updated_progress,
        "inserted_cycle_rows": inserted_cycles,
        "inserted_priorities": inserted_priorities,
        "inserted_question_attempts": inserted_question_attempts,
        "inserted_sessions": inserted_sessions,
        "inserted_session_minutes": inserted_session_minutes,
        "question_total": inserted_question_attempts * 10,
        "question_correct": inserted_correct,
        "report": report,
    }


def read_priorities(c):
    exists = c.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='excel_control_priorities'"
    ).fetchone()
    if not exists:
        return {"items": []}
    latest = c.execute(
        "SELECT digest FROM excel_control_imports ORDER BY imported_at DESC, id DESC LIMIT 1"
    ).fetchone()
    if not latest:
        return {"items": []}
    rows = c.execute(
        """SELECT subject,subject_rank,section_title,item_rank,item,priority_label
           FROM excel_control_priorities WHERE digest=?
           ORDER BY subject_rank,item_rank,id""",
        (latest["digest"],),
    ).fetchall()
    return {"items": [dict(row) for row in rows]}
