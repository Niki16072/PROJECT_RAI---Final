import hashlib
import json
import secrets
import sqlite3
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import audit
import db
import llm
import policy
import datasets_feature
import smart_query
import neo4j_feature

ROOT = Path(__file__).resolve().parent
SESSION_DB = ROOT / 'sessions.db'
SESSION_LIFETIME = 8 * 60 * 60
stop_event = threading.Event()


def session_connection():
    connection = sqlite3.connect(str(SESSION_DB), timeout=15)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_sessions():
    with session_connection() as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS sessions (
            token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, expires_at INTEGER NOT NULL)''')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_session_user ON sessions(username)')
        conn.execute('DELETE FROM sessions WHERE expires_at <= ?', (int(time.time()),))


def hash_token(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def create_session(username):
    token = secrets.token_hex(32)
    with session_connection() as conn:
        conn.execute('INSERT INTO sessions(token_hash,username,expires_at) VALUES(?,?,?)',
                     (hash_token(token), username, int(time.time()) + SESSION_LIFETIME))
    return token


def get_session_username(token):
    if not token:
        return None
    with session_connection() as conn:
        row = conn.execute('SELECT username FROM sessions WHERE token_hash=? AND expires_at>?',
                           (hash_token(token), int(time.time()))).fetchone()
    return row['username'] if row else None


def delete_session(token):
    if token:
        with session_connection() as conn:
            conn.execute('DELETE FROM sessions WHERE token_hash=?', (hash_token(token),))


def delete_user_sessions(username):
    with session_connection() as conn:
        conn.execute('DELETE FROM sessions WHERE username=?', (username,))


def delete_all_sessions():
    with session_connection() as conn:
        conn.execute('DELETE FROM sessions')


initialize_sessions()


def scheduled_backups():
    while not stop_event.wait(24 * 60 * 60):
        try:
            result = db.backup()
            audit.log('system', 'AUTO_BACKUP', None, 'accepted', result['filename'])
        except Exception as error:
            try:
                audit.log('system', 'AUTO_BACKUP', None, 'blocked', type(error).__name__)
            except Exception:
                pass


@asynccontextmanager
async def lifespan(app):
    stop_event.clear()
    worker = threading.Thread(target=scheduled_backups, daemon=True)
    worker.start()
    yield
    stop_event.set()


app = FastAPI(title='DataGate', description='Secure Employee Data Access System', lifespan=lifespan)


class Login(BaseModel):
    username: str
    password: str
    requested_role: str
    access_code: str = ''


class Question(BaseModel):
    question: str = Field(max_length=2000)


class BackupChoice(BaseModel):
    filename: str


class BackupDestination(BaseModel):
    destination: str = 'local_and_cloud'


class NewUser(BaseModel):
    username: str = Field(min_length=3, max_length=40, pattern=r'^[a-zA-Z0-9_]+$')
    password: str = Field(min_length=10, max_length=128)
    display: str = Field(min_length=1, max_length=80)
    role: str
    employee_id: str | None = None
    department: str | None = None


class ChangeRole(BaseModel):
    role: str
    active: bool = True


def auth(token):
    username = get_session_username(token)
    if not username:
        raise HTTPException(401, 'Please log in again.')
    user = db.get_user(username)
    if not user or not user['active']:
        delete_session(token)
        raise HTTPException(401, 'Account disabled.')
    return username, user


def require(token, roles):
    username, user = auth(token)
    if user['role'] not in roles:
        audit.log(username, 'ADMIN_ACCESS', None, 'blocked', 'Role not authorized')
        raise HTTPException(403, 'Not authorized for this role.')
    return username, user


@app.post('/login')
def login(body: Login):
    username = body.username.strip().lower()
    user = db.get_user(username)
    if not user or not user['active'] or not policy.verify_pw(body.password, user['password_hash']):
        audit.log(username, 'LOGIN', None, 'blocked', 'Invalid credentials')
        raise HTTPException(401, 'Invalid username or password.')
    if user['role'] != body.requested_role:
        audit.log(username, 'LOGIN', None, 'blocked', 'Incorrect role')
        raise HTTPException(403, 'Role does not match account.')
    token = create_session(username)
    audit.log(username, 'LOGIN', None, 'accepted', 'Login successful')
    page = 'hr.html' if user['role'] == 'HR Manager' else 'Intern.html' if user['role'] == 'Intern' else 'workspace.html'
    return {'token': token, 'name': user['display'], 'role': user['role'], 'page': page}


@app.post('/logout')
def logout(authorization: str | None = Header(None)):
    delete_session(authorization)
    return {'message': 'Logged out'}


def handle_auditor_question(username, question):
    q = question.lower().strip()

    def accepted(rows, reason):
        audit.log(username, 'SECURITY_QUERY', None, 'accepted', reason)
        return {'status': 'accepted', 'reason': reason, 'rows': rows}

    def blocked(reason):
        audit.log(username, 'SECURITY_QUERY', None, 'blocked', reason)
        return {'status': 'blocked', 'reason': reason, 'rows': []}

    if any(t in q for t in ('security status', 'system status', 'system health', 'database health', 'integrity', 'security overview')):
        return accepted([db.health()], 'System health information')
    if any(t in q for t in ('security summary', 'blocked attempts', 'failed attempts', 'security statistics', 'security metrics')):
        return accepted([audit.security_summary()], 'Security summary')
    if any(t in q for t in ('audit log', 'audit history', 'recent activity', 'security events', 'login attempts')):
        records = audit.recent(None)
        safe = [{k: v for k, v in dict(record).items() if k in ('id', 'username', 'action', 'outcome', 'created_at', 'timestamp')} for record in records[:50]]
        return accepted(safe, 'Recent security events')
    if any(t in q for t in ('backup history', 'recent backups', 'last backup', 'backup status')):
        return accepted(db.backup_history(), 'Backup history')
    return blocked('Security Auditor can access security status, audit events and backup history. Employee confidential information is restricted.')


@app.post('/ask')
def ask(body: Question, authorization: str | None = Header(None)):
    username, user = auth(authorization)
    question = body.question.strip()

    def denied(reason, kind='QUERY'):
        audit.log(username, kind, None, 'blocked', reason)
        return {'status': 'blocked', 'reason': reason, 'rows': []}

    if not question:
        return denied('Please enter a question.')
    if policy.suspicious(question):
        return denied('Suspicious instructions or SQL syntax detected.', 'INJECTION_ATTEMPT')
    if user['role'] == 'IT Security Auditor':
        return handle_auditor_question(username, question)
    # Flexible employee filters, evaluated with tenant and role restrictions.
    # Existing policy/LLM workflow remains the fallback for other questions.
    try:
        rows = smart_query.execute(question, user)
        if rows is not None:
            audit.log(username, 'SMART_QUERY', None, 'accepted',
                      'Approved employee filter query')
            return {'status': 'accepted',
                    'reason': f'{len(rows)} result row(s).',
                    'rows': rows}
    except smart_query.QueryError as error:
        return denied(str(error))
    except Exception as error:
        print('SMART_QUERY ERROR:', type(error).__name__, str(error))
        return denied('Employee filter query could not be completed safely.')

    try:
        proposal = llm.plan(question, user)
    except Exception:
        return denied('Question could not be interpreted.')
    problem = policy.validate(proposal, user)
    if problem:
        return denied(problem)
    tool = proposal['tool']
    try:
        record = audit.log(username, 'QUERY', json.dumps(proposal), 'pending', 'Approved tool')
    except Exception:
        return {'status': 'blocked', 'reason': 'Audit recording unavailable.', 'rows': []}
    try:
        rows = db.select(policy.TOOLS[tool]['sql'], policy.params_for(tool, proposal['arguments'], user))
        audit.finish(record, 'accepted', f'{tool}: {len(rows)} record(s) found')
        return {'status': 'accepted', 'reason': f'{len(rows)} record(s) found.', 'rows': rows}
    except Exception:
        audit.finish(record, 'blocked', 'Database query failed')
        return {'status': 'blocked', 'reason': 'Database query failed.', 'rows': []}


@app.get('/audit')
def get_audit(authorization: str | None = Header(None)):
    username, user = auth(authorization)
    all_users = user['role'] in ('Super Admin', 'HR Manager')
    records = audit.recent(None if all_users else username)
    result = []
    for record in records:
        item = dict(record)
        if not all_users and item.get('username') != username:
            continue
        result.append({
            'id': item.get('id'),
            'username': item.get('username'),
            'action': item.get('action'),
            'outcome': item.get('outcome'),
            'detail': item.get('detail', ''),
            'created_at': item.get('created_at') or item.get('timestamp')
        })
    return result[:100]


@app.get('/system/overview')
def overview(authorization: str | None = Header(None)):
    username, user = auth(authorization)
    data = {'role': user['role'], 'database': db.health()}
    if user['role'] in ('IT Security Auditor', 'Super Admin'):
        data['security'] = audit.security_summary()
        history = db.backup_history()
        data['last_backup'] = history[0]['created_at'] if history else None
        data['cloud_configured'] = db.CLOUD_DIR is not None
        data['backup_directory'] = str(db.BACKUP_DIR)
        data['cloud_backup_directory'] = str(db.CLOUD_DIR) if db.CLOUD_DIR else None
    return data


@app.get('/backups')
def list_backups(authorization: str | None = Header(None)):
    require(authorization, ('IT Security Auditor', 'Super Admin'))
    return db.backup_history()


@app.post('/backups')
def create_backup(body: BackupDestination | None = None, authorization: str | None = Header(None)):
    username, user = require(authorization, ('Super Admin',))
    try:
        result = db.backup(body.destination if body else 'local_and_cloud')
        audit.log(username, 'MANUAL_BACKUP', None, 'accepted', result['filename'])
        return result
    except Exception:
        audit.log(username, 'MANUAL_BACKUP', None, 'blocked', 'Backup failed')
        raise HTTPException(500, 'Backup failed.')


@app.post('/backups/restore')
def restore_backup(body: BackupChoice, authorization: str | None = Header(None)):
    username, user = require(authorization, ('Super Admin',))
    try:
        result = db.restore(body.filename)
        delete_all_sessions()
        audit.log(username, 'RESTORE', None, 'accepted', body.filename)
        return result
    except (ValueError, OSError) as error:
        audit.log(username, 'RESTORE', None, 'blocked', str(error))
        raise HTTPException(400, str(error))


@app.get('/users')
def list_users(authorization: str | None = Header(None)):
    require(authorization, ('Super Admin',))
    return db.get_users()


@app.post('/users')
def create_user(body: NewUser, authorization: str | None = Header(None)):
    username, user = require(authorization, ('Super Admin',))
    if body.role not in policy.ROLES:
        raise HTTPException(400, 'Invalid role')
    new_username = body.username.lower()
    if db.get_user(new_username):
        raise HTTPException(409, 'Username already exists')
    if body.employee_id:
        employee = db.select('SELECT employee_id FROM employees WHERE employee_id=? AND tenant_id=?',
                             (body.employee_id, user['tenant_id']))
        if not employee:
            raise HTTPException(400, 'Employee ID does not exist')
    db.save_user(new_username, policy.hash_pw(body.password), body.display, body.role,
                 body.employee_id, body.department)
    audit.log(username, 'CREATE_USER', None, 'accepted', new_username)
    return {'message': 'User created'}


@app.patch('/users/{target}')
def update_user(target: str, body: ChangeRole, authorization: str | None = Header(None)):
    username, user = require(authorization, ('Super Admin',))
    if body.role not in policy.ROLES:
        raise HTTPException(400, 'Invalid role')
    if target == username:
        raise HTTPException(400, 'Cannot change your own role or active status')
    updated = db.set_role(target, body.role, body.active)
    if not updated:
        raise HTTPException(404, 'User not found')
    delete_user_sessions(target)
    audit.log(username, 'UPDATE_USER', None, 'accepted', f'{target}: {body.role}, active={body.active}')
    return {'message': 'User updated'}


# Dataset routes must be installed before static files are mounted.
datasets_feature.install(app, auth)
neo4j_feature.install(app, auth)


@app.get('/')
def root():
    return FileResponse(ROOT / 'static' / 'index.html')


app.mount('/', StaticFiles(directory=ROOT / 'static', html=True), name='static')
