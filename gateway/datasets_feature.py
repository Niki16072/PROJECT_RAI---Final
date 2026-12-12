"""Additive DataGate CSV dataset manager. Call install(app, auth) before static mount."""
import csv
import io
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
import db

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 10000
MAX_COLS = 50
OPS = ('view', 'add', 'edit', 'delete')
ROLES = ('Super Admin', 'HR Manager', 'Department Manager', 'Finance Officer', 'IT Security Auditor', 'Team Lead', 'Intern', 'Employee')
router = APIRouter(prefix='/datasets', tags=['Datasets'])
_auth = None

def install(app, auth):
    global _auth
    _auth = auth
    initialize()
    app.include_router(router)

def initialize():
    with db.connect() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS uploaded_datasets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, original_filename TEXT NOT NULL,
            columns_json TEXT NOT NULL, tenant_id INTEGER NOT NULL,
            created_by TEXT NOT NULL, created_at TEXT NOT NULL,
            UNIQUE(name,tenant_id)
        );
        CREATE TABLE IF NOT EXISTS uploaded_dataset_rows (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dataset_id INTEGER NOT NULL REFERENCES uploaded_datasets(id) ON DELETE CASCADE,
            data_json TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_uploaded_rows_dataset ON uploaded_dataset_rows(dataset_id);
        CREATE TABLE IF NOT EXISTS uploaded_dataset_permissions (
            dataset_id INTEGER NOT NULL REFERENCES uploaded_datasets(id) ON DELETE CASCADE,
            role TEXT NOT NULL,
            can_view INTEGER NOT NULL DEFAULT 0,
            can_add INTEGER NOT NULL DEFAULT 0,
            can_edit INTEGER NOT NULL DEFAULT 0,
            can_delete INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(dataset_id,role)
        );''')

def audit_event(username, action, outcome, detail):
    # Audit failure blocks writes, not silently ignored.
    import audit
    audit.log(username, action, None, outcome, detail)

def identity(token):
    if not token or _auth is None:
        raise HTTPException(401, 'Please log in.')
    return _auth(token)

def lookup(c, dataset_id, user):
    row = c.execute('SELECT * FROM uploaded_datasets WHERE id=? AND tenant_id=?',
                    (dataset_id, user.get('tenant_id', 1))).fetchone()
    if not row:
        raise HTTPException(404, 'Dataset not found.')
    return dict(row)

def allowed(c, dataset_id, user, op):
    if user['role'] == 'Super Admin':
        return True
    row = c.execute('SELECT * FROM uploaded_dataset_permissions WHERE dataset_id=? AND role=?',
                    (dataset_id, user['role'])).fetchone()
    return bool(row and row['can_' + op])

def check_access(c, dataset_id, user, op, username):
    ds = lookup(c, dataset_id, user)
    if not allowed(c, dataset_id, user, op):
        audit_event(username, 'DATASET_ACCESS', 'blocked', f'Dataset {dataset_id}: {op} denied')
        raise HTTPException(403, f'You do not have {op} permission for this dataset.')
    return ds

def validate_values(data, columns):
    if not isinstance(data, dict) or set(data) != set(columns):
        raise HTTPException(400, 'Record fields must match the dataset columns exactly.')
    values = {}
    for col in columns:
        v = data[col]
        if v is not None and not isinstance(v, (str, int, float, bool)):
            raise HTTPException(400, 'Only simple values are allowed.')
        if v is not None and len(str(v)) > 10000:
            raise HTTPException(400, 'A cell exceeds the 10000 character limit.')
        values[col] = '' if v is None else str(v)
    return values

class Permissions(BaseModel):
    role: str
    view: bool = False
    add: bool = False
    edit: bool = False
    delete: bool = False

class Record(BaseModel):
    data: dict

@router.post('/upload')
async def upload(request: Request, authorization: str | None = Header(None)):
    username, user = identity(authorization)
    if user['role'] != 'Super Admin':
        audit_event(username, 'DATASET_UPLOAD', 'blocked', 'Admin only')
        raise HTTPException(403, 'Only Super Admin can upload CSV files.')
    if request.headers.get('content-type', '').split(';')[0].lower() != 'text/csv':
        raise HTTPException(415, 'Send a CSV file as text/csv.')
    filename = request.headers.get('x-filename', 'upload.csv')
    filename = Path(filename.replace('\\', '/')).name
    if not filename.lower().endswith('.csv'):
        raise HTTPException(400, 'Only .csv files are accepted.')
    raw = await request.body()
    if not raw or len(raw) > MAX_BYTES:
        raise HTTPException(413, 'CSV must be between 1 byte and 5 MB.')
    try:
        text = raw.decode('utf-8-sig')
        reader = csv.reader(io.StringIO(text, newline=''), strict=True)
        header = next(reader)
        if not header or len(header) > MAX_COLS:
            raise ValueError('CSV must have 1 to 50 columns.')
        header = [h.strip() for h in header]
        if any(not h or len(h) > 80 for h in header) or len(set(h.lower() for h in header)) != len(header):
            raise ValueError('CSV headers must be unique, nonempty and at most 80 characters.')
        rows = []
        for row in reader:
            if len(row) != len(header):
                raise ValueError('CSV rows must match the header column count.')
            if any(len(v) > 10000 for v in row):
                raise ValueError('A CSV cell is too long.')
            rows.append(dict(zip(header, row)))
            if len(rows) > MAX_ROWS:
                raise ValueError('CSV exceeds 10000 rows.')
    except (UnicodeError, csv.Error, StopIteration, ValueError) as e:
        raise HTTPException(400, f'Invalid CSV: {e}')
    if not rows:
        raise HTTPException(400, 'CSV must contain at least one data row.')
    name = re.sub(r'[^a-z0-9_]+', '_', Path(filename).stem.lower()).strip('_')[:60]
    if not name:
        raise HTTPException(400, 'Invalid dataset filename.')
    now = datetime.now(timezone.utc).isoformat(timespec='seconds')
    try:
        with db.connect() as c:
            cur = c.execute('INSERT INTO uploaded_datasets(name,original_filename,columns_json,tenant_id,created_by,created_at) VALUES(?,?,?,?,?,?)',
                            (name, filename, json.dumps(header), user.get('tenant_id', 1), username, now))
            did = cur.lastrowid
            c.executemany('INSERT INTO uploaded_dataset_rows(dataset_id,data_json) VALUES(?,?)',
                          [(did, json.dumps(r, ensure_ascii=False)) for r in rows])
            for role in ROLES:
                c.execute('INSERT INTO uploaded_dataset_permissions(dataset_id,role,can_view,can_add,can_edit,can_delete) VALUES(?,?,?,?,?,?)',
                          (did, role, int(role == 'Super Admin'), 0, 0, 0))
            audit_event(username, 'DATASET_UPLOAD', 'accepted', f'Dataset {did}: {name}, {len(rows)} rows')
    except sqlite3.IntegrityError:
        raise HTTPException(409, 'A dataset with this name already exists. Rename the CSV and try again.')
    return {'status': 'accepted', 'id': did, 'name': name, 'row_count': len(rows), 'columns': header}

@router.get('')
def list_datasets(authorization: str | None = Header(None)):
    username, user = identity(authorization)
    with db.connect(readonly=True) as c:
        ds = c.execute('SELECT * FROM uploaded_datasets WHERE tenant_id=? ORDER BY id DESC',
                       (user.get('tenant_id', 1),)).fetchall()
        result = []
        for d in ds:
            if allowed(c, d['id'], user, 'view'):
                count = c.execute('SELECT COUNT(*) FROM uploaded_dataset_rows WHERE dataset_id=?', (d['id'],)).fetchone()[0]
                result.append({'id': d['id'], 'name': d['name'], 'columns': json.loads(d['columns_json']),
                               'row_count': count, 'permissions': {op: allowed(c, d['id'], user, op) for op in OPS}})
        return result

@router.get('/{dataset_id}/permissions')
def get_permissions(dataset_id: int, authorization: str | None = Header(None)):
    username, user = identity(authorization)
    if user['role'] != 'Super Admin':
        raise HTTPException(403, 'Admin only.')
    with db.connect(readonly=True) as c:
        lookup(c, dataset_id, user)
        return [dict(r) for r in c.execute('SELECT * FROM uploaded_dataset_permissions WHERE dataset_id=? ORDER BY role', (dataset_id,))]

@router.put('/{dataset_id}/permissions')
def set_permissions(dataset_id: int, body: Permissions, authorization: str | None = Header(None)):
    username, user = identity(authorization)
    if user['role'] != 'Super Admin':
        audit_event(username, 'DATASET_PERMISSIONS', 'blocked', 'Admin only')
        raise HTTPException(403, 'Admin only.')
    if body.role not in ROLES or body.role == 'Super Admin':
        raise HTTPException(400, 'Choose a valid non-admin role.')
    with db.connect() as c:
        lookup(c, dataset_id, user)
        audit_event(username, 'DATASET_PERMISSIONS', 'accepted', f'Dataset {dataset_id} role {body.role}: {body.model_dump()}')
        c.execute('''INSERT INTO uploaded_dataset_permissions(dataset_id,role,can_view,can_add,can_edit,can_delete)
                     VALUES(?,?,?,?,?,?) ON CONFLICT(dataset_id,role) DO UPDATE SET
                     can_view=excluded.can_view,can_add=excluded.can_add,can_edit=excluded.can_edit,can_delete=excluded.can_delete''',
                  (dataset_id, body.role, int(body.view), int(body.add), int(body.edit), int(body.delete)))
    return {'status': 'accepted'}

@router.get('/{dataset_id}/download')
def download_dataset(dataset_id: int, authorization: str | None = Header(None)):
    username, user = identity(authorization)
    with db.connect(readonly=True) as c:
        ds = check_access(c, dataset_id, user, 'view', username)
        columns = json.loads(ds['columns_json'])
        records = c.execute(
            'SELECT data_json FROM uploaded_dataset_rows WHERE dataset_id=? ORDER BY id',
            (dataset_id,)
        ).fetchall()
        output = io.StringIO(newline='')
        writer = csv.writer(output)
        writer.writerow(columns)
        for record in records:
            values = json.loads(record['data_json'])
            writer.writerow([values.get(column, '') for column in columns])
        csv_content = output.getvalue().encode('utf-8-sig')
    audit_event(username, 'DATASET_DOWNLOAD', 'accepted', f'Dataset {dataset_id}: {len(records)} rows')
    safe_name = re.sub(r'[^a-zA-Z0-9_-]', '_', ds['name'])[:60] or 'dataset'
    return StreamingResponse(
        iter([csv_content]),
        media_type='text/csv; charset=utf-8',
        headers={
            'Content-Disposition': f'attachment; filename="{safe_name}_updated.csv"',
            'Cache-Control': 'no-store',
            'X-Content-Type-Options': 'nosniff'
        }
    )

@router.get('/{dataset_id}/rows')
def get_rows(dataset_id: int, limit: int = 100, offset: int = 0, authorization: str | None = Header(None)):
    username, user = identity(authorization)
    if not 1 <= limit <= 200 or offset < 0:
        raise HTTPException(400, 'Invalid pagination.')
    with db.connect(readonly=True) as c:
        ds = check_access(c, dataset_id, user, 'view', username)
        rows = c.execute('SELECT id,data_json FROM uploaded_dataset_rows WHERE dataset_id=? ORDER BY id LIMIT ? OFFSET ?',
                         (dataset_id, limit, offset)).fetchall()
        return {'name': ds['name'], 'columns': json.loads(ds['columns_json']),
                'rows': [{'id': r['id'], **json.loads(r['data_json'])} for r in rows]}

@router.post('/{dataset_id}/rows')
def add_row(dataset_id: int, body: Record, authorization: str | None = Header(None)):
    username, user = identity(authorization)
    with db.connect() as c:
        ds = check_access(c, dataset_id, user, 'add', username)
        values = validate_values(body.data, json.loads(ds['columns_json']))
        audit_event(username, 'DATASET_ADD', 'accepted', f'Dataset {dataset_id}')
        cur = c.execute('INSERT INTO uploaded_dataset_rows(dataset_id,data_json) VALUES(?,?)', (dataset_id, json.dumps(values)))
        return {'status': 'accepted', 'row_id': cur.lastrowid}

@router.put('/{dataset_id}/rows/{row_id}')
def edit_row(dataset_id: int, row_id: int, body: Record, authorization: str | None = Header(None)):
    username, user = identity(authorization)
    with db.connect() as c:
        ds = check_access(c, dataset_id, user, 'edit', username)
        values = validate_values(body.data, json.loads(ds['columns_json']))
        existing = c.execute('SELECT id FROM uploaded_dataset_rows WHERE id=? AND dataset_id=?', (row_id, dataset_id)).fetchone()
        if not existing:
            raise HTTPException(404, 'Row not found.')
        audit_event(username, 'DATASET_EDIT', 'accepted', f'Dataset {dataset_id}, row {row_id}')
        c.execute('UPDATE uploaded_dataset_rows SET data_json=? WHERE id=? AND dataset_id=?', (json.dumps(values), row_id, dataset_id))
        return {'status': 'accepted'}

@router.delete('/{dataset_id}/rows/{row_id}')
def delete_row(dataset_id: int, row_id: int, authorization: str | None = Header(None)):
    username, user = identity(authorization)
    with db.connect() as c:
        check_access(c, dataset_id, user, 'delete', username)
        existing = c.execute('SELECT id FROM uploaded_dataset_rows WHERE id=? AND dataset_id=?', (row_id, dataset_id)).fetchone()
        if not existing:
            raise HTTPException(404, 'Row not found.')
        audit_event(username, 'DATASET_DELETE', 'accepted', f'Dataset {dataset_id}, row {row_id}')
        c.execute('DELETE FROM uploaded_dataset_rows WHERE id=? AND dataset_id=?', (row_id, dataset_id))
        return {'status': 'accepted'}
