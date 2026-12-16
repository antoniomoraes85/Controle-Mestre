/** REST JSON same-origin. Sessões hospedadas usam cookie HttpOnly e token CSRF. */
function readCookie(name){
 const part=document.cookie.split('; ').find(x=>x.startsWith(name+'='));
 return part?decodeURIComponent(part.slice(name.length+1)):'';
}
export async function api(path,args){
 const isPost=args!==undefined;
 const headers=isPost?{'Content-Type':'application/json'}:{};
 if(isPost){
  const csrf=readCookie('cm_csrf');
  if(csrf)headers['X-CM-CSRF']=csrf;
 }
 const opts=isPost
  ?{method:'POST',headers,body:JSON.stringify(args),credentials:'same-origin'}
  :{method:'GET',credentials:'same-origin'};
 const resp=await fetch('/api/'+path,opts);
 let data;try{data=await resp.json()}catch{throw Error('Resposta inválida do servidor')}
 if(resp.status===401 && path!=='auth/login'){
  window.location.replace('/login');
  throw Error('Sessão encerrada. Entre novamente.');
 }
 if(!resp.ok)throw Error(data.error||`Erro HTTP ${resp.status}`);
 return data;
}
