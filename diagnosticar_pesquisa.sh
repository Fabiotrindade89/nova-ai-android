#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
python3 - <<'PY'
import json, socket, ssl, subprocess, shutil, urllib.request
import server
print('NOVA 0.3.2 — diagnóstico rede + DuckDuckGo (0 USD de API)')
print('Não envia nem imprime chaves OpenRouter.')
checks={}
for host in ('example.com','html.duckduckgo.com','lite.duckduckgo.com'):
    try:
        addresses=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
        checks[host]={'dns':'OK','address_families':sorted({str(a[0].name) for a in addresses})}
    except Exception as exc:
        checks[host]={'dns':'ERRO','details':server._network_error_detail(exc)}
try:
    req=urllib.request.Request('https://example.com/',headers={'User-Agent':'NOVA/0.3.2'})
    with urllib.request.urlopen(req,timeout=8) as r:
        checks['https_python']={'http_status':r.status,'ok':200<=r.status<400}
except Exception as exc:
    checks['https_python']={'ok':False,'error':server._network_error_detail(exc)}
if shutil.which('curl'):
    try:
        c=subprocess.run(['curl','-q','--silent','--show-error','--location','--proto','=https','--proto-redir','=https','--connect-timeout','6','--max-time','10','--output','/dev/null','--write-out','%{http_code}','https://example.com/'],capture_output=True,text=True,timeout=12)
        checks['https_curl']={'ok':c.returncode==0 and c.stdout.strip()=='200','http_status':c.stdout.strip(),'curl_exit_code':c.returncode,'error':c.stderr.strip()[:160] if c.returncode else None}
    except Exception as exc:
        checks['https_curl']={'ok':False,'error':server._network_error_detail(exc)}
else:checks['https_curl']={'ok':False,'error':'curl não instalado'}
print('TESTES REDE:')
print(json.dumps(checks,ensure_ascii=False,indent=2))
print('PESQUISA:')
print(json.dumps(server.search_test(),ensure_ascii=False,indent=2))
print('Fim. Se falhar, copia a saída acima sem incluir credenciais.')
PY
