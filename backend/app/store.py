import sqlite3, json, secrets
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime, timezone


def now(): return datetime.now(timezone.utc).isoformat()

class Store:
    def __init__(self, path):
        self.path = path
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.conn() as c:
            c.executescript('''
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE NOT NULL,password TEXT NOT NULL,role TEXT NOT NULL DEFAULT 'user');
            CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,owner TEXT NOT NULL REFERENCES users(id),topic TEXT NOT NULL,depth INTEGER NOT NULL,status TEXT NOT NULL,stage TEXT NOT NULL,created TEXT NOT NULL,updated TEXT NOT NULL,result TEXT,error TEXT);
            CREATE INDEX IF NOT EXISTS jobs_owner ON jobs(owner,created);
            ''')
            c.execute("UPDATE jobs SET status='failed',stage='Interrupted',error='Server restarted before completion',updated=? WHERE status IN ('queued','running')", (now(),))
    @contextmanager
    def conn(self):
        c = sqlite3.connect(self.path, timeout=15)
        c.row_factory = sqlite3.Row
        c.execute('PRAGMA foreign_keys=ON')
        try:
            yield c
            c.commit()
        except Exception:
            c.rollback(); raise
        finally: c.close()
    def create_user(self,email,password):
        uid = secrets.token_hex(16)
        with self.conn() as c: c.execute('INSERT INTO users(id,email,password) VALUES(?,?,?)',(uid,email,password))
        return uid
    def user(self,email):
        with self.conn() as c: return c.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
    def user_id(self,uid):
        with self.conn() as c: return c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
    def create_job(self,owner,topic,depth,limit):
        jid=secrets.token_hex(16); t=now()
        with self.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            count=c.execute("SELECT count(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0]
            if count>=limit: return None
            c.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?)',(jid,owner,topic,depth,'queued','Queued',t,t,None,None))
        return jid
    def update(self,jid,status,stage,result=None,error=None):
        with self.conn() as c: c.execute('UPDATE jobs SET status=?,stage=?,updated=?,result=?,error=? WHERE id=?',(status,stage,now(),json.dumps(result) if result is not None else None,error,jid))
    def get(self,owner,jid):
        with self.conn() as c: r=c.execute('SELECT * FROM jobs WHERE id=? AND owner=?',(jid,owner)).fetchone()
        if r is None: return None
        d=dict(r); d.pop('owner'); d['result']=json.loads(d['result']) if d['result'] else None; return d
    def list(self,owner):
        with self.conn() as c: return [dict(r) for r in c.execute('SELECT id,topic,depth,status,stage,created,updated FROM jobs WHERE owner=? ORDER BY created DESC LIMIT 100',(owner,))]
    def delete(self,owner,jid):
        with self.conn() as c: return c.execute("DELETE FROM jobs WHERE id=? AND owner=? AND status IN ('completed','failed')",(jid,owner)).rowcount
