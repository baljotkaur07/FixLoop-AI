import re
from pathlib import Path


def extract_failed_tests(stdout, stderr=""):
    output = (stdout or "") + "\n" + (stderr or "")
    failures = []

    pattern = re.compile(
        r"^FAILED\s+(.+?)::(.+?)(?:\s+-\s+(.*))?$",
        re.MULTILINE
    )

    for match in pattern.finditer(output):
        failures.append({
            "file": match.group(1).strip(),
            "test_name": match.group(2).strip(),
            "error_type": (
                match.group(3).strip()
                if match.group(3)
                else "Test failed"
            ),
            "status": "failed"
        })

    return failures


def extract_error_summary(stdout, stderr=""):
    output = (stdout or "") + "\n" + (stderr or "")

    pattern = re.compile(
        r"^(.+\.py):(\d+):\s*([A-Za-z_][A-Za-z0-9_]*Error|Exception)",
        re.MULTILINE
    )

    errors = []

    for match in pattern.finditer(output):
        errors.append({
            "file": match.group(1).strip(),
            "line": int(match.group(2)),
            "error_type": match.group(3)
        })

    return errors


def get_code_context(project_path, file_name, line_number, context=3):
    project_path = Path(project_path).resolve()
    file_path = Path(file_name)

    if not file_path.is_absolute():
        file_path = project_path / file_path

    file_path = file_path.resolve()

    if not file_path.is_relative_to(project_path):
        return {
            "success": False,
            "error": "File is outside the uploaded project."
        }

    if not file_path.exists() or not file_path.is_file():
        return {
            "success": False,
            "error": "Source file not found."
        }

    if file_path.suffix.lower() != ".py":
        return {
            "success": False,
            "error": "Only Python files are supported."
        }

    try:
        lines = file_path.read_text(
            encoding="utf-8-sig"
        ).splitlines()

        start = max(0, line_number - context - 1)
        end = min(len(lines), line_number + context)

        code_lines = []

        for index in range(start, end):
            code_lines.append({
                "line": index + 1,
                "code": lines[index],
                "is_failure_line": index + 1 == line_number
            })

        return {
            "success": True,
            "file": str(file_path.relative_to(project_path)),
            "failure_line": line_number,
            "context": code_lines
        }

    except (OSError, UnicodeDecodeError) as error:
        return {
            "success": False,
            "error": str(error)
        }


def analyze_test_failure(project_path, test_result):

    if test_result.get("status") != "failed":
        return {
            "success": True,
            "status": test_result.get("status", "unknown"),
            "message": "No failed tests to analyse.",
            "failures": [],
            "errors": [],
            "code_contexts": []
        }

    stdout = test_result.get("stdout", "")
    stderr = test_result.get("stderr", "")

    failures = extract_failed_tests(stdout, stderr)
    errors = extract_error_summary(stdout, stderr)

    code_contexts = []

    for error in errors:
        context = get_code_context(
            project_path,
            error["file"],
            error["line"]
        )

        code_contexts.append(context)

    return {
        "success": True,
        "status": "analysis_completed",
        "total_failures": len(failures),
        "failures": failures,
        "errors": errors,
        "code_contexts": code_contexts
    }