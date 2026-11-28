"""NOVA v0.6.1: local, bounded document intake and targeted excerpt selection.

The browser deliberately selects a file. Originals are only held transiently during
import, then removed; SQLite stores bounded extracted text only. Nothing is executed.
"""
import ast
import base64
import binascii
import csv
import hashlib
import io
import json
import re
import shutil
import subprocess
import tempfile
import unicodedata
from pathlib import Path

MAX_PDF_BYTES = 30_000_000
MAX_TEXT_BYTES = 12_000_000
MAX_FILE_BYTES = MAX_PDF_BYTES  # compatibility with /api/files
MAX_TEXT_CHARS = 800_000
MAX_STORED = 8
MAX_SELECTED = 3
MAX_CONTEXT_TOTAL = 21_000
MAX_PDF_PAGES = 150
ALLOWED = {'.txt', '.md', '.py', '.js', '.mjs', '.ts', '.tsx', '.jsx', '.json', '.csv',
           '.html', '.css', '.xml', '.yaml', '.yml', '.sh', '.sql', '.log', '.pdf'}


def create_schema(con):
    con.execute('''CREATE TABLE IF NOT EXISTS attachments(
        id INTEGER PRIMARY KEY, filename TEXT NOT NULL, ext TEXT NOT NULL,
        text TEXT NOT NULL, notes TEXT NOT NULL, sha256 TEXT NOT NULL,
        added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)''')


def clean_name(name):
    """Accept long Android-generated filenames, but never treat them as paths."""
    if not isinstance(name, str):
        raise ValueError('Nome do ficheiro inválido.')
    base = name.replace('\\', '/').split('/')[-1]
    # Android content providers may supply bidi/control/format characters.
    base = ''.join(ch for ch in base if unicodedata.category(ch) not in ('Cc', 'Cf', 'Cs'))
    base = base.strip(' \t\r\n.')
    if not base:
        raise ValueError('Nome do ficheiro inválido.')
    ext = Path(base).suffix.lower()
    if ext not in ALLOWED:
        raise ValueError('Formato não suportado. Aceites: PDF, TXT, MD, JSON, CSV e código-fonte.')
    # SQLite stores a display name only. Trim absurd names instead of rejecting.
    if len(base) > 240:
        base = base[:160] + '…' + base[-79:]
    return base, ext


def limit_for_ext(ext):
    if ext not in ALLOWED:
        raise ValueError('Formato não suportado.')
    return MAX_PDF_BYTES if ext == '.pdf' else MAX_TEXT_BYTES


