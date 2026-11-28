"""Android-only NOVA UI audit corrections, applied after resilience adapter.

Do not change the Termux UI or backend. Every edit requires an exact upstream
anchor, so divergence fails the build rather than silently regressing behavior.
"""
from __future__ import annotations


def adapt_audit_ui(html: str) -> str:
    def once(old: str, new: str) -> None:
        nonlocal html
        count = html.count(old)
        if count != 1:
            raise ValueError(f"NOVA UI audit anchor count={count}: {old[:100]}")
        html = html.replace(old, new, 1)

    # P0: preserve a newly typed B while an earlier message A is awaiting a
    # response. An unmodified, empty composer can safely recover A inline.
    once(
        "async function send(){\n if(busy)return;",
        """let novaDraftInputRevision=0;
let novaDraftAttempts=[];
let novaDraftReady=false;
let novaDraftWarning=null;
let novaDraftQueue=Promise.resolve();
let novaDraftSaved='';
function novaDraftProblem(){
 if(novaDraftWarning?.isConnected)return;
 novaDraftWarning=message('system','Não foi possível guardar ou ler o rascunho no dispositivo.');
}
function novaStoreDraft(){
 const request=novaDraftQueue.catch(()=>{}).then(async()=>{
   const state={draft:$('question').value,attempts:novaDraftAttempts};
   const snapshot=JSON.stringify(state);
   if(snapshot===novaDraftSaved)return;
   await api('/_nova/draft',state);
   novaDraftSaved=snapshot;
 });
 novaDraftQueue=request;
 return request;
}
function novaForgetAttempt(attempt){
 novaDraftAttempts=novaDraftAttempts.filter(item=>item!==attempt);
}
function novaShowRecoverableAttempt(attempt){
 const recovery=message('system',
   'O texto de um envio anterior está disponível para copiar. Consulta o histórico antes de o repetir.');
 const previous=document.createElement('textarea');
 previous.className='nova-recover-draft';
 previous.value=attempt.text;previous.readOnly=true;previous.rows=3;
 previous.setAttribute('aria-label','Texto do envio anterior');
 const dismiss=document.createElement('button');
 dismiss.type='button';dismiss.className='tiny nova-dismiss-draft';
 dismiss.textContent='Dispensar texto guardado';
 dismiss.onclick=async()=>{
   dismiss.disabled=true;
   novaForgetAttempt(attempt);
   try{await novaStoreDraft();recovery.remove()}
   catch(e){
     novaDraftAttempts.push(attempt);
     dismiss.disabled=false;
     novaDraftProblem();
   }
 };
 recovery.querySelector('.message-content').append(previous,dismiss);
}
const novaEditor=$('question');
novaEditor.readOnly=true;
$('send').disabled=true;
get('/_nova/draft').then(state=>{
 novaEditor.value=state.draft;
 novaDraftAttempts=state.attempts;
 novaDraftSaved=JSON.stringify({draft:state.draft,attempts:state.attempts});
 for(const attempt of novaDraftAttempts)novaShowRecoverableAttempt(attempt);
 resizeComposer();
 novaDraftReady=true;
 novaEditor.readOnly=false;
 $('send').disabled=false;
}).catch(novaDraftProblem);
novaEditor.addEventListener('input',()=>{
 novaDraftInputRevision++;
 novaStoreDraft().catch(novaDraftProblem);
});
function novaShouldRestoreAttempt(currentText,sentRevision,currentRevision){
 return currentText===''&&sentRevision===currentRevision;
}
async function send(){
 if(busy||!novaDraftReady)return;""",
    )
    once(
        " const text=$('question').value.trim();if(!text)return;",
        """ const rawText=$('question').value;
 const text=rawText.trim();if(!text)return;
 if(novaDraftAttempts.length>=8){
   message('system','Dispensa um texto de envio anterior antes de enviar outra mensagem.');
   return;
 }""",
    )
    once(
        """ busy=true;$('send').disabled=true;$('question').value='';resizeComposer();
 const attemptedUserMessage=message('user',text);
 const wait=""",
        """ busy=true;$('send').disabled=true;
 const revisionAtSend=novaDraftInputRevision;
 const chatRequest={message:text,model:chosen,paid_consent:paying,
   auto_router:$('novaFreeRouter').checked,research:$('research').checked,
   deep:$('deep').checked,structured:$('structured').checked,attachment_ids:[...chosenFiles]};
 const attempt={id:crypto.randomUUID(),text:rawText};
 novaDraftAttempts.push(attempt);
 $('question').value='';resizeComposer();
 try{await novaStoreDraft()}catch(e){
   if(novaShouldRestoreAttempt(novaEditor.value,revisionAtSend,novaDraftInputRevision)){
     novaForgetAttempt(attempt);
     novaEditor.value=rawText;
     resizeComposer();
   }else novaShowRecoverableAttempt(attempt);
   novaStoreDraft().catch(novaDraftProblem);
   novaDraftProblem();
   busy=false;$('send').disabled=false;
   return;
 }
 const attemptedUserMessage=message('user',text);
 const wait=""",
    )
    once(
        "response=await api('/api/chat',{message:text,model:$('model').value,paid_consent:paying,"
        "auto_router:$('novaFreeRouter').checked,research:$('research').checked,deep:$('deep').checked,"
        "structured:$('structured').checked,attachment_ids:[...chosenFiles]});",
        "response=await api('/api/chat',chatRequest);",
    )
    once(
        """     attemptedUserMessage.remove();
     $('question').value=text;
     resizeComposer();
   }
   showChatDeliveryUnknown(e);""",
        """     attemptedUserMessage.remove();
     const editor=$('question');
     if(novaShouldRestoreAttempt(editor.value,revisionAtSend,novaDraftInputRevision)){
       // No new input since A was sent: safe to restore A into the editor.
       novaForgetAttempt(attempt);
       editor.value=rawText;
       resizeComposer();
       novaStoreDraft().catch(novaDraftProblem);
     }else{
       // B exists, or the user edited the field: never overwrite it.
       novaShowRecoverableAttempt(attempt);
     }
   }else novaShowRecoverableAttempt(attempt);
   showChatDeliveryUnknown(e);""",
    )
    once(
        "  wait.remove();\n  const delivery=chatDeliveryReceipt(response);",
        """  wait.remove();
  novaForgetAttempt(attempt);
  novaStoreDraft().catch(novaDraftProblem);
  const delivery=chatDeliveryReceipt(response);""",
    )
    # A completed request cannot steal focus from an open drawer, dialog or a
    # keyboard the person deliberately dismissed.
    once(
        "}finally{clearTimeout(slowStatus);busy=false;\n  $('send').disabled=false;$('question').focus()}",
        "}finally{clearTimeout(slowStatus);busy=false;\n  $('send').disabled=false}",
    )

    # P1: one authoritative overlay lifecycle shared by all existing drawers,
    # the navigation panel, Escape and the Android hardware/gesture Back hook.
    navigation_old = """const navBackdrop=$('navBackdrop');
function setToolsOpen(open){toolsPanel.hidden=!open;toolsToggle.setAttribute('aria-expanded',String(open));toolsToggle.setAttribute('aria-label',open?'Ocultar ferramentas':'Mostrar ferramentas')}
toolsToggle.addEventListener('click',()=>setToolsOpen(toolsPanel.hidden));
function setNavOpen(open){navBackdrop.classList.toggle('open',open);navBackdrop.setAttribute('aria-hidden',String(!open));$('openNav').setAttribute('aria-expanded',String(open));if(open)$('closeNav').focus();else $('openNav').focus()}
$('openNav').addEventListener('click',()=>setNavOpen(true));$('closeNav').addEventListener('click',()=>setNavOpen(false));
navBackdrop.addEventListener('click',e=>{if(e.target===navBackdrop)setNavOpen(false)});
for(const id of ['fileBtn','learningBtn','memoryBtn','labBtn'])$(id).addEventListener('click',()=>setNavOpen(false));
for(const id of ['fileDrawer','memoryDrawer','learningDrawer','labDrawer','usageDrawer','modelAdvisorDrawer'])$(id).addEventListener('click',e=>{if(e.target.id===id)e.target.classList.remove('open')});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){setToolsOpen(false);if(navBackdrop.classList.contains('open'))setNavOpen(false);for(const id of ['fileDrawer','memoryDrawer','learningDrawer','labDrawer','usageDrawer','modelAdvisorDrawer'])$(id).classList.remove('open')}});
"""
    navigation_new = """const navBackdrop=$('navBackdrop');
const novaDrawerIds=['fileDrawer','memoryDrawer','learningDrawer','labDrawer',
                     'usageDrawer','modelAdvisorDrawer'];
const novaDrawerReturnFocus=Object.create(null);
const novaAppRoot=document.querySelector('.app');
function novaActiveDrawer(){
 return novaDrawerIds.find(id=>$(id).classList.contains('open'))||null;
}
function novaSyncModalState(){
 const active=!!novaActiveDrawer();
 const navOpen=navBackdrop.classList.contains('open');
 if(novaAppRoot){
  novaAppRoot.inert=active||navOpen;
  novaAppRoot.setAttribute('aria-hidden',String(active||navOpen));
 }
 navBackdrop.inert=active;
 navBackdrop.setAttribute('aria-hidden',String(!navOpen));
 for(const id of novaDrawerIds){
  const panel=$(id),opened=panel.classList.contains('open');
  panel.inert=!opened;
  panel.setAttribute('aria-hidden',String(!opened));
  panel.setAttribute('aria-modal',String(opened));
 }
}
function setToolsOpen(open){
 toolsPanel.hidden=!open;
 toolsToggle.setAttribute('aria-expanded',String(open));
 toolsToggle.setAttribute('aria-label',open?'Ocultar ferramentas':'Mostrar ferramentas');
}
toolsToggle.addEventListener('click',()=>setToolsOpen(toolsPanel.hidden));
function setNavOpen(open,restoreFocus=true){
 if(open)setToolsOpen(false);
 navBackdrop.classList.toggle('open',open);
 $('openNav').setAttribute('aria-expanded',String(open));
 if(open)$('closeNav').focus({preventScroll:true});
 novaSyncModalState();
 if(!open&&restoreFocus&&!novaActiveDrawer())$('openNav').focus({preventScroll:true});
}
function novaSetDrawerOpen(id,open,trigger=null,restoreFocus=true){
 const backdrop=$(id);
 if(!backdrop)return;
 if(open){
  if(backdrop.classList.contains('open'))return;
  for(const other of novaDrawerIds){
   if(other!==id&&$(other).classList.contains('open'))
    novaSetDrawerOpen(other,false,null,false);
  }
  if(navBackdrop.classList.contains('open'))setNavOpen(false,false);
  const from=trigger||document.activeElement;
  novaDrawerReturnFocus[id]=navBackdrop.contains(from)?$('openNav'):from;
  backdrop.classList.add('open');
  backdrop.setAttribute('role','dialog');
  backdrop.setAttribute('aria-label',
   backdrop.querySelector('h2')?.textContent?.trim()||'Painel NOVA');
  backdrop.inert=false;
  backdrop.querySelector('.drawer button')?.focus({preventScroll:true});
  novaSyncModalState();
 }else{
  if(!backdrop.classList.contains('open'))return;
  backdrop.classList.remove('open');
  novaSyncModalState();
  const target=novaDrawerReturnFocus[id];
  novaDrawerReturnFocus[id]=null;
  if(restoreFocus&&target?.isConnected&&!novaActiveDrawer())
   target.focus({preventScroll:true});
 }
}
function novaCloseTopLayer(){
 // Browser modal knowledge dialog takes priority over panels.
 const dialog=document.getElementById('novaKnowledgeDialog');
 if(dialog?.open){dialog.close();return true}
 const drawer=novaActiveDrawer();
 if(drawer){novaSetDrawerOpen(drawer,false);return true}
 if(navBackdrop.classList.contains('open')){setNavOpen(false);return true}
 if(!toolsPanel.hidden){setToolsOpen(false);toolsToggle.focus({preventScroll:true});return true}
 return false;
}
// Called synchronously by native WebView.evaluateJavascript on Android Back.
// This does not send a request, change chat history or invoke paid inference.
window.novaHandleAndroidBack=()=>novaCloseTopLayer();
$('openNav').addEventListener('click',()=>setNavOpen(true));
$('closeNav').addEventListener('click',()=>setNavOpen(false));
navBackdrop.addEventListener('click',e=>{
 if(e.target===navBackdrop)setNavOpen(false);
});
for(const id of ['fileBtn','learningBtn','memoryBtn','labBtn']){
 $(id).addEventListener('click',()=>setNavOpen(false,false));
}
for(const id of novaDrawerIds){
 $(id).addEventListener('click',e=>{
  if(e.target.id===id)novaSetDrawerOpen(id,false);
 });
}
document.addEventListener('keydown',e=>{
 if(e.key==='Escape'){
  if(novaCloseTopLayer())e.preventDefault();
  return;
 }
 if(e.key!=='Tab')return;
 const drawer=novaActiveDrawer();
 const modal=drawer?$(drawer).querySelector('.drawer'):
   (navBackdrop.classList.contains('open')?
    navBackdrop.querySelector('.navpanel'):null);
 if(!modal)return;
 const choices=[...modal.querySelectorAll(
  'button:not([disabled]),a[href],input:not([disabled]),select:not([disabled]),'+
  'textarea:not([disabled]),[tabindex]:not([tabindex="-1"])'
 )].filter(node=>!node.closest('[hidden]')&&node.getClientRects().length);
 if(!choices.length){e.preventDefault();modal.focus();return}
 const first=choices[0],last=choices[choices.length-1];
 if(!modal.contains(document.activeElement)){
  e.preventDefault();first.focus({preventScroll:true});
 }else if(e.shiftKey&&document.activeElement===first){
  e.preventDefault();last.focus({preventScroll:true});
 }else if(!e.shiftKey&&document.activeElement===last){
  e.preventDefault();first.focus({preventScroll:true});
 }
});
novaSyncModalState();
"""
    once(navigation_old,navigation_new)

    # All existing controls use the same overlay coordinator, including
    # menu -> drawer transitions and "apply model" closes.
    drawers={
        "fileDrawer":"fileBtn",
        "memoryDrawer":"memoryBtn",
        "learningDrawer":"learningBtn",
        "labDrawer":"labBtn",
        "usageDrawer":"usageBtn",
        "modelAdvisorDrawer":"modelAdvisorBtn",
    }
    for drawer,trigger in drawers.items():
        once("$('"+drawer+"').classList.add('open')",
             "novaSetDrawerOpen('"+drawer+"',true,$('"+trigger+"'))")
    for drawer in drawers:
        old="$('"+drawer+"').classList.remove('open')"
        new="novaSetDrawerOpen('"+drawer+"',false)"
        expected=2 if drawer=="modelAdvisorDrawer" else 1
        found=html.count(old)
        if found!=expected:
            raise ValueError(f"Expected {expected} drawer close handlers for {drawer}; got {found}")
        html=html.replace(old,new)
    old="$('navBackdrop').classList.remove('open')"
    if html.count(old)!=2:
        raise ValueError("Navigation to secondary drawer changed upstream")
    html=html.replace(old,"setNavOpen(false,false)")

    # A keyboard or pointer focus ring must be visible on the composer shell.
    # Feedback and reply action buttons need a larger, measurable tap surface.
    once("</style>", """/* NOVA UI audit P1: visible keyboard focus and Android tap targets. */
html[data-nova-theme] .input-shell:focus-within{
 border-color:var(--nv-focus)!important;
 box-shadow:0 0 0 2px var(--nv-focus)!important;
}
html[data-nova-theme] .copy-answer,
html[data-nova-theme] .nova-dismiss-draft,
html[data-nova-theme] .rating-actions button{
 min-height:48px;min-width:48px;touch-action:manipulation
}
html[data-nova-theme] .nova-recover-draft{
 display:block;box-sizing:border-box;width:100%;
 min-height:80px;max-height:160px;resize:vertical;
 margin-top:10px;padding:10px;font:inherit;font-size:14px;
 background:var(--nv-soft);color:var(--nv-ink);
 border:1px solid var(--nv-line);border-radius:6px;
}
</style>""")
    return html
