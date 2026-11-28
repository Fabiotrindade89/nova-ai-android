"""Android-only UI resilience layer: no visual redesign and no model calls.

Each source anchor must occur once. A changed upstream UI fails CI rather
than silently dropping a loading, error, empty or narrow-screen fix.
"""
from __future__ import annotations


def adapt_resilience(html: str) -> str:
    def once(old: str, new: str) -> None:
        nonlocal html
        count = html.count(old)
        if count != 1:
            raise ValueError(f"Resilience UI anchor mismatch ({count}): {old[:90]}")
        html = html.replace(old, new, 1)

    # A status appears in the CHAT itself, not just at the bottom of the
    # navigation menu, while the first persisted conversation is retrieved.
    once(
        'organiza informação.</p></div></section>',
        'organiza informação.</p></div>'
        '<div id="novaInitialState" class="nova-ui-state" role="status" aria-live="polite">'
        'A carregar conversas guardadas…</div></section>',
    )

    # Persist the existing visual system. These are layout constraints and
    # overflow handling; they change neither palette nor typography.
    once('</style>', """/* NOVA UI resilience: layout only, palette unchanged. */
html[data-nova-theme] .topbar,
html[data-nova-theme] .headright,
html[data-nova-theme] .brand,
html[data-nova-theme] .main,
html[data-nova-theme] .drawer,
html[data-nova-theme] .drawer .entry,
html[data-nova-theme] .tools-panel,
html[data-nova-theme] .tool-item,
html[data-nova-theme] .navpanel,
html[data-nova-theme] .message-content{min-width:0}
html[data-nova-theme] .drawer,
html[data-nova-theme] .navpanel{overflow-x:hidden;overscroll-behavior:contain}
html[data-nova-theme] .entry,
html[data-nova-theme] .model-compact,
html[data-nova-theme] .navstatus,
html[data-nova-theme] .usage-line,
html[data-nova-theme] .usage-note,
html[data-nova-theme] .nova-ui-state,
html[data-nova-theme] #labPreview,
html[data-nova-theme] #labAuditReport,
html[data-nova-theme] #filesList,
html[data-nova-theme] #memoryList,
html[data-nova-theme] #knowledgeList,
html[data-nova-theme] #topicsList,
html[data-nova-theme] #candidatesList,
html[data-nova-theme] #lessonsList,
html[data-nova-theme] #advisorCatalog,
html[data-nova-theme] #novaKnowledgeList{
  overflow-wrap:anywhere;word-break:normal;max-width:100%;min-width:0
}
html[data-nova-theme] .drawer pre,
html[data-nova-theme] .message-content pre{
  overflow-x:auto;max-width:100%;white-space:pre
}
html[data-nova-theme] .drawer .row>*{min-width:0}
html[data-nova-theme] .drawer .row button,
html[data-nova-theme] .navpanel button{flex-shrink:0}
html[data-nova-theme] .model-compact summary,
html[data-nova-theme] .model-detail{
  overflow-wrap:anywhere;min-width:0
}
html[data-nova-theme] .usage-line{
  display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline
}
html[data-nova-theme] .usage-line>*{
  min-width:0;overflow-wrap:anywhere
}
html[data-nova-theme] .nova-ui-state{
  color:var(--nv-muted);font-size:12px;line-height:1.55;
  padding:8px 0;white-space:normal
}
html[data-nova-theme] .nova-ui-state[hidden]{display:none!important}
html[data-nova-theme] .nova-ui-state button{
  display:inline-block;min-height:44px;margin-top:8px
}
html[data-nova-theme] .chat .nova-ui-state{align-self:center;text-align:center}
html[data-nova-theme] .composer{min-width:0}
html[data-nova-theme] .input-shell,
html[data-nova-theme] .compose,
html[data-nova-theme] .compose-foot,
html[data-nova-theme] .compose-left{
  min-width:0;max-width:100%
}
html[data-nova-theme] #toolsSummary{
  min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap
}
html[data-nova-theme] .tool-grid{min-width:0}
html[data-nova-theme] .tool-item{overflow-wrap:anywhere}
@media(max-width:370px){
 html[data-nova-theme] .headright{min-width:0;flex:1;justify-content:flex-end}
 html[data-nova-theme] .model-wrap{flex:1;min-width:0;max-width:145px}
 html[data-nova-theme] .model-wrap select{width:100%;min-width:0}
 html[data-nova-theme] .brandname{font-size:15px}
 html[data-nova-theme] .tool-grid{grid-template-columns:minmax(0,1fr)}
 html[data-nova-theme] .navpanel{width:min(91vw,330px)}
 html[data-nova-theme] .drawer{padding-inline:12px}
 html[data-nova-theme] .drawer .entry{padding:11px}
}
@media(max-height:540px){
 html[data-nova-theme] .tools-panel{max-height:38dvh}
 html[data-nova-theme] .composer{padding-top:6px;padding-bottom:6px}
 html[data-nova-theme] .chat{padding-top:12px;padding-bottom:9px}
}
</style>""")

    # Generic action rows: one async destructive action at a time. This
    # prevents duplicate deletions/approvals if an API is slow.
    once(
        "b.onclick=fn;row.append(b)",
        """b.onclick=async()=>{if(b.disabled)return;b.disabled=true;
          try{await fn()}finally{b.disabled=false}};
         row.append(b)""",
    )

    # File library. Do not wipe prior good data when a GET fails.
    once(
        "const ids=new Set((files||[]).map(f=>f.id));chosenFiles=new Set([...chosenFiles].filter(i=>ids.has(i)));",
        """const list=Array.isArray(files)?files:[];
 const ids=new Set(list.map(f=>f.id));
 chosenFiles=new Set([...chosenFiles].filter(i=>ids.has(i)));
 if(!list.length){
   const state=document.createElement('p');state.className='nova-ui-state';
   state.textContent='Ainda não há ficheiros importados. Usa Anexar ficheiro para começar.';
   parent.append(state);setFileIndicator();return;
 }""",
    )
    once(
        "async function refreshFiles(){renderFiles((await get('/api/files')).attachments)}",
        """let novaFilesEpoch=0;
async function refreshFiles(){
 const serial=++novaFilesEpoch;
 const root=$('filesList');
 const hadData=!!root.querySelector('.entry');
 if(!hadData)root.textContent='A carregar ficheiros…';
 try{
   const data=await get('/api/files');
   if(serial===novaFilesEpoch)renderFiles(data.attachments);
   return data;
 }catch(e){
   if(serial!==novaFilesEpoch)throw e;
   if(!hadData)root.textContent='Não foi possível carregar os ficheiros.';
   $('uploadStatus').textContent='Falha ao consultar ficheiros: '+e.message+
     '. Abre novamente Ficheiros para tentar outra vez.';
   throw e;
 }
}""",
    )
    once(
        "del.onclick=async()=>{if(!confirm('Eliminar texto extraído de '+f.filename+'?'))return;try{const r=await api('/api/files/delete',{id:f.id});chosenFiles.delete(f.id);renderFiles(r.attachments)}catch(e){alert(e.message)}};",
        """del.onclick=async()=>{
   if(del.disabled||!confirm('Eliminar texto extraído de '+f.filename+'?'))return;
   del.disabled=true;del.textContent='A eliminar…';
   try{
     const r=await api('/api/files/delete',{id:f.id});
     chosenFiles.delete(f.id);renderFiles(r.attachments);
   }catch(e){$('uploadStatus').textContent='Não foi possível eliminar: '+e.message}
   finally{del.disabled=false;del.textContent='Eliminar'}
 };""",
    )

    # The memory drawer must not look blank while the initial GET is pending
    # or if the user opens it before initialization has finished.
    once(
        '<div id="memoryList"></div>',
        '<p id="novaMemoryStatus" class="nova-ui-state" role="status" aria-live="polite">'
        'A carregar memórias…</p><div id="memoryList"></div>',
    )
    once(
        "try{renderMemory((await api('/api/memory/delete',{id:m.id})).memories)}catch(e){alert(e.message)}",
        "try{renderMemory((await api('/api/memory/delete',{id:m.id})).memories);"
        "$('novaMemoryStatus').textContent=''}catch(e){"
        "$('novaMemoryStatus').textContent='Não foi possível eliminar: '+e.message}",
    )
    # Persisted personal memory. An empty list is not a broken list.
    once(
        "function renderMemory(items){clearChildren('memoryList');",
        """function renderMemory(items){clearChildren('memoryList');
 $('novaMemoryStatus').textContent='';
 if(!Array.isArray(items)||!items.length){
   const state=document.createElement('p');state.className='nova-ui-state';
   state.textContent='Ainda não existem memórias guardadas.';
   $('memoryList').append(state);return;
 }""",
    )
    once(
        """$('saveMemory').onclick=async()=>{const value=$('memoryText').value.trim();if(!value)return;try{const r=await api('/api/memory',{content:value});renderMemory(r.memories);$('memoryText').value=''}catch(e){alert(e.message)}};""",
        """$('saveMemory').onclick=async()=>{
 const value=$('memoryText').value.trim();if(!value)return;
 const button=$('saveMemory');if(button.disabled)return;
 button.disabled=true;button.textContent='A guardar…';
 try{
   const r=await api('/api/memory',{content:value});
   renderMemory(r.memories);$('memoryText').value='';
   $('novaMemoryStatus').textContent='';
 }catch(e){
   $('novaMemoryStatus').textContent='Não foi possível guardar memória: '+e.message+
      '. O texto foi preservado para tentar novamente.';
 }
 finally{button.disabled=false;button.textContent='Guardar memória'}
};""",
    )

    # Learning: distinct empty, pending, and failed states in the existing
    # containers, with no new network calls or background work.
    once(
        "function renderLearning(d){$('autoLearn').checked=!!d.enabled;",
        """function renderLearning(d){d=d||{};$('autoLearn').checked=!!d.enabled;
 const empty=(id,text)=>{const root=$(id);const p=document.createElement('p');
 p.className='nova-ui-state';p.textContent=text;root.append(p)};""",
    )
    once(
        "clearChildren('topicsList');(d.topics||[]).forEach(",
        """clearChildren('topicsList');
 if(!Array.isArray(d.topics)||!d.topics.length)
   empty('topicsList','Ainda não existem temas de pesquisa.');
 (d.topics||[]).forEach(""",
    )
    once(
        "clearChildren('candidatesList');(d.candidates||[]).forEach(",
        """clearChildren('candidatesList');
 if(!Array.isArray(d.candidates)||!d.candidates.length)
   empty('candidatesList','Nenhuma correção à espera de aprovação.');
 (d.candidates||[]).forEach(""",
    )
    once(
        "d.knowledge_count+' notas';clearChildren('knowledgeList');(d.recent_knowledge||[]).forEach(",
        """(Number(d.knowledge_count)||0)+' notas';clearChildren('knowledgeList');
 if(!Array.isArray(d.recent_knowledge)||!d.recent_knowledge.length)
   empty('knowledgeList','Ainda não existem notas de pesquisa.');
 (d.recent_knowledge||[]).forEach(""",
    )
    once(
        "async function refreshLearning(){renderLearning(await get('/api/learning/state'));await refreshQualityState()}",
        """let novaLearningEpoch=0;
async function refreshLearning(){
 const serial=++novaLearningEpoch;
 const label=$('novaLearningState');
 label.hidden=false;label.textContent='A carregar aprendizagem…';
 try{
   const result=await get('/api/learning/state');
   if(serial!==novaLearningEpoch)return;
   renderLearning(result);
   label.hidden=true;
   await refreshQualityState();
 }catch(e){
   if(serial!==novaLearningEpoch)throw e;
   label.hidden=false;
   label.textContent='Não foi possível atualizar aprendizagem: '+e.message+
      '. Volta a abrir este menu para tentar novamente.';
   throw e;
 }
}""",
    )
    once(
        "clearChildren('lessonsList');\n  for(const item of r.lessons||[]){",
        """clearChildren('lessonsList');
  if(!Array.isArray(r.lessons)||!r.lessons.length){
   const note=document.createElement('p');note.className='nova-ui-state';
   note.textContent='Ainda não existem regras nem correções avaliadas.';
   $('lessonsList').append(note);
  }
  for(const item of r.lessons||[]){""",
    )
    once(
        '<div id="topicsList"></div>',
        '<div id="novaLearningState" class="nova-ui-state" role="status" aria-live="polite" hidden></div>'
        '<div id="topicsList"></div>',
    )

    # Initial chat history. It must have a visible error and user-initiated
    # retry; never auto-resend any inference when loading fails.
    once(
        "async function load(){try{const s=await get('/api/state');",
        """async function load(){
 const stateEl=$('novaInitialState');
 stateEl.hidden=false;stateEl.textContent='A carregar conversas guardadas…';
 try{const s=await get('/api/state');""",
    )
    once(
        """(s.messages||[]).forEach(m=>message(m.role,m.content,m.sources||[],m.quality||null,m.id||null,m.feedback||null));""",
        """(s.messages||[]).forEach(m=>{
  const id=m.id?String(m.id):'';
  if(id && chat.querySelector('[data-nova-history-id="'+id+'"]'))return;
  const node=message(m.role,m.content,m.sources||[],m.quality||null,m.id||null,m.feedback||null);
  if(id)node.dataset.novaHistoryId=id;
 });""",
    )
    once(
        """+' USD / '+s.internal_cap_usd+' USD'}catch(e){$('status').textContent='Erro: '+e.message}}""",
        """+' USD / '+s.internal_cap_usd+' USD';
  stateEl.hidden=true;
 }catch(e){
  $('status').textContent='Erro ao carregar histórico: '+e.message;
  $('novaMemoryStatus').textContent=
    'Não foi possível carregar memórias. Tenta novamente no ecrã da conversa.';
  stateEl.hidden=false;stateEl.replaceChildren();
  const line=document.createElement('span');
  line.textContent='Não foi possível carregar o histórico. As conversas locais não foram apagadas.';
  const retry=document.createElement('button');retry.type='button';
  retry.textContent='Tentar carregar novamente';
  retry.onclick=()=>{if(!busy)load()};
  stateEl.append(line,retry);
 }}""",
    )

    # Chat loading: long provider latency gets an explanatory status,
    # not another request (especially important for paid models).
    once(
        "wait.querySelector('.message-content').replaceChildren(pulse,progressText);\n try{",
        """wait.querySelector('.message-content').replaceChildren(pulse,progressText);
 const slowStatus=setTimeout(()=>{
   if(wait.isConnected)progressText.textContent=
     'A resposta está a demorar. A NOVA não repetirá o pedido automaticamente.';
 },8000);
 try{""",
    )
    once(
        "}finally{busy=false;$('send').disabled=false;$('question').focus()}",
        """}finally{clearTimeout(slowStatus);busy=false;
  $('send').disabled=false;$('question').focus()}""",
    )

    # The advisor previously showed an unlabelled blank catalogue on [].
    once(
        "result.replaceChildren();catalog.replaceChildren();",
        """result.replaceChildren();catalog.replaceChildren();
 if(!models.length)advisorText(catalog,'Nenhum modelo disponível nesta listagem. Tenta atualizar a recomendação.','nova-ui-state');""",
    )
    once(
        "$('advisorStatus').textContent='Não foi possível recomendar: '+e.message;",
        """$('advisorStatus').textContent='Não foi possível recomendar: '+e.message;
   $('modelRecommendation').replaceChildren();
   $('advisorCatalog').replaceChildren();
   advisorText($('advisorCatalog'),'Falha ao carregar modelos. Toca em Recomendar modelo para tentar novamente.','nova-ui-state');""",
    )

    # Projects: distinguish pending from empty/error, and disable Refresh
    # during a slow GET so older responses cannot overwrite newer results.
    once(
        """async function refreshLabProjects(){
 const root=$('labProjects');root.replaceChildren();
 try{""",
        """let novaLabEpoch=0;
async function refreshLabProjects(){
 const serial=++novaLabEpoch;
 const root=$('labProjects'),button=$('labRefresh');
 button.disabled=true;root.textContent='A carregar projetos…';
 try{""",
    )
    once(
        "}catch(e){root.textContent='Erro: '+e.message}\n}\nasync function runLabAudit(id){",
        """}catch(e){root.textContent='Não foi possível carregar projetos: '+e.message}
 finally{button.disabled=false}
}
async function runLabAudit(id){""",
    )

    once(
        "  const r=await get('/api/lab');\n  if(!r.projects||!r.projects.length)",
        "  const r=await get('/api/lab');\n  if(serial!==novaLabEpoch)return;\n  if(!r.projects||!r.projects.length)",
    )
    # Usage: retain previous counters on failure, but replace empty
    # initial placeholders with an explicit loading state.
    once(
        """$('usageStatus').textContent='A consultar Tavily e OpenRouter (sem inferência)…';""",
        """$('usageStatus').textContent='A consultar Tavily e OpenRouter (sem inferência)…';
 for(const id of ['tavilyUsage','openrouterUsage','localUsage']){
  const panel=$(id);if(panel.textContent.trim()==='Não consultado.')
   panel.textContent='A carregar limites…';
 }""",
    )
    once(
        """}catch(e){$('usageStatus').textContent='Não foi possível consultar os limites: '+e.message}
 finally{button.disabled=false}""",
        """}catch(e){$('usageStatus').textContent='Não foi possível consultar os limites: '+e.message;
  for(const id of ['tavilyUsage','openrouterUsage','localUsage']){
   const panel=$(id);if(panel.textContent.trim()==='A carregar limites…')
     panel.textContent='Consulta indisponível. Podes tocar em Atualizar limites.';
  }
 }
 finally{button.disabled=false}""",
    )

    # Owner-approved knowledge: pending indicator, safe concurrent writes,
    # retained input on failure and retryable error text.
    once(
        "async function refresh(){\n   const resp=await get('/_nova/knowledge');",
        """async function refresh(){
   const pending=document.createElement('p');
   pending.className='nova-ui-state';
   pending.textContent='A carregar correções aprovadas…';
   notes.append(pending);
   try{
   const resp=await get('/_nova/knowledge');""",
    )
    once(
        """     notes.append(wrap);
   }
 }
 btn.onclick=async function(){""",
        """     notes.append(wrap);
   }
   }finally{pending.remove()}
 }
 btn.onclick=async function(){""",
    )
    once(
        """if(!window.confirm('Eliminar esta correção aprovada?'))return;
       try{await api('/_nova/knowledge/delete',{id:item.id,approved:true});await refresh();}
       catch(e){status.textContent='Erro ao eliminar: '+e.message;}""",
        """if(remove.disabled||!window.confirm('Eliminar esta correção aprovada?'))return;
       remove.disabled=true;remove.textContent='A eliminar…';
       try{await api('/_nova/knowledge/delete',{id:item.id,approved:true});await refresh();}
       catch(e){status.textContent='Erro ao eliminar: '+e.message;}
       finally{remove.disabled=false;remove.textContent='Eliminar nota'}""",
    )
    once(
        """ $n('novaKnowledgeSave').onclick=async function(){
   if(!$n('novaKnowledgeApprove').checked){""",
        """ $n('novaKnowledgeSave').onclick=async function(){
   const save=$n('novaKnowledgeSave');
   if(save.disabled)return;
   if(!$n('novaKnowledgeApprove').checked){""",
    )
    once(
        """   try{
     await api('/_nova/knowledge/add',payload);""",
        """   save.disabled=true;save.textContent='A guardar…';
   try{
     await api('/_nova/knowledge/add',payload);""",
    )
    once(
        """   }catch(e){status.textContent='Não foi possível guardar: '+e.message;}
 };""",
        """   }catch(e){status.textContent='Não foi possível guardar: '+e.message;
     status.textContent+=' Os campos foram preservados para corrigir e tentar novamente.';}
   finally{save.disabled=false;save.textContent='Guardar correção'}
 };""",
    )
    return html
