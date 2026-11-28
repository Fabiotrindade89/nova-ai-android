"""Presentational EasyUI changes to the generated Android HTML."""
from pathlib import Path
import re


NAV_GROUPS = (
    ("Conversa", ("fileBtn", "exportChatBtn")),
    ("Memória e aprendizagem", ("memoryBtn", "novaKnowledgeBtn", "learningBtn")),
    ("Modelos e ferramentas", ("modelAdvisorBtn", "usageBtn", "labBtn")),
    ("Aplicação", ("androidSettingsBtn", "novaThemeToggle")),
)


def adapt_easyui(html, replace_once):
    nav = re.search(r'(<nav class="navpanel"[^>]*>)(.*?)(</nav>)', html, re.S)
    if nav is None:
        raise ValueError("Navegação Android em falta")
    content = nav[2]
    actions = list(re.finditer(r'<(button|a) id="([^"]+)"[^>]* class="nav-action"[^>]*>.*?</\1>', content, re.S))
    by_id = {item[2]: item[0] for item in actions}
    if len(actions) != len(by_id) or set(by_id) != {key for _, keys in NAV_GROUPS for key in keys}:
        raise ValueError("Os controlos da navegação Android mudaram")
    if content[actions[0].start():actions[-1].end()] != "".join(item[0] for item in actions):
        raise ValueError("A navegação Android contém elementos adicionais")
    groups = "".join(
        f'<section class="nova-nav-group"><h3>{heading}</h3>'
        + "".join(by_id[key] for key in keys) + "</section>"
        for heading, keys in NAV_GROUPS
    )
    html = replace_once(html, nav[0], nav[1] + content[:actions[0].start()] + groups
                        + content[actions[-1].end():] + nav[3])
    active = '<p id="modelSelected" class="hint" aria-live="polite"></p>'
    html = replace_once(html, active, "")
    anchor = '<label class="hint" for="advisorTask">Tipo de tarefa</label>'
    html = replace_once(html, ' <div class="entry">\n  ' + anchor,
                        ' ' + active + '\n <div class="entry">\n  ' + anchor)
    html = replace_once(
        html,
        '<p class="hint">Memórias aprovadas entram no contexto enviado à OpenRouter. Podes adicionar ou eliminar. As sugestões automáticas exigem revisão.</p>',
        '<div class="memory-mode"><p class="hint">As memórias ficam neste dispositivo.</p>'
        '<h3>Com IA Local</h3><p class="hint">O GGUF usa apenas a pergunta atual e processa-a no dispositivo.</p>'
        '<h3>Com OpenRouter</h3><p class="hint">As memórias guardadas ficam na NOVA. A OpenRouter recebe o pedido enviado e o contexto da conversa. '
        'Podes adicionar ou eliminar memórias. As sugestões automáticas exigem revisão.</p></div>',
    )
    css = Path(__file__).with_name("easyui.css").read_text(encoding="utf-8")
    return replace_once(html, "</style>", "\n" + css + "</style>")
