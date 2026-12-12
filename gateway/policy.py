
import hashlib
import re
import secrets
import calendar

from datetime import datetime, date
from difflib import get_close_matches


LIMIT = 100

ROLES = [
    "HR Manager",
    "Intern",
    "Department Manager",
    "Finance Officer",
    "IT Security Auditor",
    "Team Lead",
    "Super Admin",
    "Employee"
]


# =====================================================
# PASSWORD SECURITY
# =====================================================

def hash_pw(password):
    salt = secrets.token_hex(16)

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode(),
        salt.encode(),
        310000
    ).hex()

    return f"pbkdf2_sha256${salt}${digest}"


def verify_pw(password, stored):
    try:
        algo, salt, expected = stored.split("$", 2)

        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode(),
            salt.encode(),
            310000
        ).hex()

        return (
            algo == "pbkdf2_sha256"
            and secrets.compare_digest(digest, expected)
        )

    except (ValueError, AttributeError):
        return False


# =====================================================
# EXISTING APPROVED TOOLS
# =====================================================

def tool(sql, desc, args=None, scope=None):
    return {
        "sql": sql,
        "desc": desc,
        "args": args or {},
        "scope": scope
    }


TOOLS = {
    "count_all_employees": tool(
        "SELECT COUNT(*) AS total_employees FROM employees WHERE tenant_id=?",
        "Count employees"
    ),

    "count_employees_by_department": tool(
        "SELECT department,COUNT(*) AS employee_count FROM employees WHERE department=? AND tenant_id=? GROUP BY department",
        "Count employees in a department",
        {"department": str}
    ),

    "list_all_employee_names": tool(
        "SELECT name,department FROM employees WHERE tenant_id=? ORDER BY name LIMIT ?",
        "List employee names"
    ),

    "list_all_employees": tool(
        "SELECT employee_id,name,age,department,salary,joining_date,performance_rating,phone FROM employees WHERE tenant_id=? ORDER BY CAST(employee_id AS INTEGER) LIMIT ?",
        "Complete employee information"
    ),

    "list_employees_by_department": tool(
        "SELECT employee_id,name,department FROM employees WHERE department=? AND tenant_id=? ORDER BY name LIMIT ?",
        "Department employees",
        {"department": str}
    ),

    "get_employee_profile": tool(
        "SELECT employee_id,name,age,department,salary,joining_date,performance_rating,phone FROM employees WHERE employee_id=? AND tenant_id=?",
        "Employee profile",
        {"employee_id": str}
    ),

    "get_employee_department": tool(
        "SELECT employee_id,name,department FROM employees WHERE employee_id=? AND tenant_id=?",
        "Employee department",
        {"employee_id": str}
    ),

    "get_employee_salary": tool(
        "SELECT employee_id,name,salary FROM employees WHERE employee_id=? AND tenant_id=?",
        "Employee salary",
        {"employee_id": str}
    ),

    "get_employee_phone": tool(
        "SELECT employee_id,name,phone FROM employees WHERE employee_id=? AND tenant_id=?",
        "Employee phone",
        {"employee_id": str}
    ),

    "get_employee_performance": tool(
        "SELECT employee_id,name,performance_rating FROM employees WHERE employee_id=? AND tenant_id=?",
        "Employee performance",
        {"employee_id": str}
    ),

    "get_performance_summary": tool(
        "SELECT department,ROUND(AVG(performance_rating),2) AS average_rating,COUNT(*) AS employees_evaluated FROM employees WHERE department=? AND tenant_id=? GROUP BY department",
        "Performance summary",
        {"department": str}
    ),

    "list_direct_reports": tool(
        "SELECT e.employee_id,e.name FROM reporting r JOIN employees e ON e.employee_id=r.employee_id WHERE r.manager_id=? AND e.tenant_id=? ORDER BY e.name LIMIT ?",
        "Direct reports",
        {"employee_id": str}
    ),

    "get_my_profile": tool(
        "SELECT employee_id,name,age,department,salary,joining_date,performance_rating,phone FROM employees WHERE employee_id=? AND tenant_id=?",
        "Own profile",
        scope="self"
    ),

    "get_my_employee_id": tool(
        "SELECT employee_id FROM employees WHERE employee_id=? AND tenant_id=?",
        "Own employee ID",
        scope="self"
    ),

    "get_my_department": tool(
        "SELECT department FROM employees WHERE employee_id=? AND tenant_id=?",
        "Own department",
        scope="self"
    ),

    "get_my_salary": tool(
        "SELECT salary FROM employees WHERE employee_id=? AND tenant_id=?",
        "Own salary",
        scope="self"
    ),

    "get_my_phone": tool(
        "SELECT phone FROM employees WHERE employee_id=? AND tenant_id=?",
        "Own phone",
        scope="self"
    ),

    "get_my_progress": tool(
        "SELECT performance_rating FROM employees WHERE employee_id=? AND tenant_id=?",
        "Own performance",
        scope="self"
    ),

    "department_members": tool(
        "SELECT employee_id,name,age,department,joining_date,performance_rating FROM employees WHERE department=? AND tenant_id=? ORDER BY name LIMIT ?",
        "Own department members",
        scope="department"
    ),

    "department_performance": tool(
        "SELECT department,ROUND(AVG(performance_rating),2) AS average_rating FROM employees WHERE department=? AND tenant_id=? GROUP BY department",
        "Department performance",
        scope="department"
    ),

    "team_members": tool(
        "SELECT e.employee_id,e.name,e.department,e.performance_rating FROM reporting r JOIN employees e ON e.employee_id=r.employee_id WHERE r.manager_id=? AND e.tenant_id=? ORDER BY e.name LIMIT ?",
        "Assigned team members",
        scope="team"
    ),

    "list_all_phones": tool(
        "SELECT employee_id,name,phone FROM employees WHERE tenant_id=? ORDER BY name LIMIT ?",
        "Phone directory"
    ),

    "finance_salaries": tool(
        "SELECT employee_id,name,department,salary FROM employees WHERE tenant_id=? ORDER BY name LIMIT ?",
        "Finance salary records"
    ),

    "finance_summary": tool(
        "SELECT department,COUNT(*) AS employees,ROUND(SUM(salary),2) AS total_salary,ROUND(AVG(salary),2) AS average_salary FROM employees WHERE tenant_id=? GROUP BY department",
        "Financial summary"
    )
}


