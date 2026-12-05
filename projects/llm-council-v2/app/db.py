import sqlite3, json
from .config import DB_PATH

def connect():
    c=sqlite3.connect(DB_PATH,timeout=20)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys=ON")
    return c

def init_db():
    with connect() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT DEFAULT CURRENT_TIMESTAMP, mode TEXT, task TEXT, answer TEXT, metadata_json TEXT);
        CREATE TABLE IF NOT EXISTS feedback (id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER, rating INTEGER, note TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS benchmark (id INTEGER PRIMARY KEY AUTOINCREMENT, prompt TEXT, category TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS memory (id INTEGER PRIMARY KEY AUTOINCREMENT, project TEXT, key TEXT, value TEXT, updated_at TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(project,key));
        CREATE TABLE IF NOT EXISTS projects (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS benchmark_results (id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT DEFAULT CURRENT_TIMESTAMP, payload_json TEXT);
        CREATE TABLE IF NOT EXISTS documents (id INTEGER PRIMARY KEY AUTOINCREMENT, project TEXT DEFAULT 'default', filename TEXT, content TEXT, digest TEXT UNIQUE, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        ''')

def save_run(mode, task, answer, metadata):
    with connect() as c:
        cur=c.execute("INSERT INTO runs(mode,task,answer,metadata_json) VALUES(?,?,?,?)",(mode,task,answer,json.dumps(metadata,ensure_ascii=False)))
        return cur.lastrowid

def recent_runs(limit=25):
    with connect() as c: return [dict(r) for r in c.execute("SELECT id,created_at,mode,task,answer,metadata_json FROM runs ORDER BY id DESC LIMIT ?",(limit,))]

def add_feedback(run_id,rating,note=""):
    with connect() as c: c.execute("INSERT INTO feedback(run_id,rating,note) VALUES(?,?,?)",(run_id,rating,note))

def add_benchmark(prompt,category="general"):
    with connect() as c: c.execute("INSERT INTO benchmark(prompt,category) VALUES(?,?)",(prompt,category))

def benchmark_items():
    with connect() as c: return [dict(r) for r in c.execute("SELECT * FROM benchmark ORDER BY id DESC")]

def save_benchmark_result(payload):
    with connect() as c: c.execute("INSERT INTO benchmark_results(payload_json) VALUES(?)",(json.dumps(payload,ensure_ascii=False),))

def memory_put(project,key,value):
    with connect() as c: c.execute("INSERT INTO memory(project,key,value) VALUES(?,?,?) ON CONFLICT(project,key) DO UPDATE SET value=excluded.value,updated_at=CURRENT_TIMESTAMP",(project,key,value))

def memory_get(project):
    with connect() as c: return [dict(r) for r in c.execute("SELECT key,value,updated_at FROM memory WHERE project=? ORDER BY key",(project,))]

def memory_search(project,query,limit=10):
    q=f"%{query}%"
    with connect() as c: return [dict(r) for r in c.execute("SELECT key,value,updated_at FROM memory WHERE project=? AND (key LIKE ? OR value LIKE ?) ORDER BY updated_at DESC LIMIT ?",(project,q,q,limit))]

def document_put(project,filename,content,digest):
    with connect() as c:
        c.execute("INSERT OR IGNORE INTO documents(project,filename,content,digest) VALUES(?,?,?,?)",(project,filename,content,digest))

def document_search(project,query,limit=5):
    q=f"%{query}%"
    with connect() as c:
        rows=[dict(r) for r in c.execute("SELECT id,filename,content,created_at FROM documents WHERE project=? AND content LIKE ? ORDER BY id DESC LIMIT ?",(project,q,limit))]
    out=[]
    for row in rows:
        content=row.pop("content","")
        pos=content.lower().find(query.lower())
        start=max(0,pos-900); end=min(len(content),pos+len(query)+3100)
        row["excerpt"]=content[start:end]
        out.append(row)
    return out

def documents_list(project):
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT id,filename,length(content) AS characters,created_at FROM documents WHERE project=? ORDER BY id DESC",(project,))]

def benchmark_history(limit=10):
    with connect() as c:
        rows=c.execute("SELECT id,created_at,payload_json FROM benchmark_results ORDER BY id DESC LIMIT ?",(limit,))
        return [dict(r) for r in rows]
