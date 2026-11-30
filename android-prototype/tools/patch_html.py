"""Android-only NOVA HTML adapter. Termux UI remains unchanged.

Do not use a JavaScript bridge: the local HTML exposes accurate guidance
for actions implemented by native Android dialogs, with real native file picker.
"""
from __future__ import annotations


def _once(html: str, old: str, new: str) -> str:
    count = html.count(old)
    if count != 1:
        raise ValueError(f"Android UI patch expected exactly one anchor, found {count}: {old[:85]}")
    return html.replace(old, new, 1)


def adapt(html: str) -> str:
    html = _once(html, '<title>NOVA AI 0.9.2 · OPPO</title>',
                 '<title>NOVA AI 1.1.3 · OPPO</title>')
    html = _once(html, '<option value="rapido" selected>',
                 '<option value="rapido">')
    html = _once(
        html,
        "const p=document.createElement('p');p.append(novaInline(paragraph.join(' ')));root.append(p);",
        """const p=document.createElement('p');
    paragraph.forEach((line,index)=>{
      if(index) p.append(document.createElement('br'));
      p.append(novaInline(line));
    });
    root.append(p);""",
    )
    # Android intentionally blocks paid inference. Hide options which the
    # backend would reject rather than suggesting unusable providers.
    for key in ("economico", "rapido", "principal", "avancado", "premium"):
        import re
        pattern = r'<option value="' + key + r'"(?: selected)?>[^<]*</option>'
        found = re.findall(pattern, html)
        if len(found) != 1:
            raise ValueError("Modelo Android inesperado: " + key)
        html = html.replace(found[0], "", 1)
    html = _once(
        html,
        'Os modelos gratuitos têm limites e podem registar pedidos. Evita enviar dados privados ou documentos sensíveis.',
        'Modelos gratuitos têm quotas. Alguns fornecedores retêm ou utilizam pedidos para treino. '
        'As memórias guardadas ficam na NOVA. Evita enviar dados privados ou documentos sensíveis.',
    )
    html = _once(
        html,
        '<option value="economia">Menor custo pago configurado</option>',
        '',
    )
    html = _once(
        html,
        '<option value="qualidade">Análise/complexidade (custo superior)</option>',
        '',
    )
    html = _once(
        html,
        '<option value="free_gemma">Gemma 4 · grátis</option>',
        '<option value="free_ernie" selected>ERNIE 5.5 Flash · grátis</option>'
        '<option value="free_super_vl">Nemotron 3.5 Super VL · texto · grátis</option>'
        '<option value="free_lightning">Nemotron 3.5 Lightning · grátis</option>'
        '<option value="free_gemma">Gemma 4 26B · texto · grátis</option>'
        '<option value="free_gemma_31b">Gemma 4 31B · texto · grátis</option>'
        '<option value="paid_luna">GPT-6 Luna · pago ($0,10/$0,50 por M)</option>'
        '<option value="paid_deepseek">DeepSeek V4.1 Flash · pago ($0,13/$0,52 por M)</option>'
        '<option value="paid_sonnet">Claude Sonnet 5.5 · pago ($2/$10 por M)</option>',
    )
    html = _once(
        html,
        '<option value="equilibrio">Equilíbrio</option>',
        '<option value="equilibrio">Equilíbrio · gratuito</option>',
    )
    html = _once(
        html,
        '<option value="gratuito">Gratuito (se apropriado)</option>',
        '<option value="gratuito">Apenas gratuito</option>',
    )
    html = _once(
        html,
        '<button id="exportChatBtn" class="nav-action" type="button">↓　Exportar conversa</button>',
        # Keep the DOM node for the old JS event wiring, but hide the
        # unsupported Blob-based download action on Android WebView.
        '<button id="exportChatBtn" class="nav-action" type="button" disabled hidden>'
        '↓　Exportar conversa</button>',
    )
    html = _once(
        html,
        '<button id="labBtn" class="nav-action" type="button">⌘　Laboratório de código</button>',
        '<button id="labBtn" class="nav-action" type="button">⌘　Laboratório de código</button>'
        '<a id="androidSettingsBtn" class="nav-action" '
        'href="/_nova/android/settings" '
        'style="display:block;text-decoration:none">'
        '⚙　Definições da aplicação</a>',
    )
    # The original NOVA CSS already renders a single masked vector via
    # ::before on both buttons. 1.0.2 added child SVGs, duplicating each icon.
    # Preserve those original masks (and hidden font glyphs) and only center
    # their pseudo-elements. The toggle rotates the icon once, not the button.
    html = _once(
        html,
        '</style>',
        '#toolsToggle,#send{display:flex!important;align-items:center!important;'
        'justify-content:center!important;padding:0!important;'
        'box-sizing:border-box!important;font-size:0!important;'
        'line-height:0!important;flex-shrink:0}'
        '#toolsToggle::before,#send::before{display:block!important;'
        'margin:0!important;width:21px!important;height:21px!important;'
        'flex:0 0 21px!important;position:static!important;'
        'align-self:center!important}'
        '#toolsToggle[aria-expanded=true]{transform:none!important}'
        '#toolsToggle svg,#send svg{display:none!important}'
        '</style>',
    )
    # Paid model selection is deliberate: the UI requires confirmation
    # immediately before EVERY paid request, and the Python server independently
    # rejects paid models without paid_consent:true.
    html = _once(
        html,
        """async function send(){
 if(busy)return;
 const text=$('question').value.trim();if(!text)return;
 busy=true;""",
        """async function send(){
 if(busy)return;
 const text=$('question').value.trim();if(!text)return;
 const paidOptions={
  paid_luna:'GPT-6 Luna',paid_deepseek:'DeepSeek V4.1 Flash',
  paid_sonnet:'Claude Sonnet 5.5'
 };
 const chosen=$('model').value;
 const paying=Object.prototype.hasOwnProperty.call(paidOptions,chosen);
 if(paying){
  const accepted=window.confirm(
   'MODELO PAGO: '+paidOptions[chosen]+'\\n\\n'
   +'Cada mensagem enviada pode gerar custos reais na OpenRouter, '
   +'incluindo tokens de raciocínio e contexto da conversa. '
   +'O travão local é de 8 USD/mês estimados e 0,15 USD/pedido estimados. '
   +'NÃO é uma garantia de cobrança máxima. '
   +'Confirma um limite de 10 USD na chave OpenRouter e recarga automática desligada. '
   +'\\n\\nAutorizar ESTA chamada paga?'
  );
  if(!accepted)return;
 }
 busy=true;""",
    )
    html = _once(
        html,
        """response=await api('/api/chat',{message:text,model:$('model').value,research:$('research').checked,""",
        """response=await api('/api/chat',{message:text,model:$('model').value,paid_consent:paying,research:$('research').checked,""",
    )
    html = _once(
        html,
        """function updateToolsSummary(){const names=[];if($('model').value.startsWith('free_'))names.push('Grátis · ver privacidade');""",
        """function updateToolsSummary(){const names=[];if($('model').value.startsWith('paid_'))names.push('PAGO · confirmar envio · teto local estimado 8 USD/mês');if($('model').value.startsWith('free_'))names.push('Grátis · ver privacidade');""",
    )

    # Vercel-inspired monochrome UI: preserve NOVA's identity and default
    # dark preference, offer an opt-in 'paper' theme and never use networks.
    html = _once(
        html,
        '⚙　Definições da aplicação</a>',
        '⚙　Definições da aplicação</a>'
        '<button id="novaThemeToggle" type="button" class="nav-action" '
        'aria-label="Alternar entre tema escuro e papel claro">'
        '◐　Tema: escuro</button>',
    )
    html = _once(
        html,
        '</style>',
        """/* NOVA VERCEL UI 1.0.8 — monochrome, compact, accessible. */
:root{
  color-scheme:dark;
  --nv-bg:#0a0a0a; --nv-surface:#101010; --nv-raised:#171717;
  --nv-soft:#1c1c1c; --nv-line:#333333; --nv-line-soft:#242424;
  --nv-ink:#ededed; --nv-copy:#d4d4d4; --nv-muted:#a3a3a3;
  --nv-action:#fafafa; --nv-on-action:#171717;
  --nv-focus:#fafafa; --nv-shadow:rgba(0,0,0,.22);
}
html[data-nova-theme="paper"]{
  color-scheme:light;
  --nv-bg:#fafafa; --nv-surface:#ffffff; --nv-raised:#ffffff;
  --nv-soft:#f5f5f5; --nv-line:#e5e5e5; --nv-line-soft:#ebebeb;
  --nv-ink:#171717; --nv-copy:#4d4d4d; --nv-muted:#666666;
  --nv-action:#171717; --nv-on-action:#ffffff;
  --nv-focus:#171717; --nv-shadow:rgba(0,0,0,.05);
}
html[data-nova-theme]{
  --bg:var(--nv-bg);--panel:var(--nv-surface);--panel2:var(--nv-raised);
  --line:var(--nv-line);--text:var(--nv-ink);--mute:var(--nv-muted);
  --accent:var(--nv-action);--focus:var(--nv-focus);
}
html[data-nova-theme] body{
  background:var(--nv-bg);color:var(--nv-ink);
  font:400 15px/1.55 "Geist Sans","Inter",system-ui,-apple-system,Roboto,Arial,sans-serif;
  letter-spacing:0;-webkit-font-smoothing:antialiased;
}
html[data-nova-theme] .app{background:var(--nv-bg)}
html[data-nova-theme] button,html[data-nova-theme] select,
html[data-nova-theme] input:not([type=checkbox]){
  border-radius:6px;background:var(--nv-raised);
  color:var(--nv-ink);border:1px solid var(--nv-line);
}
html[data-nova-theme] button{touch-action:manipulation;transition:background-color .15s,border-color .15s}
html[data-nova-theme] button:focus-visible,
html[data-nova-theme] select:focus-visible,
html[data-nova-theme] textarea:focus-visible,
html[data-nova-theme] input:focus-visible{
  outline:2px solid var(--nv-focus);outline-offset:2px;
}
html[data-nova-theme] button.primary{
  background:var(--nv-action);color:var(--nv-on-action);
  border:1px solid var(--nv-action);font-weight:550;
}
html[data-nova-theme] button:disabled{opacity:.48}
html[data-nova-theme] .topbar{
  height:56px;min-height:56px;background:var(--nv-bg);
  padding:0 10px;gap:8px;border-bottom:1px solid var(--nv-line-soft);box-shadow:none;
}
html[data-nova-theme] .brand{gap:5px}
html[data-nova-theme] .brandmark{display:none}
html[data-nova-theme] .brandname{
  font-size:17px;letter-spacing:-.025em;font-weight:600;
  color:var(--nv-ink);white-space:nowrap;
}
html[data-nova-theme] button.icon-btn{
  width:44px;min-width:44px;height:44px;min-height:44px;
  display:grid;place-items:center;border:1px solid transparent;
  border-radius:6px;background:transparent;color:var(--nv-ink);
  box-shadow:none;
}
html[data-nova-theme] button.icon-btn:active{
  background:var(--nv-soft);border-color:var(--nv-line);
}
html[data-nova-theme] .model-wrap select{
  width:clamp(116px,36vw,175px);height:40px;
  background:var(--nv-raised);color:var(--nv-ink);
  border:1px solid var(--nv-line);border-radius:6px;
  font-size:12px;font-weight:500;line-height:1.35;
  text-overflow:ellipsis;padding:7px 26px 7px 10px;
}
html[data-nova-theme] #clearBtn{
  color:var(--nv-ink);background:transparent;border:1px solid transparent;
}
html[data-nova-theme] .main{max-width:900px}
html[data-nova-theme] .chat{
  gap:14px;padding:20px clamp(12px,4vw,32px) 15px;
  scrollbar-color:var(--nv-line) transparent;
}
html[data-nova-theme] .welcome{padding:18px 10px;max-width:540px}
html[data-nova-theme] .welcome::before{
  content:"N";height:64px;width:64px;border-radius:14px;
  background:var(--nv-action);color:var(--nv-on-action);
  font-weight:650;letter-spacing:-.055em;font-size:34px;
  margin:0 auto 24px;box-shadow:none;
}
html[data-nova-theme] .welcome h2{
  color:var(--nv-ink);font-size:clamp(26px,7vw,34px);
  line-height:1.15;letter-spacing:-.05em;font-weight:450;margin-bottom:14px;
}
html[data-nova-theme] .welcome p{
  color:var(--nv-muted);font-size:14px;line-height:1.6;
}
html[data-nova-theme] .msg,
html[data-nova-theme] .msg.assistant{
  color:var(--nv-copy);font-size:15px;line-height:1.62;
  background:transparent;border:0;border-radius:0;box-shadow:none;
  padding:11px 6px;max-width:100%;
}
html[data-nova-theme] .msg.user{
  color:var(--nv-ink);background:var(--nv-soft);
  border:1px solid var(--nv-line);border-radius:8px;
  padding:11px 14px;max-width:88%;
  box-shadow:none;align-self:flex-end;
}
html[data-nova-theme] .msg.system{
  background:var(--nv-surface);border:1px solid var(--nv-line);
  border-radius:8px;padding:13px 15px;color:var(--nv-copy);
}
html[data-nova-theme] .who{
  color:var(--nv-muted);font-size:11px;line-height:1.5;
  font-weight:550;letter-spacing:.075em;text-transform:uppercase;
  font-family:"Geist Mono",ui-monospace,SFMono-Regular,Consolas,monospace;
}
html[data-nova-theme] .message-content,
html[data-nova-theme] .message-content p{
  color:var(--nv-copy);
}
html[data-nova-theme] .message-content h2,
html[data-nova-theme] .message-content h3,
html[data-nova-theme] .message-content h4,
html[data-nova-theme] .message-content h5,
html[data-nova-theme] .message-content h6{
  color:var(--nv-ink);font-weight:600;letter-spacing:-.025em;
}
html[data-nova-theme] .message-content strong{color:var(--nv-ink);font-weight:600}
html[data-nova-theme] .message-content a,
html[data-nova-theme] .sources a,
html[data-nova-theme] .resource a{
  color:var(--nv-ink);text-decoration:underline;
  text-decoration-color:var(--nv-muted);text-underline-offset:3px;
}
html[data-nova-theme] .message-content blockquote{
  border-left:2px solid var(--nv-line);color:var(--nv-muted);
}
html[data-nova-theme] .message-content hr{
  background:var(--nv-line);border:0;
}
html[data-nova-theme] .message-content pre{
  background:var(--nv-surface);border:1px solid var(--nv-line);
  border-radius:6px;color:var(--nv-ink);
  font-family:"Geist Mono",ui-monospace,Consolas,monospace;
}
html[data-nova-theme] .message-content :not(pre)>code{
  background:var(--nv-soft);border:1px solid var(--nv-line);
  border-radius:4px;color:var(--nv-ink);
}
html[data-nova-theme] .md-table-scroll th{
  background:var(--nv-soft);color:var(--nv-ink);
}
html[data-nova-theme] .md-table-scroll th,
html[data-nova-theme] .md-table-scroll td{
  border:1px solid var(--nv-line);color:var(--nv-copy);
}
html[data-nova-theme] .quality-report,
html[data-nova-theme] .sources{
  color:var(--nv-muted);border-top:1px solid var(--nv-line);
  font-family:"Geist Mono",ui-monospace,Consolas,monospace;
  font-size:11px;
}
html[data-nova-theme] .copy-actions button,
html[data-nova-theme] .rating-actions button,
html[data-nova-theme] .copy-answer{
  background:transparent;border:1px solid var(--nv-line);
  border-radius:6px;color:var(--nv-muted);font-size:12px;
  min-height:36px;box-shadow:none;
}
html[data-nova-theme] .copy-actions button:active,
html[data-nova-theme] .rating-actions button[aria-pressed="true"]{
  background:var(--nv-soft);color:var(--nv-ink);
}
html[data-nova-theme] .composer{
  background:var(--nv-bg);border-top:1px solid var(--nv-line-soft);
  box-shadow:none;padding:10px clamp(10px,3vw,18px) max(10px,env(safe-area-inset-bottom));
}
html[data-nova-theme] .input-shell{
  background:var(--nv-surface);border:1px solid var(--nv-line);
  border-radius:8px;box-shadow:none;max-width:800px;
  padding:11px 11px 8px;
}
html[data-nova-theme] .input-shell:focus-within{
  border-color:var(--nv-muted);
  box-shadow:0 0 0 1px var(--nv-line);
}
html[data-nova-theme] .compose textarea{
  font-size:16px;line-height:1.55;min-height:58px;
  background:transparent;color:var(--nv-ink);
  padding:6px 5px 10px;border:0;
}
html[data-nova-theme] .compose textarea::placeholder{color:var(--nv-muted)}
html[data-nova-theme] .compose-foot{min-height:44px;gap:8px}
html[data-nova-theme] #toolsToggle{
  width:44px;min-width:44px;height:44px;min-height:44px;
  border:1px solid var(--nv-line);border-radius:6px;
  background:transparent;color:var(--nv-ink);
  display:flex;align-items:center;justify-content:center;
  padding:0;box-shadow:none;transform:none;
}
html[data-nova-theme] #send{
  width:44px;min-width:44px;height:44px;min-height:44px;
  border:1px solid var(--nv-action);border-radius:6px;
  background:var(--nv-action);color:var(--nv-on-action);
  display:flex;align-items:center;justify-content:center;
  padding:0;box-shadow:none;transform:none;
}
html[data-nova-theme] #send:disabled{
  color:var(--nv-muted);background:var(--nv-soft);border-color:var(--nv-line);
}
html[data-nova-theme] #toolsToggle::before,
html[data-nova-theme] #send::before{
  width:21px;height:21px;flex:0 0 21px;align-self:center;
  margin:auto;position:static;
}
html[data-nova-theme] #toolsSummary{
  color:var(--nv-muted);font-size:12px;line-height:1.5;
}
html[data-nova-theme] .tools-panel{
  background:var(--nv-surface);border:1px solid var(--nv-line);
  border-radius:8px;box-shadow:none;padding:12px;
}
html[data-nova-theme] .tool-heading{color:var(--nv-ink);font-size:13px;font-weight:600}
html[data-nova-theme] .tool-item{
  background:var(--nv-soft);border:1px solid var(--nv-line);
  border-radius:6px;color:var(--nv-copy);min-height:44px;
}
html[data-nova-theme] .tool-footer,
html[data-nova-theme] .hint,
html[data-nova-theme] .tag{color:var(--nv-muted)}
html[data-nova-theme] .tag{
  background:var(--nv-soft);border:1px solid var(--nv-line);
  border-radius:5px;font-family:"Geist Mono",ui-monospace,monospace;
  font-size:11px;letter-spacing:.025em;
}
html[data-nova-theme] .navpanel,
html[data-nova-theme] .drawer{
  background:var(--nv-surface);color:var(--nv-ink);
  border-color:var(--nv-line);
}
html[data-nova-theme] .navpanel h2,
html[data-nova-theme] .drawer h2{
  color:var(--nv-ink);font-size:20px;font-weight:550;letter-spacing:-.045em;
}
html[data-nova-theme] .navpanel .nav-action,
html[data-nova-theme] .navpanel a.nav-action{
  min-height:44px;display:flex;align-items:center;text-align:left;
  padding:9px 12px;background:transparent;border:1px solid transparent;
  color:var(--nv-copy);border-radius:6px;font-size:14px;
  text-decoration:none;font-weight:450;
}
html[data-nova-theme] .navpanel .nav-action:hover,
html[data-nova-theme] .navpanel .nav-action:focus-visible{
  background:var(--nv-soft);border-color:var(--nv-line);
  color:var(--nv-ink);
}
html[data-nova-theme] #novaThemeToggle{
  border:1px solid var(--nv-line);
  color:var(--nv-ink);font-weight:500;
}
html[data-nova-theme] .navstatus{
  border-top:1px solid var(--nv-line);color:var(--nv-muted);
  font-family:"Geist Mono",ui-monospace,Consolas,monospace;
  font-size:11px;line-height:1.5;
}
html[data-nova-theme] .entry,
html[data-nova-theme] .model-compact{
  background:var(--nv-surface);border:1px solid var(--nv-line);
  border-radius:6px;color:var(--nv-copy);box-shadow:none;
}
html[data-nova-theme] .drawer input[type=text],
html[data-nova-theme] .drawer select{
  background:var(--nv-soft);color:var(--nv-ink);border-color:var(--nv-line);
}
html[data-nova-theme] #qualityMetrics,
html[data-nova-theme] .status,
html[data-nova-theme] .model-detail{
  color:var(--nv-copy);
}
html[data-nova-theme] #jumpLatest{
  background:var(--nv-surface);color:var(--nv-ink);
  border:1px solid var(--nv-line);border-radius:6px;
}
@media(max-width:390px){
 html[data-nova-theme] .topbar{padding:0 8px}
 html[data-nova-theme] .model-wrap select{width:clamp(108px,35vw,145px)}
 html[data-nova-theme] .chat{padding-left:12px;padding-right:12px}
 html[data-nova-theme] .msg.user{max-width:91%}
 html[data-nova-theme] .tool-grid{grid-template-columns:1fr}
}
@media(prefers-reduced-motion:reduce){
 html[data-nova-theme] button,html[data-nova-theme] .msg{
   animation:none!important;transition:none!important;
 }
}
""" + '</style>',
    )
    html = _once(
        html,
        '</body>',
        """<script>
/* Theme preferences are stored only in this local WebView, never sent out. */
(function(){
  var storageKey='nova-vercel-theme-v1';
  var root=document.documentElement;
  var saved='dark';
  try{if(localStorage.getItem(storageKey)==='paper')saved='paper';}catch(e){}
  var toggle=document.getElementById('novaThemeToggle');
  function apply(mode){
    root.setAttribute('data-nova-theme',mode);
    if(toggle){
      toggle.textContent=mode==='paper'?'◐  Tema: papel claro':'◐  Tema: escuro';
      toggle.setAttribute('aria-pressed',mode==='paper'?'true':'false');
    }
  }
  window.novaApplyTheme=apply;
  apply(saved);
  if(toggle)toggle.addEventListener('click',function(){
    var next=root.getAttribute('data-nova-theme')==='paper'?'dark':'paper';
    apply(next);
    if(window.novaSavePreferences)window.novaSavePreferences();
    try{localStorage.setItem(storageKey,next);}catch(e){}
  });
})();
</script></body>""",
    )

    # Privacy: keep user's research preference. A fresh install defaults
    # to OFF; enabling search always requires a visible choice.
    html = _once(
        html,
        '<input type="checkbox" id="research" checked>',
        '<input type="checkbox" id="research">',
    )
    html = _once(
        html,
        '</body>',
        """<script>
/* Persistent per-device research consent: OFF until explicitly enabled. */
(function(){
 const key='nova-android-research-consent-v1',r=document.getElementById('research');
 const deep=document.getElementById('deep');
 if(!r)return;
 try{r.checked=localStorage.getItem(key)==='on';}catch(e){r.checked=false;}
 if(deep)deep.disabled=!r.checked;
 r.addEventListener('change',function(){
   try{localStorage.setItem(key,r.checked?'on':'off');}catch(e){}
 });
})();
</script></body>""",
    )
    # Optional deterministic routing, never a silent paid-model decision.
    html = _once(
        html,
        '<button id="fileQuick" type="button" class="tool-item">Anexar ficheiro</button>',
        '<label class="tool-item"><input type="checkbox" id="novaFreeRouter">'
        ' Roteamento inteligente · apenas modelos grátis</label>'
        '<button id="fileQuick" type="button" class="tool-item">Anexar ficheiro</button>',
    )
    html = _once(
        html,
        "paid_consent:paying,research:$('research').checked,",
        "paid_consent:paying,auto_router:$('novaFreeRouter').checked,research:$('research').checked,",
    )
    html = _once(
        html,
        '<button id="memoryBtn" class="nav-action" type="button">▣　Memória</button>',
        '<button id="memoryBtn" class="nav-action" type="button">▣　Memória</button>'
        '<button id="novaKnowledgeBtn" class="nav-action" type="button">'
        '▧　Conhecimento aprovado</button>',
    )
    # Add provenance as user-visible metadata without altering model answer or
    # pretending that offline information was verified today.
    html = _once(
        html,
        """  saved.dataset.chatDeliveryState=delivery.status;""",
        """  if(response.freshness?.status==='not_checked_mutable'){
    const hint=document.createElement('div');
    hint.className='nova-freshness';
    hint.textContent='Pesquisa online desligada · informação sujeita a alterações; não verificada agora.';
    saved.append(hint);
  }
  if(response.routing?.selected && response.routing.reason?.startsWith('free_')
      && response.routing.selected!=='free_auto'){
    const hint=document.createElement('div');
    hint.className='nova-route';
    hint.textContent='Router gratuito: '+(
      response.routing.selected==='free_nemotron'?'Nemotron Ultra':'Gemma 4'
    )+' · sem alteração para modelo pago.';
    saved.append(hint);
  }
  saved.dataset.chatDeliveryState=delivery.status;""",
    )
    html = _once(
        html,
        '</style>',
        """/* NOVA Knowledge V1: private, explicit, accessible manual approvals. */
html[data-nova-theme] #novaKnowledgeDialog{
  background:var(--nv-surface);color:var(--nv-ink);
  border:1px solid var(--nv-line);border-radius:10px;
  padding:18px;max-width:min(92vw,540px);width:100%;
  max-height:80vh;overflow:auto;box-shadow:0 20px 60px var(--nv-shadow);
}
html[data-nova-theme] #novaKnowledgeDialog::backdrop{
  background:rgba(0,0,0,.72);
}
html[data-nova-theme] #novaKnowledgeDialog input[type=text],
html[data-nova-theme] #novaKnowledgeDialog input[type=url],
html[data-nova-theme] #novaKnowledgeDialog textarea{
  background:var(--nv-soft);color:var(--nv-ink);
  border:1px solid var(--nv-line);border-radius:6px;padding:10px;
  width:100%;font:inherit;font-size:16px;min-height:44px;
}
html[data-nova-theme] #novaKnowledgeDialog textarea{min-height:86px}
html[data-nova-theme] .nova-knowledge-field{display:block;font-size:13px;
  margin:12px 0;color:var(--nv-copy)}
html[data-nova-theme] .nova-knowledge-field>input,
html[data-nova-theme] .nova-knowledge-field>textarea{margin-top:5px}
html[data-nova-theme] .nova-knowledge-actions{display:flex;gap:8px;flex-wrap:wrap}
html[data-nova-theme] #novaKnowledgeList .entry{margin:6px 0;padding:10px}
html[data-nova-theme] .nova-freshness,
html[data-nova-theme] .nova-route{
  font:12px/1.5 "Geist Mono",monospace;color:var(--nv-muted);
  border-left:2px solid var(--nv-line);padding:5px 8px;margin-top:6px;
}
""" + '</style>',
    )
    html = _once(
        html,
        '</body>',
        """<dialog id="novaKnowledgeDialog" aria-label="Conhecimento aprovado da NOVA">
 <div style="display:flex;align-items:center;justify-content:space-between;gap:12px">
  <h2 style="margin:0;font-size:20px">Conhecimento aprovado</h2>
  <button id="novaKnowledgeClose" type="button" aria-label="Fechar conhecimento">Fechar</button>
 </div>
 <p class="hint">Estas notas são dadas e aprovadas por ti, não são factos verificados pela NOVA.
 Não treinam modelos e não ativam a pesquisa ou chamadas pagas. Guarda apenas correções sem segredos.</p>
 <div id="novaKnowledgeList" aria-live="polite"></div>
 <hr>
 <label class="nova-knowledge-field">Tema ou palavras-chave (3–100 caracteres)
  <input id="novaKnowledgeTopic" type="text" maxlength="100" autocomplete="off">
 </label>
 <label class="nova-knowledge-field">Correção factual (10–500 caracteres)
  <textarea id="novaKnowledgeFact" maxlength="500" rows="3"></textarea>
 </label>
 <label class="nova-knowledge-field">URL de referência HTTPS (opcional)
  <input id="novaKnowledgeSource" type="url" maxlength="500" inputmode="url">
 </label>
 <label class="nova-knowledge-field">
  <input id="novaKnowledgeReview" type="checkbox" checked>
  A informação pode mudar e deve ser revista quando necessário
 </label>
 <label class="nova-knowledge-field">
  <input id="novaKnowledgeApprove" type="checkbox">
  Aprovo explicitamente guardar esta nota na NOVA
 </label>
 <div class="nova-knowledge-actions">
  <button id="novaKnowledgeSave" type="button">Guardar correção</button>
 </div>
 <p id="novaKnowledgeStatus" class="hint" role="status"></p>
</dialog>
<script>
(function(){
 const $n=id=>document.getElementById(id);
 const btn=$n('novaKnowledgeBtn'),dialog=$n('novaKnowledgeDialog');
 const status=$n('novaKnowledgeStatus'),notes=$n('novaKnowledgeList');
 const router=$n('novaFreeRouter');
 if(router)router.addEventListener('change',function(){
   if(router.checked && $n('model').value!=='free_auto'){
     router.checked=false;
     const summary=$n('toolsSummary');
     if(summary)summary.textContent='Router apenas com Gratuito · automático';
   }
 });
 $n('model').addEventListener('change',function(){
   if(router && this.value!=='free_auto')router.checked=false;
 });
 async function refresh(){
   const resp=await get('/_nova/knowledge');
   notes.replaceChildren();
   const rows=Array.isArray(resp.notes)?resp.notes:[];
   if(!rows.length){const x=document.createElement('p');x.textContent='Nenhuma correção aprovada ainda.';notes.append(x);}
   for(const item of rows){
     const wrap=document.createElement('div');wrap.className='entry';
     const strong=document.createElement('strong');strong.textContent=item.topic;
     const fact=document.createElement('div');fact.textContent=item.fact;
     const date=document.createElement('small');
     date.textContent='Aprovado por ti: '+String(item.approved_at||'').slice(0,10)
         +(item.needs_recheck?' · requer revisão':'');
     const remove=document.createElement('button');
     remove.type='button';remove.textContent='Eliminar nota';
     remove.onclick=async function(){
       if(!window.confirm('Eliminar esta correção aprovada?'))return;
       try{await api('/_nova/knowledge/delete',{id:item.id,approved:true});await refresh();}
       catch(e){status.textContent='Erro ao eliminar: '+e.message;}
     };
     wrap.append(strong,fact,date,remove);
     notes.append(wrap);
   }
 }
 btn.onclick=async function(){
   if(typeof setNavOpen==='function')setNavOpen(false);
   status.textContent='';
   dialog.showModal();
   try{await refresh();}catch(e){status.textContent='Erro ao ler as notas: '+e.message;}
 };
 $n('novaKnowledgeClose').onclick=()=>dialog.close();
 $n('novaKnowledgeSave').onclick=async function(){
   if(!$n('novaKnowledgeApprove').checked){
     status.textContent='Confirma explicitamente que aprovas esta correção.';return;
   }
   const payload={topic:$n('novaKnowledgeTopic').value.trim(),
     fact:$n('novaKnowledgeFact').value.trim(),
     source_url:$n('novaKnowledgeSource').value.trim(),
     needs_recheck:$n('novaKnowledgeReview').checked,approved:true};
   try{
     await api('/_nova/knowledge/add',payload);
     $n('novaKnowledgeTopic').value='';$n('novaKnowledgeFact').value='';
     $n('novaKnowledgeSource').value='';$n('novaKnowledgeApprove').checked=false;
     status.textContent='Correção aprovada e guardada. Nenhuma chamada ao modelo.';
     await refresh();
   }catch(e){status.textContent='Não foi possível guardar: '+e.message;}
 };
})();
</script></body>""",
    )
    # Preserve a structured backend error code, rather than treating
    # all 4xx responses as uncertain transport failures. Only Android uses
    # this adaptation; browser/Termux behavior is kept intact.
    html = _once(
        html,
        """async function api(path,data){const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data||{})});const j=await r.json();if(!r.ok)throw Error(j.error||('Erro HTTP '+r.status));return j}""",
        """async function api(path,data){const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data||{})});const j=await r.json();
if(!r.ok){const err=Error(j.error||('Erro HTTP '+r.status));
err.code=typeof j.code==='string'?j.code:'';
err.status=r.status;throw err}return j}""",
    )
    html = _once(
        html,
        """ const node=message('system','Não foi possível confirmar o resultado deste envio: '+detail+""",
        """ if(error?.code==='free_model_empty'){
   const node=message('system',detail+
     ' O modelo gratuito terminou sem resposta visível. Nenhuma segunda chamada foi realizada. '+
     'Podes escolher outro modelo gratuito no seletor acima; o texto foi mantido na caixa de mensagem.');
   node.dataset.chatDeliveryState='provider_completed_empty';
   node.dataset.reasonCode='free_model_empty';
   return {version:1,status:'provider_completed_empty',reason_code:'free_model_empty',
     allowed_actions:['choose_free_model'],source:'provider_response',cost_usd:0};
 }
 const node=message('system','Não foi possível confirmar o resultado deste envio: '+detail+""",
    )
    # A paid request can complete with no visible text; never conceal the
    # possibility of billing. A budget rejection is local and definitely
    # occurs before any provider call.
    html = _once(
        html,
        """ const node=message('system','Não foi possível confirmar o resultado deste envio: '+detail+""",
        """ if(error?.code==='paid_model_empty'){
   const node=message('system',detail+
     ' Não foi feita nova chamada. Consulta a utilização real na OpenRouter.');
   node.dataset.chatDeliveryState='provider_completed_empty';
   node.dataset.reasonCode='paid_model_empty';
   return {version:1,status:'provider_completed_empty',reason_code:'paid_model_empty',
     allowed_actions:['inspect_provider_usage'],source:'provider_response',cost_usd:null};
 }
 if(error?.code==='paid_budget_blocked'||error?.code==='paid_consent_required'){
   const node=message('system','Pedido pago bloqueado antes do envio: '+detail+
     ' Não houve chamada à OpenRouter neste pedido.');
   node.dataset.chatDeliveryState='rejected_locally';
   node.dataset.reasonCode=error.code;
   return {version:1,status:'rejected_locally',reason_code:error.code,
     allowed_actions:['choose_free_model'],source:'local_server',cost_usd:0};
 }
 const node=message('system','Não foi possível confirmar o resultado deste envio: '+detail+""",
    )
    # A query with unrelated hits was rejected before model inference. Never
    # show the generic "perhaps billed" warning for this deterministic error.
    html = _once(
        html,
        """ const node=message('system','Não foi possível confirmar o resultado deste envio: '+detail+""",
        """ if(error?.code==='search_no_relevant_sources'){
   const node=message('system',detail);
   node.dataset.chatDeliveryState='rejected_locally';
   node.dataset.reasonCode='search_no_relevant_sources';
   return {version:1,status:'rejected_locally',
     reason_code:'search_no_relevant_sources',
     allowed_actions:['refine_query','disable_research'],
     source:'local_relevance_filter',cost_usd:0};
 }
 const node=message('system','Não foi possível confirmar o resultado deste envio: '+detail+""",
    )
    # A missing OpenRouter key is rejected locally *before* contacting
    # any provider. Never show the generic possible-billing warning for it.
    html = _once(
        html,
        """ const node=message('system','Não foi possível confirmar o resultado deste envio: '+detail+""",
        """ if(detail.startsWith('OpenRouter não configurado.')){
   const node=message('system','Pedido bloqueado antes de contactar a OpenRouter: '+detail+
     ' Não houve chamada nem cobrança pela OpenRouter neste pedido.');
   node.dataset.chatDeliveryState='rejected_locally';
   node.dataset.reasonCode='missing_openrouter_key';
   return {version:1,status:'rejected_locally',reason_code:'missing_openrouter_key',
     allowed_actions:['configure_provider'],source:'local_server',cost_usd:0};
 }
 const node=message('system','Não foi possível confirmar o resultado deste envio: '+detail+""",
    )
    # Preserve the unsent text as a draft, rather than suggesting a retry.
    html = _once(
        html,
        """ message('user',text);
 const wait=message('assistant','A processar…');""",
        """ const attemptedUserMessage=message('user',text);
 const wait=message('assistant','A processar…');""",
    )
    html = _once(
        html,
        """   showChatDeliveryUnknown(e);
   return;""",
        """   if(['free_model_empty','paid_model_empty','paid_budget_blocked',
       'paid_consent_required','search_no_relevant_sources'].includes(e?.code) ||
      String(e?.message||e).startsWith('OpenRouter não configurado.')){
     attemptedUserMessage.remove();
     $('question').value=text;
     resizeComposer();
   }
   showChatDeliveryUnknown(e);
   return;""",
    )
    html = _once(
        html,
        '<input id="autoLearn" type="checkbox"> Ativar investigação periódica (0 USD de API)',
        '<input id="autoLearn" type="checkbox" disabled aria-disabled="true">'
        ' Investigação periódica indisponível nesta APK; usa Investigar agora',
    )
    html = _once(
        html,
        'Enquanto o servidor estiver ativo, investiga até dois temas por ciclo, '
        'guarda excertos e tenta ler uma página por tema. Não chama OpenRouter; '
        'ler uma página não garante que a informação é verdadeira. '
        'O Android pode suspender o processo.',
        'Investigação manual disponível. O agendamento em segundo plano está '
        'desativado nesta APK. A pesquisa não chama o modelo de IA, mas depende '
        'da ligação e dos limites do fornecedor.',
    )
    html = _once(
        html,
        'Até 12 temas. Atualização automática aproximadamente a cada 24 h '
        'quando o Termux está ativo.',
        'Até 12 temas. As pesquisas só são executadas quando selecionas '
        'Investigar agora; não há tarefas automáticas Android.',
    )
    # OPPO WebView: let the native keyboard resize the app once, rather than
    # fighting CSS !important heights and the legacy 90px JavaScript minimum.
    # Only the Android copy is modified; Termux keeps the original composer.
    html = _once(
        html,
        "function resizeComposer(){const t=$('question');t.style.height='auto';const max=Math.min(window.innerHeight*.39,230);t.style.height=Math.min(t.scrollHeight,Math.max(90,max))+'px'}",
        """function resizeComposer(){
 const t=$('question');
 const viewport=window.visualViewport;
 const visibleHeight=Math.min(window.innerHeight,viewport?viewport.height:window.innerHeight);
 const maximum=Math.max(43,Math.min(146,Math.floor(visibleHeight*.24)));
 t.style.setProperty('height','43px','important');
 const required=t.scrollHeight;
 t.style.setProperty('height',Math.max(43,Math.min(required,maximum))+'px','important');
 t.style.overflowY=required>maximum?'auto':'hidden';
}""",
    )
    html = _once(
        html,
        "$('question').addEventListener('input',resizeComposer);window.addEventListener('resize',resizeComposer);resizeComposer();",
        """function novaSyncVisibleViewport(){
 const viewport=window.visualViewport;
 const available=Math.min(window.innerHeight,viewport?viewport.height:window.innerHeight);
 document.documentElement.style.setProperty('--nova-visible-height',
   Math.floor(available)+'px');
 resizeComposer();
}
$('question').addEventListener('input',resizeComposer);
$('question').addEventListener('focus',novaSyncVisibleViewport);
window.addEventListener('resize',novaSyncVisibleViewport);
if(window.visualViewport){
 window.visualViewport.addEventListener('resize',novaSyncVisibleViewport);
 window.visualViewport.addEventListener('scroll',novaSyncVisibleViewport);
}
novaSyncVisibleViewport();""",
    )
    html = _once(
        html,
        '</style>',
        """/* NOVA Android 1.0.13: one keyboard-safe composer and one focus ring. */
html[data-nova-theme] .app{
 height:var(--nova-visible-height,100dvh);min-height:0
}
html[data-nova-theme] .compose #question{
 box-sizing:border-box;width:100%;min-width:0;min-height:43px!important;
 height:43px!important;max-height:min(26dvh,146px)!important;
 field-sizing:fixed!important;resize:none;margin:0;
 padding:8px 5px 9px;line-height:1.5;overflow-y:auto;
 background:transparent;color:var(--nv-ink);border:0!important;
 box-shadow:none!important
}
html[data-nova-theme] #question:focus,
html[data-nova-theme] #question:focus-visible{
 outline:0!important;outline-offset:0!important;box-shadow:none!important
}
html[data-nova-theme] .input-shell:focus-within{
 border-color:var(--nv-muted);box-shadow:none
}
@media(max-height:540px){
 html[data-nova-theme] .composer{padding-top:6px;padding-bottom:6px}
 html[data-nova-theme] .compose-foot{min-height:36px}
}
</style>""",
    )
    from resilience_ui import adapt_resilience
    from audit_ui_114 import adapt_audit_ui
    from ui_p2_polish import adapt_p2_ui
    html = adapt_p2_ui(adapt_audit_ui(adapt_resilience(html)))
    from pathlib import Path
    local_ui = Path(__file__).with_name("local_chat_ui.js").read_text(encoding="utf-8")
    html = _once(html, '<option value="free_auto">',
                 '<option value="local_gguf">IA Local · Offline</option>'
                 + '<option value="free_auto">')
    html = _once(html, '<div class="input-shell">',
                 '<div id="localControls" hidden>'
                 '<div class="tool-buttons">'
                 '<button id="localChoose" type="button">Selecionar GGUF</button>'
                 '<button id="localStop" type="button" disabled>Parar</button>'
                 '</div><span id="localModel"></span>'
                 '<span id="localState" role="status"></span></div><div class="input-shell">')
    html = _once(html, '</style>', """
#localControls{padding:6px 10px;color:var(--nv-copy);font-size:13px}
#localControls[hidden]{display:none}
#localControls .tool-buttons{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:4px}
#localControls button{min-height:44px}
#localState,#localModel{display:block;overflow-wrap:anywhere}
#labBtn,#labDrawer{display:none!important}
</style>""")
    html = _once(html, " if(busy||!novaDraftReady)return;",
                 " if(busy||!novaDraftReady||novaLocalImporting||novaLocalManaging)return;\n"
                 " await novaInitialMode;\n"
                 " if(busy||!novaModeReady||novaLocalImporting||novaLocalManaging)return;\n"
                 " if(novaIsLocal())return novaSendLocal();")
    html = _once(html, "   response=await api('/api/chat',chatRequest);",
                 "   await novaModeWrite;\n   response=await api('/api/chat',chatRequest);")
    from easyui_ui import adapt_easyui
    html = adapt_easyui(html, _once)
    selection = '<p id="modelSelected" class="hint" aria-live="polite"></p>'
    hint = '<p class="hint">Sugestões calculadas localmente. Não são testes de desempenho nem uma consulta de disponibilidade ou preços atuais. Não executam IA.</p>'
    html = _once(html, hint + '\n ' + selection, selection + """
 <section id="localModelLibrary" class="entry" aria-labelledby="localLibraryTitle">
  <h3 id="localLibraryTitle">Modelos offline</h3>
  <div id="localLibraryList"></div>
  <button id="localLibraryImport" type="button">Importar GGUF</button>
  <p id="localLibraryStatus" class="hint" role="status"></p>
  <details class="usage-details"><summary>Ficheiros autorizados</summary>
   <ul id="localLibraryCatalog"></ul>
  </details>
 </section>
 <div id="cloudModelAdvisor">
 """ + hint)
    html = _once(html, ' </div></div>\n<div id="usageDrawer"', ' </div></div></div>\n<div id="usageDrawer"')
    html = _once(html, ' advisorSelection();refreshModelAdvice();', " advisorSelection();novaOpenModelLibrary();")
    return _once(html, '</script></body></html>', local_ui + '</script></body></html>')


if __name__ == "__main__":
    from pathlib import Path
    import sys
    if len(sys.argv) != 3:
        raise SystemExit("usage: patch_html.py original.html target.html")
    Path(sys.argv[2]).write_text(
        adapt(Path(sys.argv[1]).read_text(encoding="utf-8")),
        encoding="utf-8",
    )
