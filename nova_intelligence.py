"""NOVA v0.8: deterministic task routing and evidence-quality auditing.

No model inference, web requests or execution of generated code occurs here.
Results are *diagnostic*, not factual-verification or a guarantee of correctness.
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit

_CITATION = re.compile(r'(?<!\w)\[(\d{1,3})\]')
_NO_SEARCH = re.compile(
    r'(?i)(?:n[aã]o\s+(?:foi|fiz|realizei|executei|houve|consegui)\s+(?:uma?\s+)?(?:pesquis|consult)|'
    r'n[aã]o\s+(?:tenho|tive)\s+acesso\s+[aà]\s+internet|'
    r'pesquisa\s+n[aã]o\s+(?:foi|p[oô]de\s+ser)\s+(?:feita|efetuada))'
)
_ZERO_READ = re.compile(
    r'(?i)(?:n[aã]o\s+li\s+nenhuma\s+p[aá]gina|nenhuma\s+p[aá]gina\s+(?:foi\s+)?(?:lida|consultada|aberta)|'
    r'0\s+p[aá]ginas?\s+(?:lidas?|consultadas?|abertas?))'
)
_OFFICIAL_RE = re.compile(r'(?i)(?:fontes?\s+oficiais?\s+(?:consultadas?|verificadas?)|confirmei\s+(?:no|na|pela)\s+(?:site|documenta[cç][aã]o)\s+oficial)')
_FACTUAL_VERIFY = re.compile(r'(?i)\b(?:verificado\s+independentemente|confirmei\s+(?:independentemente|pela\s+fonte)|comprovado\s+por\s+fontes?)\b')
_CODE = re.compile(r'(?i)\b(?:c[oó]digo|programa[cç][aã]o|python|javascript|html|api\b|bug\b|script|fun[cç][aã]o|teste\s+unit[aá]rio)\b')
_DOCUMENT = re.compile(r'(?i)\b(?:pdf|ficheiro|documento|anexo|relat[oó]rio|contrato|texto\s+anexado)\b')
_RESEARCH = re.compile(r'(?i)\b(?:pesquisa|investiga|fontes?|not[ií]cias|recente|atualizad|lan[cç]ament|estudo|compara)')


def primary_candidate(url):
    """Known canonical publisher paths, not proof that a claim is true."""
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or '').lower()
        path = parsed.path.lower()
        return (parsed.scheme == 'https' and (
            host == 'qwenlm.github.io' or
            (host == 'huggingface.co' and path.startswith('/qwen/')) or
            (host == 'github.com' and path.startswith('/qwenlm/')) or
            host in ('alibabacloud.com', 'www.alibabacloud.com')))
    except (TypeError, ValueError):
        return False


def plan(question, research=False, attachment_count=0, sources=None):
    """A short transparent action plan to improve prompting, not private reasoning."""
    q = str(question)[:4500]
    if attachment_count or _DOCUMENT.search(q):
        kind = 'documentos'
        steps = ('Identificar o objetivo e os excertos disponíveis.',
                 'Separar observações documentais de inferências.',
                 'Indicar páginas ou conteúdo ausente antes de concluir.')
    elif _CODE.search(q):
        kind = 'programacao'
        steps = ('Definir comportamento esperado e restrições.',
                 'Propor código ou correção verificável.',
                 'Distinguir revisão estática de testes executados.')
    elif research and _RESEARCH.search(q):
        kind = 'investigacao'
        steps = ('Identificar a pergunta e os critérios de confirmação.',
                 'Comparar fontes com origem e leitura assinaladas.',
                 'Separar concordância entre fontes de confirmação independente.')
    else:
        kind = 'geral'
        steps = ('Responder diretamente ao pedido.',
                 'Distinguir factos, suposições e lacunas relevantes.',
                 'Não afirmar ferramentas ou testes que não foram executados.')
    if research and sources:
        read = sum(s.get('read_status') in ('read','read_partial') for s in sources)
        extra = (f'Neste pedido foram obtidos {len(sources)} links e texto extraído de {read} páginas; '
                 'não afirmar leitura integral nem veracidade independente.')
    elif research:
        extra = 'Pesquisa pedida; não inventar resultados quando a recolha falha.'
    else:
        extra = 'Pesquisa online desativada neste pedido; não alegar verificação atual.'
    return {'kind': kind, 'steps': list(steps), 'evidence_instruction':extra}


def evidence_report(answer, sources=None, searches=None, research=False):
    """Cheap, reproducible checks against *tool metadata*, not fact checking.

    Warnings are advisory; do not remove or rewrite the model's paid response.
    """
    sources = sources if isinstance(sources,list) else []
    searches = searches if isinstance(searches,list) else []
    a = str(answer or '')[:40000]
    read = sum(s.get('read_status') in ('read','read_partial') for s in sources)
    partial = sum(s.get('read_status') == 'read_partial' for s in sources)
    snippet = sum(s.get('read_status') in (None,'snippet_only') for s in sources)
    failed = sum(s.get('read_status') == 'unavailable' for s in sources)
    primary = sum(primary_candidate(s.get('url','')) for s in sources)
    found = sorted({int(x) for x in _CITATION.findall(a)})
    invalid = [n for n in found if not 1<=n<=len(sources)] if research else []
    warnings=[]
    if research and sources and _NO_SEARCH.search(a):
        warnings.append('A resposta afirma que não houve pesquisa, mas o servidor recolheu fontes neste pedido.')
    if research and read and _ZERO_READ.search(a):
        warnings.append('A resposta afirma que nenhuma página foi lida, embora tenha havido extração de texto.')
    if invalid:
        warnings.append('A resposta menciona referências sem correspondência nos links recolhidos: '+', '.join(f'[{i}]' for i in invalid[:8])+'.')
    if research and primary == 0 and _OFFICIAL_RE.search(a):
        warnings.append('A resposta afirma consultar documentação oficial, mas nenhum URL recolhido coincide com os domínios oficiais conhecidos deste tema.')
    if research and read == 0 and _FACTUAL_VERIFY.search(a):
        warnings.append('A resposta afirma verificação factual, mas só foram obtidos excertos ou páginas inacessíveis.')
    if research and not sources:
        warnings.append('Não foram obtidas fontes nesta pesquisa.')
    if research and sources and read == 0:
        warnings.append('Nenhuma página teve texto extraído; os resultados não substituem a leitura dos documentos.')
    if len(a.strip()) < 25:
        warnings.append('Resposta muito curta para avaliação de qualidade.')
    if not research:
        level = 'sem_pesquisa_neste_pedido'
    elif read and primary:
        level = 'texto_extraido_com_fonte_primaria_candidata'
    elif read:
        level = 'texto_extraido_sem_fonte_primaria_identificada'
    elif sources:
        level = 'apenas_resultados_de_pesquisa'
    else:
        level = 'pesquisa_sem_resultados'
    return {
        'status': 'rever' if warnings else 'sem_inconsistencias_mecanicas',
        'level': level,
        'warnings': warnings[:5],
        'metrics': {'searches':len(searches) if research else 0,
                    'links':len(sources) if research else 0,
                    'pages_extracted':read,'pages_partial':partial,
                    'snippet_only':snippet,'unavailable':failed,
                    'primary_candidates':primary,'unmatched_citations':len(invalid)},
        'note':'Auditoria mecânica; não confirma se as afirmações são verdadeiras.'
    }


def selftest():
    """Fixed no-network acceptance fixtures; reproducible and free."""
    fixtures = [
        ("O servidor pesquisou e comparou [1].",[{'url':'https://qwenlm.github.io/post/qwen/','read_status':'read'}], True,'sem_inconsistencias_mecanicas'),
        ("Não houve pesquisa neste pedido.",[{'url':'https://example.org/a','read_status':'read'}], True,'rever'),
        ("Não li nenhuma página.",[{'url':'https://example.org/a','read_status':'read'}], True,'rever'),
        ("A fonte [3] sustenta a afirmação.",[{'url':'https://example.org/a','read_status':'snippet_only'}], True,'rever'),
        ("Analisei o código fornecido sem executar testes.",[],False,'sem_inconsistencias_mecanicas'),
        ("Texto sem pesquisa online neste pedido.",[],True,'rever'),
    ]
    rows=[]
    for i,(answer,sources,research,wanted) in enumerate(fixtures,1):
        result=evidence_report(answer,sources,[],research)
        rows.append({'test':i,'passed':result['status']==wanted})
    return {'ok':all(item['passed'] for item in rows),'passed':sum(x['passed'] for x in rows),
            'total':len(rows),'results':rows,'cost_usd':0,
            'note':'Testa regras mecânicas em exemplos fixos, NÃO mede a inteligência do modelo.'}
