import {api} from './http.js';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let selected=null,preview=null;
function toBase64(file){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result).split(',')[1]||'');reader.onerror=()=>reject(new Error('Falha ao ler o arquivo.'));reader.readAsDataURL(file);});}
export function renderExcelControl(container){
  container.innerHTML=`
  <section class="panel"><div class="panel-head"><div><h2>Importar controle Excel</h2><p>Traga o catálogo de aulas e a estrutura dos ciclos para o CONTROLE MESTRE.</p></div><span class="hint">XLSX / XLSM</span></div>
  <div class="panel-content">
    <div class="info-box">A importação lê nomes das abas, aulas, assuntos e alocações do ciclo. Não executa macros, não importa fórmulas como resultados e não apaga sessões, questões, revisões ou histórico existentes. O arquivo é processado localmente e não é enviado para serviços externos.</div>
    <div class="field" style="margin-top:16px"><label for="excel-control-file">Selecione sua planilha (.xlsx ou .xlsm)</label><input id="excel-control-file" type="file" accept=".xlsx,.xlsm"></div>
    <div class="form-actions"><button class="btn primary" id="excel-control-preview" disabled>Verificar planilha</button></div>
    <div id="excel-control-result" aria-live="polite"></div>
  </div></section>`;
  const input=container.querySelector('#excel-control-file'),btn=container.querySelector('#excel-control-preview'),out=container.querySelector('#excel-control-result');
  input.addEventListener('change',()=>{selected=input.files?.[0]||null;preview=null;btn.disabled=!selected;out.innerHTML='';});
  btn.addEventListener('click',async()=>{if(!selected)return;btn.disabled=true;out.textContent='Lendo e verificando a planilha…';try{
    const workbook=await toBase64(selected);preview={workbook,report:await api('excel/preview',{workbook})};
    const p=preview.report;
    out.innerHTML=`<div class="panel" style="margin-top:16px"><div class="panel-head"><h3>Resultado da verificação</h3><span class="tag high">Prévia</span></div><div class="panel-content">
      <div class="metrics"><article class="metric"><label>Abas identificadas</label><div class="num">${p.sheets.length}</div></article><article class="metric"><label>Aulas e assuntos</label><div class="num">${p.lesson_count}</div></article><article class="metric"><label>Alocações de ciclo</label><div class="num">${p.cycle_entries}</div></article></div>
      <p><b>Abas:</b> ${p.sheets.map(esc).join(' · ')}</p>
      ${p.warnings.length?`<div class="info-box">${p.warnings.map(esc).join('<br>')}</div>`:''}
      <p>Na confirmação, os assuntos serão adicionados ao catálogo e as alocações reconhecidas serão criadas como ciclos importados. Registros existentes não serão sobrescritos.</p>
      <div class="form-actions"><button class="btn ghost" id="excel-control-cancel">Cancelar</button><button class="btn primary" id="excel-control-import">Confirmar importação</button></div>
    </div></div>`;
    out.querySelector('#excel-control-cancel').addEventListener('click',()=>{preview=null;out.innerHTML='Importação cancelada.';});
    out.querySelector('#excel-control-import').addEventListener('click',async e=>{const b=e.currentTarget;b.disabled=true;b.textContent='Importando…';try{const result=await api('excel/import',{workbook:preview.workbook,confirm:true});out.innerHTML=`<div class="info-box"><b>Importação concluída.</b><br>Aulas/assuntos novos: ${result.inserted_lessons}.<br>Alocações de ciclo: ${result.inserted_cycle_rows}.${result.already_imported?' Este arquivo já havia sido importado.':''}</div>`;preview=null;}catch(err){b.disabled=false;b.textContent='Confirmar importação';out.insertAdjacentHTML('beforeend',`<p class="error">${esc(err.message)}</p>`);}});
  }catch(err){out.textContent=err.message;}finally{btn.disabled=!selected;}});
}
