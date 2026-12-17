import {escapeHTML as e,fmtHour as hm,pct,dateFmt,shortDay} from './format.js';

const button=(action,text,id='',style='ghost') =>
  `<button class="btn ${style}" data-action="${action}" data-id="${id}">${text}</button>`;
const box=(title,content)=>`<section class="panel af-box"><div class="panel-head"><h2>${e(title)}</h2></div><div class="panel-content">${content}</div></section>`;
const rate=x=>x.total?pct(x.correct/x.total):'Sem questões';
const lesson=(r,compact=false)=>`<article class="af-row">
 <div><small>${e(r.subject)} · ${e(r.lesson)} · ${r.progress>=100?'Concluída':'Em aberto'}</small>
 <p>${e(r.topic)}</p><small>${hm(r.minutes)} · ${r.total} questões · ${rate(r)}</small></div>
 <div class="af-actions"><select class="af-method" aria-label="Modalidade de estudo">
 ${['Teoria','Questões','Revisão','Caderno de erros','Lei seca','Simulado'].map(v=>`<option ${r.progress>=100&&v==='Revisão'?'selected':''}>${v}</option>`).join('')}</select>
 ${button('af-time','▶ Estudar',r.id,compact?'primary':'ghost')}
 ${button('af-questions','Questões',r.id)}
 ${r.progress>=100?'':button('af-complete','Concluir aula',r.id)}</div></article>`;

export function afreView(d,page,{heading,metric,heroBanner},selected){
 const a=d.afre;
 const day=a.days.find(v=>v.day===selected)||a.days.find(v=>v.day===a.selected);
 const all=a.groups.flatMap(g=>g.lessons);
 const byId=new Map(all.map(r=>[r.id,r]));
 const due=a.due;
 const pair=day.pair.map(id=>byId.get(id));
 const cycleDays=a.days.filter(v=>v.cycle===day.cycle);
 const cycleTotal=key=>hm(cycleDays.reduce((sum,v)=>sum+v[key],0));
 const pills=`<div class="af-actions">${button('open-session','+ Registrar sessão')}${button('review','Revisões · '+due.length)}
 ${button('fiscal','Edital e metas')}${button('questions','Questões')}${button('af-refresh','Atualizar')}</div>`;
 const agenda=()=>box('Agenda · ciclo '+day.cycle,`
 <p>${shortDay(cycleDays[0].day)} a ${shortDay(cycleDays.at(-1).day)} · ${cycleTotal('actual')} de ${cycleTotal('minutes')} no ciclo</p>
 <div class="af-actions"><label>Data <select id="af-day">${a.days.map(v=>`<option value="${v.day}" ${v===day?'selected':''}>${dateFmt(v.day)} · ${v.minutes?'7 h':'Descanso'}</option>`).join('')}</select></label>
 <strong>${hm(day.actual)} de ${hm(day.minutes)}</strong></div>
 ${d.today>a.end?'<p>Período encerrado.</p>':day.day!==d.today?'<p>Prévia. O cronômetro e a conclusão de aulas usam a data real.</p>':''}
 ${!day.minutes?'<p>Domingo livre. Revisões pendentes ficam na fila.</p>':`
 <p>05h30 e 07h15 · 90 min de teoria por disciplina. Às 09h, 60 min de revisão. Às 13h30, 90 min de questões. Às 15h15, 90 min de correção.</p>
 <small>As aulas sugeridas mudam com o progresso. Simulados substituem blocos.</small>
 ${pair.map(r=>lesson(r,true)).join('')||'<p>Teoria concluída. Retome questões e revisões.</p>'}`}
 ${due.length?`<h3>Revisar até hoje</h3>${due.slice(0,4).map(r=>`<div class="af-row"><span>${shortDay(r.due_on)} · ${e(r.subject)} · ${e(r.topic)}</span>${button('complete-review','Revisada',r.id)}</div>`).join('')}`:''}`);
 const ranking=()=>box('Prioridades da semana',`
 <p>A ordem considera carga restante, nível inicial, prioridades da planilha, intervalo sem estudo, revisões e acertos nos últimos 21 dias. Reservados ${a.transversal} min semanais para atividades transversais.</p>
 ${a.groups.map(g=>`<article class="af-row"><div><b>${e(g.name)}</b>
 <p>${e(g.level)} · ${hm(g.minutes)} de ${hm(g.goal)} · ${g.done}/${g.lessons.length} aulas</p>
 <small>${g.due} revisões devidas · ${g.total} questões · ${rate(g)} · ${g.reason}</small></div>
 ${g.next?button('af-time','▶ '+e(byId.get(g.next).lesson),g.next):button('review','Revisões')}</article>`).join('')}`);
 if(page==='fiscal')return heading('Edital verticalizado',a.done+' de '+a.count+' aulas concluídas. A conclusão agenda D+1, D+7 e D+28.')+
 `<div class="af-actions"><input type="search" id="af-find" placeholder="Buscar disciplina ou assunto" aria-label="Buscar no edital"></div>`+
 a.groups.map(g=>`<details class="panel af-box af-group"><summary>${e(g.name)} · ${g.done}/${g.lessons.length}</summary>
 <div class="panel-content">${g.priorities.length?`<details><summary>Prioridades importadas · ${g.priorities.length}</summary><ol>${g.priorities.map(x=>'<li>'+e(x)+'</li>').join('')}</ol></details>`:''}
 ${g.lessons.map(r=>lesson(r)).join('')}</div></details>`).join('');
 if(page==='insights')return heading('Ciclo adaptativo','Use o cronômetro na aula sugerida para registrar o tempo.')+ranking();
 if(page==='plan')return heading('Planejamento SEFAZ-RS','Segunda a sábado · 42 h por semana completa · 728 h no período')+agenda()+ranking();
 if(page==='today')return heading('Estudar hoje','Duas disciplinas principais e revisões por conteúdo.')+pills+agenda();
 const stats=`<div class="metrics">${metric('Período',hm(a.minutes),'Meta de '+hm(a.goal),'orange','◷')}
 ${metric('Semana',hm(a.groups.reduce((sum,g)=>sum+g.minutes,0)),'Meta de '+hm(d.metrics.weekly_target),'green','◷')}
 ${metric('Edital',a.done+' / '+a.count,'Aulas concluídas','yellow','✓')}
 ${metric('Acertos na semana',rate(d.metrics.week_questions),d.metrics.week_questions.total+' questões','blue','%')}</div>`;
 return heroBanner(d)+stats+pills+agenda()+box('Histórico anterior',`<p>${a.previous.sessions} sessões importadas · ${a.previous.correct} acertos em ${a.previous.total} questões sem data. Consulte Desempenho para ver os totais acumulados.</p>
 <a class="btn ghost" href="/migration">Backup e restauração</a>`);
}

export function bindAfre(changeDay){
 document.querySelector('#af-day')?.addEventListener('change',ev=>changeDay(ev.target.value));
 document.querySelector('#af-find')?.addEventListener('input',ev=>{
   const clean=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
   const term=clean(ev.target.value.trim());
   for(const group of document.querySelectorAll('.af-group')){
     let visible=false;
     for(const row of group.querySelectorAll('.af-row')){
       row.hidden=!clean(row.textContent).includes(term);
       visible ||= !row.hidden;
     }
     group.hidden=!visible;
     group.open=Boolean(term&&visible);
   }
 });
}
