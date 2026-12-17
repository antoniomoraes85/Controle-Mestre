/* CONTROLE MESTRE v0.5 — entrypoint incremental com módulos ES nativos.
   API local: sem dados fictícios e sem multiusuário nesta versão. */
import {escapeHTML,fmt,fmtInt,pct,fmtHour,shortDay,dateFmt,selectOptions} from './modules/format.js';
import {api} from './modules/http.js';
import {assessmentsView,mockForm,essayForm} from './modules/assessments.js';
import {adaptiveView} from './modules/adaptive.js';
import {sourcesView} from './modules/sources.js';
import {fiscalView,fiscalTodayPanel} from './modules/fiscal.js';
import {ankiBridgeView} from './modules/anki_bridge.js';
import {renderQuestionsPanel, renderCaderno, renderQuestionHistory} from './modules/questions.js';
import {renderStudyGuide} from './modules/study_guide.js';
import {renderStudyTime} from './modules/study_time.js';
import {createStudyTimer} from './modules/study_timer.js';
import {renderAnkiAnalytics} from './modules/anki_analytics.js';
import {renderAssessmentInsights, portugueseForm} from './modules/assessment_insights.js';
import {renderQuestionBankPerformance} from './modules/question_bank.js';
import {renderCurriculum} from './modules/curriculum.js';
import {renderCyclePlanner} from './modules/cycle_planner.js';
import {renderExcelControl} from './modules/excel_control.js';
import {afreView,bindAfre} from './modules/afre.js';
let afDay, questionLesson;
const $=(s,root=document)=>root.querySelector(s);
const $$=(s,root=document)=>Array.from(root.querySelectorAll(s));
const dayNames=['Dom','Seg','Ter','Qua','Qui','Sex','Sáb'];
const icons={home:'<path d="m3 10 9-7 9 7v10h-6v-6H9v6H3z"/>',today:'<rect x="4" y="4" width="16" height="17" rx="2"/><path d="M8 2v4m8-4v4M4 10h16m-12 5h8"/>',insights:'<path d="M4 20h16M6 17l4-5 4 3 4-9"/>',plan:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',chart:'<path d="M4 20V4m0 16h17M7 15l4-4 3 3 6-8"/>',subjects:'<path d="M5 3h14v18H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM3 18a3 3 0 0 1 3-3h13M8 7h8"/>',questions:'<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 1 1 5 2c-1 1-2 1.4-2 3m0 3h.01"/>',review:'<path d="M20 7v5h-5M4 17v-5h5"/><path d="M5 9a8 8 0 0 1 14-2l1 5M4 12l1 5a8 8 0 0 0 14-2"/>',archive:'<rect x="3" y="4" width="18" height="6" rx="1"/><path d="M5 10v10h14V10M10 15h4"/>',assess:'<path d="M4 5h16v14H4zM8 9h8M8 13h5"/>',settings:'<circle cx="12" cy="12" r="3"/><path d="m19 13 2-1-2-1-.8-2 1-2-2-2-2 1-2-.8-1-2-1 2-2 .8-2-1-2 2 1 2-.8 2-2 1 2 1 .8 2-1 2 2 2 2-1 2 .8 1 2 1-2 2-.8 2 1 2-2-1-2z"/>',cycle:'<path d="M3 12a9 9 0 1 1 9 9M3 5v7h7"/>',clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l4 3"/>'};
const icon=name=>`<svg viewBox="0 0 24 24" aria-hidden="true">${icons[name]||icons.home}</svg>`;
const nav=[['home','Minha meta','home'],['today','Estudar hoje','today'],['plan','Planejamento','plan'],['fiscal','Trilha Fiscal RS + SC','cycle'],['guide','Meu guia e incidências','subjects'],['insights','Inteligência de estudos','insights'],['chart','Desempenho','chart'],['subjects','Disciplinas','subjects'],['cycle','Ciclos','cycle'],['questions','Questões','questions'],['review','Revisões e Anki','review'],['assess','Simulados e redações','assess'],['sources','Materiais e TEC Concursos','subjects'],['excel','Importar planilha Excel','archive'],['archive','Arquivo','archive'],['settings','Configurações','settings']];
let state={ankiLive:null,data:null,page:'home',filter:'pending',fiscalPreview:null,fiscalWeek:null,timer:{started:null,elapsed:0},busy:false};
const views=Object.fromEntries(nav.map(x=>[x[0],x[1]]));
const actionBtn=(action,label='Acessar',extra='')=>`<button class="btn ${extra}" data-action="${escapeHTML(action)}">${escapeHTML(label)}</button>`;
function navMarkup(){return `<div class="nav-group-title">ORGANIZAÇÃO</div>`+nav.map((n,i)=>`${i===5?'<div class="nav-group-title" style="margin-top:18px">ANÁLISE E HISTÓRICO</div>':''}<button class="nav-item ${state.page===n[0]?'is-active':''}" data-page="${n[0]}" aria-current="${state.page===n[0]?'page':'false'}">${icon(n[2])}<span>${state.data?.afre&&n[0]==='fiscal'?'Edital e metas':n[1]}</span>${n[0]==='review'&&state.data?.metrics.overdue_reviews?`<span class="badge">${state.data.metrics.overdue_reviews}</span>`:''}</button>`).join('')}
function heading(title,sub,action=''){return `<div class="page-heading"><div><span class="eyebrow">SEFAZ-RS / CONTROLE MESTRE</span><h1>${escapeHTML(title)}</h1><p class="subtitle">${escapeHTML(sub)}</p></div><div class="heading-aside">${action||'<span class="pill"><span class="dot"></span> Preparação em andamento</span>'}</div></div>`}
const empty=(title,body,action='',label='Começar agora')=>`<div class="empty"><div class="empty-illustration">✦</div><h3>${escapeHTML(title)}</h3><p>${escapeHTML(body)}</p>${action?actionBtn(action,label,'primary'):''}</div>`;
function metric(label,value,caption,color,mark){return `<article class="metric ${color}"><span class="metric-icon" aria-hidden="true">${mark}</span><label>${escapeHTML(label)}</label><div class="num">${escapeHTML(value)}</div><small>${escapeHTML(caption)}</small></article>`}
function pItem(x,i,max){const sc=Math.max(0,Number(x.prioridade||0));const width=max?Math.min(100,100*sc/max):0;return `<div class="priority-item"><span class="rank">${i+1}</span><div class="grow"><b title="${escapeHTML(x.disciplina)}">${escapeHTML(x.disciplina)}</b><small>${x.questoes?`${fmtInt(x.questoes)} questões · ${pct(x.rendimento)}${x.questoes_historicas_excel?` · ${fmtInt(x.questoes_historicas_excel)} do Excel sem data`:''}`:'Sem diagnóstico de questões'}</small><div class="micro-progress"><span style="width:${width.toFixed(1)}%"></span></div></div><span class="num-badge">${fmt(sc)}</span></div>`}
function priorityPanel(rows,n=5){if(!rows.length)return empty('Sem disciplinas','Cadastre disciplinas para definir prioridades');const max=Math.max(...rows.map(x=>Number(x.prioridade||0)));return `<div class="panel-content">${rows.slice(0,n).map((x,i)=>pItem(x,i,max)).join('')}<p class="period-caption" style="margin-top:10px">Índice heurístico de necessidade. Sem questões suficientes, a posição é provisória.</p></div>`}
function activitiesTable(rows,includeDate=false){if(!rows.length)return empty('Nenhuma atividade neste período','Gere sua meta semanal para receber atividades por disciplina, assunto e modalidade.','plan','Montar planejamento');return `<div class="table-wrap"><table class="act-table"><thead><tr><th>Disciplina e assunto</th><th>Tipo</th>${includeDate?'<th>Data</th>':''}<th>Tempo</th><th>Status</th><th>Ação</th></tr></thead><tbody>${rows.map((x,i)=>`<tr><td><div class="subject-cell"><i class="bullet ${x.status==='Concluída'?'done':''}"></i><div><strong>${escapeHTML(x.subject)}</strong><small title="${escapeHTML(x.topic||'')}">${escapeHTML(x.topic||'Assunto a definir')}</small></div></div></td><td><span class="kind-chip ${x.method==='Revisão'?'revision':x.method==='Questões'?'quest':''}">${escapeHTML(x.method)}</span></td>${includeDate?`<td>${shortDay(x.day)}</td>`:''}<td>${fmtHour(x.target_minutes)}</td><td><span class="tag ${x.status==='Concluída'?'high':'warn'}">${escapeHTML(x.status)}</span></td><td><button class="task-check ${x.status==='Concluída'?'done':''}" data-action="toggle-task" data-id="${x.id}" data-status="${x.status==='Concluída'?'Pendente':'Concluída'}" title="${x.status==='Concluída'?'Reabrir tarefa':'Concluir tarefa'}">${x.status==='Concluída'?'✓':'○'}</button></td></tr>`).join('')}</tbody></table></div>`}
function chartSvg(series){if(!series.some(x=>x.minutes>0))return `<div class="chart">${empty('Sem histórico de horas','Seu gráfico aparecerá após você registrar as primeiras sessões.')}</div>`;const w=650,h=225,left=39,right=15,top=18,bottom=32;const max=Math.max(1,...series.map(x=>x.hours));const x=i=>left+(i*(w-left-right))/(series.length-1);const y=v=>h-bottom-(v/max)*(h-bottom-top);const pts=series.map((s,i)=>`${x(i).toFixed(1)},${y(s.hours).toFixed(1)}`).join(' ');const area=`M ${x(0)},${h-bottom} L ${pts.replace(/ /g,' L ')} L ${x(series.length-1)},${h-bottom} Z`;return `<div class="chart"><svg role="img" aria-label="Horas líquidas por semana" viewBox="0 0 ${w} ${h}" preserveAspectRatio="xMidYMid meet"><g>${[0,.5,1].map(r=>`<line x1="${left}" x2="${w-right}" y1="${y(max*r)}" y2="${y(max*r)}" class="light-line"/><text x="2" y="${y(max*r)+3}" class="chart-x">${fmt(max*r)}h</text>`).join('')}</g><path class="chart-fill" d="${area}"/><polyline class="chart-path" points="${pts}"/>${series.map((s,i)=>`<circle cx="${x(i)}" cy="${y(s.hours)}" r="3.2" fill="#FFD600"><title>${s.period}: ${fmt(s.hours)} horas</title></circle>${i%2===0?`<text class="chart-x" text-anchor="middle" x="${x(i)}" y="${h-9}">${s.period}</text>`:''}`).join('')}</svg></div>`}
function goalPanel(d){const tasks=d.plans,done=d.done,total=tasks.length;const progress=total?100*done/total:0,met=d.metrics;const pctTime=met.weekly_target?100*met.weekly_minutes/met.weekly_target:0;const focus=d.focus_on||'Suas disciplinas prioritárias';return `<div class="hero-grid"><section class="panel"><div class="panel-head"><div><h2>◧ &nbsp;Meta atual</h2><p>Seu plano semanal de atividades</p></div><span class="goal-state">Semana ${shortDay(d.week_start)} — ${shortDay(d.week_end)}</span></div><div class="goal-body"><div class="goal-top"><span class="goal-sequence">PLANO PESSOAL • SEFAZ-RS</span><span class="tag ${tasks.length?'high':'warn'}">${tasks.length?'Em andamento':'Aguardando planejamento'}</span></div><h2>${tasks.length?`Sua meta desta semana`:'Sua próxima etapa começa aqui'}</h2><p class="goal-note">${tasks.length?`${total} atividades distribuídas conforme sua disponibilidade e prioridades.`:'Gere seu planejamento para visualizar atividades específicas em cada matéria.'}</p><div class="goal-progress-row"><strong>${done} de ${total} atividades concluídas</strong><small>${fmt(progress)}% da meta de atividades</small></div><div class="progress-rail"><div class="progress-fill" style="width:${Math.min(100,progress)}%"></div></div><div class="goal-bottom"><span><strong>${fmtHour(met.weekly_minutes)}</strong> de ${fmtHour(met.weekly_target)} de estudo</span><span>${fmt(pctTime)}% da meta de horas</span></div><div class="goal-footer">${actionBtn(tasks.length?'today':'plan',tasks.length?'Ver minhas atividades →':'Criar planejamento →','primary')}<span class="goal-faint">${tasks.length?'Meta recalculável sem apagar atividades concluídas.':'Planejamento inicial baseado em pesos, não em dados inventados.'}</span></div></div></section><section class="panel next-card"><div class="panel-head"><h2>✧ &nbsp;Direção estratégica</h2><span class="hint">RECOMENDAÇÃO</span></div><div class="next-inner"><span class="next-step">PRÓXIMO FOCO</span><h3>${escapeHTML(focus)}</h3><p>${d.ranking[0]?.questoes>=15?`Desempenho em ${d.ranking[0].questoes} questões: ${pct(d.ranking[0].rendimento)}. Priorize pontos fracos e revise erros.`:'Prioridade inicial calculada a partir dos pesos estratégicos. Registre questões para calibrar seu plano com evidências.'}</p>${actionBtn('insights','Ver diagnóstico inteligente →','primary')}</div></section></div>`}
function heroBanner(d){const m=d.metrics;return `<section class="cm-new-hero" id="hero-banner" aria-label="Identidade e estratégia Controle Mestre">
<img class="cm-hero-photo" src="/assets/branding/banner_v085.webp" alt="Peão realista prateado em colisão com rei dourado, com o slogan O poder não está na peça. Está na estratégia de quem a move.">
<div class="cm-hero-copy">
  <span class="cm-hero-kicker">PLATAFORMA DE ESTUDOS • SEFAZ-RS</span>
  <h1 class="cm-hero-title"><span>CONTROLE</span> <strong>MESTRE</strong></h1>
  <p class="cm-hero-quote">O PODER NÃO ESTÁ NA PEÇA.<br><em>ESTÁ NA ESTRATÉGIA DE QUEM A MOVE.</em></p>
  <p class="cm-hero-support">Planejamento, execução e análise de resultados. Cada movimento tem um propósito.</p>
  <div class="hero-actions">
     <button class="btn primary" data-action="today">▶ Estudar hoje</button>
     <button class="btn ghost" data-action="guide">Meu guia de estudos</button>
     <span class="hero-pill-status">Meta semanal: ${fmtHour(m.weekly_target)}</span>
  </div>
</div>
<div class="cm-hero-art" aria-label="Animação de peão prateado avançando e derrubando o rei dourado em um tabuleiro de xadrez">
<svg class="cm-chess-motion" viewBox="0 0 640 330" role="img" aria-label="Peão de xadrez prateado avança e derruba rei dourado.">
<defs>
 <linearGradient id="cm-silver" x1="0" x2="1" y1="0" y2=".25">
  <stop offset="0" stop-color="#495668"/><stop offset=".18" stop-color="#ebf5fd"/>
  <stop offset=".45" stop-color="#8498ac"/><stop offset=".65" stop-color="#f6ffff"/>
  <stop offset="1" stop-color="#3b4555"/></linearGradient>
 <linearGradient id="cm-gold" x1="0" x2="1" y1="0" y2=".23">
  <stop offset="0" stop-color="#795012"/><stop offset=".2" stop-color="#fbe49a"/>
  <stop offset=".5" stop-color="#bd7d0f"/><stop offset=".72" stop-color="#ffe498"/>
  <stop offset="1" stop-color="#653b07"/></linearGradient>
 <radialGradient id="cm-floor"><stop offset="0" stop-color="#ccb277" stop-opacity=".25"/>
 <stop offset="1" stop-color="#06080a" stop-opacity="0"/></radialGradient>
 <filter id="cm-piece-shadow" x="-120%" y="-80%" width="320%" height="270%">
  <feGaussianBlur stdDeviation="4"/></filter>
 <filter id="cm-piece-glow"><feDropShadow dx="1.5" dy="3" stdDeviation="3" flood-opacity=".46"/></filter>
</defs>
<ellipse cx="330" cy="277" rx="300" ry="54" fill="url(#cm-floor)"/>
<path d="M30 277L570 277L640 323H0Z" fill="#191b1e" stroke="#8e7d49" stroke-opacity=".3"/>
<path d="M100 277L65 323M170 277L155 323M240 277L245 323M310 277L335 323M380 277L425 323M450 277L515 323M520 277L605 323" fill="none" stroke="#c9b280" stroke-opacity=".22"/>
<path d="M0 300H604M0 315H632" stroke="#c9b280" stroke-opacity=".12"/>
<ellipse cx="455" cy="281" rx="71" ry="11" fill="#020304" opacity=".5"/>
<ellipse class="cm-pawn-shadow" cx="120" cy="282" rx="49" ry="9" fill="#020304" opacity=".6"/>
<g class="cm-king-piece" filter="url(#cm-piece-glow)">
  <path d="M-51 -7Q-52 -18-40 -20L39 -20Q53 -18 51 -7L51 0L-51 0Z" fill="url(#cm-gold)" stroke="#f6d477" stroke-width="1.2"/>
  <ellipse cx="0" cy="-19" rx="46" ry="9" fill="url(#cm-gold)"/>
  <path d="M-34 -30Q-26 -45-20 -89L-30 -125Q-38 -137-29 -144L-13 -131L-5 -148L5 -148L13 -131L29 -144Q37 -137 30 -125L20 -89Q26 -45 34 -30Z" fill="url(#cm-gold)" stroke="#f7d97a" stroke-width="1.4"/>
  <path d="M-39 -33Q0 -43 39 -33L37 -22L-37 -22Z" fill="url(#cm-gold)"/>
  <path d="M-31 -104Q-5 -92 29 -104" fill="none" stroke="#fff5cf" opacity=".64" stroke-width="2.8"/>
  <ellipse cx="0" cy="-146" rx="24" ry="9" fill="url(#cm-gold)"/>
  <path d="M-5 -159L-5 -183L5 -183L5 -159M-15 -173H15" stroke="#fff1c8" stroke-width="8" stroke-linejoin="round" stroke-linecap="round"/>
  <path d="M-5 -159L-5 -183L5 -183L5 -159M-15 -173H15" stroke="#c38b28" stroke-width="4" stroke-linecap="round"/>
  <ellipse cx="0" cy="-31" rx="39" ry="7" fill="#fff0af" opacity=".3"/>
</g>
<g class="cm-pawn-piece" filter="url(#cm-piece-glow)">
  <path d="M-37 -9Q-40 -20-32 -26H32Q40 -20 37 -9V0H-37Z" fill="url(#cm-silver)" stroke="#f0faff" stroke-width="1.5"/>
  <ellipse cx="0" cy="-25" rx="34" ry="8" fill="url(#cm-silver)"/>
  <path d="M-26 -27Q-16 -42-12 -67Q-21 -75-17 -82H17Q21 -75 12 -67Q16 -42 26 -27Z" fill="url(#cm-silver)" stroke="#f4feff" stroke-width="1.4"/>
  <ellipse cx="0" cy="-84" rx="28" ry="7" fill="url(#cm-silver)"/>
  <circle cx="0" cy="-112" r="27" fill="url(#cm-silver)" stroke="#e6f5ff" stroke-width="1.4"/>
  <ellipse cx="-9" cy="-123" rx="9" ry="13" fill="#fff" opacity=".45" transform="rotate(-25 -9 -123)"/>
</g>
<g class="cm-chess-impact"><circle cx="395" cy="230" r="12" fill="#f3d17c" opacity=".7"/>
 <path d="M395 195V180M405 203L416 193M407 220H424M379 207L365 196" stroke="#ffe9a7" stroke-width="4" stroke-linecap="round"/></g>
</svg>
<span class="cm-duel-caption">UM MOVIMENTO MUDA O JOGO.</span>
</div>
</section>`}
function overviewView(d){const m=d.metrics;const activeDays=new Set(d.sessions.filter(s=>s.day>=d.week_start&&s.day<=d.today).map(s=>s.day)).size;const average=activeDays?m.weekly_minutes/activeDays:0;const tasks=state.filter==='pending'?d.plans.filter(x=>x.status!=='Concluída'):d.plans;return `${heroBanner(d)}${heading('Painel geral','Planeje com clareza, execute com constância e acompanhe o que realmente importa.',`<div class="heading-actions"><span class="pill"><span class="dot"></span> Pré-edital · SEFAZ-RS</span>${actionBtn('today','+ Registrar estudo','ghost')}</div>`)}${goalPanel(d)}${fiscalTodayPanel(d.fiscal,d.today)}<div class="metrics">${metric('Meu rendimento · 30 dias',pct(m.last30_questions.rate),m.last30_questions.rate==null?'Aguardando questões':'Acertos por questão','blue','◈')}${metric('Horas líquidas · semana',fmtHour(m.weekly_minutes),`Meta ${fmtHour(m.weekly_target)}`,'green','◷')}${metric('Questões resolvidas',fmtInt(m.week_questions.total),`${fmtInt(m.week_questions.correct)} acertos na semana`,'orange','✓')}${metric('Média por dia de estudo',fmtHour(Math.round(average)),activeDays?`${activeDays} dias ativos na semana`:'Nenhum dia ativo na semana','yellow','⌛')}</div><div class="content-grid"><section class="panel"><div class="panel-head"><div><h2>Atividades da minha meta</h2><p>Marque o que foi concluído para atualizar o progresso</p></div><span class="pill muted">${d.done} / ${d.plans.length} concluídas</span></div><div class="panel-content" style="padding-bottom:0"><div class="tabstrip"><button class="tab ${state.filter==='pending'?'active':''}" data-action="filter-pending">Pendentes</button><button class="tab ${state.filter==='all'?'active':''}" data-action="filter-all">Todas as atividades</button></div></div>${activitiesTable(tasks.slice(0,7),true)}${d.plans.length>7?`<div class="panel-content">${actionBtn('today','Visualizar todas →','ghost small')}</div>`:''}</section><section class="panel"><div class="panel-head"><div><h2>Prioridades por disciplina</h2><p>O que exige mais atenção no momento</p></div><span class="hint">ÍNDICE DE NECESSIDADE</span></div>${priorityPanel(d.ranking)}</section></div><div class="small-grid"><section class="panel"><div class="panel-head"><div><h2>Evolução da carga de estudos</h2><p>Horas líquidas registradas nas últimas 12 semanas</p></div><span class="hint">12 SEMANAS</span></div><div class="panel-content">${chartSvg(d.weeks)}</div></section><section class="panel"><div class="panel-head"><div><h2>Situação da preparação</h2><p>Indicadores que merecem acompanhamento</p></div></div><div class="panel-content"><div class="activity-list"><div class="activity-row"><div><b>Revisões pendentes vencidas</b><small>Revisões que ultrapassaram a data programada</small></div><strong>${m.overdue_reviews}</strong></div><div class="activity-row"><div><b>Flashcards Anki · semana</b><small>Dados importados do Anki, sem somar horas duas vezes</small></div><strong>${fmtInt(m.anki_cards)}</strong></div><div class="activity-row"><div><b>Questões · mês</b><small>Questões com resultado efetivamente registrado</small></div><strong>${fmtInt(m.month_questions.total)}</strong></div></div></div></section></div>`}
function todayView(d){let tasks=d.plans.filter(x=>x.day===d.today);const row=d.days.find(x=>x.day===d.today);return `${heading('Estudar hoje','Atividades objetivas e acompanhamento do tempo de estudo.',`<div class="heading-actions">${actionBtn('open-session','+ Registrar sessão','primary')}${actionBtn('questions-form','+ Questões','ghost')}</div>`)}<div class="info-box">Hoje: <b>${dateFmt(d.today)}</b> · Tipo de dia: <b>${escapeHTML(row?.kind||'Livre leve')}</b> · Disponibilidade prevista: <b>${fmtHour(row?.cap_minutes||0)}</b>. O cronômetro permanece acessível no topo.</div><section class="panel"><div class="panel-head"><div><h2>Atividades planejadas para hoje</h2><p>Concluir uma meta não contabiliza automaticamente minutos de estudo.</p></div><span class="pill muted">${tasks.filter(x=>x.status==='Concluída').length} de ${tasks.length}</span></div>${activitiesTable(tasks)}</section>${fiscalTodayPanel(d.fiscal,d.today)}<div style="height:17px"></div><div class="small-grid"><section class="panel"><div class="panel-head"><h2>Registrar sessão de estudo</h2></div><div class="panel-content"><p class="subtitle" style="margin-bottom:20px">Registre disciplina, assunto e tempo líquido. Revise a sugestão de tipo de dia, principalmente quando estiver de plantão.</p>${actionBtn('open-session','Registrar minha sessão','primary')}</div></section><section class="panel"><div class="panel-head"><h2>Revisões pendentes</h2><span class="hint">${d.reviews.length} próximas</span></div><div class="panel-content">${d.reviews.length?d.reviews.slice(0,3).map(x=>`<div class="priority-item"><span class="rank">◷</span><div class="grow"><b>${escapeHTML(x.subject)}</b><small>${escapeHTML(x.topic)} · ${dateFmt(x.due_on)}</small></div></div>`).join(''):empty('Tudo em dia por enquanto','As revisões serão programadas conforme seus estudos.')}</div></section></div>`}
function planView(d){
const week=`<div class="info-box">A distribuição respeita limites por tipo de dia, como <b>plantões (máximo 2h)</b> e recuperação. As atividades já concluídas são preservadas no replanejamento.</div><div class="section-title"><h2>Disponibilidade da semana</h2><small>Semana ${shortDay(d.week_start)} a ${shortDay(d.week_end)}</small></div><div class="weekdays">${d.days.map(x=>`<div class="day-card"><h3>${dayNames[new Date(x.day+'T12:00:00').getDay()]}</h3><time>${dateFmt(x.day)}</time><span class="day-type">${escapeHTML(x.kind)}</span><strong class="day-duration">${fmtHour(x.cap_minutes)}</strong><button class="btn small" data-action="edit-day" data-day="${x.day}">Editar dia</button></div>`).join('')}</div><div style="height:18px"></div><section class="panel"><div class="panel-head"><h2>Atividades planejadas</h2><span class="hint">${d.plans.length} atividades</span></div>${activitiesTable(d.plans,true)}</section>`;
return `${heading('Planejamento de estudos','Escolha Semana fixa ou Por ciclos e monte seu roteiro com disciplinas, assuntos e modalidades.')}
 <section class="cm-plan-modes" aria-label="Modalidade do planejamento">
   <div><strong>Como você quer organizar seus estudos?</strong>
     <p>O modo escolhido permanece salvo. Alternar não exclui ciclos nem atividades semanais.</p></div>
   <div class="cm-plan-toggle" role="group" aria-label="Escolha a modalidade">
     <button type="button" class="btn cm-mode-option" data-action="planning-mode"
       data-mode="Semana fixa" aria-pressed="false">▦ SEMANA FIXA</button>
     <button type="button" class="btn cm-mode-option" data-action="planning-mode"
       data-mode="Ciclo" aria-pressed="false">↻ POR CICLOS</button>
   </div>
 </section>
 <div id="cm-plan-weekly" hidden>
   <div class="cm-week-heading">${actionBtn('generate','Recalcular esta semana','primary')}</div>
   ${week}
 </div>
 <div id="cm-plan-cyclic" hidden><div id="cm-plan-cycle-planner"></div></div>`
}
async function showPlanningMode(modeOverride){
 const weekly=$('#cm-plan-weekly'),cyclic=$('#cm-plan-cyclic');
 if(!weekly||!cyclic)return;
 const data=modeOverride?{mode:modeOverride}:await api('study-cycles');
 const cyclicSelected=data.mode==='Ciclo';
 weekly.hidden=cyclicSelected;cyclic.hidden=!cyclicSelected;
 for(const button of document.querySelectorAll('.cm-mode-option')){
   const selected=button.dataset.mode===(cyclicSelected?'Ciclo':'Semana fixa');
   button.classList.toggle('is-active',selected);
   button.setAttribute('aria-pressed',String(selected));
 }
 if(cyclicSelected)await renderCyclePlanner($('#cm-plan-cycle-planner'));
}
function chartView(d){const m=d.metrics;return `${heading('Análise de desempenho','Indicadores reais e tendências da sua preparação, sem comparações inventadas.') }<div id="study-time-report"></div><div class="metrics">${metric('Rendimento · 30 dias',pct(m.last30_questions.rate),'Questões respondidas','blue','◈')}${metric('Tempo líquido · mês',fmtHour(m.monthly_minutes),'Sessões registradas','green','◷')}${metric('Questões · mês',fmtInt(m.month_questions.total),'Volume registrado','orange','✓')}${metric('Revisões vencidas',fmtInt(m.overdue_reviews),'Controle de pendências','yellow','↻')}</div><div class="small-grid"><section class="panel"><div class="panel-head"><h2>Evolução de horas</h2><span class="hint">12 SEMANAS</span></div><div class="panel-content">${chartSvg(d.weeks)}</div></section><section class="panel"><div class="panel-head"><h2>Radar de desempenho</h2><span class="hint">POR DISCIPLINA</span></div>${d.ranking.filter(x=>x.questoes>=15).length>=3?`<div class="panel-content">${d.ranking.filter(x=>x.questoes>=15).sort((a,b)=>b.rendimento-a.rendimento).slice(0,8).map(x=>`<div class="priority-item"><div class="grow"><b>${escapeHTML(x.disciplina)}</b><div class="micro-progress"><span style="width:${(x.rendimento*100).toFixed(1)}%"></span></div></div><strong>${pct(x.rendimento)}</strong></div>`).join('')}</div>`:empty('Diagnóstico em construção','É necessário resolver ao menos 15 questões em três disciplinas para gerar um perfil comparativo confiável.')}</section></div><div style="height:16px"></div><section class="panel"><div class="panel-head"><h2>Desempenho por disciplina</h2><span class="hint">ACERTOS PONDERADOS</span></div>${rankTable(d.ranking)}</section>`}
function rankTable(rows){return `<div class="table-wrap"><table class="act-table"><thead><tr><th>Disciplina</th><th>Peso</th><th>Horas</th><th>Questões</th><th>Acertos</th><th>Progresso da teoria</th></tr></thead><tbody>${rows.map(x=>`<tr><td>${escapeHTML(x.disciplina)}</td><td>${fmt(x.peso)}</td><td>${fmt(x.horas)} h</td><td>${fmtInt(x.questoes)}</td><td>${pct(x.rendimento)}</td><td>${x.progresso===null?'—':fmt(x.progresso)+'%'}</td></tr>`).join('')}</tbody></table></div>${rows.some(x=>x.questoes_historicas_excel>0)?'<p class="subtitle">O acumulado por disciplina inclui questões históricas do Excel sem data; elas não entram nas métricas diárias, semanais ou mensais.</p>':''}`}
function subjectsView(d){return `${heading('Disciplinas e conteúdos','Clique em uma disciplina para consultar aulas, assuntos, incidência, importância, PDFs e rendimento.')}<div id="cm-subject-curriculum"></div>`}
function excelView(d){return heading('Importar planilha de controle','Migre o catálogo de aulas e a estrutura do ciclo da sua planilha, sem substituir seus históricos.')+'<div id="excel-control-panel"></div>'}
function cycleView(d){return `${heading('Ciclos e microciclos de estudos','Crie ciclos por matéria e microciclos por assunto, com modalidades e blocos de 30 minutos.')}<div id="cm-cycle-planner"></div>`}
function guideView(d){return `${heading('Meu guia de estudos e incidências','Crie um guia próprio, acompanhe progresso e consulte as fontes dos percentuais históricos.')}
<div id="curriculum-report"></div><div id="study-guide-panel"></div>`}
function questionsView(d){return `
  ${heading('Questões e caderno de erros','Registre resultados por bateria ou por questão, com causas detalhadas.')}
  <div id="question-registration"></div>
  <div class="metrics">
    ${metric('Questões · semana',fmtInt(d.metrics.week_questions.total),'Total de questões','orange','✓')}
    ${metric('Acertos · semana',fmtInt(d.metrics.week_questions.correct),'Respostas corretas','green','◈')}
    ${metric('Rendimento · semana',pct(d.metrics.week_questions.rate),'Taxa ponderada','blue','%')}
    ${metric('Rendimento · 30 dias',pct(d.metrics.last30_questions.rate),'Últimos 30 dias','yellow','↑')}
  </div>
  <div id="question-bank-report"></div>
  <section class="panel" id="historico-de-questoes">
    <div class="panel-head"><h2>Meu histórico de questões</h2>
      <span class="hint">REGISTROS ANTIGOS E DETALHADOS</span></div>
    <div class="panel-content" id="question-batches"></div>
  </section>
  <section class="panel">
    <div class="panel-head"><h2>Caderno de erros individuais</h2></div>
    <div class="panel-content" id="question-caderno"></div>
  </section>`}
function reviewsView(d){return `${heading('Revisões e Anki','Acompanhe retenção de conteúdo e revisões pendentes sem duplicar horas.')}${ankiBridgeView(d,state.ankiLive)}<div id="anki-analytics-report"></div><div class="info-box" style="margin:16px 0">Os dados das antigas importações CSV do Anki são mantidos no banco separadamente. As métricas acima mostram respostas recentes obtidas diretamente do AnkiConnect. A fila de revisões abaixo pertence ao CONTROLE MESTRE e não deve ser confundida com cartões vencidos no Anki.</div><div class="metrics">${metric('Revisões internas vencidas',fmtInt(d.metrics.overdue_reviews),'Pendências da agenda do CONTROLE MESTRE','yellow','↻')}</div><section class="panel"><div class="panel-head"><h2>Fila de revisões</h2><span class="hint">PRÓXIMAS ${d.reviews.length}</span></div>${d.reviews.length?`<div class="table-wrap"><table class="act-table"><thead><tr><th>Disciplina</th><th>Assunto</th><th>Prazo</th><th>Status</th><th>Ação</th></tr></thead><tbody>${d.reviews.map(x=>`<tr><td>${escapeHTML(x.subject)}</td><td>${escapeHTML(x.topic||'—')}</td><td>${dateFmt(x.due_on)}</td><td><span class="tag ${x.due_on<d.today?'warn':'high'}">${x.due_on<d.today?'Vencida':'Pendente'}</span></td><td><button class="task-check" data-action="complete-review" data-id="${x.id}">✓</button></td></tr>`).join('')}</tbody></table></div>`:empty('Nenhuma revisão pendente',`As sessões de teoria podem criar revisões automáticas ${d.afre?'D+1, D+7 e D+28':'D+1, D+7, D+15 e D+30'}.`)}</section>`}
function archiveView(d){return `${heading('Histórico de estudos','Registros efetivamente realizados e contabilizados no banco local.')}<section class="panel"><div class="panel-head"><h2>Últimas sessões registradas</h2><span class="hint">ÚLTIMOS 80 REGISTROS</span></div>${d.sessions.length?`<div class="table-wrap"><table class="act-table"><thead><tr><th>Disciplina</th><th>Assunto</th><th>Tipo</th><th>Data</th><th>Tempo líquido</th></tr></thead><tbody>${d.sessions.map(x=>`<tr><td>${escapeHTML(x.subject)}</td><td>${escapeHTML(x.topic||'—')}</td><td>${escapeHTML(x.method)}</td><td>${dateFmt(x.day)}</td><td>${fmtHour(x.minutes)}</td></tr>`).join('')}</tbody></table></div>`:empty('Ainda não existem sessões no histórico','Use o cronômetro do topo ou registre estudos manualmente.','open-session','Registrar sessão')}</section><p class="subtitle" style="margin-top:18px">O backup completo do banco e a importação Excel/Anki continuam disponíveis na versão Streamlit.</p>`}
function settingsView(d){return `${heading('Configurações da preparação','Ajuste sua meta semanal sem alterar sessões ou questões registradas.')}<section class="panel"><div class="panel-head"><h2>Meta de horas líquidas</h2></div><div class="panel-content"><form id="settings-form"><div class="fields"><div class="field"><label for="hours-set">Carga semanal prevista (horas)</label><input id="hours-set" name="hours" type="number" min="1" max="80" step="1" required value="${Math.round(d.metrics.weekly_target/60)}"></div></div><button class="btn primary" type="submit">Salvar meta semanal</button></form></div></section><div class="info-box" style="margin-top:17px">O acesso móvel privado usa o mesmo banco deste computador. Salve a sessão antes de mudar de dispositivo.</div>`}
function setupBrandLogo(){
 const img=document.querySelector('.cm-brand-photo');
 const container=img?.closest('.brand-link');
 if(!img||!container||container.dataset.cmLogoBound==='1')return;
 container.dataset.cmLogoBound='1';
 const show=()=>{if(img.naturalWidth>0)container.classList.add('cm-brand-loaded');};
 img.addEventListener('load',show,{once:true});
 if(img.complete)show();
}
function setupHeroParallax(){
 const hero=document.getElementById('hero-banner');
 if(!hero)return;
 const photo=hero.querySelector('.cm-hero-photo');
 if(photo){
   const activate=()=>{if(photo.naturalWidth)hero.classList.add('cm-banner-loaded');};
   photo.addEventListener('load',activate,{once:true});
   if(photo.complete)activate();
 }
 if(window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;
 hero.addEventListener('pointermove',event=>{
   const bounds=hero.getBoundingClientRect();
   const x=(event.clientX-bounds.left)/bounds.width-.5;
   const y=(event.clientY-bounds.top)/bounds.height-.5;
   hero.style.setProperty('--parallax-x',(x*14).toFixed(1)+'px');
   hero.style.setProperty('--parallax-y',(y*9).toFixed(1)+'px');
 });
 hero.addEventListener('pointerleave',()=>{
   hero.style.setProperty('--parallax-x','0px');
   hero.style.setProperty('--parallax-y','0px');
 });
}
function render(){const d=state.data;if(!d)return;setupBrandLogo();$('#side-nav').innerHTML=navMarkup();$('#crumb').textContent=views[state.page];const chips={home:overviewView,today:todayView,plan:planView,insights:d=>adaptiveView(d,{heading,actionBtn}),chart:chartView,subjects:subjectsView,cycle:cycleView,guide:guideView,questions:questionsView,review:reviewsView,assess:assessmentsView,sources:d=>sourcesView(d,{heading}),excel:excelView,fiscal:d=>fiscalView(d,{heading},state.fiscalPreview),archive:archiveView,settings:settingsView};const focused=d.afre&&['home','today','plan','fiscal','insights'].includes(state.page);
if(d.afre&&state.page==='fiscal')$('#crumb').textContent='Edital e metas';
$('#content').innerHTML=focused?afreView(d,state.page,{heading,metric,heroBanner},afDay):chips[state.page](d);
if(focused)bindAfre(day=>{afDay=day;render()});
if(d.afre&&state.page==='settings'){
 $('#content').insertAdjacentHTML('afterbegin','<a class="btn ghost" href="/migration">Backup e restauração</a>');
 $('#settings-form').innerHTML='<p>Plano ativo · 42 horas semanais, de segunda a sábado.</p>';
 $('.subtitle').textContent='SEFAZ-RS · Carga de estudo e cópias de segurança.';
}
if(d.afre&&state.page==='cycle')$('#content').insertAdjacentHTML('afterbegin','<div class="info-box">Para o ciclo de 30 dias, consulte Planejamento. Os ciclos manuais desta tela são independentes.</div>');
if(state.page==='guide')renderStudyGuide($('#study-guide-panel')).catch(e=>toast(e.message,true));
if(state.page==='guide')renderCurriculum($('#curriculum-report')).catch(e=>toast(e.message,true));
if(state.page==='subjects')renderCurriculum($('#cm-subject-curriculum'),{includeEmpty:true}).catch(e=>toast(e.message,true));
if(state.page==='cycle')renderCyclePlanner($('#cm-cycle-planner')).catch(e=>toast(e.message,true));
if(state.page==='excel')renderExcelControl($('#excel-control-panel'));
if(!d.afre&&state.page==='plan')showPlanningMode().catch(e=>toast('Não foi possível carregar o modo: '+e.message,true));
if(state.page==='home')setupHeroParallax();
if(d.afre&&state.page==='home')$('#content').querySelector('.af-actions')?.setAttribute('aria-label','Atalhos do plano');
if(state.page==='chart')renderStudyTime($('#study-time-report')).catch(e=>toast(e.message,true));
if(state.page==='review')renderAnkiAnalytics($('#anki-analytics-report')).catch(e=>toast(e.message,true));
studyTimer.update();
if(state.page==='assess'){
  $('#content').insertAdjacentHTML('beforeend','<div id="assessment-insights-report"></div>');
  renderAssessmentInsights($('#assessment-insights-report')).catch(e=>toast(e.message,true));
}
if(state.page==='questions'){
  const registration=$('#question-registration');
  const preset=questionLesson;
  questionLesson=null;
  renderQuestionsPanel(registration,d.subjects,load,preset).catch(e=>{
    registration.textContent='Não foi possível abrir o registro detalhado: '+e.message;
  });
  const caderno=$('#question-caderno');
  renderCaderno(caderno).catch(e=>{caderno.textContent='Erro ao carregar caderno: '+e.message;});
  const history=$('#question-batches');
  renderQuestionHistory(history).catch(e=>{history.textContent='Erro ao carregar histórico: '+e.message;});
  const banks=$('#question-bank-report');
  renderQuestionBankPerformance(banks).catch(e=>{banks.textContent='Erro ao carregar estatísticas: '+e.message;});
}
$('#today-chip').textContent=new Date(d.today+'T12:00:00').toLocaleDateString('pt-BR',{day:'2-digit',month:'short',year:'numeric'});$('#screen-overlay').classList.remove('show');$('#sidebar').classList.remove('open');initParallax()}
function initParallax(){const banner=$('#hero-banner');if(!banner)return;if(window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches)return;if(window.matchMedia&&window.matchMedia('(pointer: coarse)').matches)return;let ticking=false,mouseX=0,mouseY=0;function update(){banner.style.setProperty('--px',mouseX);banner.style.setProperty('--py',mouseY);ticking=false}banner.addEventListener('mousemove',e=>{const rect=banner.getBoundingClientRect();const x=((e.clientX-rect.left)/rect.width)*2-1;const y=((e.clientY-rect.top)/rect.height)*2-1;mouseX=Math.max(-1,Math.min(1,x));mouseY=Math.max(-1,Math.min(1,y));if(!ticking){requestAnimationFrame(update);ticking=true}},{passive:true});banner.addEventListener('mouseleave',()=>{mouseX=0;mouseY=0;if(!ticking){requestAnimationFrame(update);ticking=true}})}
async function load(){try{const d=await api('overview');if(state.fiscalWeek)d.fiscal=await api('fiscal/status',{week:state.fiscalWeek});state.data=d;render()}catch(e){$('#content').innerHTML=`<section class="panel"><div class="panel-content">${empty('Não foi possível carregar dados','Confira se o servidor local está iniciado. '+e.message)}</div></section>`;toast(e.message,true)}}
function navigate(page){afDay=null;state.page=page;state.filter='pending';window.location.hash=page;render();$('#content').focus({preventScroll:true});window.scrollTo(0,0)}
function toast(msg,isError=false){const el=$('#toast');el.textContent=msg;el.classList.toggle('error',isError);el.hidden=false;clearTimeout(toast.id);toast.id=setTimeout(()=>el.hidden=true,3600)}
function modal(title,body,onSubmit){$('#modal-title').textContent=title;$('#modal-body').innerHTML=body;$('#modal-backdrop').hidden=false;const fm=$('#modal-body form');if(fm){fm.addEventListener('submit',async e=>{e.preventDefault();if(state.busy)return;state.busy=true;try{await onSubmit(new FormData(fm));$('#modal-backdrop').hidden=true;await load();toast('Registro salvo com sucesso.')}catch(ex){toast(ex.message,true)}finally{state.busy=false}})}}
const baseFormActions='<div class="form-actions"><button class="btn ghost" type="button" data-action="close-modal">Cancelar</button><button class="btn primary" type="submit">Salvar</button></div>';
function sessionForm(minutes=50,fromTimer=false){const d=state.data,subject=d.subjects[0]?.name||'',kind=d.days.find(x=>x.day===d.today)?.kind||'Livre leve';modal('Registrar sessão de estudo',`<form><div class="fields"><div class="field"><label for="fs-sub">Disciplina</label><select id="fs-sub" name="subject" required>${selectOptions(d.subjects.map(x=>x.name),subject)}</select></div><div class="field"><label for="fs-method">Modalidade</label><select id="fs-method" name="method">${selectOptions(d.methods,'Teoria')}</select></div></div><div class="fields"><div class="field"><label for="fs-topic">Assunto</label><input id="fs-topic" name="topic" maxlength="200" placeholder="Ex.: Obrigação tributária"></div></div><div class="fields"><div class="field"><label for="fs-mins">Minutos líquidos</label><input id="fs-mins" name="minutes" type="number" min="1" max="600" value="${Math.min(600,Math.max(1,Math.ceil(minutes)))}" required></div><div class="field"><label for="fs-kind">Tipo de dia</label><select id="fs-kind" name="kind">${selectOptions(Object.keys(d.types),kind)}</select></div></div><label style="font-size:11px;color:#cbd7ae"><input type="checkbox" name="revisions"> Agendar revisões ${d.afre?'D+1, D+7 e D+28':'D+1, D+7, D+15 e D+30'}</label>${baseFormActions}</form>`,async f=>{await api('session',{subject:f.get('subject'),method:f.get('method'),topic:f.get('topic'),minutes:Number(f.get('minutes')),kind:f.get('kind'),revisions:f.has('revisions')});if(fromTimer){timer.elapsed=0;timer.startMs=0;timer.running=false;tick()}})}
function questionsForm(){const d=state.data;modal('Registrar questões',`<form><div class="fields"><div class="field"><label for="fq-sub">Disciplina</label><select id="fq-sub" name="subject" required>${selectOptions(d.subjects.map(x=>x.name),d.subjects[0]?.name)}</select></div><div class="field"><label for="fq-topic">Assunto</label><input id="fq-topic" name="topic" maxlength="200"></div></div><div class="fields"><div class="field"><label for="fq-n">Total de questões</label><input type="number" min="1" max="1000" id="fq-n" name="total" value="20" required></div><div class="field"><label for="fq-good">Acertos</label><input type="number" min="0" max="1000" id="fq-good" name="correct" value="0" required></div></div><div class="fields"><div class="field"><label for="fq-bank">Banca</label><input id="fq-bank" name="bank" value="FCC" maxlength="80"></div><div class="field"><label for="fq-platform">Plataforma</label><input id="fq-platform" name="platform" value="TEC Concursos" maxlength="80"></div></div><div class="fields"><div class="field"><label for="fq-err">Erro predominante</label><select id="fq-err" name="error_type">${selectOptions(['','Conceito','Atenção','Lei seca','Interpretação','Cálculo','Chute'],'')}</select></div></div>${baseFormActions}</form>`,async f=>{await api('questions',{subject:f.get('subject'),topic:f.get('topic'),total:Number(f.get('total')),correct:Number(f.get('correct')),bank:f.get('bank'),platform:f.get('platform'),error_type:f.get('error_type')})})}
function dayForm(day){const d=state.data;const row=d.days.find(x=>x.day===day);if(!row)return;modal('Disponibilidade • '+dateFmt(day),`<form><div class="fields"><div class="field"><label for="fd-kind">Tipo de dia</label><select id="fd-kind" name="kind">${selectOptions(Object.keys(d.types),row.kind)}</select></div><div class="field"><label for="fd-minutes">Tempo disponível (minutos)</label><input id="fd-minutes" name="minutes" type="number" min="0" max="360" value="${row.cap_minutes}" required></div></div><p class="subtitle">O limite por tipo de dia será aplicado automaticamente. Um dia Reset não exige estudo.</p>${baseFormActions}</form>`,async f=>{await api('day',{day,kind:f.get('kind'),minutes:Number(f.get('minutes'))})})}
const studyTimer=createStudyTimer({
  api,
  getSubjects:()=>state.data?.subjects||[],
  onSaved:async result=>{await load();toast(result.inserted?'Estudo registrado e somado ao histórico.':'Sessão já registrada anteriormente.');},
  onError:msg=>toast(msg,true)
});
async function handleAction(el){const action=el.dataset.action;try{
 if(action==='af-refresh'){afDay=null;await load();return}
 if(action.startsWith('af-')){
   const r=state.data.afre.groups.flatMap(g=>g.lessons).find(v=>v.id===Number(el.dataset.id));
   if(!r)throw Error('Atualize o edital para localizar a aula.');
   if(action==='af-time'){
     const method=el.closest('.af-row')?.querySelector('.af-method')?.value;
     studyTimer.beginLesson(r.subject,r.record,method||(r.progress>=100?'Revisão':'Teoria'));
     toast('Cronômetro iniciado · '+r.lesson);return;
   }
   if(action==='af-questions'){questionLesson=r;navigate('questions');return}
   if(action==='af-complete'&&confirm('Concluir '+r.lesson+' de '+r.subject+' hoje e agendar D+1, D+7 e D+28?')){
     const result=await api('afre/complete',{id:r.id});
     await load();toast(result.created?'Aula concluída · '+result.reviews+' revisões agendadas.':'Aula já concluída.');
   }
   return;
 }
 if(views[action]){navigate(action);return}
 if(action==='planning-mode'){
   const mode=el.dataset.mode;
   if(!['Semana fixa','Ciclo'].includes(mode))throw Error('Modalidade inválida.');
   await api('study-cycles/mode',{mode});
   await showPlanningMode(mode);
   toast(mode==='Ciclo'?'Modo por ciclos ativado. Monte seu roteiro abaixo.':'Modo semanal ativado.');
   return;
 }
 if(action==='filter-pending'||action==='filter-all'){state.filter=action==='filter-all'?'all':'pending';render();return}
 if(action==='close-modal'){$('#modal-backdrop').hidden=true;return}
 if(action==='open-session'){sessionForm();return}
 if(action==='questions-form'){questionsForm();return}
 if(action==='portuguese-form'){portugueseForm(modal,api);return}
 if(action==='portuguese-delete'){
   if(!confirm('Excluir definitivamente este resultado de prova de Português?'))return;
   await api('assessment/portuguese/delete',{id:Number(el.dataset.id)});
   await load();toast('Registro da prova excluído.');return;
 }
 if(action==='link-lesson'){
   const subject=el.dataset.subject||'',topic=el.dataset.topic||'';
   modal('Vincular caderno de questões à aula',`<form>
     <div class="fields"><div class="field"><label>Disciplina</label><input readonly name="subject" value="${escapeHTML(subject)}"></div>
     <div class="field"><label>Assunto</label><input readonly name="topic" value="${escapeHTML(topic)}"></div></div>
     <div class="field"><label>Nome do caderno</label><input required name="title" maxlength="180" value="${escapeHTML(topic)} — questões"></div>
     <div class="field"><label>URL HTTPS do caderno (TEC, QConcursos ou questo.es)</label><input required type="url" name="url" placeholder="https://www.tecconcursos.com.br/..."></div>
     ${baseFormActions}</form>`,async fd=>{await api('materials/lesson-link',{label:fd.get('title'),url:fd.get('url'),subject,topic});});
   return;
 }
 if(action==='mock-form'){mockForm(modal,api,async()=>{});return}
 if(action==='essay-form'){essayForm(modal,api,async()=>{});return}
 if(action==='assessment-delete'){
   if(!confirm('Excluir este registro? Esta operação não pode ser desfeita.'))return;
   await api('assessment/delete',{kind:el.dataset.kind,id:Number(el.dataset.id)});
   await load();toast('Registro excluído.');return;
 }
 if(action==='edit-day'){dayForm(el.dataset.day);return}
 if(action==='toggle-task'){await api('task/complete',{id:Number(el.dataset.id),status:el.dataset.status});await load();toast('Status da atividade atualizado.');return}
 if(action==='complete-review'){await api('review/complete',{id:Number(el.dataset.id)});await load();toast('Revisão concluída.');return}
 if(action==='apply-adaptive'){
    const p=state.data.adaptive_preview;
    const msg=`Aplicar ${p.task_count} atividades do plano inteligente? As tarefas PENDENTES da semana serão substituídas; as concluídas serão preservadas.`;
    if(!confirm(msg))return;
    await api('plan/adaptive',{week:state.data.week_start,confirm:true});
    await load();toast('Plano inteligente aplicado com sucesso.');navigate('plan');return;
 }
 if(action==='anki-check'){
   const result=await api('anki/check');state.ankiLive=result;render();toast('AnkiConnect detectado.');return;
 }
 if(action==='anki-sync'){
   if(!confirm('Sincronizar contagens dos baralhos atuais para o banco LOCAL? Não serão lidos textos dos cartões nem alterados agendamentos.'))return;
   const profile=prompt('Identificação do perfil Anki atualmente aberto (use nomes distintos para perfis distintos):','Principal');
   if(profile===null)return;
   const result=await api('anki/sync',{profile,confirm:true});state.ankiLive=null;await load();navigate('review');toast(`${result.subject_count} disciplinas sincronizadas.`);return;
 }
 if(action==='fiscal-activate'){
   if(!confirm('Ativar a trilha comum RS + SC? Serão cadastrados os assuntos-base sem apagar seus dados existentes.'))return;
   await api('fiscal/activate',{confirm:true});state.fiscalPreview=null;await load();toast('Trilha ativada.');navigate('fiscal');return;
 }
 if(action==='fiscal-week-this'||action==='fiscal-week-next'){
   const w=state.data.week_start;
   state.fiscalWeek=action==='fiscal-week-next'?new Date(new Date(w+'T12:00:00').getTime()+7*864e5).toISOString().slice(0,10):null;
   state.fiscalPreview=null;await load();navigate('fiscal');return;
 }
 if(action==='fiscal-preview-this'||action==='fiscal-preview-next'){
   const w=state.data.week_start;
   const week=action==='fiscal-preview-next'?new Date(new Date(w+'T12:00:00').getTime()+7*864e5).toISOString().slice(0,10):w;
   state.fiscalPreview=await api('fiscal/preview',{week});
   state.fiscalWeek=week;await load();navigate('fiscal');return;
 }
 if(action==='fiscal-apply'){
   const p=state.fiscalPreview;if(!p)return;
   if(!confirm(`Salvar ${p.task_count} atividades da semana de ${p.week_start}? A operação não altera os outros planos.`))return;
   await api('fiscal/apply',{week:p.week_start,confirm:true});state.fiscalWeek=p.week_start;
   state.fiscalPreview=null;await load();navigate('fiscal');toast('Plano da trilha salvo.');return;
 }
 if(action==='fiscal-complete'){
   const task=state.data.fiscal?.tasks?.find(x=>x.id===Number(el.dataset.id));if(!task)return;
   const question=task.method.includes('Questões');
   modal('Registrar atividade da Trilha Fiscal',`<form><div class="info-box"><b>${escapeHTML(task.subject)}</b> — ${escapeHTML(task.topic)}<br>${escapeHTML(task.method)} | Tempo previsto: ${task.minutes} min. Registre apenas tempo realmente estudado.</div><div class="field" style="margin-top:12px"><label>Minutos líquidos realmente estudados (0 se não medidos)</label><input type="number" name="minutes" min="0" max="600" value="0" required></div>${question?`<div class="fields"><div class="field"><label>Questões resolvidas (opcional)</label><input type="number" name="total" min="1" max="500" placeholder="Ex.: 12"></div><div class="field"><label>Acertos</label><input type="number" name="correct" min="0" max="500" placeholder="Ex.: 9"></div></div><div class="field"><label>Motivo predominante, se houve erros (não é diagnóstico por questão)</label><select name="error_type"><option value="">Não informado</option>${['Desconhecimento','Esquecimento','Confusão conceitual','Interpretação','Atenção','Cálculo','Gestão de tempo','Não identificado'].map(x=>`<option>${x}</option>`).join('')}</select></div>`:''}${baseFormActions}</form>`,async f=>{
       const t=f.get('total'),c=f.get('correct');
       await api('fiscal/complete',{id:task.id,minutes:Number(f.get('minutes')||0),
         total:t!==''?Number(t):null,correct:c!==''?Number(c):null,error_type:f.get('error_type')||'',day:state.data.today});
    });return;
 }
 if(action==='set-material-root'){
   const path=prompt('Cole o caminho completo da sua pasta MATERIAL TEÓRICO no Windows (sem mover nenhum PDF):', '');
   if(path===null||!path.trim())return;
   if(!confirm('Autorizar a leitura local de PDFs apenas desta pasta MATERIAL TEÓRICO? Não serão copiados ou enviados para a nuvem.'))return;
   await api('sources/root',{path:path.trim(),confirm:true});
   await load();navigate('sources');toast('Pasta configurada. Clique em Atualizar biblioteca.');return;
 }
 if(action==='open-material'){
    const id=Number(el.dataset.id);
    if(!Number.isInteger(id)||id<=0)throw Error('Material inválido.');
    try{
      await api('materials/open',{id,confirm:true});
      toast('PDF enviado ao leitor padrão do Windows.');
    }catch(err){
      if(confirm('Não foi possível abrir no leitor do Windows: '+err.message+'\\nDeseja baixar o PDF para abrir manualmente?')){
        window.location.href='/api/fiscal/pdf/'+id+'?download=1';
      }
    }
    return;
 }
 if(action==='autolink-materials'){
   if(!confirm('Analisar PDFs já catalogados e preencher somente disciplinas/assuntos vazios quando houver correspondência segura? Nenhum vínculo manual será substituído.'))return;
   const result=await api('sources/autolink',{confirm:true});
   await load();
   toast('Vínculos automáticos: '+result.subjects_assigned+' disciplinas, '+
      result.topics_assigned+' assuntos, '+result.types_assigned+' tipos. '+
      result.remaining_unlinked+' ainda exigem revisão.');
   return;
 }
 if(action==='scan-materials'){
   const result=await api('sources/scan',{});
   await load();toast(`${result.scanned} PDF(s) catalogado(s) · ${result.auto_linked?.topics_assigned||0} novo(s) assunto(s) vinculado(s). ${result.errors.length?' · '+result.errors.length+' aviso(s)':''}`);return;
 }
 if(action==='edit-material'){
   const item=state.data.sources.materials.find(x=>x.id===Number(el.dataset.id));if(!item)return;
   modal('Vincular aula ao edital',`<form><div class="fields"><div class="field"><label>Curso</label><input name="course" maxlength="180" value="${escapeHTML(item.course)}"></div><div class="field"><label>Aula</label><input name="lesson" maxlength="180" value="${escapeHTML(item.lesson)}"></div></div><div class="fields"><div class="field"><label>Disciplina</label><select name="subject"><option value="">— Escolher —</option>${state.data.subjects.map(x=>`<option value="${escapeHTML(x.name)}" ${x.name===item.subject?'selected':''}>${escapeHTML(x.name)}</option>`).join('')}</select></div><div class="field"><label>Assunto</label><input name="topic" maxlength="180" value="${escapeHTML(item.topic)}"></div></div><div class="field"><label>Tipo de material</label><select name="material_type">${selectOptions(['Teoria','Simplificado','Questões','Passo Estratégico','Bizu Estratégico'],item.material_type||'Teoria')}</select></div>${baseFormActions}</form>`,async f=>{await api('sources/material',{id:item.id,subject:f.get('subject'),topic:f.get('topic'),course:f.get('course'),lesson:f.get('lesson'),material_type:f.get('material_type')})});return;
 }
 if(action==='new-tec-bookmark'){
   modal('Salvar caderno TEC Concursos',`<form><div class="fields"><div class="field"><label>Título do caderno</label><input name="title" maxlength="180" required></div><div class="field"><label>URL oficial (https://www.tecconcursos.com.br/...)</label><input type="url" name="url" required></div></div><div class="fields"><div class="field"><label>Disciplina</label><select name="subject"><option value="">— Opcional —</option>${state.data.subjects.map(x=>`<option>${escapeHTML(x.name)}</option>`).join('')}</select></div><div class="field"><label>Assunto</label><input name="topic" maxlength="180"></div></div>${baseFormActions}</form>`,async f=>{await api('tec/bookmark',{title:f.get('title'),url:f.get('url'),subject:f.get('subject'),topic:f.get('topic')})});return;
 }
 if(action==='tec-preview'){
   const file=$('#tec-file')?.value;if(!file)return;
   const pre=await api('tec/preview',{file_name:file});
   const message=`${pre.rows} registros · ${pre.questions} questões · ${pre.correct} acertos. ${pre.already_imported?'Arquivo já importado.':'Confirme que nenhum desses resultados foi cadastrado manualmente.'}`;
   if(!confirm(message))return;
   const res=await api('tec/import',{file_name:file,confirm:true});await load();toast(`${res.inserted} blocos importados; ${res.skipped} ignorados.`);return;
 }
 if(action==='generate'){await api('plan/generate',{week:state.data.week_start});await load();toast('Planejamento da semana atualizado.');return}
 }catch(e){toast(e.message,true)}}
async function init(){
 const auth=await api('auth/me').catch(()=>null);
 if(auth&&!auth.required)$('#logout-btn').hidden=true;
 let hash=window.location.hash.replace('#','');if(views[hash])state.page=hash;$('#side-nav').addEventListener('click',e=>{const item=e.target.closest('[data-page]');if(item)navigate(item.dataset.page)});$('#content').addEventListener('click',e=>{const button=e.target.closest('[data-action]');if(button)handleAction(button)});$('#modal-backdrop').addEventListener('click',e=>{if(e.target===$('#modal-backdrop'))$('#modal-backdrop').hidden=true;const act=e.target.closest('[data-action]');if(act)handleAction(act)});$('#modal-close').addEventListener('click',()=>$('#modal-backdrop').hidden=true);$('#refresh-btn').addEventListener('click',load);$('#logout-btn')?.addEventListener('click',async()=>{try{await api('auth/logout',{});}finally{window.location.replace('/login')}});$('#nav-open').addEventListener('click',()=>{$('#sidebar').classList.add('open');$('#screen-overlay').classList.add('show')});$('#screen-overlay').addEventListener('click',()=>{$('#sidebar').classList.remove('open');$('#screen-overlay').classList.remove('show')});studyTimer.init();document.addEventListener('keydown',e=>{if(e.key==='Escape'){$('#modal-backdrop').hidden=true;$('#sidebar').classList.remove('open');$('#screen-overlay').classList.remove('show')}});$('#content').addEventListener('submit',async e=>{if(e.target.id==='settings-form'){e.preventDefault();try{await api('setting',{weekly_target_minutes:Number($('#hours-set').value)*60});await load();toast('Meta semanal atualizada.')}catch(x){toast(x.message,true)}}});await load()}
init();
// Reler o banco compartilhado ao voltar, sem perder formulários em edição.
document.addEventListener('visibilitychange',()=>{
 if(!document.hidden&&state.data?.afre&&['home','today','insights','plan'].includes(state.page)
    &&$('#modal-backdrop').hidden&&!state.busy)load();
});
window.addEventListener('hashchange',()=>{
 const next=location.hash.slice(1)||'home';
 if(views[next]&&state.page!==next){afDay=null;state.page=next;render()}
});