
import ast
import shutil
import subprocess
from pathlib import Path


IGNORED_DIRS = {
    "__pycache__",
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "site-packages",
    ".pytest_cache"
}


def discover_tests(project_path):

    project_path = Path(project_path).resolve()

    if not project_path.exists() or not project_path.is_dir():
        return {
            "success": False,
            "error": "Project directory does not exist.",
            "test_files": [],
            "total_test_files": 0
        }

    test_files = []

    for file_path in project_path.rglob("*.py"):

        if any(part in IGNORED_DIRS for part in file_path.parts):
            continue

        if (
            file_path.name.startswith("test_")
            or file_path.name.endswith("_test.py")
        ):
            test_files.append(
                str(file_path.relative_to(project_path))
            )

    return {
        "success": True,
        "project_path": str(project_path),
        "total_test_files": len(test_files),
        "test_files": test_files,
        "status": (
            "Test files found"
            if test_files
            else "No pytest test files found"
        )
    }


def inspect_test_functions(project_path, test_files):

    project_path = Path(project_path).resolve()
    results = []

    for relative_path in test_files:

        file_path = project_path / relative_path

        try:
            source = file_path.read_text(encoding="utf-8-sig")
            tree = ast.parse(source)

            functions = []

            for node in ast.walk(tree):

                if (
                    isinstance(
                        node,
                        (ast.FunctionDef, ast.AsyncFunctionDef)
                    )
                    and node.name.startswith("test_")
                ):
                    functions.append({
                        "name": node.name,
                        "line": node.lineno
                    })

            results.append({
                "file": relative_path,
                "test_functions": functions,
                "total_tests": len(functions),
                "status": "inspected"
            })

        except (OSError, UnicodeDecodeError, SyntaxError) as error:

            results.append({
                "file": relative_path,
                "test_functions": [],
                "total_tests": 0,
                "status": "inspection_failed",
                "error": str(error)
            })

    return results


def run_tests_in_docker(project_path, timeout=60):

    project_path = Path(project_path).resolve()

    if not project_path.exists() or not project_path.is_dir():
        return {
            "success": False,
            "status": "error",
            "message": "Project directory does not exist."
        }

    # Find Docker using system PATH
    docker_exe = shutil.which("docker")

    if not docker_exe:
        return {
            "success": False,
            "status": "error",
            "message": (
                "Docker executable was not found in system PATH. "
                "Restart VS Code after starting Docker Desktop."
            )
        }

    try:

        # Verify Docker connection
        docker_check = subprocess.run(
            [docker_exe, "info"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False
        )

        if docker_check.returncode != 0:
            return {
                "success": False,
                "status": "docker_unavailable",
                "message": "Docker Engine is not accessible.",
                "stderr": docker_check.stderr
            }

        # Verify test runner image
        image_check = subprocess.run(
            [
                docker_exe,
                "image",
                "inspect",
                "fixloop-test-runner:latest"
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False
        )

        if image_check.returncode != 0:
            return {
                "success": False,
                "status": "image_missing",
                "message": (
                    "Test runner image not found. "
                    "Build fixloop-test-runner:latest first."
                ),
                "stderr": image_check.stderr
            }

        # Docker test execution
        command = [
            docker_exe,
            "run",
            "--rm",

            "--network", "none",

            "--memory", "256m",
            "--cpus", "1",
            "--pids-limit", "64",

            "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges",
            "--read-only",

            "--tmpfs", "/tmp:rw,noexec,nosuid,size=64m",

            "--mount",
            f"type=bind,source={project_path},target=/workspace,readonly",

            "--workdir", "/workspace",

            "--env", "PYTHONDONTWRITEBYTECODE=1",
            "--env", "TMPDIR=/tmp",

            "fixloop-test-runner:latest",

            "python",
            "-m",
            "pytest",
            "-q",
            "-p", "no:cacheprovider",
            "/workspace"
        ]

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False
        )

        if result.returncode == 0:
            status = "passed"
            success = True

        elif result.returncode == 1:
            status = "failed"
            success = True

        elif result.returncode == 5:
            status = "no_tests_found"
            success = True

        else:
            status = "execution_error"
            success = False

        return {
            "success": success,
            "status": status,
            "return_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr
        }

    except subprocess.TimeoutExpired as error:

        return {
            "success": False,
            "status": "timeout",
            "message": "Test execution exceeded the time limit.",
            "stdout": (
                error.stdout.decode(errors="replace")
                if isinstance(error.stdout, bytes)
                else error.stdout
            ),
            "stderr": (
                error.stderr.decode(errors="replace")
                if isinstance(error.stderr, bytes)
                else error.stderr
            )
        }

    except OSError as error:

        return {
            "success": False,
            "status": "error",
            "message": str(error)
        }
