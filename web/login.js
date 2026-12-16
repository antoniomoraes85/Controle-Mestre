const form=document.querySelector('#login-form');
const button=document.querySelector('#submit');
const message=document.querySelector('#message');
form.addEventListener('submit',async event=>{
 event.preventDefault();
 message.textContent='';
 button.disabled=true;
 button.textContent='Verificando…';
 try{
  const response=await fetch('/api/auth/login',{
   method:'POST',
   credentials:'same-origin',
   headers:{'Content-Type':'application/json'},
   body:JSON.stringify({
    username:form.elements.username.value.trim(),
    password:form.elements.password.value
   })
  });
  const data=await response.json();
  if(!response.ok)throw new Error(data.error||'Não foi possível entrar.');
  window.location.replace('/');
 }catch(error){
  message.textContent=error.message||'Falha de conexão. Tente novamente.';
  button.disabled=false;
  button.textContent='Entrar';
 }
});
