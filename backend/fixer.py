
import subprocess
from pathlib import Path


def apply_ruff_fixes(project_path, approved=False):

    if not approved:
        return {
            "success": False,
            "status": "pending",
            "message": "Approval required before applying fixes."
        }

    project_path = Path(project_path).resolve()

    if not project_path.exists() or not project_path.is_dir():
        return {
            "success": False,
            "status": "error",
            "message": "Project directory not found."
        }

    try:

        result = subprocess.run(
            [
                "ruff",
                "check",
                "--fix",
                "--select",
                "F401,I001",
                str(project_path)
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False
        )

        if result.returncode not in (0, 1):
            return {
                "success": False,
                "status": "error",
                "message": result.stderr
            }

        return {
            "success": True,
            "status": "completed",
            "message": "Ruff fixes processed.",
            "output": result.stdout
        }

    except (OSError, subprocess.TimeoutExpired) as error:

        return {
            "success": False,
            "status": "error",
            "message": str(error)
        }
