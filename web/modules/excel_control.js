import {api} from './http.js';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let selected=null,preview=null;
function toBase64(file){
  return new Promise((resolve,reject)=>{
    const reader=new FileReader();
    reader.onload=()=>resolve(String(reader.result).split(',')[1]||'');
    reader.onerror=()=>reject(new Error('Falha ao ler o arquivo.'));
    reader.readAsDataURL(file);
  });
}
function prioritiesMarkup(items){
  if(!items?.length)return '<p class="subtitle">Nenhuma matriz de prioridades foi importada ainda.</p>';
  const groups=new Map();
  for(const item of items){
    if(!groups.has(item.subject))groups.set(item.subject,[]);
    groups.get(item.subject).push(item);
  }
  return [...groups.entries()].map(([subject,rows])=>`
    <details class="cm-curr-subject">
      <summary><div class="cm-curr-title"><strong>${esc(subject)}</strong>
        <span>${rows.length} prioridade(s) · posição geral ${rows[0].subject_rank}</span></div></summary>
      <div class="table-wrap"><table class="act-table"><thead><tr>
        <th>Ordem</th><th>Aula / assunto indicado</th><th>Classificação</th>
      </tr></thead><tbody>${rows.map(x=>`<tr><td>${x.item_rank}</td><td>${esc(x.item)}</td>
        <td>${esc(x.priority_label||'Não especificada')}</td></tr>`).join('')}</tbody></table></div>
    </details>`).join('');
}
export function renderExcelControl(container){
  container.innerHTML=`
  <section class="panel"><div class="panel-head"><div><h2>Importar controle Excel</h2>
    <p>Traga o catálogo de aulas, a sequência de ciclos e a matriz de prioridades para o CONTROLE MESTRE.</p>
  </div><span class="hint">XLSX / XLSM</span></div>
  <div class="panel-content">
    <div class="info-box">Confira a prévia antes de confirmar. A importação lê a planilha sem executar macros
      nem alterar o arquivo. Entram no histórico as sessões pausadas ou encerradas de pelo menos
      5 minutos. Tempos na aba CICLO não somam minutos ao histórico.</div>
    <div class="field" style="margin-top:16px"><label for="excel-control-file">Selecione sua planilha (.xlsx ou .xlsm)</label>
      <input id="excel-control-file" type="file" accept=".xlsx,.xlsm"></div>
    <div class="form-actions"><button class="btn primary" id="excel-control-preview" disabled>Verificar planilha</button></div>
    <div id="excel-control-result" aria-live="polite"></div>
    <div id="excel-control-saved-priorities" style="margin-top:18px"></div>
  </div></section>`;
  const input=container.querySelector('#excel-control-file');
  const btn=container.querySelector('#excel-control-preview');
  const out=container.querySelector('#excel-control-result');
  const saved=container.querySelector('#excel-control-saved-priorities');

  api('excel/priorities').then(data=>{
    saved.innerHTML=`<section class="panel"><div class="panel-head"><h3>Prioridades estratégicas importadas</h3>
      <span class="hint">${data.items.length} ITENS</span></div><div class="panel-content">
      ${prioritiesMarkup(data.items)}</div></section>`;
  }).catch(error=>{saved.textContent='Não foi possível carregar as prioridades: '+error.message;});

  input.addEventListener('change',()=>{
    selected=input.files?.[0]||null;
    preview=null;
    btn.disabled=!selected;
    out.innerHTML='';
  });

  btn.addEventListener('click',async()=>{
    if(!selected)return;
    if(selected.size>12*1024*1024){
      out.textContent='O arquivo excede o limite de 12 MB.';
      return;
    }
    btn.disabled=true;
    out.textContent='Lendo e verificando a planilha…';
    try{
      const workbook=await toBase64(selected);
      preview={workbook,report:await api('excel/preview',{workbook,filename:selected.name})};
      const p=preview.report;
      out.innerHTML=`<div class="panel" style="margin-top:16px"><div class="panel-head">
        <h3>Resultado da verificação</h3><span class="tag high">Prévia</span></div><div class="panel-content">
        <div class="metrics">
          <article class="metric"><label>Abas</label><div class="num">${p.sheets.length}</div></article>
          <article class="metric"><label>Aulas e assuntos</label><div class="num">${p.lesson_count}</div></article>
          <article class="metric"><label>Aulas marcadas concluídas</label><div class="num">${p.completed_lessons}</div></article>
          <article class="metric"><label>Etapas de ciclo</label><div class="num">${p.cycle_entries}</div></article>
          <article class="metric"><label>Prioridades</label><div class="num">${p.priority_count}</div></article>
          <article class="metric"><label>Questões históricas</label><div class="num">${p.question_total}</div></article>
          <article class="metric"><label>Tempo histórico válido</label><div class="num">${Math.floor(p.session_minutes/60)}h${String(p.session_minutes%60).padStart(2,"0")}</div></article>
        </div>
        <p><b>Plano de estudo</b> · ${p.cycle_summary.reduce((total, row) => total + row.hours, 0).toLocaleString('pt-BR')} h previstas · ${p.session_count} sessões válidas no histórico.</p>
        <p><b>Arquivo:</b> ${esc(p.filename)}</p>
        <p><b>Abas:</b> ${p.sheets.map(esc).join(' · ')}</p>
        <details><summary>Disciplinas e aulas reconhecidas</summary>
          <div class="table-wrap"><table class="act-table"><thead><tr><th>Disciplina</th><th>Aulas</th><th>Concluídas</th></tr></thead>
          <tbody>${p.subject_summary.map(x=>`<tr><td>${esc(x.subject)}</td><td>${x.lessons}</td><td>${x.completed}</td></tr>`).join('')}</tbody></table></div>
        </details>
        <details><summary>Etapas de ciclo reconhecidas</summary>
          <div class="table-wrap"><table class="act-table"><thead><tr><th>Ciclo</th><th>Etapas</th><th>Horas previstas</th></tr></thead>
          <tbody>${p.cycle_summary.map(x=>`<tr><td>${x.round}</td><td>${x.entries}</td><td>${Number(x.hours).toLocaleString('pt-BR',{maximumFractionDigits:1})}</td></tr>`).join('')}</tbody></table></div>
        </details>
        <details><summary>Tempos históricos por disciplina</summary>
          <div class="table-wrap"><table class="act-table"><thead><tr><th>Disciplina</th><th>Sessões</th><th>Tempo</th></tr></thead>
          <tbody>${p.session_summary.map(x=>`<tr><td>${esc(x.subject)}</td><td>${x.sessions}</td><td>${(x.minutes/60).toLocaleString('pt-BR',{maximumFractionDigits:1})} h</td></tr>`).join('')}</tbody></table></div>
          <p class="subtitle">${p.session_skipped} linha(s) excluída(s): zeradas, com menos de 5 minutos ou sem dados válidos.</p>
        </details>
        <details><summary>Questões históricas por disciplina (sem data)</summary>
          <div class="table-wrap"><table class="act-table"><thead><tr><th>Disciplina</th><th>Lotes</th><th>Questões</th><th>Acertos</th><th>Rendimento</th></tr></thead>
          <tbody>${p.question_summary.map(x=>`<tr><td>${esc(x.subject)}</td><td>${x.attempts}</td><td>${x.total}</td><td>${x.correct}</td><td>${Number(x.rate*100).toLocaleString('pt-BR',{maximumFractionDigits:1})}%</td></tr>`).join('')}</tbody></table></div>
        </details>
        <details><summary>Prévia das prioridades (até 12 primeiras)</summary>
          <div class="table-wrap"><table class="act-table"><thead><tr><th>Matéria</th><th>Ordem</th><th>Conteúdo</th><th>Prioridade</th></tr></thead>
          <tbody>${p.priorities.slice(0,12).map(x=>`<tr><td>${esc(x.subject)}</td><td>${x.item_rank}</td><td>${esc(x.item)}</td><td>${esc(x.priority_label||'—')}</td></tr>`).join('')}</tbody></table></div>
        </details>
        ${p.warnings.length?`<div class="info-box" style="margin-top:12px"><b>Atenção</b><ul>${p.warnings.map(x=>`<li>${esc(x)}</li>`).join('')}</ul></div>`:''}
        <p>Na confirmação, aulas, status de conclusão, ciclos e prioridades serão adicionados.
          O progresso importado pode elevar o progresso de um assunto, mas nunca reduzi-lo.
          As notas brutas das colunas CICLO entram como histórico de questões sem data; não entram nas métricas diárias/semanais/mensais. Sessões datadas PAUSADO/ENCERRADO com pelo menos 5 minutos são importadas; linhas zeradas/curtas são excluídas. Fórmulas não são migradas.</p>
        <div class="form-actions"><button class="btn ghost" id="excel-control-cancel">Cancelar</button>
          <button class="btn primary" id="excel-control-import">Confirmar importação</button></div>
      </div></div>`;

      out.querySelector('#excel-control-cancel').addEventListener('click',()=>{
        preview=null;
        out.innerHTML='Importação cancelada.';
      });
      out.querySelector('#excel-control-import').addEventListener('click',async event=>{
        const button=event.currentTarget;
        button.disabled=true;
        button.textContent='Importando…';
        try{
          const result=await api('excel/import',{
            workbook:preview.workbook,filename:selected.name,confirm:true
          });
          const title=result.already_imported
            ?(result.synchronized?'Planilha já importada; dados complementares sincronizados.':'Esta planilha já havia sido importada.')
            :'Importação concluída.';
          out.innerHTML=`<div class="info-box"><b>${title}</b><br>
            Aulas/assuntos novos: ${result.inserted_lessons}.<br>
            Progressos existentes atualizados: ${result.updated_progress||0}.<br>
            Etapas de ciclo criadas: ${result.inserted_cycle_rows}.<br>
            Prioridades importadas: ${result.inserted_priorities}.<br>
            Lotes de questões históricas importados: ${result.inserted_question_attempts||0} (${result.question_total||0} questões).<br>
            Sessões históricas importadas: ${result.inserted_sessions||0} (${((result.inserted_session_minutes||0)/60).toLocaleString('pt-BR',{maximumFractionDigits:1})} h).</div>`;
          preview=null;
          const data=await api('excel/priorities');
          saved.innerHTML=`<section class="panel"><div class="panel-head"><h3>Prioridades estratégicas importadas</h3>
            <span class="hint">${data.items.length} ITENS</span></div><div class="panel-content">
            ${prioritiesMarkup(data.items)}</div></section>`;
        }catch(error){
          button.disabled=false;
          button.textContent='Confirmar importação';
          out.insertAdjacentHTML('beforeend',`<p class="error">${esc(error.message)}</p>`);
        }
      });
    }catch(error){
      out.textContent=error.message;
    }finally{
      btn.disabled=!selected;
    }
  });
}
