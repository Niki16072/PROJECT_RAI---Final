import sqlite3
from pathlib import Path
PATH=Path(__file__).resolve().parent/'audit.db'

def connection():
    return sqlite3.connect(PATH,timeout=15)

with connection() as c:
    c.execute('''CREATE TABLE IF NOT EXISTS audit (
        id INTEGER PRIMARY KEY, ts TEXT DEFAULT CURRENT_TIMESTAMP,
        user TEXT, question TEXT, proposal TEXT, outcome TEXT, detail TEXT)''')

def log(user,question,proposal,outcome,detail):
    with connection() as c:
        cur=c.execute('INSERT INTO audit(user,question,proposal,outcome,detail) VALUES(?,?,?,?,?)',
                      (user,question,proposal,outcome,detail))
        return cur.lastrowid

def finish(row_id,outcome,detail):
    with connection() as c:
        c.execute('UPDATE audit SET outcome=?,detail=? WHERE id=?',(outcome,detail,row_id))

def recent(user=None,limit=50):
    with connection() as c:
        c.row_factory=sqlite3.Row
        if user is None:
            rows=c.execute('SELECT id,ts,user,question,outcome,detail FROM audit ORDER BY id DESC LIMIT ?', (limit,))
        else:
            rows=c.execute('SELECT id,ts,user,question,outcome,detail FROM audit WHERE user=? ORDER BY id DESC LIMIT ?', (user,limit))
        return [dict(r) for r in rows]

def security_summary():
    with connection() as c:
        total=c.execute("SELECT COUNT(*) FROM audit WHERE outcome='blocked'").fetchone()[0]
        attacks=c.execute("SELECT COUNT(*) FROM audit WHERE question='INJECTION_ATTEMPT'").fetchone()[0]
    return {'blocked_requests':total,'injection_attempts':attacks}
