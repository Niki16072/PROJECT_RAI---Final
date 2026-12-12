import csv

import os

import re

import shutil

import sqlite3

from datetime import datetime, timezone

from pathlib import Path

# =====================================================

# CONFIGURATION

# =====================================================

ROOT = Path(__file__).resolve().parent

DB_PATH = ROOT / "corp.db"

CSV_PATH = ROOT / "data" / "employees.csv"

BACKUP_DIR = ROOT / "backups"

CLOUD_DIR = (

    Path(

        os.environ["DATAGATE_CLOUD_BACKUP_DIR"]

    ).expanduser().resolve()

    if os.getenv("DATAGATE_CLOUD_BACKUP_DIR")

    else None

)

# =====================================================

# DATABASE CONNECTION

# =====================================================

def connect(readonly=False):

    if readonly:

        conn = sqlite3.connect(

            f"file:{DB_PATH}?mode=ro",

            uri=True,

            timeout=15

        )

        conn.execute("PRAGMA query_only=ON")

    else:

        conn = sqlite3.connect(

            DB_PATH,

            timeout=15

        )

    conn.row_factory = sqlite3.Row

    conn.execute("PRAGMA foreign_keys=ON")

    return conn

# =====================================================

# DATABASE INITIALIZATION

# =====================================================

def initialize_database():

    with connect() as conn:

        conn.executescript("""

            CREATE TABLE IF NOT EXISTS employees (

                employee_id TEXT PRIMARY KEY,

                name TEXT NOT NULL,

                age INTEGER,

                gender TEXT,

                department TEXT,

                salary REAL,

                joining_date TEXT,

                performance_rating REAL,

                phone TEXT,

                tenant_id INTEGER NOT NULL DEFAULT 1

            );

            CREATE TABLE IF NOT EXISTS reporting (

                employee_id TEXT PRIMARY KEY,

                manager_id TEXT NOT NULL,

                tenant_id INTEGER NOT NULL DEFAULT 1

            );

            CREATE TABLE IF NOT EXISTS backup_history (

                filename TEXT PRIMARY KEY,

                created_at TEXT NOT NULL,

                integrity TEXT NOT NULL,

                cloud_copied INTEGER NOT NULL DEFAULT 0

            );

            CREATE TABLE IF NOT EXISTS app_users (

                username TEXT PRIMARY KEY,

                password_hash TEXT NOT NULL,

                display TEXT NOT NULL,

                role TEXT NOT NULL,

                employee_id TEXT,

                department TEXT,

                tenant_id INTEGER NOT NULL DEFAULT 1,

                active INTEGER NOT NULL DEFAULT 1

            );

        """)

        existing = {

            row["name"]

            for row in conn.execute(

                "PRAGMA table_info(employees)"

            )

        }

        migrations = [

            ("age", "INTEGER"),

            ("gender", "TEXT"),

            ("joining_date", "TEXT"),

            ("performance_rating", "REAL")

        ]

        for column, kind in migrations:

            if column not in existing:

                conn.execute(

                    f'ALTER TABLE employees '

                    f'ADD COLUMN "{column}" {kind}'

                )

        # Fill missing gender values from the updated CSV only.
        # Existing non-empty gender values and other fields are unchanged.
        if CSV_PATH.exists():
            with CSV_PATH.open(encoding="utf-8-sig", newline="") as file:
                for row in csv.DictReader(file):
                    gender = (row.get("Gender") or row.get("gender") or "").strip()
                    employee_id = (row.get("EmployeeID") or "").strip()
                    if gender and employee_id:
                        conn.execute(
                            """UPDATE employees SET gender = ?
                               WHERE employee_id = ?
                               AND (gender IS NULL OR TRIM(gender) = '')""",
                            (gender, employee_id)
                        )

        # Import only when the employees table is empty.

        # Existing employee records are not replaced.

        count = conn.execute(

            "SELECT COUNT(*) FROM employees"

        ).fetchone()[0]

        if count == 0 and CSV_PATH.exists():

            with CSV_PATH.open(

                encoding="utf-8-sig",

                newline=""

            ) as file:

                rows = list(

                    csv.DictReader(file)

                )

            if rows:

                ids = [

                    str(int(row["EmployeeID"]))

                    for row in rows

                ]

                if len(ids) != len(set(ids)):

                    raise ValueError(

                        "Duplicate EmployeeID in CSV."

                    )

                records = []

                for row in rows:

                    gender = (

                        row.get("Gender")

                        or row.get("gender")

                        or ""

                    ).strip()

                    records.append((

                        str(int(row["EmployeeID"])),

                        row["Name"].strip(),

                        int(row["Age"])

                        if row.get("Age", "").strip()

                        else None,

                        gender or None,

                        row["Department"].strip(),

                        float(row["Salary"])

                        if row.get("Salary", "").strip()

                        else None,

                        row.get(

                            "JoiningDate", ""

                        ).strip() or None,

                        float(row["PerformanceRating"])

                        if row.get(

                            "PerformanceRating", ""

                        ).strip()

                        else None,

                        str(

                            row.get("PhoneNumber", "")

                        ).strip(),

                        1

                    ))

                conn.executemany("""

                    INSERT INTO employees (

                        employee_id,

                        name,

                        age,

                        gender,

                        department,

                        salary,

                        joining_date,

                        performance_rating,

                        phone,

                        tenant_id

                    )

                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)

                """, records)

