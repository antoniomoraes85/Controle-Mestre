import {api} from './modules/http.js';
const fileInput=document.querySelector('#database-file');
const previewButton=document.querySelector('#preview');
const restoreButton=document.querySelector('#restore');
const result=document.querySelector('#result');
let encodedDatabase='';
let previewReport=null;
function show(message){result.textContent=message;result.classList.remove('hidden')}
function formatCounts(counts){
 return Object.entries(counts||{}).map(([name,count])=>name+': '+Number(count).toLocaleString('pt-BR')).join('\n');
}
fileInput.addEventListener('change',()=>{
 encodedDatabase='';previewReport=null;restoreButton.disabled=true;
 const file=fileInput.files?.[0];
 previewButton.disabled=!file;
 show(file?('Arquivo selecionado: '+file.name+' ('+(file.size/1024/1024).toFixed(2)+' MB).'):'Selecione um backup.');
});
previewButton.addEventListener('click',async()=>{
 const file=fileInput.files?.[0];if(!file)return;
 if(file.size>40*1024*1024){show('O arquivo excede o limite de 40 MB.');return}
 previewButton.disabled=true;restoreButton.disabled=true;show('Validando integridade do banco…');
 try{
  const dataUrl=await new Promise((resolve,reject)=>{
   const reader=new FileReader();reader.onload=()=>resolve(String(reader.result));reader.onerror=()=>reject(Error('Falha ao ler o arquivo.'));reader.readAsDataURL(file);
  });
  encodedDatabase=dataUrl.split(',')[1]||'';
  previewReport=await api('admin/database/restore/preview',{database:encodedDatabase});
  show('BACKUP VÁLIDO\nTamanho: '+(previewReport.bytes/1024/1024).toFixed(2)+' MB\nTabelas: '+previewReport.tables+'\n\nRegistros encontrados:\n'+formatCounts(previewReport.counts)+'\n\nO banco online ainda não foi alterado.');
  restoreButton.disabled=false;
 }catch(error){encodedDatabase='';previewReport=null;show(error.message||'Não foi possível validar o backup.')}
 finally{previewButton.disabled=false}
});
restoreButton.addEventListener('click',async()=>{
 if(!encodedDatabase||!previewReport)return;
 const summary=formatCounts(previewReport.counts);
 if(!window.confirm('ATENÇÃO: esta ação substituirá os dados do banco online pelo backup selecionado. O sistema fará uma cópia do banco online antes da operação.\n\nRegistros do backup:\n'+summary+'\n\nDeseja continuar?'))return;
 restoreButton.disabled=true;previewButton.disabled=true;show('Restaurando o banco. Não feche esta página…');
 try{
  const restored=await api('admin/database/restore',{database:encodedDatabase,confirm:true});
  show('RESTAURAÇÃO CONCLUÍDA\n\nRegistros restaurados:\n'+formatCounts(restored.report?.counts)+'\n\nBackup anterior do ambiente online: '+(restored.previous_backup||'não disponível')+'\n\nA sessão será recarregada para atualizar o painel.');
  setTimeout(()=>window.location.replace('/'),1200);
 }catch(error){show(error.message||'Falha ao restaurar. O banco online deve permanecer preservado pelo backup anterior.')}
 finally{restoreButton.disabled=false;previewButton.disabled=false}
});
