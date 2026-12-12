"""One-time DataGate registration of the seven designated CSV role accounts.
Run from the gateway directory: python register_employees.py
"""
import csv
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

import db
import policy

ROOT = Path(__file__).resolve().parent
CSV_PATH = ROOT / 'data' / 'employees.csv'
CREDENTIALS = {
    'lucas21': ('Super Admin', 'Lucas@21', '21'),
    'matthew11': ('HR Manager', 'Matthew@11', '11'),
    'alice4': ('Department Manager', 'Alice@04', '4'),
    'bob3': ('Finance Officer', 'Bob@0303', '3'),
    'emma16': ('IT Security Auditor', 'Emma@16', '16'),
    'john1': ('Team Lead', 'John@0101', '1'),
    'lily12': ('Intern', 'Lily@12', '12'),
}

def main():
    if not CSV_PATH.is_file():
        raise SystemExit(f'Missing CSV: {CSV_PATH}')
    with CSV_PATH.open(newline='', encoding='utf-8-sig') as handle:
        reader = csv.DictReader(handle)
        required = {'EmployeeID', 'Name', 'Department', 'LoginUsername', 'AssignedRole'}
        if not required.issubset(set(reader.fieldnames or [])):
            raise SystemExit('Use the FINAL role-assigned CSV; required columns: ' + ', '.join(sorted(required)))
        employees = {r['LoginUsername'].strip().lower(): r for r in reader}
    for username, (role, password, employee_id) in CREDENTIALS.items():
        row = employees.get(username)
        if not row or row['EmployeeID'].strip() != employee_id or row['AssignedRole'].strip() != role:
            raise SystemExit(f'CSV mismatch for {username}; no accounts were changed.')
        if role not in policy.ROLES:
            raise SystemExit(f'Role {role} is missing in policy.py')
    with db.connect(readonly=True) as con:
        existing = {str(r[0]) for r in con.execute('SELECT employee_id FROM employees')}
    missing = [eid for _, _, eid in CREDENTIALS.values() if eid not in existing]
    if missing:
        raise SystemExit('These employee IDs are not in corp.db: ' + ', '.join(missing) + '. Check CSV import first.')
    backup_dir = ROOT / 'backups'
    backup_dir.mkdir(exist_ok=True)
    backup_file = backup_dir / ('before_registration_' + datetime.now().strftime('%Y%m%d_%H%M%S') + '.db')
    with sqlite3.connect(backup_file) as destination, db.connect() as source:
        source.backup(destination)
    for username, (role, password, eid) in CREDENTIALS.items():
        row = employees[username]
        department = row['Department'].strip() if role == 'Department Manager' else None
        db.save_user(username, policy.hash_pw(password), row['Name'].strip(), role, eid, department)
        print(f'Registered {username} -> {row["Name"].strip()} ({role})')
    print('\nRegistration complete. Database backup:', backup_file)
    print('Restart Uvicorn and log in with the assigned username, password, and role.')

if __name__ == '__main__':
    main()