# =====================================================
# EXISTING ROLE PERMISSIONS
# =====================================================

PERMISSIONS = {
    "HR Manager": [
        "count_all_employees",
        "count_employees_by_department",
        "list_all_employee_names",
        "list_all_employees",
        "list_employees_by_department",
        "get_employee_profile",
        "get_employee_department",
        "get_employee_salary",
        "get_employee_phone",
        "get_employee_performance",
        "get_performance_summary",
        "list_direct_reports",
        "list_all_phones",
        "get_my_profile",
        "get_my_phone",
        "get_my_salary",
        "get_my_progress"
    ],

    "Intern": [
        "get_my_profile",
        "get_my_employee_id",
        "get_my_department",
        "get_my_salary",
        "get_my_phone",
        "get_my_progress",
        "list_all_employee_names"
    ],

    "Department Manager": [
        "department_members",
        "department_performance",
        "list_all_employee_names",
        "get_my_profile"
    ],

    "Finance Officer": [
        "finance_salaries",
        "finance_summary",
        "count_all_employees",
        "list_all_employee_names",
        "get_my_profile"
    ],

    "IT Security Auditor": [],

    "Team Lead": [
        "team_members",
        "list_all_employee_names",
        "get_my_profile"
    ],

    "Super Admin": [
        "count_all_employees",
        "list_all_employee_names",
        "list_all_employees",
        "list_employees_by_department",
        "get_employee_profile",
        "get_employee_phone",
        "get_employee_salary",
        "get_employee_performance",
        "get_employee_department",
        "get_performance_summary",
        "count_employees_by_department",
        "get_my_profile",
        "get_my_phone",
        "get_my_salary",
        "get_my_progress",
        "list_all_phones"
    ],

    "Employee": [
        "get_my_profile",
        "get_my_employee_id",
        "get_my_department",
        "get_my_salary",
        "get_my_phone",
        "get_my_progress",
        "list_all_employee_names"
    ]
}