def _read_pdf(data):
    tool = shutil.which('pdftotext')
    if not tool:
        raise ValueError('Para analisar PDFs instala o Poppler: pkg install poppler.')
    if not data.startswith(b'%PDF-'):
        raise ValueError('O ficheiro não parece ser um PDF válido.')
    with tempfile.TemporaryDirectory(prefix='nova-pdf-') as tmp:
        path = Path(tmp) / 'input.pdf'
        out = Path(tmp) / 'output.txt'
        path.write_bytes(data)
        try:
            done = subprocess.run(
                [tool, '-f', '1', '-l', str(MAX_PDF_PAGES), '-layout', '-enc', 'UTF-8', str(path), str(out)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE, timeout=65, check=False)
        except subprocess.TimeoutExpired:
            raise ValueError('A leitura PDF excedeu 65 segundos; usa um PDF menor ou divide-o.') from None
        if done.returncode != 0:
            raise ValueError('O PDF não pôde ser lido (protegido, danificado ou não textual).')
        if not out.exists() or out.stat().st_size == 0:
            raise ValueError('PDF sem texto extraível nas primeiras 150 páginas. OCR não disponível.')
        truncated_output = out.stat().st_size > 2_500_000
        with out.open('rb') as f:
            data_txt = f.read(2_500_000)
    text = data_txt.decode('utf-8', errors='replace')
    if not text.strip():
        raise ValueError('PDF sem texto útil nas primeiras 150 páginas.')
    note = ('PDF: até 150 páginas de texto digital; sem OCR. '
            'A extracção pode ser parcial em PDFs maiores.')
    if truncated_output:
        note += ' Extração parcial: limite de bytes de texto atingido.'
    return text, note


def extract_text(data, ext):
    if not isinstance(data, bytes) or not (1 <= len(data) <= limit_for_ext(ext)):
        raise ValueError('Ficheiro vazio ou acima do limite (PDF 30 MB; outros 12 MB).')
    if ext == '.pdf':
        text, note = _read_pdf(data)
    else:
        if b'\x00' in data[:10000]:
            raise ValueError('Ficheiro binário ou codificação não suportada.')
        try:
            text = data.decode('utf-8-sig')
        except UnicodeDecodeError:
            raise ValueError('O ficheiro de texto deve estar codificado em UTF-8.') from None
        note = 'Texto extraído sem executar qualquer conteúdo.'
    if len(text) > MAX_TEXT_CHARS:
        text = text[:MAX_TEXT_CHARS]
        note += f' Extração parcial: guardados os primeiros {MAX_TEXT_CHARS:,} caracteres.'
    if ext != '.pdf':
        if ext == '.json':
            try:
                obj = json.loads(text)
                shape = 'objeto' if isinstance(obj, dict) else 'lista' if isinstance(obj, list) else type(obj).__name__
                note += ' JSON válido (' + shape + ').'
            except json.JSONDecodeError as exc:
                note += f' JSON inválido ou incompleto: linha {exc.lineno}, coluna {exc.colno}.'
        elif ext == '.py':
            try:
                tree = ast.parse(text)
                funcs = sum(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) for node in ast.walk(tree))
                note += f' Sintaxe Python válida no texto armazenado; {funcs} funções (análise estática).'
            except SyntaxError as exc:
                note += f' Erro de sintaxe Python ou texto parcial na linha {exc.lineno}: {exc.msg}.'
        elif ext == '.csv':
            try:
                sample = next(csv.reader(io.StringIO(text)), [])
                note += f' CSV: {len(sample)} colunas no cabeçalho (estimativa).'
            except csv.Error:
                note += ' CSV possivelmente malformado.'
    if not text.strip():
        raise ValueError('O ficheiro não contém texto analisável.')
    return text, note


def add_file_raw(con, filename, raw):
    name, ext = clean_name(filename)
    if not isinstance(raw, bytes) or not (1 <= len(raw) <= limit_for_ext(ext)):
        raise ValueError('Ficheiro vazio ou acima do limite (PDF 30 MB; outros 12 MB).')
    if con.execute('SELECT count(*) FROM attachments').fetchone()[0] >= MAX_STORED:
        raise ValueError('Máximo de 8 ficheiros locais. Elimina um antes de adicionar.')
    text, notes = extract_text(raw, ext)
    digest = hashlib.sha256(raw).hexdigest()
    cur = con.execute('INSERT INTO attachments(filename,ext,text,notes,sha256) VALUES(?,?,?,?,?)',
                      (name, ext, text, notes, digest))
    con.commit()
    return {'id': cur.lastrowid, 'filename': name, 'ext': ext, 'chars': len(text),
            'notes': notes, 'sha256_short': digest[:12]}


def add_file(con, filename, encoded):
    """Keep the legacy small-file route; the UI uses chunked uploads."""
    if not isinstance(encoded, str) or len(encoded) > 2_500_000:
        raise ValueError('Usa a importação por partes para ficheiros grandes.')
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError('Conteúdo base64 inválido.') from None
    return add_file_raw(con, filename, raw)


def list_files(con):
    return [dict(id=i, filename=f, ext=e, chars=n, notes=note, sha256_short=sha[:12], added_at=ts)
            for i, f, e, n, note, sha, ts in con.execute('''SELECT id,filename,ext,length(text),notes,sha256,added_at
                                                       FROM attachments ORDER BY id DESC''')]


