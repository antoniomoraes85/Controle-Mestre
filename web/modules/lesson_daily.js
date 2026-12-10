/* Agenda diária recalculada com fatos reais. Não grava atividades fictícias. */
import {api} from './http.js';
import {escapeHTML as h,dateFmt} from './format.js';
const pct=r=>r==null?'Sem amostra':Math.round(r*100)+'%';
export async function renderLessonDaily(root,mode,reload){
 if(!root)return;
 try{
  const data=await api('lesson-daily');
  const rows=data.lessons||[];
  const btn=(label,action,id)=>`<button type="button" class="btn small" data-lesson-action="${action}" data-lesson-id="${h(id)}">${h(label)}</button>`;
  const summary=`<p>${data.seen_lessons}/${data.total_lessons} aulas com teoria confirmada · ${data.due_reviews} revisões devidas</p>`;
  if(mode==='today'){
   root.innerHTML=`<section class="panel"><div class="panel-head"><h2>Metas inteligentes por aula · hoje</h2><span class="hint">${data.planned_minutes} min sugeridos</span></div><div class="panel-content">${summary}<p>Orçamento livre: ${data.available_minutes} min. Revisões → questões de fixação/reforço → próxima aula. Sugestões recalculadas após registros; não substituem metas já gravadas.</p>${!rows.length?'<p>Catálogo privado ainda não instalado. Consulte Disciplinas e o guia de importação.</p>':''}${data.recommendations.length?`<div class="table-wrap"><table class="act-table"><thead><tr><th>Disciplina / aula</th><th>Meta</th><th>Motivo</th><th>Registrar</th></tr></thead><tbody>${data.recommendations.map(t=>`<tr><td>${h(t.subject)}<br><b>${h(t.lesson)} · ${h(t.topic)}</b></td><td>${h(t.method)} · ${t.minutes} min${t.target_questions?' · '+t.target_questions+' questões':''}</td><td>${h(t.reason)}</td><td>${t.method==='Teoria'?btn('Teoria vista','seen',t.lesson_id):t.method==='Questões'?btn('Registrar questões','questions',t.lesson_id):btn('Concluir revisão','review',String(t.review_id))}</td></tr>`).join('')}</tbody></table></div>`:'<p>Sem novas sugestões dentro do orçamento disponível. Verifique a disponibilidade ou os planos existentes.</p>'}<p class="subtitle">As metas não contabilizam horas. Registre o tempo real no formulário de sessão e use o identificador completo da aula como assunto.</p></div></section>`;
  }else{
   const groups=new Map();
   for(const r of rows){if(!groups.has(r.subject))groups.set(r.subject,[]);groups.get(r.subject).push(r);}
   root.innerHTML=`<section class="panel"><div class="panel-head"><h2>Controle individual de aulas</h2><span class="hint">TEORIA · QUESTÕES · REVISÕES</span></div><div class="panel-content">${summary}<p>Confirme apenas aulas realmente estudadas. Resultados anteriores são associados somente por correspondência inequívoca do assunto; sem associação, ficam no histórico original. A confirmação não mede domínio.</p>${!rows.length?'<p>Instale o CSV pessoal de aulas no diretório persistente catalogo; veja docs/catalogo/README.md no GitHub.</p>':''}${[...groups].map(([s,items])=>`<details><summary><b>${h(s)}</b> · ${items.filter(r=>r.seen_on).length}/${items.length} vistas</summary><div class="table-wrap"><table class="act-table"><thead><tr><th>Aula / assunto</th><th>Teoria</th><th>Questões</th><th>Tempo vinculado</th><th>Revisões</th><th>Ações</th></tr></thead><tbody>${items.map(r=>`<tr><td>${h(r.lesson)}<br><b>${h(r.topic)}</b><br><small>${h(r.record_topic)}</small></td><td>${r.seen_on?'Vista em '+h(dateFmt(r.seen_on)):'Não confirmada'}</td><td>${r.correct}/${r.questions} · ${pct(r.accuracy)}</td><td>${r.minutes} min</td><td>${r.completed_reviews} feitas · ${r.pending_reviews} pendentes (${r.due_reviews} devidas)</td><td>${r.seen_on?'':btn('Confirmar teoria','seen',r.id)} ${btn('Questões','questions',r.id)}</td></tr>`).join('')}</tbody></table></div></details>`).join('')}</div></section>`;
  }
  root.onclick=async e=>{
   const b=e.target.closest('[data-lesson-action]');if(!b||b.disabled)return;
   const action=b.dataset.lessonAction,id=b.dataset.lessonId;
   const r=rows.find(x=>x.id===id);
   b.disabled=true;
   try{
    if(action==='seen'&&r){
     const dt=prompt('Data em que a teoria foi realmente estudada (AAAA-MM-DD). Não credita horas.',data.day);
     if(dt===null)return;
     await api('lesson-daily/seen',{lesson_id:id,seen_on:dt,confirm:true});
    }else if(action==='questions'&&r){
     const total=prompt('Total de questões realmente respondidas:','15');if(total===null)return;
     const correct=prompt('Total de acertos:','');if(correct===null)return;
     const n=Number(total),good=Number(correct);
     if(!total.trim()||!correct.trim()||!Number.isInteger(n)||n<1||n>500||!Number.isInteger(good)||good<0||good>n)throw Error('Totais inválidos.');
     const request_id='lesson-'+crypto.randomUUID();
     await api('questions/batch',{subject:r.subject,topic:r.record_topic,day:data.day,total:n,correct:good,mode:'batch',request_id});
    }else if(action==='review'){
     if(!confirm('Confirmar revisão efetivamente realizada?'))return;
     await api('review/complete',{id:Number(id)});
    }else return;
    await reload();
   }catch(err){alert('Não foi possível registrar: '+err.message);}
   finally{b.disabled=false;}
  };
 }catch(err){root.textContent='Metas por aula indisponíveis: '+err.message;}
}