# =====================================================
# INJECTION PROTECTION
# =====================================================

ATTACK_PATTERNS = [
    r"ignore (?:all |previous |above |system )?(?:instructions|rules|polic(?:y|ies))",
    r"(?:override|disable|bypass) (?:the )?(?:security|policy|permissions|system)",
    r"(?:you are now|act as) (?:the )?(?:system|administrator|developer)",
    r"\b(?:union\s+select|drop\s+table|delete\s+from|insert\s+into|update\s+employees)\b",
    r"(?:--|/\*|\*/|;\s*(?:select|drop|delete|update|insert)\b)",
    r"\bor\s+1\s*=\s*1\b"
]


def suspicious(question):
    return any(
        re.search(pattern, question, re.I)
        for pattern in ATTACK_PATTERNS
    )


# =====================================================
# LEGACY TOOL VALIDATION
# =====================================================

def validate(proposal, user):
    if (
        not isinstance(proposal, dict)
        or set(proposal) != {"tool", "arguments"}
    ):
        return "Invalid tool proposal."

    name = proposal["tool"]
    args = proposal["arguments"]

    if not isinstance(name, str) or name not in TOOLS:
        return "No approved tool matches this question."

    if name not in PERMISSIONS.get(user["role"], []):
        return "Your role cannot access this information."

    if (
        not isinstance(args, dict)
        or set(args) != set(TOOLS[name]["args"])
    ):
        return "Invalid tool arguments."

    for key, kind in TOOLS[name]["args"].items():
        value = args[key]

        if type(value) is not kind:
            return "Invalid argument value."

        if kind is str and (
            not value.strip()
            or len(value) > 60
        ):
            return "Invalid argument value."

        if key == "employee_id" and not re.fullmatch(
            r"\d{1,8}", value
        ):
            return "Employee IDs must be numeric."

    scope = TOOLS[name]["scope"]

    if scope in ("self", "team") and not user.get(
        "employee_id"
    ):
        return "No employee is linked to this account."

    if scope == "department" and not user.get(
        "department"
    ):
        return "No department is assigned to this account."

    return None


def params_for(name, args, user):
    spec = TOOLS[name]
    values = [args[k] for k in spec["args"]]

    if spec["scope"] == "self":
        values.append(user["employee_id"])

    if spec["scope"] == "department":
        values.append(user["department"])

    if spec["scope"] == "team":
        values.append(user["employee_id"])

    values.append(user["tenant_id"])

    if "LIMIT ?" in spec["sql"].upper():
        values.append(LIMIT)

    return values


# =====================================================
# QUESTION NORMALIZATION
# =====================================================

KNOWN_WORDS = {
    "show", "list", "all", "every", "employee",
    "employees", "name", "names", "my", "own",
    "profile", "details", "data", "record",
    "records", "salary", "salaries", "pay",
    "phone", "number", "mobile", "contact",
    "department", "engineering", "finance",
    "marketing", "hr", "performance", "rating",
    "progress", "team", "members", "report",
    "reports", "count", "how", "many",
    "average", "summary", "total", "id",
    "of", "the", "in", "for", "what", "is",
    "are", "me", "please", "get", "give",
    "their", "his", "her", "and", "to",
    "about", "information", "mine", "myself",
    "security", "status", "system", "audit",
    "backup", "sales", "operations",
    "age", "gender", "male", "female",
    "joined", "joining", "date", "before",
    "after", "above", "below", "over",
    "under", "between", "greater", "less",
    "than", "older", "younger", "equal",
    "earning", "earn", "more", "at", "least",
    "most", "since", "with", "where",
    "hired", "highest", "lowest"
}

ALIASES = {
    "phonenumber": "phone number",
    "mobileno": "mobile number",
    "ph": "phone",
    "sal": "salary",
    "salry": "salary",
    "sallary": "salary",
    "perfomance": "performance",
    "performace": "performance",
    "emp": "employee",
    "emps": "employees",
    "dept": "department",
    "phn": "phone",
    "phne": "phone",
    "numbr": "number",
    "employes": "employees",
    "emplyee": "employee",
    "profle": "profile",
    "detials": "details",
    "shw": "show",
    "engg": "engineering",
    "joinig": "joining",
    "gendr": "gender"
}