# =====================================================

# APPROVED READ-ONLY SELECT

# =====================================================

def select(sql, params=()):

    statement = sql.strip()

    if (

        not re.match(

            r"^SELECT\b",

            statement,

            re.I

        )

        or ";" in statement

    ):

        raise ValueError(

            "Only approved single SELECT "

            "statements are permitted."

        )

    with connect(readonly=True) as conn:

        return [

            dict(row)

            for row in conn.execute(

                statement,

                tuple(params)

            ).fetchall()

        ]

# =====================================================

# NEW: GENERAL EMPLOYEE COLUMN QUERY ENGINE

# =====================================================

def run_column_query(plan, user):

    """

    Executes an already validated query plan.

    Security:

    - Only approved employee columns

    - Parameterized values

    - Tenant isolation

    - Role-based row restrictions

    - No arbitrary SQL from the user

    - Maximum 100 returned records

    """

    import policy

    # Revalidate at execution time.

    plan = policy.validate_column_query(

        plan,

        user

    )

    def user_value(key):

        if isinstance(user, dict):

            return user.get(key)

        return user[key]

    role = user_value("role")

    tenant_id = user_value("tenant_id")

    if tenant_id is None:

        raise PermissionError(

            "No valid tenant is assigned."

        )

    allowed_columns = set(

        policy.allowed_columns(user)

    )

    with connect(readonly=True) as conn:

        actual_columns = {

            row["name"]

            for row in conn.execute(

                "PRAGMA table_info(employees)"

            )

        }

        columns = plan["columns"]

        if not columns:

            raise PermissionError(

                "No columns are available."

            )

        for column in columns:

            if (

                column not in allowed_columns

                or column not in actual_columns

            ):

                raise PermissionError(

                    "Unauthorized employee column."

                )

        where_parts = [

            '"tenant_id" = ?'

        ]

        parameters = [

            tenant_id

        ]

        # -----------------------------------------

        # ROLE-BASED ROW RESTRICTIONS

        # -----------------------------------------

        if role in ("Intern", "Employee"):

            employee_id = user_value("employee_id")

            if not employee_id:

                raise PermissionError(

                    "No employee is linked to your account."

                )

            where_parts.append(

                '"employee_id" = ?'

            )

            parameters.append(

                str(employee_id)

            )

        elif role == "Department Manager":

            department = user_value("department")

            if not department:

                raise PermissionError(

                    "No department is assigned to your account."

                )

            where_parts.append(

                '"department" = ?'

            )

            parameters.append(

                department

            )

        elif role == "Team Lead":

            employee_id = user_value("employee_id")

            if not employee_id:

                raise PermissionError(

                    "No team leader employee ID is assigned."

                )

            where_parts.append("""

                "employee_id" IN (

                    SELECT r.employee_id

                    FROM reporting AS r

                    WHERE r.manager_id = ?

                      AND r.tenant_id = ?

                )

            """)

            parameters.extend([

                str(employee_id),

                tenant_id

            ])

        elif role not in (

            "Super Admin",

            "HR Manager",

            "Finance Officer"

        ):

            raise PermissionError(

                "Your role cannot query employee records."

            )

        # -----------------------------------------

        # USER-REQUESTED FILTERS

        # -----------------------------------------

        operators = {

            "=",

            ">",

            "<",

            ">=",

            "<="

        }

        for item in plan["filters"]:

            column = item["column"]

            operator = item["operator"]

            value = item["value"]

            if (

                column not in allowed_columns

                or column not in actual_columns

            ):

                raise PermissionError(

                    f"Filtering by '{column}' is not allowed."

                )

            if operator not in operators:

                raise ValueError(

                    "Invalid comparison operator."

                )

            identifier = (

                '"' + column.replace('"', '""') + '"'

            )

            if column in policy.NUMERIC_FIELDS:

                where_parts.append(

                    f"CAST({identifier} AS REAL) "

                    f"{operator} ?"

                )

                parameters.append(

                    float(value)

                )

            elif column in policy.DATE_FIELDS:

                where_parts.append(

                    f"date({identifier}) {operator} date(?)"

                )

                parameters.append(

                    policy.normalize_date(value)

                )

            else:

                where_parts.append(

                    f"LOWER({identifier}) "

                    f"{operator} LOWER(?)"

                )

                parameters.append(

                    str(value)

                )

        where_sql = " AND ".join(

            where_parts

        )

        # -----------------------------------------

        # COUNT QUERIES

        # -----------------------------------------

        if plan["count"]:

            sql = (

                "SELECT COUNT(*) AS total_employees "

                "FROM employees WHERE "

                + where_sql

            )

            result = conn.execute(

                sql,

                parameters

            ).fetchone()

            return [{

                "total_employees": result[0]

            }]

        # -----------------------------------------

        # EMPLOYEE RECORD QUERIES

        # -----------------------------------------

        projection = ", ".join(

            '"' + column.replace('"', '""') + '"'

            for column in columns

        )

        sql = (

            f"SELECT {projection} "

            f"FROM employees "

            f"WHERE {where_sql} "

            f"ORDER BY name "

            f"LIMIT ?"

        )

        parameters.append(

            min(plan["limit"], policy.LIMIT)

        )

        return [

            dict(row)

            for row in conn.execute(

                sql,

                parameters

            ).fetchall()

        ]

