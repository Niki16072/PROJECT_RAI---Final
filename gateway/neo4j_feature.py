"""Optional, read-only Neo4j graph visualization for DataGate."""
import os
from fastapi import APIRouter, Header, HTTPException
import db

router = APIRouter(prefix='/graph', tags=['Graph'])
_auth = None


def install(app, auth):
    global _auth
    _auth = auth
    app.include_router(router)


def identity(token):
    if not token or _auth is None:
        raise HTTPException(401, 'Please log in.')
    username, user = _auth(token)
    if user['role'] not in ('Super Admin', 'HR Manager', 'IT Security Auditor'):
        raise HTTPException(403, 'Graph access is restricted.')
    return username, user


def driver():
    try:
        from neo4j import GraphDatabase
    except ImportError:
        raise HTTPException(503, 'Neo4j Python driver missing. Run: pip install neo4j')
    uri = os.getenv('NEO4J_URI', 'bolt://localhost:7687')
    username = os.getenv('NEO4J_USER', 'neo4j')
    password = os.getenv('NEO4J_PASSWORD', '')
    if not password:
        raise HTTPException(503, 'Set NEO4J_PASSWORD in your server environment.')
    return GraphDatabase.driver(uri, auth=(username, password), connection_timeout=4)


def log_event(username, action, outcome, detail):
    try:
        import audit
        audit.log(username, action, None, outcome, detail)
    except Exception:
        pass


@router.get('/status')
def status(authorization: str | None = Header(None)):
    identity(authorization)
    try:
        with driver() as d:
            d.verify_connectivity()
        return {'connected': True, 'message': 'Neo4j connected'}
    except HTTPException as exc:
        return {'connected': False, 'message': exc.detail}
    except Exception:
        return {'connected': False, 'message': 'Neo4j unavailable. DataGate remains operational.'}


@router.post('/sync')
def sync(authorization: str | None = Header(None)):
    username, user = identity(authorization)
    if user['role'] != 'Super Admin':
        raise HTTPException(403, 'Only Super Admin can synchronize the graph.')
    tenant = int(user['tenant_id'])
    with db.connect(readonly=True) as conn:
        employees = [dict(r) for r in conn.execute(
            'SELECT employee_id, name, department FROM employees WHERE tenant_id=?', (tenant,)
        )]
        reports = [dict(r) for r in conn.execute(
            'SELECT r.employee_id, r.manager_id FROM reporting r '
            'JOIN employees e ON e.employee_id=r.employee_id AND e.tenant_id=r.tenant_id '
            'JOIN employees m ON m.employee_id=r.manager_id AND m.tenant_id=r.tenant_id '
            'WHERE r.tenant_id=?', (tenant,)
        )]
    try:
        with driver() as d:
            with d.session() as session:
                session.run('CREATE CONSTRAINT datagate_employee_key IF NOT EXISTS '
                            'FOR (e:DGEmployee) REQUIRE (e.tenant_id, e.employee_id) IS UNIQUE').consume()
                session.run('CREATE CONSTRAINT datagate_department_key IF NOT EXISTS '
                            'FOR (d:DGDepartment) REQUIRE (d.tenant_id, d.name) IS UNIQUE').consume()
                # Replace only the DataGate graph for this tenant, never unrelated Neo4j data.
                session.run('MATCH (e:DGEmployee {tenant_id:$tenant}) DETACH DELETE e', tenant=tenant).consume()
                session.run('MATCH (d:DGDepartment {tenant_id:$tenant}) DETACH DELETE d', tenant=tenant).consume()
                if employees:
                    session.run('''UNWIND $rows AS row
                        MERGE (e:DGEmployee {tenant_id:$tenant, employee_id:row.employee_id})
                        SET e.name=row.name, e.department=row.department
                        WITH e, row WHERE row.department IS NOT NULL AND trim(row.department) <> ''
                        MERGE (d:DGDepartment {tenant_id:$tenant, name:row.department})
                        MERGE (e)-[:BELONGS_TO]->(d)''', rows=employees, tenant=tenant).consume()
                if reports:
                    session.run('''UNWIND $rows AS row
                        MATCH (e:DGEmployee {tenant_id:$tenant, employee_id:row.employee_id})
                        MATCH (m:DGEmployee {tenant_id:$tenant, employee_id:row.manager_id})
                        MERGE (e)-[:REPORTS_TO]->(m)''', rows=reports, tenant=tenant).consume()
        log_event(username, 'GRAPH_SYNC', 'accepted', f'{len(employees)} employees, {len(reports)} reporting links')
        return {'status': 'accepted', 'employees': len(employees), 'reporting_links': len(reports)}
    except HTTPException:
        raise
    except Exception as exc:
        log_event(username, 'GRAPH_SYNC', 'blocked', type(exc).__name__)
        raise HTTPException(503, 'Neo4j synchronization failed. Check the Neo4j server and credentials.')


@router.get('/data')
def data(limit: int = 150, authorization: str | None = Header(None)):
    username, user = identity(authorization)
    if not 1 <= limit <= 500:
        raise HTTPException(400, 'Limit must be between 1 and 500.')
    tenant = int(user['tenant_id'])
    try:
        with driver() as d:
            with d.session() as session:
                result = session.run('''MATCH (e:DGEmployee {tenant_id:$tenant})
                    RETURN e.employee_id AS id, e.name AS name, e.department AS department
                    ORDER BY toInteger(e.employee_id), e.employee_id LIMIT $limit''', tenant=tenant, limit=limit)
                employees = [dict(r) for r in result]
                ids = [r['id'] for r in employees]
                if not ids:
                    return {'nodes': [], 'edges': [], 'shown_employees': 0}
                depts = [dict(r) for r in session.run('''MATCH (e:DGEmployee {tenant_id:$tenant})-[:BELONGS_TO]->(d:DGDepartment {tenant_id:$tenant})
                    WHERE e.employee_id IN $ids RETURN DISTINCT d.name AS name''', tenant=tenant, ids=ids)]
                links = [dict(r) for r in session.run('''MATCH (e:DGEmployee {tenant_id:$tenant})-[rel:BELONGS_TO|REPORTS_TO]->(x)
                    WHERE e.employee_id IN $ids AND
                      ((x:DGDepartment AND x.tenant_id=$tenant) OR
                       (x:DGEmployee AND x.tenant_id=$tenant AND x.employee_id IN $ids))
                    RETURN e.employee_id AS source, type(rel) AS kind,
                    CASE WHEN x:DGDepartment THEN x.name ELSE x.employee_id END AS target''', tenant=tenant, ids=ids)]
        nodes = [{'id': 'e:'+str(r['id']), 'label': str(r['name']), 'subtitle': 'ID '+str(r['id']), 'kind': 'employee'} for r in employees]
        nodes += [{'id': 'd:'+str(r['name']), 'label': str(r['name']), 'subtitle': 'Department', 'kind': 'department'} for r in depts]
        edges = [{'source': 'e:'+str(r['source']), 'target': ('d:' if r['kind']=='BELONGS_TO' else 'e:')+str(r['target']), 'label': r['kind']} for r in links]
        return {'nodes': nodes, 'edges': edges, 'shown_employees': len(employees)}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, 'Neo4j unavailable. DataGate remains operational.')
