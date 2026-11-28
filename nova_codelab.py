"""Explicit-approval Code Lab; files live ONLY under NOVA/data/lab.

No execution of generated Python, JS, shell scripts or arbitrary test commands.
Static syntax checks are not a sandbox and are not correctness guarantees.
"""
import ast
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import subprocess
import shutil

MAX_FILES=5
MAX_FILE_CHARS=45_000
MAX_TOTAL_CHARS=120_000
ALLOWED={'.py','.js','.mjs','.json','.html','.css','.md','.txt','.sh','.ts','.jsx','.tsx'}


def init(con):
    con.execute('''CREATE TABLE IF NOT EXISTS lab_proposals(
        id TEXT PRIMARY KEY, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        prompt TEXT NOT NULL, files_json TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
        project_id TEXT, model TEXT NOT NULL)''')
    con.commit()


def safe_path(value):
    if not isinstance(value,str) or not (1<=len(value)<=120) or '\\' in value or '\x00' in value:
        raise ValueError('Nome de ficheiro inválido.')
    parts=value.split('/')
    if len(parts)>3 or any(not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,59}',p) or p in ('.','..') or p.startswith('.') for p in parts):
        raise ValueError('Caminho não permitido no laboratório: '+value[:100])
    if any('.' in part for part in parts[:-1]):
        raise ValueError('Pasta com extensão não permitida.')
    if Path(value).suffix.lower() not in ALLOWED:
        raise ValueError('Extensão não suportada: '+value[:90])
    return '/'.join(parts)


def parse_proposal(answer):
    if not isinstance(answer,str):raise ValueError('O modelo não enviou texto JSON.')
    txt=answer.strip()
    if txt.startswith('```'):
        txt=re.sub(r'^```(?:json)?\s*|\s*```$', '',txt, flags=re.I).strip()
    try:data=json.loads(txt)
    except json.JSONDecodeError as exc:raise ValueError('O modelo não devolveu JSON de projeto válido. Não foram criados ficheiros.') from exc
    if not isinstance(data,dict) or not isinstance(data.get('files'),list) or not 1<=len(data['files'])<=MAX_FILES:
        raise ValueError('A proposta deve conter entre 1 e 5 ficheiros.')
    files=[]; seen=set(); total=0
    for f in data['files']:
        if not isinstance(f,dict):raise ValueError('Formato de ficheiro incorreto.')
        path=safe_path(f.get('path'))
        content=f.get('content')
        if not isinstance(content,str) or len(content)>MAX_FILE_CHARS:
            raise ValueError('Conteúdo inválido ou demasiado grande em '+path)
        if path.casefold() in seen:raise ValueError('Ficheiros duplicados na proposta.')
        seen.add(path.casefold());total+=len(content)
        files.append({'path':path,'content':content})
    if total>MAX_TOTAL_CHARS:raise ValueError('Proposta demasiado grande.')
    return files


def static_check(item):
    path=item['path'];content=item['content'];extension=Path(path).suffix.lower()
    try:
        if extension=='.py':ast.parse(content,filename=path)
        elif extension=='.json':json.loads(content)
        elif extension=='.html':
            p=HTMLParser();p.feed(content);p.close()
        elif extension in ('.js','.mjs'):
            node=shutil.which('node')
            if node is None:return {'path':path,'status':'não_verificado','detail':'Node.js indisponível'}
            # --check parses but does not execute the input program.
            r=subprocess.run([node,'--check','-'],input=content,text=True,stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE,timeout=3,check=False)
            if r.returncode:raise ValueError((r.stderr or 'Sintaxe JavaScript inválida')[:240])
        else:return {'path':path,'status':'não_verificado','detail':'Sem verificador sintático disponível'}
        return {'path':path,'status':'sintaxe_ok','detail':'Verificação estática; código não executado'}
    except (SyntaxError, ValueError, subprocess.TimeoutExpired) as exc:
        return {'path':path,'status':'erro_sintaxe','detail':str(exc)[:300]}


def checks(files):return [static_check(f) for f in files]


def create_proposal(con,prompt,files,model):
    init(con)
    ident=secrets.token_hex(10)
    con.execute('INSERT INTO lab_proposals(id,prompt,files_json,model) VALUES(?,?,?,?)',
                (ident,prompt,json.dumps(files,ensure_ascii=False),model));con.commit()
    return {'id':ident,'files':[{'path':f['path'],'chars':len(f['content'])} for f in files],
            'checks':checks(files),'status':'pending'}


def get_proposal(con,ident):
    if not isinstance(ident,str) or not re.fullmatch(r'[a-f0-9]{20}',ident):raise ValueError('Proposta inválida.')
    row=con.execute('SELECT files_json,status,project_id FROM lab_proposals WHERE id=?',(ident,)).fetchone()
    if not row:raise ValueError('Proposta não encontrada.')
    return {'id':ident,'files':json.loads(row[0]),'status':row[1],'project_id':row[2]}


def apply(con,root,ident,approved):
    if approved is not True:raise ValueError('É exigida a aprovação explícita antes de criar ficheiros.')
    prop=get_proposal(con,ident)
    if prop['status']!='pending':raise ValueError('Proposta já aplicada.')
    files=prop['files']
    for f in files:safe_path(f['path'])
    root=Path(root)
    if any(part.is_symlink() for part in (root,root.parent,root.parent.parent)):
        raise ValueError('A pasta do laboratório não pode ser um link simbólico.')
    root=root.resolve();root.mkdir(parents=True,exist_ok=True)
    project_id='projeto_'+ident
    dest=root/project_id
    if dest.exists() or dest.is_symlink():raise ValueError('Destino ocupado: nenhuma alteração efetuada.')
    dest.mkdir(mode=0o700)
    try:
        for f in files:
            target=dest/f['path']
            target.parent.mkdir(parents=True,exist_ok=True)
            if target.is_symlink() or target.exists():raise ValueError('Ficheiro duplicado no destino.')
            with open(target,'x',encoding='utf-8') as out:out.write(f['content'])
            os.chmod(target,0o600)
        con.execute("UPDATE lab_proposals SET status='applied',project_id=? WHERE id=? AND status='pending'",(project_id,ident))
        con.commit()
    except Exception:
        shutil.rmtree(dest,ignore_errors=True)
        raise
    return {'ok':True,'project_id':project_id,'path':str(dest),'checks':checks(files),
            'note':'Ficheiros criados apenas no laboratório NOVA. Nenhum código foi executado.'}


def recent(con,limit=10):
    init(con)
    return [{'id':r[0],'status':r[1],'project_id':r[2],'created_at':r[3]}
            for r in con.execute('SELECT id,status,project_id,created_at FROM lab_proposals ORDER BY created_at DESC,id DESC LIMIT ?', (limit,))]
