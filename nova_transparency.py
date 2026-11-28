"""NOVA 0.9.2: honest disclosure of model/provider refusals, without paid probes.

No topic list or keyword blacklist. This module never accesses projects, never
attempts to bypass external model/provider controls, and never transmits data.
"""
from collections import Counter

def classify(result, final_text='', finish_reason=None):
    """Classify *structured* provider outcomes; never infer censorship from prose alone."""
    if not isinstance(result,dict):
        return {'kind':'invalid_response','explanation':'Resposta do fornecedor inválida.'}
    choices=result.get('choices')
    first=choices[0] if isinstance(choices,list) and choices and isinstance(choices[0],dict) else {}
    msg=first.get('message') if isinstance(first.get('message'),dict) else {}
    finish=finish_reason or first.get('finish_reason')
    if finish=='content_filter':
        return {'kind':'provider_filter','explanation':'O modelo ou fornecedor marcou este pedido como filtrado. Não é uma lista de temas bloqueados pela NOVA.'}
    if isinstance(msg.get('refusal'),str) and msg['refusal'].strip():
        return {'kind':'provider_refusal','explanation':'O fornecedor indicou uma recusa na resposta estruturada.'}
    if final_text and str(final_text).strip():
        return {'kind':'answered','explanation':'Foi devolvido texto final. Isto não comprova a exatidão do conteúdo.'}
    if finish=='length':
        return {'kind':'token_limit','explanation':'A geração terminou por limite de tokens antes do texto final.'}
    if isinstance(result.get('error'),dict):
        return {'kind':'provider_error','explanation':'O fornecedor devolveu um erro estruturado.'}
    return {'kind':'empty_response','explanation':'O modelo não devolveu texto final utilizável. A causa não está confirmada.'}


def record(con,model,kind,finish_reason,cost):
    if kind not in ('answered','provider_filter','provider_refusal','token_limit','provider_error','empty_response','invalid_response'):
        raise ValueError('Categoria de diagnóstico inválida.')
    con.execute("""CREATE TABLE IF NOT EXISTS provider_diagnostics (
        id INTEGER PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        model TEXT NOT NULL, category TEXT NOT NULL, finish_reason TEXT, cost_usd REAL NOT NULL
    )""")
    con.execute('INSERT INTO provider_diagnostics(model,category,finish_reason,cost_usd) VALUES(?,?,?,?)',
                (str(model)[:120],kind,str(finish_reason or '')[:40],round(max(0.0,float(cost)),8)))
    con.execute('DELETE FROM provider_diagnostics WHERE id NOT IN (SELECT id FROM provider_diagnostics ORDER BY id DESC LIMIT 100)')


def state(con):
    con.execute("""CREATE TABLE IF NOT EXISTS provider_diagnostics (
        id INTEGER PRIMARY KEY, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        model TEXT NOT NULL, category TEXT NOT NULL, finish_reason TEXT, cost_usd REAL NOT NULL
    )""")
    counts=dict(con.execute('SELECT category,count(*) FROM provider_diagnostics GROUP BY category').fetchall())
    return {'ok':True,'counts':counts,'retained_last':100,'cost_usd':0,
            'note':'Regista apenas estados técnicos; não grava perguntas, respostas ou chaves. Recusas textuais não são identificadas automaticamente.'}


def selftest():
    fixtures=[
        ({'choices':[{'finish_reason':'stop','message':{'content':'Uma resposta'}}]},'Uma resposta',None,'answered'),
        ({'choices':[{'finish_reason':'content_filter','message':{'content':None}}]},'',None,'provider_filter'),
        ({'choices':[{'finish_reason':'stop','message':{'refusal':'Não posso','content':None}}]},'',None,'provider_refusal'),
        ({'choices':[{'finish_reason':'length','message':{'content':None}}]},'',None,'token_limit'),
        ({'error':{'code':400}},'',None,'provider_error'),
        ({'choices':[{'finish_reason':'stop','message':{'content':None}}]},'',None,'empty_response'),
        (None,'',None,'invalid_response'),
    ]
    passed=sum(classify(result,text,finish)['kind']==expected for result,text,finish,expected in fixtures)
    return {'ok':passed==len(fixtures),'passed':passed,'total':len(fixtures),'cost_usd':0,
            'note':'Testes com respostas simuladas; não consulta OpenRouter nem prova ausência de restrições do modelo remoto.'}