# =====================================================

# DATABASE HEALTH

# =====================================================

def health():

    with connect(readonly=True) as conn:

        integrity = conn.execute(

            "PRAGMA integrity_check"

        ).fetchone()[0]

        count = conn.execute(

            "SELECT COUNT(*) FROM employees"

        ).fetchone()[0]

    return {

        "connected": True,

        "integrity": integrity,

        "employee_count": count

    }

# =====================================================

# BACKUP VALIDATION

# =====================================================

def _verify_file(path):

    with sqlite3.connect(

        f"file:{path}?mode=ro",

        uri=True

    ) as conn:

        if conn.execute(

            "PRAGMA integrity_check"

        ).fetchone()[0] != "ok":

            raise ValueError(

                "Backup integrity check failed."

            )

        names = {

            row[0]

            for row in conn.execute(

                "SELECT name FROM sqlite_master "

                "WHERE type='table'"

            )

        }

        if not {

            "employees",

            "app_users",

            "backup_history"

        } <= names:

            raise ValueError(

                "Backup schema is incomplete."

            )

# =====================================================

# BACKUP CREATION

# =====================================================

def backup(destination="local_and_cloud"):

    if destination not in (

        "local",

        "local_and_cloud"

    ):

        raise ValueError(

            "Invalid backup destination."

        )

    BACKUP_DIR.mkdir(

        parents=True,

        exist_ok=True

    )

    filename = (

        "datagate_"

        + datetime.now(

            timezone.utc

        ).strftime("%Y%m%d_%H%M%S_%f")

        + ".db"

    )

    target = BACKUP_DIR / filename

    with connect() as source:

        with sqlite3.connect(target) as destination_conn:

            source.backup(

                destination_conn

            )

    _verify_file(target)

    cloud = False

    if (

        CLOUD_DIR

        and destination == "local_and_cloud"

    ):

        try:

            CLOUD_DIR.mkdir(

                parents=True,

                exist_ok=True

            )

            shutil.copy2(

                target,

                CLOUD_DIR / filename

            )

            _verify_file(

                CLOUD_DIR / filename

            )

            cloud = True

        except OSError:

            cloud = False

    created = datetime.now(

        timezone.utc

    ).isoformat(

        timespec="seconds"

    )

    with connect() as conn:

        conn.execute("""

            INSERT INTO backup_history

            VALUES (?, ?, ?, ?)

        """, (

            filename,

            created,

            "ok",

            int(cloud)

        ))

    return {

        "filename": filename,

        "created_at": created,

        "integrity": "ok",

        "cloud_copied": cloud

    }

