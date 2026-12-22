# FixLoop AI

### Automated Python Project Analysis, Testing & Code Repair Assistant

FixLoop AI is a developer-focused platform designed to analyse Python projects, detect code quality issues, execute automated tests, diagnose test failures, and suggest code corrections for developer review.

It combines code analysis, automated testing, failure diagnosis, and controlled patch application into a unified development workflow.

---

## Live Application

**(https://fixloop-ai-81x6.onrender.com)**

---

## Overview

Debugging and fixing software issues can be time-consuming, especially when developers need to switch between multiple tools for code inspection, testing, and debugging.

FixLoop AI simplifies this process by providing a unified workspace where developers can upload Python projects and examine potential issues.

The platform also generates suggested code replacements that developers can review and approve before applying changes.

---

## Key Features

### 1. Project Import
- Upload Python projects using ZIP archives.
- Validate uploaded ZIP files.
- Extract project files.
- Enforce upload size restrictions.

### 2. Automated Code Analysis
- Analyse Python source files using AST.
- Detect common code quality issues.
- Integrate Ruff for linting and code checks.
- Display findings with relevant file information.

### 3. Automated Testing
- Discover pytest test files.
- Inspect test functions.
- Execute tests inside Docker containers.
- Display test execution output and results.

### 4. Failure Diagnosis
- Analyse failed test output.
- Extract relevant failure information.
- Identify potential root causes.
- Generate repair suggestions.

### 5. Code Repair Workflow
- Display suggested code changes.
- Review original and replacement code.
- Compare code before applying changes.
- Require developer approval.
- Apply approved patches.
- Preserve original code through the backup workflow.

### 6. Reports
- View code analysis findings.
- View test execution summaries.
- Copy analysis and test reports.
- Download analysis reports.

---

## Application Workflow

1. Upload a Python project ZIP archive.
2. Validate and extract the project.
3. Run automated source code analysis.
4. Discover and execute pytest test cases.
5. Analyse test failures.
6. Generate possible repair suggestions.
7. Review and compare suggested code changes.
8. Approve and apply the patch.
9. Run tests again to verify the changes.

---

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Backend | Flask |
| Frontend | HTML, CSS, JavaScript |
| Code Analysis | Python AST, Ruff |
| Testing Framework | Pytest |
| Test Execution | Docker |
| API Communication | REST API |
| Version Control | Git, GitHub |

---

## Project Structure

```text
FixLoop-AI/
│
├── backend/
│   ├── __init__.py
│   ├── upload.py
│   ├── analyzer.py
│   ├── diagnosis.py
│   ├── fixer.py
│   ├── patch_manager.py
│   ├── test_runner.py
│   ├── failure_analyzer.py
│   ├── failure_diagnosis.py
│   └── repair_engine.py
│
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js
│
├── utils/
│   └── archive_handler.py
│
├── sandbox/
│   └── Dockerfile
│
├── tests/
├── uploads/
├── reports/
│
├── app.py
├── config.py
├── requirements.txt
└── README.md
```

---

## Installation and Setup

### Prerequisites

- Python 3.11
- Docker Desktop
- Git
- Visual Studio Code (recommended)

### 1. Clone the Repository

```bash
git clone https://github.com/baljotkaur07/FixLoop-AI.git
cd FixLoop-AI
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
```

Activate on Windows:

```bash
venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Build the Docker Test Runner

```bash
docker build -t fixloop-test-runner:latest -f sandbox/Dockerfile .
```

Make sure Docker Desktop is running before executing tests.

### 5. Start the Application

```bash
python app.py
```

Open the application:

```text
http://127.0.0.1:5000/
```

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Check backend health status |
| POST | `/upload` | Upload and validate a Python project ZIP archive |
| GET | `/analyze/<upload_id>` | Analyse project source code |
| GET | `/diagnose/<upload_id>` | Diagnose detected code issues |
| GET | `/test/<upload_id>` | Discover and execute project tests |
| POST | `/apply-fix/<upload_id>` | Apply a developer-approved code patch |

---

## Security Considerations

FixLoop AI uses Docker-based test execution with restrictions such as:

- Network access disabled for the test container.
- Memory and CPU limits.
- Process limits.
- Dropped Linux capabilities.
- Read-only project mount.
- Restricted filesystem access.

**Note:** Docker restrictions reduce execution risks but do not guarantee complete isolation or security. Additional security hardening and testing are necessary before production deployment.

---

## Current Limitations

- Currently supports Python projects.
- Test execution requires Docker.
- Repair suggestions depend on the implemented diagnosis and repair logic.
- Suggested changes require developer review and approval.
- Complex bugs may require manual debugging.
- The project is currently an MVP and has not been validated against every possible project structure.

---

## Future Enhancements

- AI-assisted code diagnosis and repair.
- Support for additional programming languages.
- Advanced code quality analysis.
- Automated regression testing.
- Improved patch validation and rollback.
- Detailed downloadable analysis and testing reports.
- GitHub repository and pull request integration.

---

## Author

**Baljot Kaur**

B.Tech Computer Science and Engineering

GitHub: [@baljotkaur07](https://github.com/baljotkaur07)

---

**FixLoop AI — Analyse. Test. Diagnose. Repair.**