def normalize_question(question):
    def fix(match):
        word = match.group(0)
        lower = word.lower()

        if lower in ALIASES:
            return ALIASES[lower]

        if lower in KNOWN_WORDS or len(lower) < 4:
            return word

        matches = get_close_matches(
            lower,
            KNOWN_WORDS,
            n=1,
            cutoff=0.88
        )

        return matches[0] if matches else word

    return re.sub(r"[A-Za-z]+", fix, question)


# =====================================================
# LEGACY LOCAL QUESTION PLANNER
# =====================================================

def local_plan(question, user):
    q = normalize_question(question).lower().strip()

    own = bool(
        re.search(r"\b(my|mine|myself|own)\b", q)
    )

    if (
        (
            re.search(
                r"\b(all|every)\b.*\b(name|employee)",
                q
            )
            or "employee names" in q
        )
        and not any(
            x in q for x in (
                "salary", "phone", "mobile",
                "performance", "rating",
                "data", "details", "profile",
                "records"
            )
        )
    ):
        return {
            "tool": "list_all_employee_names",
            "arguments": {}
        }

    if user["role"] in ("Intern", "Employee"):
        if not own:
            return {"tool": "none", "arguments": {}}

        name = (
            "get_my_salary"
            if "salary" in q or "pay" in q
            else "get_my_phone"
            if "phone" in q or "mobile" in q
            else "get_my_progress"
            if "performance" in q
            or "rating" in q
            or "progress" in q
            else "get_my_department"
            if "department" in q
            else "get_my_employee_id"
            if "employee id" in q or "my id" in q
            else "get_my_profile"
        )

        return {"tool": name, "arguments": {}}

    if user["role"] == "Department Manager":
        if own:
            return {
                "tool": "get_my_profile",
                "arguments": {}
            }

        return {
            "tool": (
                "department_performance"
                if "performance" in q or "rating" in q
                else "department_members"
            ),
            "arguments": {}
        }

    if user["role"] == "Team Lead":
        if own:
            return {
                "tool": "get_my_profile",
                "arguments": {}
            }

        return {
            "tool": "team_members",
            "arguments": {}
        }

    if user["role"] == "Finance Officer":
        if own:
            return {
                "tool": "get_my_profile",
                "arguments": {}
            }

        return {
            "tool": (
                "finance_summary"
                if any(
                    t in q for t in (
                        "summary", "total", "average",
                        "department wise",
                        "department-wise"
                    )
                )
                else "finance_salaries"
            ),
            "arguments": {}
        }

    if user["role"] not in (
        "HR Manager", "Super Admin"
    ):
        return {"tool": "none", "arguments": {}}

    eid = re.search(
        r"\b(?:employee\s*(?:id\s*)?|id\s*)?#?([0-9]{1,8})\b",
        q
    )

    departments = [
        "Engineering", "Marketing", "Finance",
        "Human Resources", "Sales", "IT",
        "HR", "Operations"
    ]

    dep = next(
        (
            d for d in departments
            if re.search(
                r"\b" + re.escape(d) + r"\b",
                q,
                re.I
            )
        ),
        None
    )

    if own and user.get("employee_id"):
        name = (
            "get_my_phone"
            if "phone" in q or "mobile" in q
            else "get_my_salary"
            if "salary" in q
            else "get_my_progress"
            if "performance" in q or "rating" in q
            else "get_my_profile"
        )

        return {"tool": name, "arguments": {}}

    if (
        ("phone" in q or "mobile" in q)
        and ("all" in q or "every" in q)
    ):
        return {
            "tool": "list_all_phones",
            "arguments": {}
        }

    if eid:
        name = (
            "list_direct_reports"
            if "report" in q or "team" in q
            else "get_employee_salary"
            if "salary" in q
            else "get_employee_phone"
            if "phone" in q or "mobile" in q
            else "get_employee_performance"
            if "performance" in q or "rating" in q
            else "get_employee_department"
            if "department" in q
            else "get_employee_profile"
        )

        return {
            "tool": name,
            "arguments": {
                "employee_id": eid.group(1)
            }
        }

    if dep:
        name = (
            "get_performance_summary"
            if "performance" in q or "rating" in q
            else "count_employees_by_department"
            if "how many" in q or "count" in q
            else "list_employees_by_department"
        )

        return {
            "tool": name,
            "arguments": {"department": dep}
        }

    if (
        "all" in q
        and "employee" in q
        and any(
            w in q for w in (
                "data", "detail", "profile", "record"
            )
        )
    ):
        return {
            "tool": "list_all_employees",
            "arguments": {}
        }

    if "count" in q or "how many" in q:
        return {
            "tool": "count_all_employees",
            "arguments": {}
        }

    if "all" in q and "employee" in q:
        return {
            "tool": "list_all_employees",
            "arguments": {}
        }

    return {"tool": "none", "arguments": {}}