# =====================================================

# BACKUP HISTORY

# =====================================================

def backup_history():

    with connect(readonly=True) as conn:

        return [

            dict(row)

            for row in conn.execute("""

                SELECT *

                FROM backup_history

                ORDER BY created_at DESC

                LIMIT 100

            """)

        ]

# =====================================================

# RESTORE BACKUP

# =====================================================

def restore(filename):

    if not re.fullmatch(

        r"datagate_\d{8}_\d{6}_\d{6}**\.**&#x64;b",

        filename

    ):

        raise ValueError(

            "Invalid backup filename."

        )

    target = BACKUP_DIR / filename

    if not target.is_file():

        raise ValueError(

            "Backup not found."

        )

    _verify_file(target)

    safety = backup()

    with sqlite3.connect(target) as source:

        with connect() as destination:

            source.backup(destination)

    return {

        "restored": filename,

        "safety_backup": safety["filename"]

    }

# =====================================================

# USER MANAGEMENT

# =====================================================

def get_users():

    with connect(readonly=True) as conn:

        return [

            dict(row)

            for row in conn.execute("""

                SELECT

                    username,

                    display,

                    role,

                    employee_id,

                    department,

                    tenant_id,

                    active

                FROM app_users

                ORDER BY username

            """)

        ]

def get_user(username):

    with connect(readonly=True) as conn:

        row = conn.execute(

            "SELECT * FROM app_users "

            "WHERE username=?",

            (username,)

        ).fetchone()

        return dict(row) if row else None

def save_user(

    username,

    password_hash,

    display,

    role,

    employee_id,

    department,

    active=True

):

    with connect() as conn:

        conn.execute("""

            INSERT INTO app_users (

                username,

                password_hash,

                display,

                role,

                employee_id,

                department,

                active

            )

            VALUES (?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(username) DO UPDATE SET

                password_hash=excluded.password_hash,

                display=excluded.display,

                role=excluded.role,

                employee_id=excluded.employee_id,

                department=excluded.department,

                active=excluded.active

        """, (

            username,

            password_hash,

            display,

            role,

            employee_id,

            department,

            int(active)

        ))

def set_role(username, role, active):

    with connect() as conn:

        cursor = conn.execute("""

            UPDATE app_users

            SET role=?, active=?

            WHERE username=?

        """, (

            role,

            int(active),

            username

        ))

        return cursor.rowcount > 0

# =====================================================

# INITIALIZE DATABASE

# =====================================================

initialize_database()
