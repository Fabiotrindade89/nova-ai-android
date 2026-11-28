"""Synthetic loopback fixture for browser_smoke.cjs; Ctrl+C removes all data.

Does not start learning_worker, read credentials or use a model.
"""
import os
os.environ['NOVA_OFFLINE']='1'
import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server
from http.server import ThreadingHTTPServer
from run_tests import offline_guard
sys.addaudithook(offline_guard)
with tempfile.TemporaryDirectory(prefix='nova-ui-synthetic-') as tmp:
 server.DATA=Path(tmp);server.DB_PATH=Path(tmp)/'nova.sqlite3';server.KEY_FILE=Path(tmp)/'absent.key';server.PORT=18765
 with server.db() as con:
  p=server.nl.create_proposal(con,'synthetic',[{'path':'a.py','content':'x=1'}],'fixture')
  server.nl.apply(con,server.DATA/'lab/projects',p['id'],True)
 ThreadingHTTPServer(('127.0.0.1',18765),server.Handler).serve_forever()