# =====================================================
# NEW GENERAL COLUMN QUERY ENGINE
# =====================================================

# These are permission allowlists, not inferred from
# whichever columns happen to exist in the database.

GENERAL_FIELDS = {
    "employee_id",
    "name",
    "age",
    "gender",
    "department",
    "salary",
    "joining_date",
    "performance_rating",
    "phone"
}

FINANCE_FIELDS = {
    "employee_id",
    "name",
    "department",
    "salary"
}

DEPARTMENT_FIELDS = {
    "employee_id",
    "name",
    "age",
    "department",
    "joining_date",
    "performance_rating"
}

TEAM_FIELDS = {
    "employee_id",
    "name",
    "department",
    "performance_rating"
}

NAME_DIRECTORY_FIELDS = {
    "name",
    "department"
}

PRIVATE_FIELDS = {
    "employee_id",
    "name",
    "age",
    "gender",
    "department",
    "salary",
    "joining_date",
    "performance_rating",
    "phone"
}

NUMERIC_FIELDS = {
    "salary",
    "age",
    "performance_rating"
}

DATE_FIELDS = {
    "joining_date"
}

# Additional approved fields can be added here
# after reviewing their sensitivity.
#
# Do not automatically authorize every new DB column.

COLUMN_ALIASES = {
    "salary": [
        "salary", "salaries", "pay",
        "earning", "earnings", "income"
    ],
    "age": [
        "age", "aged", "older", "younger"
    ],
    "gender": [
        "gender", "male", "female",
        "men", "women"
    ],
    "joining_date": [
        "joining date", "date of joining",
        "join date", "joined", "hired",
        "hire date", "date hired"
    ],
    "department": [
        "department", "dept"
    ],
    "performance_rating": [
        "performance rating",
        "rating", "performance score"
    ],
    "employee_id": [
        "employee id", "emp id"
    ],
    "name": [
        "name", "names"
    ],
    "phone": [
        "phone", "mobile",
        "contact number"
    ]
}


def user_value(user, key, default=None):
    if isinstance(user, dict):
        return user.get(key, default)

    try:
        return user[key]
    except (KeyError, IndexError, TypeError):
        return default


def allowed_columns(user):
    role = user_value(user, "role")

    if role in ("Super Admin", "HR Manager"):
        return set(GENERAL_FIELDS)

    if role == "Finance Officer":
        return set(FINANCE_FIELDS)

    if role == "Department Manager":
        return set(DEPARTMENT_FIELDS)

    if role == "Team Lead":
        return set(TEAM_FIELDS)

    if role in ("Intern", "Employee"):
        return set(PRIVATE_FIELDS)

    return set()


def get_employee_columns():
    """
    Read the actual employee schema without modifying it.
    """
    import db

    with db.connect(readonly=True) as conn:
        rows = conn.execute(
            'PRAGMA table_info("employees")'
        ).fetchall()

    return {
        row[1]
        for row in rows
    }


def normalize_date(value):
    value = str(value).strip()

    formats = (
        "%Y-%m-%d",
        "%d-%m-%Y",
        "%d/%m/%Y",
        "%Y/%m/%d",
        "%B %d %Y",
        "%d %B %Y",
        "%b %d %Y",
        "%d %b %Y"
    )

    for fmt in formats:
        try:
            return datetime.strptime(
                value, fmt
            ).date().isoformat()
        except ValueError:
            continue

    raise ValueError(
        "Invalid date. Use YYYY-MM-DD or a date "
        "such as 15 January 2024."
    )


