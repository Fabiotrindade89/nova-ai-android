// NOVA_LOCAL_CHAT_BEGIN
let novaLocalTurn=null,novaLocalImporting=false,novaLocalInfo=null,novaSelectionRevision=0,novaLocalManaging=false;
let novaModeReady=false,novaModeWrite=Promise.resolve();
function novaIsLocal(){return $('model').value==='local_gguf'}
function novaLocalState(text){if($('localState').textContent!==text)$('localState').textContent=text}
async function novaLocalRequest(path,data){
 let timer;const fallback=typeof AbortSignal.timeout!=='function'?new AbortController():null;
 const signal=fallback?(timer=setTimeout(()=>fallback.abort(),5000),fallback.signal):AbortSignal.timeout(5000);
 try{
  const response=await fetch(path,{method:data===undefined?'GET':'POST',headers:data===undefined?{}:{'Content-Type':'application/json'},body:data===undefined?undefined:JSON.stringify(data),signal});
  const value=await response.json();if(!response.ok){const error=new Error(value.error||'Operação local não concluída.');error.code=value.code;throw error}return value;
 }finally{if(timer)clearTimeout(timer)}
}
function novaLocalControls(){
 const local=novaIsLocal();$('localControls').hidden=!local&&!novaLocalTurn;
 for(const id of ['research','deep','structured','novaFreeRouter','fileQuick','searchTest','readTest'])$(id).disabled=local;
 if(!local)$('deep').disabled=!$('research').checked;
 const locked=novaLocalImporting||novaLocalManaging||busy||!!novaLocalTurn;
 $('localChoose').disabled=locked;
 $('localLibraryImport').disabled=locked;
 $('cloudModelAdvisor').hidden=local;
 for(const button of $('localLibraryList').querySelectorAll('button'))button.disabled=locked||button.dataset.active==='true';
 $('localStop').disabled=!novaLocalTurn;
 if(local){$('toolsSummary').textContent='IA Local · sem rede';$('status').textContent='IA Local — Offline · sem OpenRouter'}
}
async function novaRefreshLocal(restore=false){
 const before=novaSelectionRevision,preferencesBefore=novaPreferenceRevision;const state=await novaLocalRequest('/_nova/local/status');novaLocalInfo=state;
 if(restore&&before===novaSelectionRevision&&state.mode==='local_gguf'){
  $('model').value='local_gguf';updateFreeModelNotice();updateToolsSummary();
 }
 if(restore&&preferencesBefore===novaPreferenceRevision&&state.preferences){
  $('research').checked=state.preferences.research;
  if(window.novaApplyTheme)window.novaApplyTheme(state.preferences.theme);
  updateToolsSummary();
 }
 novaModeReady=true;
 $('localModel').textContent=state.model?state.model.label:'Nenhum GGUF selecionado.';
 if(state.busy){novaLocalTurn=state.turn;novaLocalState('O pedido anterior ainda está a terminar. Usa Parar e aguarda.')}
 else if(!busy&&!novaLocalImporting)novaLocalState(state.model?'Modelo pronto.':'Importa um GGUF compatível.');
 novaRenderModelLibrary(state);novaLocalControls();return state;
}
function novaLibraryMessage(text){$('localLibraryStatus').textContent=text}
function novaRenderModelLibrary(state){
 const list=$('localLibraryList'),catalog=$('localLibraryCatalog');
 const focused=document.activeElement;
 const focusKey=list.contains(focused)?focused.dataset.modelAction:null;
 let nextFocus=null;
 list.replaceChildren();catalog.replaceChildren();
 const installed=state.installed_models??[];
 if(!installed.length)advisorText(list,'Ainda não tens modelos importados.','hint');
 for(const model of installed){
  const row=document.createElement('div');row.className='model-line';
  const title=document.createElement('strong');
  title.textContent=model.label+(state.model?.sha256===model.sha256?' · Selecionado':'');
  const actions=document.createElement('div');actions.className='tool-buttons';
  for(const [action,label] of [['select','Usar modelo'],['remove','Remover']]){
   const button=document.createElement('button');button.type='button';button.textContent=label;
   button.dataset.active=String(action==='select'&&state.model?.sha256===model.sha256&&novaIsLocal());
   button.dataset.modelAction=action+model.sha256;
   button.setAttribute('aria-label',label+' '+model.label);
   button.onclick=()=>novaManageModel(action,model);
   actions.append(button);
   if(button.dataset.modelAction===focusKey)nextFocus=button;
  }
  row.append(title,actions);list.append(row);
 }
 for(const label of (state.accepted_models??[])){
  const item=document.createElement('li');item.textContent=label;catalog.append(item);
 }
 if(focusKey)(nextFocus?.dataset.active==='false'?nextFocus:$('localLibraryImport')).focus({preventScroll:true});
}
async function novaOpenModelLibrary(){
 novaLibraryMessage('A carregar modelos guardados…');
 if(!novaIsLocal())refreshModelAdvice();
 try{await novaRefreshLocal();novaLibraryMessage('')}
 catch(e){novaLibraryMessage('Não foi possível consultar os modelos guardados.')}
}
async function novaManageModel(action,model){
 if(novaLocalManaging||novaLocalImporting||busy||novaLocalTurn)return;
 if(action==='remove'&&!confirm('Remover '+model.label+' da NOVA? O ficheiro original em Transferências será preservado.'))return;
 novaLocalManaging=true;
 $('send').disabled=true;$('model').disabled=true;novaLocalControls();
 try{
  await novaLocalRequest('/_nova/local/model',{action,sha256:model.sha256});
  if(action==='select'&&!novaIsLocal()){
   $('model').value='local_gguf';$('model').dispatchEvent(new Event('change'));
   await novaModeWrite;
  }
  advisorSelection();
  await novaRefreshLocal();
  novaLibraryMessage(action==='select'?'Modelo selecionado para IA Local.':'Modelo removido da NOVA.');
 }catch(error){
  novaLibraryMessage(error.message);
  await novaRefreshLocal().catch(()=>{});
 }finally{
  novaLocalManaging=false;
  $('send').disabled=busy||novaLocalImporting;$('model').disabled=busy;
  novaLocalControls();
 }
}
window.novaLocalImportStarted=()=>{
 novaLocalImporting=true;$('send').disabled=true;
 novaLocalState('A importar e verificar o GGUF…');
 novaLibraryMessage('A importar e verificar o GGUF…');novaLocalControls();
};
window.novaLocalModelChanged=async imported=>{
 novaLocalImporting=false;$('send').disabled=busy;
 try{
  await novaRefreshLocal();
  novaLibraryMessage(imported?'GGUF verificado e guardado.':'Importação recusada. Confirma o ficheiro e o espaço disponível.');
 }catch(e){novaLibraryMessage('Não foi possível consultar o modelo.')}
};
function novaPickModel(){
 if(!busy&&!novaLocalImporting&&!novaLocalManaging&&!novaLocalTurn)location.assign('/_nova/android/local-model');
}
$('localChoose').onclick=novaPickModel;
$('localLibraryImport').onclick=novaPickModel;
$('localStop').onclick=async()=>{
 if(!novaLocalTurn)return;const stopping=novaLocalTurn;$('localStop').disabled=true;novaLocalState('A parar e a libertar o modelo…');
 try{
  await novaLocalRequest('/_nova/local/cancel',{turn:stopping});
  const state=await novaLocalRequest('/_nova/local/result?'+new URLSearchParams({turn:stopping}));
  if(!['loading','generating'].includes(state.state)&&novaLocalTurn===stopping){novaLocalTurn=null;novaLocalState('Pedido terminado; modelo libertado.');novaLocalControls()}
  else $('localStop').disabled=false;
 }
 catch(e){novaLocalState('Não foi possível confirmar Parar. Sair da aplicação também pede cancelamento.');$('localStop').disabled=false}
};
$('model').addEventListener('change',()=>{
 novaSelectionRevision++;
 if(novaLocalInfo)novaRenderModelLibrary(novaLocalInfo);
 novaLocalControls();
 const mode=novaIsLocal()?'local_gguf':'cloud';
 novaModeWrite=novaModeWrite.catch(()=>{}).then(()=>novaLocalRequest('/_nova/local/mode',{mode}));
 novaModeWrite.catch(()=>novaLocalState('Não foi possível confirmar o modo. O envio não será repetido.'));
});
async function novaSendLocal(){
 if(busy||novaLocalImporting||novaLocalManaging)return;
 if(novaLocalTurn){
  try{const previous=await novaLocalRequest('/_nova/local/result?'+new URLSearchParams({turn:novaLocalTurn}));
   if(['loading','generating'].includes(previous.state)){novaLocalState('O pedido anterior ainda está ativo. Usa Parar e aguarda.');return}
   novaLocalTurn=null;
  }catch(error){if(error.code==='invalid_request')novaLocalTurn=null;else{novaLocalState('Confirma primeiro o estado do pedido anterior.');return}}
  if(busy)return;
 }
 const rawText=$('question').value;
 const text=rawText.trim();if(!text)return;
 if(novaDraftAttempts.length>=8){
  message('system','Dispensa um texto de envio anterior antes de enviar outra mensagem.');
  return;
 }
 if(!novaLocalInfo?.model){novaLocalState('Seleciona primeiro um GGUF compatível em Selecionar GGUF.');return}
 busy=true;novaSelectionRevision++;$('send').disabled=true;$('model').disabled=true;$('clearBtn').disabled=true;
 const revision=novaDraftInputRevision;
 const turn=crypto.randomUUID();
 const attempt={id:turn,text:rawText};
 novaDraftAttempts.push(attempt);
 novaLocalTurn=turn;
 $('question').value='';resizeComposer();const sent=message('user',text);const node=message('assistant','A preparar o pedido local…');
 const body=node.querySelector('.message-content');body.setAttribute('aria-live','off');
 let snapshot=null,committed=false,uncertain=false,submitted=false;
 novaLocalControls();
 const show=state=>{
  const follow=nearLatest();body.textContent=state.text||({loading:'A preparar o pedido local…',generating:'A preparar os primeiros tokens…'}[state.state]||'Sem texto de resposta.');
  if(state.chat_id)node.dataset.novaHistoryId=String(state.chat_id);
  novaLocalState({loading:'A preparar o pedido local…',generating:'A gerar no dispositivo…',cancelled:'Cancelado. Texto parcial guardado; modelo descarregado.',finished:state.source==='local_exact'?'Resposta exata guardada.':'Resposta guardada; modelo descarregado.',error:state.error||'A execução local falhou.',interrupted:'Pedido interrompido. Não foi reenviado.'}[state.state]||state.state);
  if(follow)chat.scrollTop=chat.scrollHeight;
 };
 try{
  await novaStoreDraft();await novaModeWrite;
  await novaLocalRequest('/_nova/local/mode',{mode:'local_gguf'});
  submitted=true;
  snapshot=await novaLocalRequest('/_nova/local/start',{turn,message:text,model:'local_gguf',research:false});show(snapshot);
  while(['loading','generating'].includes(snapshot.state)){
   await new Promise(resolve=>setTimeout(resolve,100));
   snapshot=await novaLocalRequest('/_nova/local/result?'+new URLSearchParams({turn}));show(snapshot);
  }
  committed=Number.isSafeInteger(snapshot.chat_id)&&snapshot.chat_id>0&&snapshot.persisted===true;
  const label=snapshot.state==='finished'
   ? (snapshot.source==='local_exact'?'IA Local — serviço exato no dispositivo':'IA Local — resposta não validada')
   : snapshot.state==='cancelled'?'IA Local — resposta interrompida':'IA Local — execução não concluída';
  body.replaceChildren(novaMarkdown('['+label+']\n'+(snapshot.text||snapshot.error||'Sem texto de resposta. Não foi reenviado.')));body.setAttribute('aria-live','polite');
  node.dataset.chatDeliveryState=committed?'committed':'unknown';
  if(committed)novaForgetAttempt(attempt);
  else novaShowRecoverableAttempt(attempt);
 }catch(error){
  // Cancel this ID only; never retry the inference or fall back to Cloud.
  if(submitted){
   try{await novaLocalRequest('/_nova/local/cancel',{turn})}catch(ignored){}
   try{
    snapshot=await novaLocalRequest('/_nova/local/result?'+new URLSearchParams({turn}));
    committed=Number.isSafeInteger(snapshot.chat_id)&&snapshot.chat_id>0&&snapshot.persisted===true;
    uncertain=['loading','generating'].includes(snapshot.state);
    if(committed)show(snapshot);
   }catch(unknown){uncertain=unknown.code!=='invalid_request'}
  }
  if(committed){novaForgetAttempt(attempt);message('system','Pedido local registado. Consulta o histórico para confirmar o texto final. Não houve reenvio nem chamada Cloud.')}
  else{
   sent.remove();node.remove();
   if(!uncertain&&novaShouldRestoreAttempt($('question').value,revision,novaDraftInputRevision)){
    novaForgetAttempt(attempt);$('question').value=rawText;resizeComposer();
   }else novaShowRecoverableAttempt(attempt);
   message('system','Envio local: '+error.message+' Consulta o histórico antes de reenviar.');
  }
  novaLocalState('Operação não confirmada. Consulta o histórico antes de tentar novamente.');
 }finally{
  if(!uncertain)novaLocalTurn=null;busy=false;$('send').disabled=false;$('model').disabled=false;$('clearBtn').disabled=false;novaLocalControls();
  novaStoreDraft().catch(novaDraftProblem);
 }
}
function novaSavePreferences(){
 novaPreferenceRevision++;
 const research=$('research').checked;
 const theme=document.documentElement.getAttribute('data-nova-theme')||'dark';
 novaPreferenceWrite=novaPreferenceWrite.catch(()=>{}).then(()=>novaLocalRequest('/_nova/preferences',{research,theme}));
 novaPreferenceWrite.catch(()=>message('system','Não foi possível guardar as preferências.'));
}
let novaPreferenceRevision=0,novaPreferenceWrite=Promise.resolve();
window.novaSavePreferences=novaSavePreferences;
$('research').addEventListener('change',novaSavePreferences);
const novaInitialMode=novaRefreshLocal(true).catch(()=>{
 novaLocalState('Não foi possível confirmar o modo. Reabre a NOVA.');
 message('system','Não foi possível confirmar o modo da aplicação. Reabre a NOVA.');
});
// NOVA_LOCAL_CHAT_END
