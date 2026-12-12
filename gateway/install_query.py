
"""Run once from gateway directory to connect smart_query to existing app.py."""
from pathlib import Path
p=Path.cwd()/'app.py'
s=p.read_text(encoding='utf-8')
if 'import smart_query' not in s:
    anchor='import datasets_feature'
    if anchor not in s:raise SystemExit('Cannot locate datasets_feature import; app.py was not changed.')
    s=s.replace(anchor,anchor+'\nimport smart_query',1)
needle='    # FIRST: Flexible column queries'
start=s.find(needle)
if start>=0:
    end=s.find('    # SECOND: Existing approved tools',start)
    if end<0:raise SystemExit('Cannot locate legacy query section; app.py was not changed.')
    s=s[:start]+'''    # FIRST: schema-aware, permission-scoped employee questions
    try:
        rows = smart_query.execute(question, user)
        if rows is not None:
            audit.log(username, "SMART_QUERY", None, "accepted", "Approved employee query")
            return {"status": "accepted", "reason": f"{len(rows)} result row(s).", "rows": rows}
    except smart_query.QueryError as error:
        return denied(str(error))
    except Exception as error:
        print("SMART QUERY ERROR:", type(error).__name__, str(error))
        return denied("Could not safely interpret this question.")

'''+s[end:]
else:
    if 'rows = smart_query.execute(question, user)' in s:
        print('Smart query is already installed. Updated smart_query.py is ready.')
        exit()
    anchor='    try:\n\n        proposal = llm.plan('
    if anchor not in s:
        anchor='    try:\n        proposal = llm.plan('
    if anchor not in s:raise SystemExit('Cannot locate the legacy planner; app.py was not changed.')
    insertion='''    # Try schema-aware employee query before legacy planner.
    try:
        rows = smart_query.execute(question, user)
        if rows is not None:
            audit.log(username, "SMART_QUERY", None, "accepted", "Approved employee query")
            return {"status": "accepted", "reason": f"{len(rows)} result row(s).", "rows": rows}
    except smart_query.QueryError as error:
        return denied(str(error))
    except Exception as error:
        print("SMART QUERY ERROR:", type(error).__name__, str(error))
        return denied("Could not safely interpret this question.")

'''
    s=s.replace(anchor,insertion+anchor,1)
compile(s,str(p),'exec')
p.write_text(s,encoding='utf-8')
print('Updated app.py successfully. Restart uvicorn.')