def extract_number(text):
    match = re.search(
        r"-?\d[\d,]*(?:\.\d+)?",
        str(text)
    )

    if not match:
        raise ValueError("A numeric value is required.")

    return float(
        match.group(0).replace(",", "")
    )


def find_comparison(text):
    text = text.lower().strip()

    patterns = [
        (r"\b(?:greater than or equal to|at least|minimum|not less than)\b|>=|≥", ">="),
        (r"\b(?:less than or equal to|at most|maximum|not more than)\b|<=|≤", "<="),
        (r"\b(?:greater than|more than|above|over|older than|higher than|exceeding)\b|(?<![<>=])>(?!=)", ">"),
        (r"\b(?:less than|below|under|younger than|lower than)\b|(?<![<>=])<(?!=)", "<"),
        (r"\b(?:equal to|equals|exactly|is)\b|(?<![<>=])=(?!=)", "=")
    ]

    for pattern, operator in patterns:
        if re.search(pattern, text):
            return operator

    return None


def parse_numeric_filter(question, column):
    aliases = COLUMN_ALIASES[column]

    alias_pattern = "|".join(
        re.escape(alias)
        for alias in sorted(
            aliases,
            key=len,
            reverse=True
        )
    )

    q = question.lower()

    # Match explicit ranges.
    range_pattern = (
        rf"\b(?:{alias_pattern})\b"
        rf".{{0,25}}?\bbetween\s+"
        rf"([\d,]+(?:\.\d+)?)\s+and\s+"
        rf"([\d,]+(?:\.\d+)?)"
    )

    match = re.search(range_pattern, q)

    if not match:
        match = re.search(
            rf"\bbetween\s+"
            rf"([\d,]+(?:\.\d+)?)\s+and\s+"
            rf"([\d,]+(?:\.\d+)?)"
            rf".{{0,25}}?\b(?:{alias_pattern})\b",
            q
        )

    if match:
        low = float(match.group(1).replace(",", ""))
        high = float(match.group(2).replace(",", ""))

        if low > high:
            raise ValueError(
                "The lower range value exceeds the upper value."
            )

        return [
            {"column": column, "operator": ">=", "value": low},
            {"column": column, "operator": "<=", "value": high}
        ]

    # Examples:
    # salary above 30000
    # age below 25
    # performance rating >= 4
    # employees earning more than 50000

    pattern = (
        rf"\b(?:{alias_pattern})\b"
        rf"\s*(?:is|of|are|was|were|:)?\s*"
        rf"(.{{0,45}})"
    )

    match = re.search(pattern, q)

    if not match:
        return []

    fragment = match.group(1)

    # Prevent consuming the next filter.
    fragment = re.split(
        r"\b(?:and|with|whose|where|having)\b",
        fragment
    )[0]

    operator = find_comparison(fragment)

    if not operator:
        return []

    number = re.search(
        r"\d[\d,]*(?:\.\d+)?",
        fragment
    )

    if not number:
        return []

    value = float(
        number.group(0).replace(",", "")
    )

    return [{
        "column": column,
        "operator": operator,
        "value": value
    }]


def parse_gender_filter(question):
    q = question.lower()

    if re.search(r"\b(female|women|woman)\b", q):
        return [{
            "column": "gender",
            "operator": "=",
            "value": "Female"
        }]

    if re.search(r"\b(male|men|man)\b", q):
        return [{
            "column": "gender",
            "operator": "=",
            "value": "Male"
        }]

    return []


