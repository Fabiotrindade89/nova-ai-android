"""NOVA 0.5.1: bounded, source-attributed reading and local relevance scoring.

No extra dependencies; NO model API calls. Data retrieved from the web is untrusted.
"""
import html
from html.parser import HTMLParser
import ipaddress
import re
import socket
import subprocess
import shutil
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

# A partial extraction from a large page is better than throwing away all evidence.
# A fixed hard cap still protects memory, bandwidth, and the phone from huge responses.
MAX_HTML_BYTES = 1_500_000
MAX_SOURCE_ATTEMPTS = 7
MAX_ARTICLE_CHARS = 5200
MAX_ARTICLES = 4
STOP = set('a o os as um uma uns umas e de do da dos das em no na nos nas por para com sem a ao aos que qual quais quem onde quando como porque pois sobre essa esse isto esta este estes essas esses são foi foram ser ter tem têm mais menos também ainda já não sim dos dois três entre pela pelo pelas pelos numa num pelo muito muita isto aquilo seu sua seus suas hoje ontem amanhã anos ano mês meses novo nova notícias informações fonte fontes internet pesquisa pesquisar consulta quero preciso gostava explica informações principais modelo modelos'.split())

def terms(value):
    norm=unicodedata.normalize('NFKD', str(value).lower())
    norm=''.join(c for c in norm if not unicodedata.combining(c))
    return set(x for x in re.findall(r'[a-z0-9]{3,}', norm) if x not in STOP)

def relevance_score(query, topic, title, snippet=''):
    q=terms(query)
    if not q: return 0
    name=terms(topic+' '+title)
    body=terms(snippet)
    return 3*len(q & name) + len(q & body)


def _safe_https_url(url):
    """Refuse LAN/localhost/dynamic-IP targets and non-HTTPS URLs.

    DNS checks are best-effort, and a race is possible for urllib; curl fallback
    explicitly pins the resolved IP. Never inspect a link not from a DDG result.
    """
    parsed=urllib.parse.urlsplit(url)
    host=(parsed.hostname or '').lower().rstrip('.')
    if (parsed.scheme!='https' or not host or parsed.username or parsed.password
        or parsed.port not in (None,443) or len(url)>1400):
        raise ValueError('URL externa não HTTPS, inválida ou com credenciais')
    if (host=='localhost' or host.endswith(('.localhost','.local','.internal','.test','.invalid','.onion'))
        or '.' not in host or host.startswith('xn--') and len(host)>240):
        raise ValueError('Destino local/privado bloqueado')
    if not re.fullmatch(r'[a-z0-9.-]{4,253}',host):
        raise ValueError('Nome de domínio inválido')
    try:
        ipaddress.ip_address(host)
        raise ValueError('Endereços IP diretos não são permitidos')
    except ValueError as e:
        if str(e)=='Endereços IP diretos não são permitidos':raise
    if any(c=='' for c in host.split('.')):
        raise ValueError('Domínio inválido')
    return host


def resolve_public(host):
    """Fail closed if DNS is unavailable rather than querying unknown network targets."""
    try:
        addresses=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ValueError('DNS indisponível para esta página: '+type(exc).__name__) from exc
    ips=[]
    for record in addresses:
        addr=record[4][0]
        ip=ipaddress.ip_address(addr)
        if not ip.is_global:
            raise ValueError('Destino não público bloqueado por segurança')
        if addr not in ips: ips.append(addr)
    if not ips: raise ValueError('DNS sem endereços públicos')
    return ips


class _SecureRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, root):self.root=root
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        domain=_safe_https_url(newurl)
        if domain.removeprefix('www.') != self.root.removeprefix('www.'):
            raise urllib.error.HTTPError(req.full_url,code,'Redirecionamento para domínio distinto bloqueado',headers,fp)
        resolve_public(domain)
        return super().redirect_request(req,fp,code,msg,headers,newurl)


class Extractor(HTMLParser):
    IGNORE={'script','style','noscript','svg','iframe','form','nav','footer','header','aside','button'}
    BLOCK={'p','h1','h2','h3','h4','li','blockquote','div','section','br','article'}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ignore=0;self.in_main=0;self.in_article=0
        self.all=[];self.central=[];self.title=[];self.in_title=False
        self.published_at=None
    def handle_starttag(self,tag,attrs):
        info=dict(attrs)
        if tag in self.IGNORE:self.ignore+=1
        if tag=='article':self.in_article+=1
        if tag=='main':self.in_main+=1
        if tag=='title':self.in_title=True
        if tag=='meta':
            prop=(info.get('property') or info.get('name') or '').lower()
            if prop in ('article:published_time','datepublished','publish_date','pubdate','date'):
                self.published_at=self.published_at or info.get('content')
        if tag=='time':self.published_at=self.published_at or info.get('datetime')
        if tag in self.BLOCK:self._add('\n')
    def handle_endtag(self,tag):
        if tag in self.BLOCK:self._add('\n')
        if tag in self.IGNORE:self.ignore=max(self.ignore-1,0)
        if tag=='article':self.in_article=max(0,self.in_article-1)
        if tag=='main':self.in_main=max(0,self.in_main-1)
        if tag=='title':self.in_title=False
    def _add(self,text):
        if self.ignore:return
        self.all.append(text)
        if self.in_main or self.in_article:self.central.append(text)
    def handle_data(self,data):
        if self.in_title:self.title.append(data)
        self._add(data)
    @staticmethod
    def _compress(parts):
        txt=html.unescape(''.join(parts))
        txt=re.sub(r'[\t\r ]+',' ',txt)
        txt=re.sub(r'\n[ \t]*\n+', '\n',txt)
        return ''.join(c for c in txt if c=='\n' or c=='\t' or ord(c)>=32).strip()
    def extracted(self):
        main=self._compress(self.central)
        fallback=self._compress(self.all)
        content=main if len(main)>300 else fallback
        # Introductory boilerplate isn't proof that the main article was fetched.
        return content[:MAX_ARTICLE_CHARS],self.published_at


