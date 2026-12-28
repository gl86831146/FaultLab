"""SQLite account store. The legacy workstation belongs to the first owner only."""
import hashlib, secrets, sqlite3, time, hmac, re
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from fastapi import HTTPException

DB=Path(__file__).resolve().parents[1]/'private'/'accounts.sqlite3'
TTL=12*3600
COOKIE='faultlab_session'
lock=Lock()
SCHEMA="""
CREATE TABLE IF NOT EXISTS users(
 id INTEGER PRIMARY KEY, name TEXT COLLATE NOCASE UNIQUE NOT NULL, salt BLOB NOT NULL,
 verifier BLOB NOT NULL, owner INTEGER NOT NULL, ai INTEGER NOT NULL DEFAULT 0);
CREATE UNIQUE INDEX IF NOT EXISTS single_owner ON users(owner) WHERE owner=1;
CREATE TABLE IF NOT EXISTS sessions(
 digest TEXT PRIMARY KEY, uid INTEGER NOT NULL REFERENCES users(id), expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS papers(
 id INTEGER PRIMARY KEY, uid INTEGER NOT NULL REFERENCES users(id), name TEXT NOT NULL,
 pages TEXT NOT NULL, created INTEGER NOT NULL, UNIQUE(uid,name));
CREATE TABLE IF NOT EXISTS turns(
 id INTEGER PRIMARY KEY, uid INTEGER NOT NULL REFERENCES users(id), question TEXT NOT NULL,
 answer TEXT NOT NULL, refs TEXT NOT NULL, created INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS recent ON turns(uid,id);
CREATE TABLE IF NOT EXISTS failures(name TEXT,stamp INTEGER);
"""

@contextmanager
def conn():
    DB.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(DB,timeout=8)
    try:
        db.row_factory=sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='users'").fetchone():
            with lock:db.executescript(SCHEMA)
        with db:yield db
    finally:db.close()

def digest(value):return hashlib.sha256(value.encode()).hexdigest()

def identity(token):
    with conn() as db:
        enabled=bool(db.execute('SELECT 1 FROM users LIMIT 1').fetchone())
        row=db.execute('SELECT u.id,u.name,u.owner,u.ai FROM sessions s JOIN users u ON s.uid=u.id WHERE s.digest=? AND s.expires>?',
                       (digest(token),int(time.time()))).fetchone() if token else None
    return enabled,dict(row) if row else None

def derive(password,salt):
    return hashlib.scrypt(password.encode(),salt=salt,n=32768,r=8,p=3,maxmem=96*1024**2)

def credentials(name,password,mode,ai=False):
    name=name.strip()
    if not re.fullmatch(r'[a-zA-Z0-9_\-\u4e00-\u9fff]{2,32}',name) or not 12<=len(password)<=128 or not password.strip():
        raise HTTPException(400,'用户名需 2–32 位中英文、数字、下划线或短横线，密码需 12–128 位。')
    now=int(time.time())
    with lock_auth,conn() as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('DELETE FROM failures WHERE stamp<=?',(now-300,))
        db.execute('DELETE FROM sessions WHERE expires<=?',(now,))
        if mode=='login':
            if db.execute('SELECT COUNT(*) FROM failures WHERE name=? COLLATE NOCASE',(name,)).fetchone()[0]>=8:
                raise HTTPException(429,'失败次数过多，请 5 分钟后再试。')
            row=db.execute('SELECT * FROM users WHERE name=?',(name,)).fetchone()
            test=derive(password,row['salt'] if row else bytes(16))
            if not row or not hmac.compare_digest(test,row['verifier']):
                db.execute('INSERT INTO failures VALUES(?,?)',(name,now))
                db.commit()
                raise HTTPException(401,'用户名或密码不正确。')
            uid=row['id']
            db.execute('DELETE FROM failures WHERE name=? COLLATE NOCASE',(name,))
        else:
            owner=mode=='setup'
            if owner and db.execute('SELECT 1 FROM users').fetchone():raise HTTPException(409,'管理员已存在，请登录。')
            salt=secrets.token_bytes(16)
            try:
                uid=db.execute('INSERT INTO users(name,salt,verifier,owner,ai) VALUES(?,?,?,?,?)',
                   (name,salt,derive(password,salt),int(owner),int(owner or ai))).lastrowid
            except sqlite3.IntegrityError:raise HTTPException(409,'用户名已存在。')
            if not owner:return None
        token=secrets.token_urlsafe(32)
        db.execute('INSERT INTO sessions VALUES(?,?,?)',(digest(token),uid,now+TTL))
        return token

lock_auth=Lock()