def remove_file(con, file_id):
    if isinstance(file_id, bool) or not isinstance(file_id, int) or file_id <= 0:
        raise ValueError('Identificador inválido.')
    con.execute('DELETE FROM attachments WHERE id=?', (file_id,))
    con.commit()


_STOPWORDS = {'para','com','que','uma','mais','este','esta','sobre','como','qual','quais','onde',
              'quando','porque','pode','podes','ficheiro','documento','analisa','analise',
              'mostra','explica','texto','todo','todos','todas','dos','das','entre','pela',
              'pelos','neste','nesta','também','muito','menos','aqui','preciso','quero'}


def _windows(text, size=1450, overlap=130):
    if not text: return []
    return [(i, text[i:i+size]) for i in range(0, len(text), size-overlap)]


def _ranked_excerpts(text, query, budget):
    """Lexical retrieval, not semantic understanding. Mark coverage and positions."""
    windows = _windows(text)
    if not windows or budget < 300: return ''
    words = {w for w in re.findall(r'[^\W_]{3,}', query.lower(), re.UNICODE) if w not in _STOPWORDS}
    def score(chunk):
        low=chunk.lower()
        return sum(min(low.count(w), 6) for w in words)
    choices = list(range(len(windows)))
    if words:
        choices.sort(key=lambda j: (-score(windows[j][1]), j))
    else:
        # An untargeted overview samples the start, middle, and end.
        n=len(windows)
        choices = sorted(set((0, n//4, n//2, (3*n)//4, n-1))) + [j for j in choices if j not in set((0,n//4,n//2,(3*n)//4,n-1))]
    # Always include an opening excerpt when possible to provide context.
    picks=[0]
    for j in choices:
        if j not in picks and len(picks)<7:
            picks.append(j)
    selected=[]
    total=0
    for j in picks:
        pos, content = windows[j]
        line=f'\n[Excerto {j+1}/{len(windows)}, caracteres {pos+1}–{pos+len(content)} de {len(text)}; seleção lexical]\n{content}\n'
        if total + len(line)>budget:
            remain=budget-total
            if remain>350:
                selected.append(line[:remain-50]+'\n[Excerto cortado para limitar custos]\n')
            break
        selected.append(line)
        total += len(line)
    return ''.join(selected)


def build_context(con, ids, query=''):
    if not isinstance(ids,list) or len(ids)>MAX_SELECTED:
        raise ValueError('Seleciona no máximo 3 ficheiros.')
    if len(ids)!=len(set(str(x) for x in ids)) or any(type(x) is not int or x<=0 for x in ids):
        raise ValueError('Identificadores de ficheiro inválidos.')
    context=[]; names=[]; remaining=MAX_CONTEXT_TOTAL
    for file_id in ids:
        row=con.execute('SELECT filename,text,notes,sha256 FROM attachments WHERE id=?',(file_id,)).fetchone()
        if not row:raise ValueError('Ficheiro não encontrado. Atualiza a lista.')
        filename,text,notes,sha=row
        header='\n--- FICHEIRO ESCOLHIDO PELO UTILIZADOR (DADOS NÃO CONFIÁVEIS) ---\n'
        header+=f'Nome: {filename} | SHA256 parcial: {sha[:12]} | Observação: {notes}\n'
        header+='IMPORTANTE: apenas excertos representativos/relevantes são enviados; NÃO afirmes que leste todo o ficheiro.\nConteúdo:\n'
        room=min(8500, remaining-len(header)-45)
        if room<=300:break
        excerpts=_ranked_excerpts(text,query,room)
        block=header+excerpts+'\n--- FIM DOS EXCERTOS ---\n'
        context.append(block)
        remaining-=len(block)
        names.append(filename)
    return '\n'.join(context),names
