"""Temporary chunked local upload receiver. Only browser-selected files; no path access.
Originals are deleted after import/cancel. Limits are enforced before disk writes.
"""
import base64
import binascii
import os
from pathlib import Path
import secrets
import tempfile
import threading
import time
import nova_files as nf

CHUNK_BYTES = 256 * 1024
MAX_UPLOADS = 2
EXPIRE_SECONDS = 30 * 60
_LOCK = threading.RLock()
_ACTIVE = {}


def _delete(upload):
    try: Path(upload['path']).unlink(missing_ok=True)
    except OSError: pass


def _cleanup():
    for id_,info in list(_ACTIVE.items()):
        if time.monotonic()-info['created'] > EXPIRE_SECONDS:
            _delete(info); _ACTIVE.pop(id_,None)


def _state(id_):
    if not isinstance(id_,str) or id_ not in _ACTIVE:
        raise ValueError('Envio expirado ou não encontrado. Seleciona novamente o ficheiro.')
    return _ACTIVE[id_]


def start(root, filename, size):
    name,ext=nf.clean_name(filename)
    if type(size) is not int or not 1<=size<=nf.limit_for_ext(ext):
        raise ValueError('Tamanho inválido. Limite: PDF 30 MB; outros formatos 12 MB.')
    root=Path(root)
    with _LOCK:
        _cleanup()
        if len(_ACTIVE)>=MAX_UPLOADS:
            raise ValueError('Existem envios pendentes. Conclui ou cancela outro envio.')
        root.mkdir(parents=True,exist_ok=True,mode=0o700)
        with tempfile.NamedTemporaryFile(dir=str(root),prefix='nova_part_',delete=False) as output:
            path=output.name
        os.chmod(path,0o600)
        id_=secrets.token_hex(20)
        _ACTIVE[id_]={'path':path,'name':name,'ext':ext,'size':size,'received':0,'created':time.monotonic()}
        return {'upload_id':id_,'chunk_bytes':CHUNK_BYTES,'max_bytes':nf.limit_for_ext(ext)}


def append(id_,offset,content_b64):
    with _LOCK:
        _cleanup(); info=_state(id_)
        if type(offset) is not int or offset!=info['received']:
            raise ValueError('Posição inválida do bloco recebido.')
        if not isinstance(content_b64,str) or len(content_b64)>360_000:
            raise ValueError('Bloco demasiado grande.')
        try: data=base64.b64decode(content_b64,validate=True)
        except (ValueError,binascii.Error):raise ValueError('Bloco base64 inválido.') from None
        if not data or len(data)>CHUNK_BYTES or offset+len(data)>info['size']:
            raise ValueError('Bloco vazio ou ultrapassa o tamanho declarado.')
        # A single session is serialized by the lock, preventing overlapping writes.
        with open(info['path'],'ab') as output:output.write(data)
        info['received']+=len(data)
        info['created']=time.monotonic()
        return {'received':info['received'],'total':info['size']}


def finish(id_,con):
    with _LOCK:
        _cleanup(); info=_state(id_)
        if info['received']!=info['size']:
            raise ValueError('Envio incompleto. Falta transferir parte do ficheiro.')
        _ACTIVE.pop(id_,None)
    try:
        with open(info['path'],'rb') as f:
            data=f.read(info['size']+1)
        if len(data)!=info['size']:
            raise ValueError('Tamanho recebido não corresponde ao declarado.')
        return nf.add_file_raw(con,info['name'],data)
    finally:
        _delete(info)


def cancel(id_):
    with _LOCK:
        info=_ACTIVE.pop(id_,None) if isinstance(id_,str) else None
        if info:_delete(info)
        return {'cancelled':bool(info)}