def _fetch_https(url, host, ips):
    req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 (Android; NOVA Research 0.5; +https://termux.dev)',
        'Accept':'text/html,text/plain;q=0.7','Accept-Language':'pt-PT,pt;q=0.9,en;q=0.6'})
    opener=urllib.request.build_opener(_SecureRedirect(host))
    try:
        with opener.open(req, timeout=9) as r:
            ctype=r.headers.get('Content-Type','').split(';')[0].strip().lower()
            if ctype not in ('text/html','text/plain','application/xhtml+xml'):
                raise ValueError('Página não é HTML/texto')
            payload=r.read(MAX_HTML_BYTES+1)
            truncated=len(payload)>MAX_HTML_BYTES
            encoding=r.headers.get_content_charset() or 'utf-8'
            return payload[:MAX_HTML_BYTES].decode(encoding,errors='replace'), truncated
    except (urllib.error.URLError,TimeoutError,OSError) as exc:
        # Termux/Android DNS can differ between Python and curl. Only retry
        # with curl after positive DNS validation, pinned to the public IP.
        if isinstance(exc,urllib.error.HTTPError):raise
        return _fetch_curl(url,host,ips)


def _fetch_curl(url,host,ips):
    exe=shutil.which('curl')
    if not exe:raise ValueError('curl indisponível')
    addr=ips[0]
    fmt='['+addr+']' if ':' in addr else addr
    args=[exe,'-q','--silent','--show-error','--proto','=https','--max-time','12',
          '--connect-timeout','7','--max-filesize',str(MAX_HTML_BYTES),'--max-redirs','0',
          '--resolve',f'{host}:443:{fmt}','--user-agent','NOVA-Research/0.5',
          '--header','Accept: text/html','--write-out','\nNOVA_STATUS:%{http_code}\nNOVA_TYPE:%{content_type}',url]
    done=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=14,check=False)
    if done.returncode:
        raise ValueError('curl código '+str(done.returncode)+': '+done.stderr.decode('utf-8','replace')[:120])
    try:
        body,tail=done.stdout.rsplit(b'\nNOVA_STATUS:',1)
        status,ctype=tail.decode('ascii','replace').split('\nNOVA_TYPE:',1)
    except ValueError:raise ValueError('Resposta curl inválida')
    if status.strip()!='200':raise ValueError('HTTP '+status.strip())
    if not ctype.lower().strip().startswith(('text/html','text/plain','application/xhtml+xml')):
        raise ValueError('A resposta não é HTML/texto')
    if len(body)>MAX_HTML_BYTES:raise ValueError('Página excessiva')
    return body.decode('utf-8',errors='replace'), False


def read_article(url):
    """Return a conservative, attributable evidence record. Never execute HTML/JS."""
    record={'url':url,'read_status':'unavailable','page_excerpt':'','published_at':None,
            'read_at':datetime.now(timezone.utc).isoformat(timespec='seconds'),'read_error':None}
    try:
        host=_safe_https_url(url)
        ips=resolve_public(host)
        fetched=_fetch_https(url,host,ips)
        # Allow plain-string fixtures from old test helpers while new readers
        # report whether a hard byte limit truncated the document.
        data,truncated=fetched if isinstance(fetched,tuple) else (fetched,False)
        parser=Extractor();parser.feed(data)
        text,published=parser.extracted()
        if len(text)<250: raise ValueError('Página acessível, mas sem texto suficiente (possível JavaScript ou bloqueio)')
        record.update(read_status='read_partial' if truncated else 'read',
                      page_excerpt=text,published_at=(published or '')[:80],
                      read_error='Documento grande: apenas leitura parcial, limitada por tamanho' if truncated else None)
    except Exception as exc:
        record['read_error']=(type(exc).__name__+': '+str(exc))[:180]
    return record


def read_sources(sources,max_articles=MAX_ARTICLES):
    """Read up to max_articles useful pages, trying alternatives after failures.

    Capped by MAX_SOURCE_ATTEMPTS, using unique domains and only HTTPS links.
    A failed source never counts against the number of useful reads.
    Always return each search result with explicit status.
    """
    max_articles=max(0,min(int(max_articles),MAX_ARTICLES))
    max_attempts=min(MAX_SOURCE_ATTEMPTS,max_articles+3)
    seen=set();attempts=0;successes=0;result=[]
    for s in sources:
        item=dict(s)
        url=item.get('url','')
        try:host=(urllib.parse.urlsplit(url).hostname or '').lower().removeprefix('www.')
        except ValueError:host=''
        if (successes<max_articles and attempts<max_attempts and host
                and host not in seen and url.startswith('https://')):
            seen.add(host);attempts+=1
            item.update(read_article(url))
            if item.get('read_status') in ('read','read_partial'):
                successes+=1
        else:
            item.update(read_status='snippet_only',page_excerpt='',published_at=None,read_at=None,read_error=None)
        result.append(item)
    return result


def ranked_memories(question,memories,max_count=7):
    """Retrieve only relevant memories + a few explicit style instructions."""
    scored=[]
    for m in memories:
        content=m['content']
        score=relevance_score(question,content,'')
        if re.search(r'\b(prefiro|responde|respostas|idioma|portugu[eê]s|sempre)\b',content,re.I):score+=3
        if score>0:scored.append((score,m))
    scored.sort(key=lambda x:(-x[0],-x[1]['id']))
    return [m for _,m in scored[:max_count]]
