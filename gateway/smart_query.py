

import re

from datetime import datetime



import db





# =====================================================

# DATAGATE - FLEXIBLE EMPLOYEE QUERY HANDLER

# =====================================================



NUMERIC = {"age", "salary", "performance_rating"}

DATES = {"joining_date"}



COLUMNS = {

    "employee_id",

    "name",

    "age",

    "gender",

    "department",

    "salary",

    "joining_date",

    "performance_rating",

    "phone",

}



ALIASES = {

    "salary": r"salary|salaries|salry|sallary|pay|earning|earnings|income|wages?",

    "age": r"age|aged|years? old",

    "performance_rating": r"performance(?: rating| score)?|rating|score|progress",

    "joining_date": r"joining date|date of joining|joined|joining|join|hired|hiring|hire date|started|start date",

    "gender": r"gender|sex",

    "department": r"department|dept",

    "employee_id": r"employee id|emp id|staff id",

    "name": r"name|named",

    "phone": r"phone(?: number)?|mobile(?: number)?|contact number",

}



ALLOWED = {

    "Super Admin": COLUMNS,

    "HR Manager": COLUMNS,

    "Finance Officer": {

        "employee_id", "name", "department", "salary"

    },

    "Department Manager": {

        "employee_id", "name", "age", "department",

        "joining_date", "performance_rating"

    },

    "Team Lead": {

        "employee_id", "name", "department",

        "performance_rating"

    },

    "Intern": COLUMNS,

    "Employee": COLUMNS,

    "IT Security Auditor": set(),

}



NUMBER = r"\d[\d,]*(?:\.\d+)?"



DATE = (

    r"(?:\d{4}-\d{1,2}-\d{1,2}|"

    r"\d{1,2}[/-]\d{1,2}[/-]\d{4}|"

    r"\d{1,2}\s+[a-z]+\s+\d{4})"

)



OP = (

    r"(?:greater than or equal to|less than or equal to|"

    r"at least|at most|no more than|no less than|"

    r"more than|greater than|less than|above|below|"

    r"under|over|older than|younger than|"

    r"equal to|equals|exactly|is|>=|<=|>|<)"

)





class QueryError(ValueError):

    pass





# =====================================================

# NORMALIZE HUMAN QUESTIONS

# =====================================================



def normalize_question(question):

    q = question.lower().strip()



    corrections = {

        "employess": "employees",

        "employes": "employees",

        "emplyees": "employees",

        "emplyee": "employee",

        "emplyoyee": "employee",

        "salry": "salary",

        "sallary": "salary",

        "salaray": "salary",

        "departmnt": "department",

        "detials": "details",

        "profle": "profile",

        "perfomance": "performance",

        "shw": "show",

        "lst": "list",

    }



    for wrong, correct in corrections.items():

        q = re.sub(

            r"\b" + re.escape(wrong) + r"\b",

            correct,

            q

        )



    return re.sub(r"\s+", " ", q)





# =====================================================

# DATE CONVERSION

# =====================================================



def date_iso(value):

    for fmt in (

        "%Y-%m-%d",

        "%d-%m-%Y",

        "%d/%m/%Y",

        "%Y/%m/%d",

        "%d %B %Y",

        "%d %b %Y",

    ):

        try:

            return datetime.strptime(

                value.strip(), fmt

            ).date().isoformat()

        except ValueError:

            pass



    raise QueryError(

        "Invalid date. Try YYYY-MM-DD."

    )





# =====================================================

# COMPARISON OPERATORS

# =====================================================



def op_from(value):

    s = value.strip().lower()



    if any(x in s for x in (

        "at least",

        "no less",

        "greater than or equal",

        ">=",

    )):

        return ">="



    if any(x in s for x in (

        "at most",

        "no more",

        "less than or equal",

        "<=",

    )):

        return "<="



    if any(x in s for x in (

        "more than",

        "greater than",

        "above",

        "over",

        "older than",

        ">",

    )):

        return ">"



    if any(x in s for x in (

        "less than",

        "below",

        "under",

        "younger than",

        "<",

    )):

        return "<"



    return "="





# =====================================================

# PARSE FILTERS

# =====================================================