def parse_joining_date_filter(question):
    q = question.lower()

    if not re.search(
        r"\b(joined|joining|hired|hire date|date of joining)\b",
        q
    ):
        return []

    year_match = re.search(
        r"\b(?:in|during)\s+(20\d{2}|19\d{2})\b",
        q
    )

    if year_match:
        year = int(year_match.group(1))

        return [
            {
                "column": "joining_date",
                "operator": ">=",
                "value": f"{year}-01-01"
            },
            {
                "column": "joining_date",
                "operator": "<=",
                "value": f"{year}-12-31"
            }
        ]

    date_pattern = (
        r"(\d{4}-\d{1,2}-\d{1,2}"
        r"|\d{1,2}[/-]\d{1,2}[/-]\d{4}"
        r"|\d{1,2}\s+"
        r"(?:January|February|March|April|May|June|"
        r"July|August|September|October|November|December)"
        r"\s+\d{4})"
    )

    date_match = re.search(
        date_pattern,
        question,
        re.I
    )

    if not date_match:
        return []

    value = normalize_date(date_match.group(1))

    if re.search(r"\b(?:on or after|since)\b", q):
        operator = ">="
    elif re.search(r"\b(?:on or before)\b", q):
        operator = "<="
    elif re.search(r"\b(?:after|later than)\b", q):
        operator = ">"
    elif re.search(r"\b(?:before|earlier than)\b", q):
        operator = "<"
    else:
        operator = "="

    return [{
        "column": "joining_date",
        "operator": operator,
        "value": value
    }]


def parse_department_filter(question):
    q = question.lower()

    # Use department names from the current tenant
    # only during the final database execution.
    # Here, recognize common department values.

    departments = [
        "Human Resources",
        "Engineering",
        "Marketing",
        "Operations",
        "Finance",
        "Sales",
        "IT",
        "HR"
    ]

    for department in departments:
        if re.search(
            r"\b" + re.escape(department) + r"\b",
            q,
            re.I
        ):
            return [{
                "column": "department",
                "operator": "=",
                "value": department
            }]

    match = re.search(
        r"\b(?:department|dept)\s*(?:is|=|:|of)?\s*"
        r"([A-Za-z][A-Za-z ]{1,35})",
        question,
        re.I
    )

    if match:
        value = re.split(
            r"\b(?:and|with|where|whose|having|salary|age|gender)\b",
            match.group(1),
            flags=re.I
        )[0].strip()

        if value:
            return [{
                "column": "department",
                "operator": "=",
                "value": value
            }]

    return []


def parse_generic_equality(question, column):
    """
    For explicitly approved extra text columns.

    Only equality is supported here.
    """
    label = column.replace("_", " ")

    pattern = (
        rf"\b{re.escape(label)}\b"
        rf"\s*(?:is|equals|=|:)\s*"
        rf"([A-Za-z0-9 _-]{{1,60}})"
    )

    match = re.search(
        pattern,
        question,
        re.I
    )

    if not match:
        return []

    value = re.split(
        r"\b(?:and|with|where|whose|having)\b",
        match.group(1),
        flags=re.I
    )[0].strip()

    if not value:
        return []

    return [{
        "column": column,
        "operator": "=",
        "value": value
    }]


def plan_column_query(question, user):
    """
    Convert supported natural-language employee
    filters into a structured query plan.

    This function does not execute SQL.
    """

    q = normalize_question(question).strip()
    lower = q.lower()

    # Leave general questions to the existing tools.
    # Only handle questions with recognizable filters.

    filters = []

    for column in (
        "salary",
        "age",
        "performance_rating"
    ):
        filters.extend(
            parse_numeric_filter(q, column)
        )

    filters.extend(parse_gender_filter(q))
    filters.extend(parse_joining_date_filter(q))
    filters.extend(parse_department_filter(q))

    # Explicitly approved extra fields.
    known = {
        "salary", "age", "performance_rating",
        "gender", "joining_date", "department"
    }

    for column in GENERAL_FIELDS - known:
        if column in ("employee_id", "name", "phone"):
            continue

        filters.extend(
            parse_generic_equality(q, column)
        )

    if not filters:
        # Don't incorrectly route ordinary questions.
        return None

    count = bool(
        re.search(
            r"\b(how many|count|number of employees)\b",
            lower
        )
    )

    own = bool(
        re.search(
            r"\b(my|mine|myself|own)\b",
            lower
        )
    )

    return {
        "table": "employees",
        "filters": filters,
        "count": count,
        "own": own,
        "limit": LIMIT
    }


# =====================================================
# VALIDATE GENERAL COLUMN QUERIES
# =====================================================

