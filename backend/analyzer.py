
import ast
import json
import subprocess
from pathlib import Path


IGNORED_DIRS = {
    "__pycache__",
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "site-packages"
}


def analyze_project(project_path):

    project_path = Path(project_path).resolve()

    if not project_path.exists():
        return {
            "success": False,
            "error": "Project directory does not exist."
        }

    if not project_path.is_dir():
        return {
            "success": False,
            "error": "Provided path is not a directory."
        }

    python_files = []
    project_files = []
    syntax_errors = []

    # Scan project files
    for file_path in project_path.rglob("*"):

        if any(part in IGNORED_DIRS for part in file_path.parts):
            continue

        if not file_path.is_file():
            continue

        relative_path = file_path.relative_to(project_path)

        project_files.append(str(relative_path))

        if file_path.suffix.lower() == ".py":
            python_files.append(file_path)

    # Check Python syntax
    for file_path in python_files:

        try:
            source_code = file_path.read_text(
                encoding="utf-8-sig"
            )

            ast.parse(
                source_code,
                filename=str(file_path)
            )

        except SyntaxError as error:

            syntax_errors.append({
                "file": str(file_path.relative_to(project_path)),
                "error": error.msg,
                "line": error.lineno,
                "column": error.offset
            })

        except UnicodeDecodeError:

            syntax_errors.append({
                "file": str(file_path.relative_to(project_path)),
                "error": "File encoding could not be decoded.",
                "line": None,
                "column": None
            })

        except OSError as error:

            syntax_errors.append({
                "file": str(file_path.relative_to(project_path)),
                "error": str(error),
                "line": None,
                "column": None
            })

    # Run Ruff code quality analysis
    code_issues = []
    ruff_status = "Not available"

    try:

        result = subprocess.run(
            [
                "ruff",
                "check",
                "--output-format",
                "json",
                str(project_path)
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False
        )

        if result.returncode in (0, 1):

            code_issues = json.loads(result.stdout or "[]")
            ruff_status = "Completed"

        else:
            ruff_status = "Failed"

    except FileNotFoundError:
        ruff_status = "Ruff not found"

    except subprocess.TimeoutExpired:
        ruff_status = "Timed out"

    except json.JSONDecodeError:
        ruff_status = "Invalid Ruff output"

    except OSError:
        ruff_status = "Execution error"

    return {
        "success": True,
        "project_path": str(project_path),
        "total_files": len(project_files),
        "python_files_count": len(python_files),
        "python_files": [
            str(file.relative_to(project_path))
            for file in python_files
        ],
        "syntax_errors_count": len(syntax_errors),
        "syntax_errors": syntax_errors,
        "ruff_status": ruff_status,
        "code_issues_count": len(code_issues),
        "code_issues": code_issues,
        "status": (
            "Syntax errors detected"
            if syntax_errors
            else "No syntax errors detected"
        )
    }
