"""NOVA source-first web research: bounded multi-query retrieval, no model calls.

Search results and page text are untrusted data. This does not verify claims.
"""
import re
import urllib.parse

MAX_SOURCES = 8
MAX_READ = 4


def followup_query(query):
    """Seek source material rather than another generic list of blog posts.

    Known vendor topic families get a targeted domain search. When no
    source is known, use a generic official-documentation query; no source is
    falsely labelled official merely because it appeared in results.
    """
    clean = ' '.join(str(query).split())[:115]
    if re.search(r'\bqwen(?:[0-9.]+)?\b', clean, flags=re.I):
        match=re.search(r'\bqwen(?:[0-9.]+)?\b', clean, flags=re.I)
        return f'{match.group(0)} documentação oficial site:huggingface.co/Qwen'
    return (clean + ' documentação oficial')[:145]


def official_candidate(url):
    """Curated publisher paths; denotes possible primary material, NOT a verified claim."""
    try:
        p=urllib.parse.urlsplit(url)
        host=(p.hostname or '').lower()
        path=p.path.lower()
    except (TypeError, ValueError):
        return False
    return (host == 'qwenlm.github.io'
            or (host == 'huggingface.co' and path.startswith('/qwen/'))
            or (host == 'github.com' and path.startswith('/qwenlm/'))
            or host in ('alibabacloud.com','www.alibabacloud.com'))


def collect(query, search, reader):
    """Two DDG queries, deduplicate URLs, read up to four distinct pages.

    `search` callable returns (sources, engine, error), `reader` is bounded
    https-only extractor; this function never uses a language model.
    """
    searches=[]; unique=[]; seen=set()
    for candidate in (query, followup_query(query)):
        try:
            found, engine, error = search(candidate)
        except Exception as exc:
            found, engine, error = [], 'DuckDuckGo', type(exc).__name__
        searches.append({'query':candidate,'engine':engine,'count':len(found),'error':error})
        for src in found:
            url=src.get('url','')
            try:
                p=urllib.parse.urlsplit(url)
                if p.scheme!='https' or not p.hostname or p.username or p.password:continue
                key=p.netloc.lower()+p.path.rstrip('/')
            except (TypeError, ValueError):continue
            if key in seen:continue
            seen.add(key)
            unique.append({'title':str(src.get('title',''))[:180],
                           'url':url,'snippet':str(src.get('snippet',''))[:500]})
            if len(unique)>=MAX_SOURCES:break
        if len(unique)>=MAX_SOURCES:break
    # Read likely primary material first when it is actually present.
    # A domain match does NOT make the claims true.
    unique.sort(key=lambda src: not official_candidate(src['url']))
    pages=reader(unique,max_articles=MAX_READ) if unique else []
    return pages, searches


def disclosure(sources, searches):
    read=sum(s.get('read_status') in ('read','read_partial') for s in sources)
    failure='; '.join(s['error'] or 'sem resultados' for s in searches if not s['count'])
    return {'searches':searches,'pages_read':read,
            'pages_partial':sum(s.get('read_status')=='read_partial' for s in sources),
            'search_error':failure[:500] or None}