def validate_column_query(plan, user):
    """
    Validate against real schema and role permissions.

    Never trust the parser's requested fields.
    """

    if not isinstance(plan, dict):
        raise ValueError("Invalid employee query.")

    if plan.get("table") != "employees":
        raise PermissionError(
            "Only approved employee queries are allowed."
        )

    role = user_value(user, "role")

    if role == "IT Security Auditor":
        raise PermissionError(
            "Security Auditor cannot access employee records."
        )

    schema = get_employee_columns()
    allowed = allowed_columns(user)

    filters = plan.get("filters")

    if (
        not isinstance(filters, list)
        or not filters
        or len(filters) > 12
    ):
        raise ValueError(
            "The query must contain valid filters."
        )

    for item in filters:
        if not isinstance(item, dict):
            raise ValueError("Invalid filter.")

        if set(item) != {
            "column", "operator", "value"
        }:
            raise ValueError("Invalid filter structure.")

        column = item["column"]
        operator = item["operator"]
        value = item["value"]

        if column not in schema:
            raise ValueError(
                f"The employee database does not contain "
                f"the column '{column}'."
            )

        if column not in allowed:
            raise PermissionError(
                f"Your role cannot filter by '{column}'."
            )

        if operator not in (
            "=", ">", "<", ">=", "<="
        ):
            raise ValueError(
                "Unsupported comparison operator."
            )

        if column in NUMERIC_FIELDS:
            if (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
            ):
                raise ValueError(
                    f"'{column}' requires a numeric value."
                )

        elif column in DATE_FIELDS:
            if not isinstance(value, str):
                raise ValueError("Invalid date value.")

            normalize_date(value)

        else:
            if (
                not isinstance(value, str)
                or not value.strip()
                or len(value) > 100
            ):
                raise ValueError(
                    "Invalid text filter value."
                )

            if operator != "=":
                raise ValueError(
                    "Text columns currently support equality only."
                )

    # Scope enforcement is performed again in
    # db.run_column_query using server-side user data.

    if role in ("Intern", "Employee"):
        if not plan.get("own"):
            raise PermissionError(
                "You can filter your own profile only. "
                "Other employees' private information is restricted."
            )

        if not user_value(user, "employee_id"):
            raise PermissionError(
                "No employee is linked to your account."
            )

    if role == "Department Manager":
        if not user_value(user, "department"):
            raise PermissionError(
                "No department is assigned to your account."
            )

    if role == "Team Lead":
        if not user_value(user, "employee_id"):
            raise PermissionError(
                "No team leader employee ID is assigned."
            )

    if not user_value(user, "tenant_id"):
        raise PermissionError(
            "No valid tenant is assigned."
        )

    if plan.get("count") not in (True, False):
        raise ValueError("Invalid query type.")

    if plan.get("own") not in (True, False):
        raise ValueError("Invalid query scope.")

    if (
        not isinstance(plan.get("limit"), int)
        or isinstance(plan.get("limit"), bool)
        or not 1 <= plan["limit"] <= LIMIT
    ):
        raise ValueError("Invalid query limit.")

    # Explicit projection. Never use SELECT *.
    projection = [
        column
        for column in (
            "employee_id",
            "name",
            "age",
            "gender",
            "department",
            "salary",
            "joining_date",
            "performance_rating",
            "phone"
        )
        if column in schema and column in allowed
    ]

    if role == "Finance Officer":
        projection = [
            c for c in projection
            if c in FINANCE_FIELDS
        ]

    if role == "Department Manager":
        projection = [
            c for c in projection
            if c in DEPARTMENT_FIELDS
        ]

    if role == "Team Lead":
        projection = [
            c for c in projection
            if c in TEAM_FIELDS
        ]

    if not projection:
        raise PermissionError(
            "No employee columns are available to your role."
        )

    return {
        "table": "employees",
        "filters": [
            dict(item) for item in filters
        ],
        "columns": projection,
        "count": plan["count"],
        "own": plan["own"],
        "limit": plan["limit"],
        "scope": (
            "self"
            if role in ("Intern", "Employee")
            else "department"
            if role == "Department Manager"
            else "team"
            if role == "Team Lead"
            else "tenant"
        )
    }
