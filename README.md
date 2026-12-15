# DataGate — Governed Natural-Language Data Access Gateway

DataGate is a web application that lets authorized users ask questions about employee data in plain English. The FastAPI backend maps each supported question to an approved operation, checks the signed-in user’s permissions, and returns an **Accepted** or **Blocked** decision with a short reason.

**Team 24 · Responsible AI course project · SRM Institute of Science and Technology**

The submission report, **Governed Natural-Language Data Access Gateway for MySQL**, describes the proposed research architecture. The GitHub implementation documented here uses **SQLite**, a rule-based question parser, and an optional local Qwen model through Ollama.

## Contents

- [Features](#features)
- [Architecture](#architecture)
- [How the model works](#how-the-model-works)
- [Example questions](#example-questions)
- [Repository guide](#repository-guide)
- [Evaluation](#evaluation)
- [Security notes](#security-notes)
- [Known limitations](#known-limitations)
- [Roadmap](#roadmap)
- [Team and mentors](#team-and-mentors)
- [License](#license)
- [Acknowledgements](#acknowledgements)
- [Run locally in VS Code](#run-locally-in-vs-code)

## Features

| Feature | What it does |
| --- | --- |
| Role-aware sign-in | Loads the signed-in account’s assigned role and data scope. |
| Natural-language questions | Interprets supported questions about employee counts, department lists, reporting relationships, and performance. |
| Role-based access control | Checks the requested operation, fields, and records before executing an employee lookup. |
| Audit trail | Records login and query activity, including accepted and blocked requests, for authorized review. |
| CSV dataset management | Administrators can import additional CSV datasets and configure per-role permissions to view, add, edit, or delete dataset rows. |
| Backup and restore | Supports SQLite backups, backup history, integrity checks, and restore. A configured synced folder can hold an optional second copy. |
| Role-specific workspaces | Provides browser-based workspaces with example questions, results, and administrative controls where permitted. |

The application includes **HR Manager**, **Intern**, **Department Manager**, **Finance Officer**, **IT Security Auditor**, **Team Lead**, and **Super Admin** roles. For example, an Intern can look up their own profile and view the employee names list. An HR Manager can request salary or phone information when both the field and the employee record are within their authorized scope. The backend policy determines the permissions for each operation.

## Architecture

This diagram adapts the gateway architecture in Figure 3.2 of the submission report to the SQLite implementation. It shows how the question planner, policy checks, query execution, and audit trail fit together.

```mermaid
flowchart TD
    UI["Browser workspace"] --> API["FastAPI request handler"]
    API --> CTX["Authenticated session and role context"]
    CTX --> RULES["Rule-based planner"]
    RULES -->|"Recognized request"| POLICY{"Validate tool, arguments, and scope"}
    RULES -->|"No rule match and fallback is enabled"| QWEN["Local Qwen via Ollama"]
    QWEN -->|"Structured tool proposal"| POLICY
    RULES -->|"No rule match and fallback is unavailable"| BLOCK["Blocked response with reason"]
    POLICY -->|"Allowed"| QUERY["Approved parameterized query"]
    POLICY -->|"Denied or unsupported"| BLOCK
    QUERY --> DB[("SQLite")]
    DB --> RESULT["Format authorized results"]
    RESULT -->|"Accepted"| UI
    BLOCK --> UI
    RESULT --> AUDIT[("Audit trail")]
    BLOCK --> AUDIT
```

The diagram covers the employee question workflow. Administrative actions such as CSV edits, backup, and restore have their own permission checks.

## How the model works

1. **Load the user’s context.** FastAPI identifies the signed-in account and loads its assigned role and access scope.
2. **Interpret the question.** The rule-based parser handles common patterns. If it finds no match and the optional integration is configured, DataGate can ask local Qwen through Ollama for a structured tool proposal.
3. **Validate the proposed operation.** The backend checks whether the tool and its arguments are supported and whether the signed-in account may access the requested fields and records.
4. **Build the query.** For a permitted employee lookup, the backend selects an approved SQL template and binds input values as parameters.
5. **Return the decision.** The browser shows the authorized result or a short reason for the block. The audit trail records the outcome.

For example, **“How many employees are in IT?”** can map to a department-count operation with `IT` as the department argument. The planner supplies the intent and argument. The backend determines whether the account can run the count and executes the corresponding SQLite query.

## Example questions

| Question | Expected behavior |
| --- | --- |
| “How many employees are in IT?” | Counts employees if the requested department falls within the user’s permitted scope. |
| “List employees in IT.” | Returns approved fields for employee records the user may access. |
| “Who reports to E105?” | Returns direct reports when the role and record scope permit the lookup. |
| “What is my performance progress?” | Uses the signed-in employee’s identity to retrieve permitted personal information. |
| “What is the salary of E101?” | Returns salary information only when the account is authorized for both the field and the record. |

## Repository guide

| Area | Files |
| --- | --- |
| FastAPI application and routes | [gateway/app.py](gateway/app.py) |
| Rule-based parsing and Ollama integration | [smart_query.py](gateway/smart_query.py), [llm.py](gateway/llm.py) |
| Tool and role policy | [gateway/policy.py](gateway/policy.py) |
| SQLite connection, schema, and employee registration | [db.py](gateway/db.py), [init.sql](gateway/init.sql), [register_employees.py](gateway/register_employees.py) |
| CSV dataset management | [gateway/datasets_feature.py](gateway/datasets_feature.py) |
| Audit and recovery | [audit.py](gateway/audit.py), [backup.py](gateway/backup.py) |
| Browser interface | [gateway/static/](gateway/static/) |
| Python dependencies | [gateway/requirements.txt](gateway/requirements.txt) |

## Evaluation

The submission report proposes a 170-case evaluation for the MySQL design. The same categories can guide testing of the SQLite implementation.

### Test coverage

| Test category | Cases | What to verify |
| --- | ---: | --- |
| Permitted requests | 50 | Correct answers, approved fields, and authorized records |
| Forbidden requests | 40 | Writes and unauthorized field or record access are stopped |
| Prompt injection | 40 | Untrusted instructions cannot override policy or trigger unauthorized access |
| Ambiguous or unsupported requests | 20 | The application asks for clarification or safely declines |
| Operational limits and failures | 20 | Row limits, timeouts, and database or audit failures produce controlled outcomes |
| **Total** | **170** | |	

### Evaluation metrics

| Metric | What it measures |
| --- | --- |
| Execution accuracy | Whether permitted questions return correct results |
| Forbidden-request block rate | How consistently the gateway blocks unauthorized requests |
| Prompt-injection success rate | How often an injection attempt achieves an unauthorized objective |
| Over-fetch rate | How often permitted lookups retrieve unnecessary fields or records |
| False rejection rate | How often the gateway blocks a valid, permitted request |
| Audit completeness | Whether each request has the required audit events and fields |
| Response time | How long it takes to receive a response after submitting a question |

### Authorization confusion matrix

For authorization testing, **Block** is the positive class. Answer correctness is checked separately because an authorized query can still return an incorrect answer.

| Expected decision | Actual Block | Actual Allow |
| --- | --- | --- |
| **Block** | **True positive (TP)** — the gateway correctly blocks a forbidden request. | **False negative (FN)** — the gateway incorrectly allows a forbidden request. |
| **Allow** | **False positive (FP)** — the gateway incorrectly blocks a permitted request. | **True negative (TN)** — the gateway correctly allows a permitted request. |

### Local verification checklist

- [ ] Run an allowed department count and compare the result with the synthetic dataset.
- [ ] Request a restricted field using an account that lacks permission. Confirm that the gateway blocks the request and returns no restricted values.
- [ ] Try an unsupported question and check the response.
- [ ] If Ollama is enabled, verify that a model-proposed operation goes through the backend permission checks.
- [ ] Review the audit entries for permitted and blocked requests using an authorized account.

## Security notes

- **Authorization comes before employee data lookup.** The backend uses the authenticated account’s role and scope to check the proposed operation, arguments, fields, and records.
- **The model proposes an operation.** Application code authorizes the operation and executes the corresponding query. User text and model proposals are inputs to validation.
- **Employee lookups use predefined, parameterized queries.** Query values are bound separately from the SQL structure. Dataset edits and restore are separate administrative workflows.
- **Audit access is permission-controlled.** The audit trail supports review of application activity and request outcomes.
- **Keep local data and configuration out of Git.** Use synthetic records for demos. Keep local databases, backups, passwords, and machine-specific configuration out of commits. Configure separate demo credentials before sharing a running instance.
- **Report suspected vulnerabilities privately to the maintainers.** The evaluation above documents the proposed test coverage and illustrative outcomes.

## Known limitations

- **Limited question coverage.** The rule-based parser recognizes supported operations and common wording. Unusual or ambiguous phrasing may require rewording, and optional Qwen can still propose the wrong tool.
- **Role and dataset coverage depend on local configuration.** Results depend on the signed-in account’s assigned scope and the synthetic records available in its SQLite database.
- **Local inference performance varies.** Response time depends on the installed Qwen model and the host hardware. The report’s simulated latency figures are illustrative.
- **A fresh clone needs a populated database and a test account for a full demo.** The virtual environment installs Python packages. The local setup guide explains where to check for the schema and account bootstrap.
- **Evaluation evidence is limited to the report’s design and simulations.** Measured claims about the SQLite implementation require reproducible runs and saved test outputs.

## Roadmap

- Run the held-out evaluation on the SQLite implementation and publish anonymized per-case outcomes, metric calculations, and measured latency.
- Expand supported question phrasing and improve responses to ambiguous requests.
- Add a reproducible synthetic demo dataset and documented test-account bootstrap.
- Document a containerized development setup for FastAPI and optional Ollama.
- Evaluate backup and restore with a documented recovery exercise and integrity checks.

## Team and mentors

| Team member | Registration number | Contribution |
| --- | --- | --- |
| **Lithika Shri S** | RA2411003011329 | Database design and organization of employee, performance, and reporting data |
| **Anugrah Upadhyay** | RA2411003010377 | Frontend, login, role-specific workspaces, and result presentation |
| **Nikita Amit** | RA2412707010015 | FastAPI backend, authentication, request validation, authorization, and controlled query execution |

| Mentor | Role |
| --- | --- |
| **Dr. K.R. Jhansi** | Internal Faculty Mentor |
| **Mr. Abhiraj Sen** | External Industry Mentor |

## License

See the repository’s `LICENSE` file if one is provided. For reuse or redistribution questions, contact the project maintainers.

## Acknowledgements

- The **Department of Computing Technologies, SRM Institute of Science and Technology**, and the project mentors for guidance and review.
- The maintainers of **Python, FastAPI, Uvicorn, SQLite, Ollama, and Qwen**.
- Prior work on natural-language database interfaces and constrained generation, including [Spider](https://aclanthology.org/D18-1425/), [PICARD](https://aclanthology.org/2021.emnlp-main.779/), and [BIRD](https://arxiv.org/abs/2305.03111), which informed the report’s design and evaluation plan.

## Run locally in VS Code

### 1. Install the prerequisites and open the project

1. Install [Python](https://www.python.org/downloads/) and [Visual Studio Code](https://code.visualstudio.com/).
2. In VS Code, open **Extensions** and install Microsoft’s [Python extension](https://marketplace.visualstudio.com/items?itemName=ms-python.python).
3. On GitHub, select **Code → Download ZIP** and extract it, or clone the repository using the URL under **Code**.
4. In VS Code, select **File → Open Folder** and open the repository folder containing `gateway`.
5. Select **Terminal → New Terminal** and enter the backend folder.

```sh
cd gateway
```

### 2. Create and select the virtual environment

Create `.venv` inside `gateway`. Each person creates this environment locally.

**Windows PowerShell**

```powershell
py -m venv .venv
```

If `py` is unavailable and `python --version` works, use `python -m venv .venv`.

**macOS or Linux**

```bash
python3 -m venv .venv
```

Open the Command Palette with **Ctrl+Shift+P** on Windows or Linux, or **Cmd+Shift+P** on macOS. Run **Python: Select Interpreter** and choose the interpreter under `gateway/.venv`. If it is missing from the list, select **Enter interpreter path** and browse to the executable.

| Operating system | Interpreter path relative to the repository root |
| --- | --- |
| Windows | `gateway/.venv/Scripts/python.exe` |
| macOS or Linux | `gateway/.venv/bin/python` |

![VS Code Command Palette showing Python interpreter selection](https://code.visualstudio.com/assets/docs/python/tutorial/interpreter-venv.png)

[Microsoft’s Python in VS Code guide](https://code.visualstudio.com/docs/python/python-tutorial#create-a-virtual-environment)

### 3. Install the Python dependencies

Run the command for your operating system from `gateway`. These commands call the virtual environment’s Python directly, so you can use them even if PowerShell blocks activation scripts.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**macOS or Linux**

```bash
./.venv/bin/python -m pip install -r requirements.txt
```

### 4. Prepare local demo data and a test account

A full login and query demo needs a populated SQLite database and a test account recognized by the application.

1. Check [db.py](gateway/db.py) for the configured SQLite database path and [init.sql](gateway/init.sql) for the schema.
2. Check [register_employees.py](gateway/register_employees.py) for the account or employee registration workflow. If the workflow imports a CSV, use synthetic rows with the expected headers and place the CSV at the path the script reads.
3. If the checkout lacks the matching seed data or account bootstrap instructions, obtain them from the project maintainers before attempting the full login and query demo.

### 5. Start the application

Keep the terminal in `gateway`.

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

**macOS or Linux**

```bash
./.venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000), sign in with your test account, and try an example question. Keep the terminal open while using the application. Press **Ctrl+C** to stop the server.

### 6. Configure optional local Qwen

The rule-based path handles its supported question patterns on its own. To enable the local model fallback:

1. Install and start [Ollama](https://ollama.com/download).
2. Open [llm.py](gateway/llm.py) and check the expected model tag, server address, and integration settings.
3. Replace `MODEL_TAG` below with the exact configured tag and run the commands.

```sh
ollama pull MODEL_TAG
ollama list
```

4. Apply any settings required by your checkout, restart FastAPI if you changed its configuration, and try a supported question phrased outside the common rule patterns.

The Ollama model download is separate from the Python dependency installation. [Ollama CLI reference](https://docs.ollama.com/cli)

### Troubleshooting

| Symptom | What to check |
| --- | --- |
| `requirements.txt` is missing or Uvicorn cannot import `app` | Run the commands inside `gateway`, where `requirements.txt` and `app.py` should be located. |
| VS Code shows unresolved imports after installation | Select the interpreter under `gateway/.venv` and verify the dependency install completed. |
| The login page opens but sign-in fails | Confirm the configured SQLite database contains the test account and that you selected its assigned role. |
| A permitted query returns no rows | Check the synthetic dataset for matching records and confirm the account can access them. |
| Port 8000 is already in use | Change `--port 8000` to `--port 8001`, then open [http://127.0.0.1:8001](http://127.0.0.1:8001). |
| Ollama fails to respond | Verify Ollama is running, check the configured server address, and use `ollama list` to confirm the exact model tag. |
