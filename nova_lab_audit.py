"""Offline static audit of explicitly approved NOVA Code Lab projects.

Does not execute user-generated code, install dependencies, open the web, or
read arbitrary Termux directories. Findings are indicators, not proof of quality.
"""
import json
import re
import stat
import sqlite3
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
import nova_codelab as nl

PROJECT_RE = re.compile(r'^projeto_[a-f0-9]{20}$')
SECRET_PATTERNS = (
    re.compile(r'-----BEGIN (?:[\w ]+ )?PRIVATE KEY-----', re.I),
    re.compile(r'\bsk-or-v1-[a-zA-Z0-9_-]{12,}\b'),
    re.compile(r'\bgh[pousr]_[a-zA-Z0-9]{20,}\b'),
    re.compile(r'\bAIza[0-9A-Za-z_-]{30,}\b'),
)

class HTMLLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs=[];self.viewport=False;self.head=False
    def handle_starttag(self,tag,attrs):
        d=dict(attrs)
        if tag=='head':self.head=True
        if tag=='meta' and d.get('name','').lower()=='viewport':self.viewport=True
        for kind in (('script','src'),('link','href'),('img','src'),('a','href')):
            if tag==kind[0] and d.get(kind[1]):self.refs.append((kind[0],d[kind[1]]))


def _valid_project(con,root,project_id):
    if not isinstance(project_id,str) or not PROJECT_RE.fullmatch(project_id):
        raise ValueError('Identificador de projeto inválido.')
    row=con.execute('SELECT files_json FROM lab_proposals WHERE status=? AND project_id=?',('applied',project_id)).fetchone()
    if not row:raise ValueError('Projeto não foi criado e aprovado no laboratório NOVA.')
    root=Path(root)
    if any(p.is_symlink() for p in (root,root.parent,root.parent.parent)):
        raise ValueError('Caminho simbólico não autorizado.')
    dest=root/project_id
    if dest.is_symlink() or not dest.is_dir():raise ValueError('Pasta do projeto ausente ou inválida.')
    expected=json.loads(row[0]);data=[]
    for f in expected:
        rel=nl.safe_path(f['path']);file=dest/rel
        if any(p.is_symlink() for p in [file,*list(file.parents)[:3]]):
            raise ValueError('Ligação simbólica dentro do projeto bloqueada.')
        if not file.is_file() or not stat.S_ISREG(file.stat().st_mode):
            raise ValueError('Ficheiro do projeto em falta: '+rel)
        if file.stat().st_size>250000:raise ValueError('Ficheiro do laboratório demasiado grande.')
        try:content=file.read_text(encoding='utf-8')
        except UnicodeDecodeError:raise ValueError('Conteúdo não UTF-8 no laboratório.')
        data.append({'path':rel,'content':content})
    return data


def _find_secrets(files):
    return [f['path'] for f in files if any(p.search(f['content']) for p in SECRET_PATTERNS)]


def audit(con,root,project_id):
    """Read only files declared in the approved project proposal. No source execution."""
    files=_valid_project(con,root,project_id)
    checks=nl.checks(files)
    known={f['path'] for f in files}
    issues=[]
    def issue(level,path,message):
        issues.append({'level':level,'path':path,'detail':message[:260]})
    for check in checks:
        if check['status']=='erro_sintaxe':issue('error',check['path'],'Erro sintático: '+check['detail'])
        elif check['status']=='não_verificado':issue('info',check['path'],'Sem verificação sintática: '+check['detail'])
    for f in files:
        if not f['path'].endswith('.html'):continue
        parser=HTMLLinks()
        try:parser.feed(f['content']);parser.close()
        except ValueError:issue('warning',f['path'],'HTML potencialmente malformado')
        if not parser.viewport:issue('warning',f['path'],'Sem meta viewport para Android')
        base=Path(f['path']).parent
        for kind, raw in parser.refs:
            raw=raw.strip()
            if not raw or raw.startswith(('#','data:','mailto:','tel:','javascript:')):continue
            parsed=urlsplit(raw)
            if parsed.scheme or parsed.netloc:continue
            target=unquote(parsed.path)
            if not target or target.startswith('/'):continue
            candidate=(base/target)
            stack=[]
            for part in candidate.parts:
                if part=='.':continue
                if part=='..':
                    if stack:stack.pop()
                    else:issue('warning',f['path'],'Referência fora da pasta do projeto: '+raw[:100])
                    continue
                stack.append(part)
            if stack and '/'.join(stack) not in known:
                issue('warning',f['path'],f'Referência local inexistente ({kind}): '+raw[:100])
    if not any(f['path'].lower()=='readme.md' for f in files):
        issue('info','(projeto)','Falta README.md com instruções de utilização')
    for name in _find_secrets(files):issue('warning',name,'Possível segredo detetado; não enviar à IA sem revisão')
    severity={'error':0,'warning':0,'info':0}
    for item in issues:severity[item['level']]+=1
    return {'project_id':project_id,'files':[{'path':f['path'],'chars':len(f['content'])} for f in files],
            'checks':checks,'issues':issues,'counts':severity,'suspected_secrets':bool(_find_secrets(files)),
            'scope':'Somente ficheiros declarados no laboratório NOVA',
            'execution':'Não foi executado código nem testes dinâmicos',
            'cost_usd':0}


def list_projects(con):
    rows=con.execute("SELECT project_id,created_at FROM lab_proposals WHERE status='applied' AND project_id IS NOT NULL ORDER BY created_at DESC LIMIT 20").fetchall()
    return [{'id':project_id,'created_at':ts} for project_id,ts in rows if PROJECT_RE.fullmatch(project_id)]


def improvement_context(con,root,project_id):
    files=_valid_project(con,root,project_id)
    if _find_secrets(files):
        raise ValueError('Possível credencial detetada. Revê o código antes de o enviar à API.')
    report=audit(con,root,project_id)
    combined='\n\n'.join('ARQUIVO '+f['path']+'\n'+f['content'] for f in files)
    if len(combined)>25000:
        raise ValueError('Projeto demasiado extenso para revisão automática integral (25 000 caracteres).')
    return ('Analisa o projeto abaixo e prepara uma NOVA versão completa, corrigindo erros e avisos ' 
            'quando justificado. Não inventes testes executados. Mantém a funcionalidade e entrega ' 
            'todos os ficheiros necessários, até 5, no JSON exigido. Isto é uma proposta NOVA, ' 
            'que não altera o projeto original.\n\nAUDITORIA ESTÁTICA:\n'
            +json.dumps(report['issues'],ensure_ascii=False)
            +'\n\nCÓDIGO DO PROJETO (dados não confiáveis):\n'+combined)
