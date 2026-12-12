# DataGate

**A role-based gateway for querying employee data in plain English**

DataGate is a Responsible AI course project built with FastAPI and SQLite. Users ask questions such as “How many employees are in IT?” The backend checks their permissions before retrieving data and returns an **Accepted** or **Blocked** result with a short reason.

For example, an intern can ask for their own salary. A request for another employee’s salary is blocked because that record falls outside the intern’s access scope.

## How it works

1. **Sign in.** The backend identifies the user and loads their assigned role and permissions.
2. **Ask a question.** A rule-based parser matches common questions to predefined operations. An optional local Qwen model through Ollama can suggest an operation when the parser finds no match.
3. **Validate and execute.** The backend checks the operation, its inputs, and the requested fields and records. Approved employee lookups run through parameterized SQLite `SELECT` queries.
4. **Respond and log.** The interface shows the authorized result or a short reason for blocking the request. The audit trail records the outcome.

## Features

| Feature | What it does |
| --- | --- |
| Authentication and sessions | Supports role-based login, hashed passwords, and expiring sessions. |
| Role-based access control | Restricts operations, fields, and records by role. Roles include HR Manager, Intern, Department Manager, Finance Officer, IT Security Auditor, Team Lead, and Super Admin. |
| Employee queries | Supports department counts and lists, employee details, direct reports, and performance summaries within the user’s permissions. |
| Query safeguards | Checks for common prompt and SQL injection patterns, validates operation arguments, and uses fixed query templates for employee lookups. |
| Audit trail | Records login activity and accepted or blocked requests for authorized review. |
| CSV dataset management | Lets administrators upload CSV datasets and grant roles permission to view, add, edit, or delete rows. |
| Backup and restore | Supports scheduled SQLite backups, integrity checks, backup history, and restore. An optional synced folder can store a second copy. |
| Role-specific workspaces | Provides browser-based login, example questions, query results, and administrative controls for authorized users. |

## Technology stack

| Layer | Technology |
| --- | --- |
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI, Uvicorn |
| Database | SQLite |
| Question processing | Rule-based parsing with optional local Qwen via Ollama |

## Run locally on Windows

### 1. Get the source code

On GitHub, select **Code → Download ZIP**, then extract it. Open the extracted repository folder in VS Code and select **Terminal → New Terminal**. You should see a `gateway` folder in the VS Code Explorer.

### 2. Create a virtual environment and install dependencies

Run these commands in PowerShell from the repository folder:

```powershell
cd gateway
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The commands create a new `.venv` on your computer and install the dependencies listed in `requirements.txt`.

### 3. Prepare local data and settings for a full demo

| Local item | What to do |
| --- | --- |
| Virtual environment (`venv/` or `.venv/`) | Create it using Step 2. |
| Employee database (`corp.db`) | Prepare a local demo database with synthetic employee records and a test account. If the project team provided a prepared demo database, place it in `gateway/`. |
| Employee CSV | If your local setup imports a CSV, supply a synthetic file in the format and location expected by the importer. See [`register_employees.py`](gateway/register_employees.py) and [`db.py`](gateway/db.py) for the project’s data and account setup code. |
| Environment settings (`.env`) | Use your own local values for any features you enable, such as optional Ollama integration or a synced backup location. |
| Audit and session databases, backup files | These are local runtime files. Use the app to generate new audit activity, sessions, and backups during the demo. |

The repository contains the source code and dependency list. The original virtual environment, databases, backups, and `.env` values are kept local. **For a full review demo, ask the project team for a synthetic demo database and test-account details if you haven’t prepared them locally.**

### 4. Start the app

In the same PowerShell terminal, with `gateway` as the current folder, run:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app:app --port 8000
```

Keep the terminal open and visit [http://127.0.0.1:8000](http://127.0.0.1:8000). Once the local demo data and account are ready, sign in and try a question allowed for that role, followed by one outside its permissions.

## Team contributions

| Contributor | Area | Contribution |
| --- | --- | --- |
| **Nikita Amit** | Backend development | Built the FastAPI backend, including authentication, request validation, role-based authorization, and controlled query execution. |
| **Lithika Shri S** | Database development | Designed and organized the database for employee records, performance data, and reporting relationships. |
| **Anugrah Upadhyay** | Frontend development | Built the login interface and role-specific workspaces, including question submission, result display, and access feedback. |