def parse(question):

    q = normalize_question(question)

    clauses = []



    def add(column, operator, value):

        clauses.append(

            (column, operator, value)

        )



    # -------------------------------

    # NUMERIC FILTERS

    # -------------------------------



    for column in NUMERIC:

        alias = ALIASES[column]



        between = re.search(

            rf"\b(?:{alias})\b\s*"

            rf"(?:is\s*)?"

            rf"(?:between|from)\s*"

            rf"({NUMBER})\s*"

            rf"(?:and|to)\s*"

            rf"({NUMBER})",

            q

        )



        if not between:

            between = re.search(

                rf"\b(?:between|from)\s*"

                rf"({NUMBER})\s*"

                rf"(?:and|to)\s*"

                rf"({NUMBER})\s*"

                rf"(?:for|in|of)?\s*"

                rf"(?:{alias})\b",

                q

            )



        if between:

            minimum = float(

                between.group(1).replace(",", "")

            )

            maximum = float(

                between.group(2).replace(",", "")

            )



            if minimum > maximum:

                raise QueryError(

                    "Minimum cannot exceed maximum."

                )



            add(column, ">=", minimum)

            add(column, "<=", maximum)

            continue



        match = re.search(

            rf"\b(?:{alias})\b\s*"

            rf"(?:(?:is|of|are|was|were|"

            rf"with|:|=)\s*)?"

            rf"((?:{OP})\s*)?"

            rf"({NUMBER})\b",

            q

        )



        if not match:

            match = re.search(

                rf"\b({OP})\s*"

                rf"({NUMBER})\s*"

                rf"(?:in|for|of)?\s*"

                rf"(?:{alias})\b",

                q

            )



        if match:

            operator = op_from(

                match.group(1) or ""

            )

            value = float(

                match.group(2).replace(",", "")

            )



            add(column, operator, value)

            continue



        if column == "age":

            match = re.search(

                rf"\b(older than|younger than)\s*"

                rf"({NUMBER})\b",

                q

            )



            if match:

                add(

                    column,

                    op_from(match.group(1)),

                    float(match.group(2).replace(",", ""))

                )



    # -------------------------------

    # JOINING DATE FILTERS

    # -------------------------------



    if re.search(

        rf"\b(?:{ALIASES['joining_date']})\b",

        q

    ):

        year_pattern = r"(?:19|20)\d{2}"

        value_pattern = rf"(?:{DATE}|{year_pattern})"



        tail = re.split(

            rf"\b(?:{ALIASES['joining_date']})\b",

            q,

            maxsplit=1

        )[-1]



        between = re.search(

            rf"\b(?:between|from)\s+"

            rf"({value_pattern})\s+"

            rf"(?:and|to)\s+"

            rf"({value_pattern})",

            tail

        )



        if between:

            def bound(value, end=False):

                if re.fullmatch(

                    year_pattern, value

                ):

                    return value + (

                        "-12-31" if end else "-01-01"

                    )

                return date_iso(value)



            minimum = bound(between.group(1))

            maximum = bound(

                between.group(2), True

            )



            if minimum > maximum:

                raise QueryError(

                    "Invalid joining-date range."

                )



            add("joining_date", ">=", minimum)

            add("joining_date", "<=", maximum)



        else:

            match = re.search(

                rf"\b(on or after|on or before|"

                rf"after|before|since|in|during|"

                rf"from|on|equal to)?\s*"

                rf"({value_pattern})\b",

                tail

            )



            if match:

                word = (

                    match.group(1) or ""

                ).strip()



                value = match.group(2)



                is_year = bool(

                    re.fullmatch(

                        year_pattern, value

                    )

                )



                if is_year:

                    if word == "after":

                        add(

                            "joining_date",

                            ">=",

                            f"{int(value) + 1}-01-01"

                        )



                    elif word == "before":

                        add(

                            "joining_date",

                            "<",

                            value + "-01-01"

                        )



                    elif word in (

                        "since", "from",

                        "on or after"

                    ):

                        add(

                            "joining_date",

                            ">=",

                            value + "-01-01"

                        )



                    elif word == "on or before":

                        add(

                            "joining_date",

                            "<=",

                            value + "-12-31"

                        )



                    else:

                        add(

                            "joining_date",

                            ">=",

                            value + "-01-01"

                        )

                        add(

                            "joining_date",

                            "<=",

                            value + "-12-31"

                        )



                else:

                    operator = {

                        "after": ">",

                        "before": "<",

                        "since": ">=",

                        "on or after": ">=",

                        "on or before": "<=",

                    }.get(word, "=")



                    add(

                        "joining_date",

                        operator,

                        date_iso(value)

                    )



    # -------------------------------

    # GENDER FILTERS

    # -------------------------------



    genders = re.findall(

        r"\b(female|females|woman|women|"

        r"male|males|man|men)\b",

        q

    )



    if genders:

        values = {

            "female"

            if gender in (

                "female", "females",

                "woman", "women"

            )

            else "male"

            for gender in genders

        }



        if len(values) > 1:

            raise QueryError(

                "Please specify one gender."

            )



        add(

            "gender",

            "=",

            next(iter(values))

        )



    # -------------------------------

    # DEPARTMENT FILTERS

    # -------------------------------



    departments = [

        "human resources",

        "engineering",

        "marketing",

        "operations",

        "finance",

        "sales",

        "it",

        "hr",

    ]



    match = re.search(

        r"\b(?:department|dept)\s*"

        r"(?:is|=|of|:)?\s*"

        r"([a-z][a-z &-]{1,45})",

        q

    )



    if match:

        value = re.split(

            r"\b(?:and|with|where|whose|"

            r"having|salary|age|joined|"

            r"earning|rating)\b",

            match.group(1)

        )[0].strip()



        if value not in (

            "employees",

            "employee",

            "data",

            "names",

            "wise",

            "by",

            "of",

            "all",

            "is",

        ):

            add(

                "department",

                "=",

                value

            )



    if not any(

        column == "department"

        for column, _, _ in clauses

    ):

        for department in departments:

            if re.search(

                r"\b" + re.escape(

                    department

                ) + r"\b",

                q

            ):

                add(

                    "department",

                    "=",

                    department

                )

                break



    # -------------------------------

    # EMPLOYEE ID / PHONE / NAME

    # -------------------------------



    # Additional natural-language name matching (existing filters unchanged).
    name_patterns = [
        r"\b(?:data|details|profile|information|records?|salary|phone|age|department|performance)\s+(?:of|for|about)\s+([a-z]+(?:\s+[a-z]+){1,3})\b",
        r"\b(?:show|display|find|fetch|get|view)\s+(?:employee\s+)?([a-z]+(?:\s+[a-z]+){1,3})'s\s+(?:data|details|profile|salary|phone|age|department)\b",
        r"\b(?:show|display|find|fetch|get|view)\s+employee\s+([a-z]+(?:\s+[a-z]+){1,3})\b",
    ]
    for name_pattern in name_patterns:
        name_match = re.search(name_pattern, q)
        if name_match:
            employee_name = re.split(
                r"\b(?:and|with|where|whose|having|from|in)\b",
                name_match.group(1)
            )[0].strip()
            if employee_name and employee_name not in {
                "employee", "employees", "employee data", "data",
                "details", "profile", "information", "records",
                "all employees", "all employee data"
            } and not employee_name.startswith(("employees ", "employee data ")):
                add("name", "=", employee_name)
                break

    patterns = [

        (

            "employee_id",

            r"\b(?:employee id|emp id|staff id)"

            r"\s*(?:is|=|:)?\s*(\d{1,8})\b"

        ),

        (

            "phone",

            r"\b(?:phone|mobile)(?: number)?"

            r"\s*(?:is|=|:)?\s*(\d{7,15})\b"

        ),

        (

            "name",

            r"\b(?:named|name is|employee called)"

            r"\s+([a-z][a-z ]{1,50})"

        ),

    ]



    for column, pattern in patterns:

        match = re.search(pattern, q)



        if match:

            value = re.split(

                r"\b(?:and|with|where|having)\b",

                match.group(1)

            )[0].strip()



            add(column, "=", value)



    # Do not mistake "employee data of employees" for an employee name.
    # Explicit names ("named Ravi", "employee called Ravi") remain supported.
    if any(column in NUMERIC for column, _, _ in clauses) and not re.search(
        r"\\b(?:named|name is|employee called)\\b", q
    ):
        clauses = [
            item for item in clauses if item[0] != "name"
        ]

    return clauses





