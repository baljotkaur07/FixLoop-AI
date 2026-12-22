
import ast
import re
from pathlib import Path


def diagnose_failure(project_path, failure_analysis):

    project_path = Path(project_path).resolve()

    diagnoses = []

    for failure in failure_analysis.get("failures", []):

        error_message = failure.get("error_type", "")
        test_name = failure.get("test_name", "")
        test_file = failure.get("file", "")

        match = re.search(
            r"assert\s+(-?\d+(?:\.\d+)?)\s*==\s*(-?\d+(?:\.\d+)?)",
            error_message
        )

        if not match:
            diagnoses.append({
                "test_name": test_name,
                "root_cause": "Unable to determine the exact cause automatically.",
                "suggestion": "Review the failed assertion and related source code.",
                "status": "manual_review"
            })
            continue

        actual = float(match.group(1))
        expected = float(match.group(2))

        test_path = (project_path / test_file).resolve()

        if not test_path.is_relative_to(project_path):
            continue

        if not test_path.exists():
            continue

        try:
            source = test_path.read_text(encoding="utf-8-sig")
            tree = ast.parse(source)

        except (OSError, UnicodeDecodeError, SyntaxError):
            continue

        function_name = None

        for node in ast.walk(tree):

            if not isinstance(node, ast.Call):
                continue

            if isinstance(node.func, ast.Name):
                function_name = node.func.id
                break

        diagnosis = {
            "test_name": test_name,
            "actual_value": actual,
            "expected_value": expected,
            "function": function_name,
            "root_cause": (
                f"The function returned {actual}, "
                f"but the test expected {expected}."
            ),
            "suggestion": (
                f"Inspect the implementation of {function_name} "
                "and verify its calculation logic."
                if function_name
                else "Inspect the implementation related to this assertion."
            ),
            "status": "suggestion_generated"
        }

        # Inspect Python source for the called function.
        if function_name:

            for source_file in project_path.rglob("*.py"):

                if any(
                    part in {
                        "__pycache__", ".git",
                        ".venv", "venv", "site-packages"
                    }
                    for part in source_file.parts
                ):
                    continue

                try:
                    source_code = source_file.read_text(
                        encoding="utf-8-sig"
                    )
                    source_tree = ast.parse(source_code)

                except (OSError, UnicodeDecodeError, SyntaxError):
                    continue

                for node in ast.walk(source_tree):

                    if (
                        isinstance(node, ast.FunctionDef)
                        and node.name == function_name
                    ):

                        diagnosis["source_file"] = str(
                            source_file.relative_to(project_path)
                        )

                        diagnosis["source_line"] = node.lineno

                        diagnosis["implementation"] = ast.get_source_segment(
                            source_code,
                            node
                        )

                        break

                if diagnosis.get("implementation"):
                    break

        diagnoses.append(diagnosis)

    return {
        "success": True,
        "total_diagnoses": len(diagnoses),
        "diagnoses": diagnoses
    }
