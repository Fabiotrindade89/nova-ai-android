"""Persist only explicit local diagnostic turns in the experimental app's existing chat DB."""
import json,re,sqlite3
from pathlib import Path

EXACT_ANSWER_LABEL = '[IA Local — serviço exato no dispositivo]\n'

def _db(files_dir,timeout=15):
    # files_dir is supplied internally by Activity.getFilesDir(), never an HTTP/file-picker argument.
    root=Path(files_dir)/"nova_data";root.mkdir(parents=True,exist_ok=True)
    con=sqlite3.connect(root/"nova.sqlite3",timeout=timeout)
    # Keep the journal mode selected by the chat server; do not race its initialization.
    return con

def record_turn(files_dir,key,prompt,answer,status,model_sha):
    if not isinstance(key,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,120}",key):raise ValueError("invalid_turn_id")
    if status not in ("finished","cancelled","error"):raise ValueError("invalid_turn_status")
    if not isinstance(prompt,str) or not prompt or len(prompt.encode())>32768:raise ValueError("invalid_prompt")
    if not isinstance(answer,str) or len(answer.encode())>131072:raise ValueError("invalid_answer")
    if not isinstance(model_sha,str) or not re.fullmatch(r"[a-f0-9]{64}",model_sha):raise ValueError("invalid_model_hash")
    con=_db(files_dir)
    try:
        with con:
            con.execute("BEGIN IMMEDIATE")
            _schema(con)
            row=con.execute("SELECT user_chat_id,answer_chat_id FROM local_turns_v1 WHERE turn_key=?",(key,)).fetchone()
            if row:return json.dumps({"inserted":False,"user_chat_id":row[0],"answer_chat_id":row[1]})
            user=con.execute("INSERT INTO chat(role,content) VALUES('user',?)",("[Teste GGUF local] "+prompt,)).lastrowid
            if answer:
                label="[GGUF local — resposta não validada"+("; interrompida" if status!="finished" else "")+"]\n"
                role="assistant";content=label+answer
            else:
                role="system";content="[Teste GGUF local] Pedido "+status+" sem texto de resposta. Não foi reenviado."
            assistant=con.execute("INSERT INTO chat(role,content) VALUES(?,?)",(role,content)).lastrowid
            con.execute("INSERT INTO local_turns_v1 VALUES(?,?,?,?,?,?)",(key,user,assistant,status,model_sha,"local_gguf_diagnostic"))
            return json.dumps({"inserted":True,"user_chat_id":user,"answer_chat_id":assistant})
    finally:con.close()

def read_turn(files_dir,key):
    con=_db(files_dir)
    try:
        row=con.execute("SELECT t.status,t.model_sha256,u.content,a.content,t.answer_chat_id,t.provider FROM local_turns_v1 t JOIN chat u ON u.id=t.user_chat_id JOIN chat a ON a.id=t.answer_chat_id WHERE t.turn_key=?",(key,)).fetchone()
        return json.dumps(None if row is None else dict(zip(("status","model_sha256","prompt","answer","chat_id","provider"),row)),ensure_ascii=False)
    finally:con.close()

def turn_count(files_dir):
    con=_db(files_dir)
    try:
        exists=con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='local_turns_v1'").fetchone()
        return con.execute("SELECT COUNT(*) FROM local_turns_v1").fetchone()[0] if exists else 0
    finally:con.close()

# Chat turns use the same tables as the diagnostic, with a durable in-progress pair.
def _schema(con):
    con.execute("CREATE TABLE IF NOT EXISTS chat(id INTEGER PRIMARY KEY,role TEXT NOT NULL,content TEXT NOT NULL,ts TEXT DEFAULT CURRENT_TIMESTAMP)")
    con.execute("CREATE TABLE IF NOT EXISTS local_turns_v1(turn_key TEXT PRIMARY KEY,user_chat_id INTEGER NOT NULL,answer_chat_id INTEGER NOT NULL,status TEXT NOT NULL,model_sha256 TEXT NOT NULL,provider TEXT NOT NULL)")
    con.execute("CREATE TRIGGER IF NOT EXISTS local_turns_chat_delete AFTER DELETE ON chat BEGIN DELETE FROM local_turns_v1 WHERE user_chat_id=OLD.id OR answer_chat_id=OLD.id; END")

def begin_chat(files_dir,key,prompt,model_sha):
    if not isinstance(key,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,120}",key):raise ValueError("invalid_turn_id")
    if not isinstance(prompt,str) or not prompt or len(prompt.encode())>32768:raise ValueError("invalid_prompt")
    if not re.fullmatch(r"[a-f0-9]{64}",model_sha):raise ValueError("invalid_model_hash")
    con=_db(files_dir)
    try:
        with con:
            con.execute("BEGIN IMMEDIATE");_schema(con)
            old=con.execute("SELECT answer_chat_id FROM local_turns_v1 WHERE turn_key=?",(key,)).fetchone()
            if old:return {"inserted":False,"chat_id":old[0]}
            user=con.execute("INSERT INTO chat(role,content) VALUES('user',?)",(prompt,)).lastrowid
            answer=con.execute("INSERT INTO chat(role,content) VALUES('assistant','')").lastrowid
            con.execute("INSERT INTO local_turns_v1 VALUES(?,?,?,?,?,?)",(key,user,answer,"loading",model_sha,"local_gguf"))
            return {"inserted":True,"chat_id":answer}
    finally:con.close()

def update_chat(files_dir,key,text,status,*,source='local_gguf'):
    if status not in ('generating','finished','cancelled','error','interrupted'):raise ValueError('invalid_status')
    if not isinstance(text,str) or len(text.encode())>131072:raise ValueError('invalid_answer')
    if source not in ('local_gguf','local_exact') or (source=='local_exact' and (status!='finished' or not text)):
        raise ValueError('invalid_source')
    label={'finished':'resposta não validada','cancelled':'interrompida','error':'falha de execução','interrupted':'interrompida ao fechar a aplicação'}.get(status)
    content=('[IA Local — '+label+']\n'+(text or 'Sem texto de resposta. Não foi reenviado.')) if label else text
    if source=='local_exact':content=EXACT_ANSWER_LABEL+text
    con=_db(files_dir,timeout=1)
    try:
        with con:
            con.execute('BEGIN IMMEDIATE')
            row=con.execute("SELECT answer_chat_id FROM local_turns_v1 WHERE turn_key=? AND provider='local_gguf'",(key,)).fetchone()
            if not row:raise ValueError('turn_not_found')
            con.execute('UPDATE chat SET content=? WHERE id=?',(content,row[0]))
            con.execute('UPDATE local_turns_v1 SET status=?,provider=? WHERE turn_key=?',(status,source,key))
    finally:con.close()

def recover_chat(files_dir):
    con=_db(files_dir)
    try:
        with con:
            con.execute('BEGIN IMMEDIATE');_schema(con)
            rows=con.execute("SELECT t.turn_key,t.answer_chat_id,c.content FROM local_turns_v1 t JOIN chat c ON c.id=t.answer_chat_id WHERE provider='local_gguf' AND status IN ('loading','generating')").fetchall()
            for key,ident,text in rows:
                con.execute('UPDATE chat SET content=? WHERE id=?',('[IA Local — interrompida ao fechar a aplicação]\n'+(text or 'Sem texto de resposta. Não foi reenviado.'),ident))
                con.execute("UPDATE local_turns_v1 SET status='interrupted' WHERE turn_key=?",(key,))
            return len(rows)
    finally:con.close()