# =====================================================

# RECOGNIZE GENERAL EMPLOYEE QUESTIONS

# =====================================================



def is_general_employee_request(question):

    q = normalize_question(question)



    employee_terms = re.search(

        r"\b(?:employee|employees|staff|"

        r"workers|personnel)\b",

        q

    )



    request_terms = re.search(

        r"\b(?:show|list|display|view|get|"

        r"give|fetch|retrieve|provide|"

        r"see|print|find|tell|"

        r"data|details|records|"

        r"information|profiles|names)\b",

        q

    )



    return bool(

        employee_terms and request_terms

    )





# =====================================================

# EXECUTE APPROVED EMPLOYEE QUERY

# =====================================================



def execute(question, user):

    q = normalize_question(question)

    role = user["role"]



    if role == "IT Security Auditor":

        return None



    # Interns and Employees must not use

    # unrestricted queries for private data.

    if role in ("Intern", "Employee"):

        if re.search(

            r"\b(my|mine|myself|own)\b",

            q

        ):

            return None



        if (

            re.search(

                r"\b(?:all|every)\b.*"

                r"\b(?:names?|employees?)\b",

                q

            )

            and not re.search(

                r"\b(?:salary|age|phone|"

                r"gender|joined|rating|pay)\b",

                q

            )

        ):

            return None



        raise QueryError(

            "Only your own private employee "

            "information is available."

        )



    filters = parse(q)



    # -------------------------------

    # AGGREGATE QUESTIONS

    # -------------------------------



    aggregate = None



    if re.search(

        r"\b(?:how many|count|"

        r"number of employees)\b",

        q

    ):

        aggregate = "count"



    elif re.search(

        r"\b(?:average|mean)\b",

        q

    ):

        aggregate = "avg"



    elif re.search(

        r"\b(?:total|sum)\b.*"

        r"\b(?:salary|pay|income)\b",

        q

    ):

        aggregate = "sum"



    elif re.search(

        r"\b(?:minimum|lowest|least)\s+"

        r"(?:salary|pay)\b",

        q

    ):

        aggregate = "min"



    elif re.search(

        r"\b(?:maximum|highest|most)\s+"

        r"(?:salary|pay)\b",

        q

    ):

        aggregate = "max"



    # -------------------------------

    # SORTING

    # -------------------------------



    order = None



    sorting_patterns = [

        (

            r"\b(?:highest|top|most paid|largest)"

            r"\s+(?:salary|paid|earner)",

            "salary", "DESC"

        ),

        (

            r"\b(?:lowest|least paid|smallest)"

            r"\s+(?:salary|paid|earner)",

            "salary", "ASC"

        ),

        (

            r"\boldest\b",

            "age", "DESC"

        ),

        (

            r"\byoungest\b",

            "age", "ASC"

        ),

        (

            r"\b(?:most recently joined|"

            r"newest employees?)\b",

            "joining_date", "DESC"

        ),

        (

            r"\b(?:earliest joined|"

            r"longest serving)\b",

            "joining_date", "ASC"

        ),

    ]



    for pattern, column, direction in sorting_patterns:

        if re.search(pattern, q):

            order = (column, direction)

            break



    # -------------------------------

    # GROUPING

    # -------------------------------



    grouped = bool(

        re.search(

            r"\b(?:by department|"

            r"per department|"

            r"department.wise|"

            r"each department)\b",

            q

        )

    )



    # -------------------------------

    # GENERAL EMPLOYEE QUESTIONS

    # -------------------------------



    if (

        not filters

        and not aggregate

        and not order

        and not grouped

    ):

        if is_general_employee_request(q):

            if role not in (

                "Super Admin",

                "HR Manager"

            ):

                return None

        else:

            return None



    allowed = ALLOWED.get(

        role, set()

    )



    if not allowed:

        raise QueryError(

            "Your role cannot access employee records."

        )



    # -------------------------------

    # DATABASE QUERY

    # -------------------------------



    with db.connect(readonly=True) as connection:



        actual = {

            row["name"]

            for row in connection.execute(

                "PRAGMA table_info(employees)"

            )

        }



        where = [

            'e."tenant_id"=?'

        ]



        arguments = [

            user["tenant_id"]

        ]



        # Department Manager restriction

        if role == "Department Manager":

            if not user.get("department"):

                raise QueryError(

                    "Your account has no assigned department."

                )



            where.append(

                'e."department"=?'

            )



            arguments.append(

                user["department"]

            )



        # Team Lead restriction

        elif role == "Team Lead":

            if not user.get("employee_id"):

                raise QueryError(

                    "Your account has no linked team leader ID."

                )



            where.append(

                'e."employee_id" IN ('

                'SELECT r.employee_id '

                'FROM reporting r '

                'WHERE r.manager_id=? '

                'AND r.tenant_id=?)'

            )



            arguments.extend([

                str(user["employee_id"]),

                user["tenant_id"]

            ])



        # -------------------------------

        # APPLY FILTERS

        # -------------------------------



        for column, operator, value in filters:



            if column not in actual:

                raise QueryError(

                    f"The database does not contain "

                    f"the {column} column."

                )



            if column not in allowed:

                raise QueryError(

                    f"Your role cannot filter by {column}."

                )



            if operator not in (

                "=", "<", ">", "<=", ">="

            ):

                raise QueryError(

                    "Invalid comparison."

                )



            identifier = (

                'e."' + column + '"'

            )



            if column in DATES:

                expression = (

                    f"CASE WHEN {identifier} "

                    f"GLOB '[0-9][0-9]-[0-9][0-9]-*' "

                    f"THEN substr({identifier},7,4)"

                    f"||'-'||substr({identifier},4,2)"

                    f"||'-'||substr({identifier},1,2) "

                    f"ELSE date({identifier}) END"

                )



                where.append(

                    f"{expression} {operator} ?"

                )



            elif column in NUMERIC:

                where.append(

                    f"{identifier} {operator} ?"

                )



            else:

                where.append(

                    f"LOWER({identifier}) "

                    f"{operator} LOWER(?)"

                )



            arguments.append(value)



        # -------------------------------

        # PERMISSION CHECKS

        # -------------------------------



        if order:

            if (

                order[0] not in allowed

                or order[0] not in actual

            ):

                raise QueryError(

                    "Sorting by that column is not available."

                )



        if grouped and "department" not in allowed:

            raise QueryError(

                "Department grouping is not available."

            )



        if (

            aggregate in (

                "avg", "sum", "min", "max"

            )

            and "salary" not in allowed

        ):

            raise QueryError(

                "Salary aggregation is not available."

            )



        where_sql = " AND ".join(where)



        # -------------------------------

        # COUNT / AVERAGE / TOTAL

        # -------------------------------



        if aggregate and not order:



            functions = {

                "count": "COUNT(*)",

                "avg": 'ROUND(AVG(e."salary"),2)',

                "sum": 'ROUND(SUM(e."salary"),2)',

                "min": 'MIN(e."salary")',

                "max": 'MAX(e."salary")',

            }



            aliases = {

                "count": "total_employees",

                "avg": "average_salary",

                "sum": "total_salary",

                "min": "minimum_salary",

                "max": "maximum_salary",

            }



            function = functions[aggregate]

            alias = aliases[aggregate]



            if grouped:

                sql = (

                    'SELECT e."department", '

                    f'{function} AS "{alias}" '

                    'FROM employees e '

                    f'WHERE {where_sql} '

                    'GROUP BY e."department" '

                    'ORDER BY e."department" '

                    'LIMIT 100'

                )



            else:

                sql = (

                    f'SELECT {function} AS "{alias}" '

                    'FROM employees e '

                    f'WHERE {where_sql}'

                )



        # -------------------------------

        # EMPLOYEE RECORDS

        # DEFAULT: EMPLOYEE ID ORDER

        # -------------------------------



        else:

            selected_columns = [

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

                    "phone",

                )

                if column in allowed

                and column in actual

            ]



            if not selected_columns:

                raise QueryError(

                    "No approved columns are available."

                )



            projection = ", ".join(

                'e."' + column + '"'

                for column in selected_columns

            )



            if grouped:

                raise QueryError(

                    "Grouping requires a count, "

                    "average, or total question."

                )



            if order:

                order_sql = (

                    'e."' + order[0] + '" '

                    + order[1]

                )

            else:

                # FIX: numeric Employee ID order

                # 1, 2, 3, 4, 5 ... instead of A-Z

                order_sql = (

                    'CAST(e."employee_id" AS INTEGER) ASC'

                )



            sql = (

                f"SELECT {projection} "

                "FROM employees e "

                f"WHERE {where_sql} "

                f"ORDER BY {order_sql} "

                "LIMIT 100"

            )



        records = connection.execute(

            sql,

            tuple(arguments)

        ).fetchall()



        return [

            dict(record)

            for record in records

        ]
