"""NOVA v0.9: offline evaluation and supervised response learning.

No web requests, model calls, execution of generated code, or automatic
promotion of unverified feedback to system instructions.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

_RULES = {
    'false_search_claim': (
        'Afirmou não ter pesquisado apesar de existir recolha web',
        'Quando o servidor fornecer resultados de pesquisa deste turno, identifica-os como pesquisa efetiva do servidor e distingue links de páginas com texto extraído.'),
    'false_read_claim': (
        'Afirmou não ter lido páginas apesar da extração',
        'Quando existir texto extraído de páginas neste turno, reconhece a extração e não a confundas com leitura integral nem com prova factual.'),
    'invalid_citation': (
        'Citou referências que não existem nos resultados',
        'Antes de citar um número [n], confirma que esse número corresponde a uma fonte recolhida neste turno; caso contrário remove a referência.'),
    'official_claim': (
        'Afirmou fonte oficial não identificada',
        'Não classifiques uma fonte como oficial apenas pelo nome. Distingue domínio oficial verificado de fonte secundária.'),
    'factual_certainty': (
        'Afirmou verificação sem páginas lidas',
        'Quando apenas existem snippets, evita declarar factos como verificados; comunica a limitação.'),
}


def init(con):
    con.execute('''CREATE TABLE IF NOT EXISTS response_feedback(
        chat_id INTEGER PRIMARY KEY,
        rating INTEGER NOT NULL CHECK (rating IN (-1,1)),
        comment TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    )''')
    con.execute('''CREATE TABLE IF NOT EXISTS learned_rules(
        id INTEGER PRIMARY KEY,
        code TEXT NOT NULL UNIQUE,
        title TEXT NOT NULL,
        instruction TEXT NOT NULL,
        source TEXT NOT NULL CHECK (source IN ('system','user')),
        status TEXT NOT NULL CHECK (status IN ('pending','approved','rejected')),
        occurrences INTEGER NOT NULL DEFAULT 1,
        origin_chat_id INTEGER,
        created_at TEXT NOT NULL
    )''')
    con.execute('CREATE INDEX IF NOT EXISTS learned_rules_status_idx ON learned_rules(status)')
    con.commit()


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def _clean_text(value, limit=350):
    if not isinstance(value, str):
        raise ValueError('A correção deve ser texto.')
    value = re.sub(r'\s+', ' ', value).strip()
    if len(value) > limit:
        raise ValueError('Correção demasiado longa.')
    return value


def feedback_for(con, chat_id):
    row=con.execute('SELECT rating,comment FROM response_feedback WHERE chat_id=?',(chat_id,)).fetchone()
    return {'rating':row[0],'comment':row[1]} if row else None


def save_feedback(con,chat_id,rating,comment='',propose_rule=False):
    if type(chat_id) is not int or chat_id<=0:
        raise ValueError('ID de mensagem inválido.')
    if type(rating) is not int or rating not in (-1,1):
        raise ValueError('Avaliação inválida.')
    if type(propose_rule) is not bool:
        raise ValueError('Proposta de regra inválida.')
    correction=_clean_text(comment,350)
    row=con.execute('SELECT role FROM chat WHERE id=?',(chat_id,)).fetchone()
    if not row or row[0]!='assistant':
        raise ValueError('Só podes avaliar respostas da NOVA guardadas no chat.')
    if propose_rule and (rating!=-1 or len(correction)<12):
        raise ValueError('Para propor uma regra, descreve uma correção com pelo menos 12 caracteres.')
    con.execute('''INSERT INTO response_feedback(chat_id,rating,comment,created_at)
                 VALUES (?,?,?,?) ON CONFLICT(chat_id) DO UPDATE SET
                 rating=excluded.rating,comment=excluded.comment,created_at=excluded.created_at''',
                (chat_id,rating,correction,_now()))
    if propose_rule:
        # The correction is NOT automatically put into the model prompt.
        code=f'user_feedback:{chat_id}'
        existing=con.execute('SELECT status FROM learned_rules WHERE code=?',(code,)).fetchone()
        if not existing:
            con.execute('''INSERT INTO learned_rules
                         (code,title,instruction,source,status,occurrences,origin_chat_id,created_at)
                         VALUES (?,?,?,'user','pending',1,?,?)''',
                        (code,'Regra proposta pelo utilizador',correction,chat_id,_now()))
        elif existing[0]=='pending':
            con.execute('UPDATE learned_rules SET instruction=? WHERE code=?',(correction,code))
        # Never silently mutate already approved or explicitly rejected lessons.
    con.commit()
    return {'ok':True,'feedback':feedback_for(con,chat_id),'cost_usd':0}


def _codes_from_quality(quality):
    warnings=quality.get('warnings',[]) if isinstance(quality,dict) else []
    result=set()
    for w in warnings:
        low=str(w).lower()
        if 'não houve pesquisa' in low or 'afirma que não houve pesquisa' in low:
            result.add('false_search_claim')
        if 'nenhuma página foi lida' in low:
            result.add('false_read_claim')
        if 'referências sem correspondência' in low:
            result.add('invalid_citation')
        if 'documentação oficial' in low:
            result.add('official_claim')
        if 'verificação factual' in low:
            result.add('factual_certainty')
    return result


def capture_mechanical_errors(con,quality,chat_id):
    """Accumulates diagnostic categories, never auto-approves a rule."""
    codes=_codes_from_quality(quality)
    for code in codes:
        title,instruction=_RULES[code]
        con.execute('''INSERT INTO learned_rules
                     (code,title,instruction,source,status,occurrences,origin_chat_id,created_at)
                     VALUES (?,?,?,'system','pending',1,?,?)
                     ON CONFLICT(code) DO UPDATE SET occurrences=occurrences+1''',
                    (code,title,instruction,chat_id,_now()))
    con.commit()
    return len(codes)


def lessons(con,limit=25):
    return [{'id':row[0],'code':row[1],'title':row[2],'instruction':row[3],
             'source':row[4],'status':row[5],'occurrences':row[6]}
            for row in con.execute('''SELECT id,code,title,instruction,source,status,occurrences
                     FROM learned_rules WHERE status != 'rejected'
                     ORDER BY CASE status WHEN 'pending' THEN 0 ELSE 1 END,
                     occurrences DESC,id DESC LIMIT ?''',(limit,))]


def approved_instructions(con,limit=5):
    return [r[0] for r in con.execute('''SELECT instruction FROM learned_rules
               WHERE status='approved' ORDER BY id DESC LIMIT ?''',(limit,))]


def decide_lesson(con,id_,action):
    if type(id_) is not int or id_<=0:
        raise ValueError('ID de regra inválido.')
    if action not in ('approve','reject','remove'):
        raise ValueError('Operação inválida.')
    item=con.execute('SELECT status FROM learned_rules WHERE id=?',(id_,)).fetchone()
    if not item:raise ValueError('Regra não encontrada.')
    if action == 'approve':
        if item[0]!='pending':raise ValueError('A regra já foi revista.')
        con.execute('UPDATE learned_rules SET status=? WHERE id=?',('approved',id_))
    elif action == 'reject':
        if item[0]!='pending':raise ValueError('A regra já foi revista.')
        con.execute('UPDATE learned_rules SET status=? WHERE id=?',('rejected',id_))
    else:
        if item[0]!='approved':raise ValueError('A remoção exige uma regra previamente aprovada.')
        con.execute('UPDATE learned_rules SET status=? WHERE id=?',('rejected',id_))
    con.commit()
    return {'ok':True,'cost_usd':0}


def metrics(con):
    """Aggregate local mechanical alerts and votes, not factual accuracy rates."""
    counts=con.execute('''SELECT
          COUNT(*), COALESCE(SUM(CASE WHEN rating=1 THEN 1 ELSE 0 END),0),
          COALESCE(SUM(CASE WHEN rating=-1 THEN 1 ELSE 0 END),0)
          FROM response_feedback''').fetchone()
    rows=con.execute('''SELECT quality_json FROM chat_quality
                    ORDER BY chat_id DESC LIMIT 100''').fetchall()
    assessed=len(rows)
    flagged=0
    for (raw,) in rows:
        try:
            if json.loads(raw).get('warnings'): flagged+=1
        except (json.JSONDecodeError,TypeError,AttributeError): flagged+=1
    return {'assessed_responses':assessed,'mechanical_alerts':flagged,
            'rated_responses':counts[0],'helpful':counts[1],'needs_correction':counts[2],
            'approved_rules':con.execute("SELECT count(*) FROM learned_rules WHERE status='approved'").fetchone()[0],
            'pending_rules':con.execute("SELECT count(*) FROM learned_rules WHERE status='pending'").fetchone()[0],
            'note':'Estatísticas locais: não medem precisão factual nem treino dos pesos do modelo.',
            'cost_usd':0}


def selftest():
    import sqlite3
    con=sqlite3.connect(':memory:')
    try:
        con.execute('CREATE TABLE chat(id INTEGER PRIMARY KEY,role TEXT,content TEXT)')
        con.execute('CREATE TABLE chat_quality(chat_id INTEGER PRIMARY KEY,quality_json TEXT)')
        init(con)
        con.execute("INSERT INTO chat(role,content) VALUES('user','pergunta')")
        con.execute("INSERT INTO chat(role,content) VALUES('assistant','resposta')")
        save_feedback(con,2,-1,'Não confundir links com páginas efetivamente lidas.',True)
        before=approved_instructions(con)
        lesson=lessons(con)[0]
        decide_lesson(con,lesson['id'],'approve')
        after=approved_instructions(con)
        capture_mechanical_errors(con,{'warnings':['A resposta afirma que não houve pesquisa, mas o servidor recolheu fontes neste pedido.']},2)
        m=metrics(con)
        checks={
            'feedback_guardado':feedback_for(con,2)['rating']==-1,
            'sem_promocao_automatica':before==[],
            'aprovacao_necessaria':len(after)==1,
            'diagnostico_gerou_candidato':any(x['source']=='system' for x in lessons(con)),
            'contadores_locais':m['needs_correction']==1 and m['pending_rules']==1,
            'sem_consumo_api':m['cost_usd']==0,
        }
        return {'ok':all(checks.values()),'passed':sum(checks.values()),'total':len(checks),
                'results':checks,'cost_usd':0,'note':m['note']}
    finally:
        con.close()
