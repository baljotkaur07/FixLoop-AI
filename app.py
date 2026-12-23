
import os
import json
import hmac
import urllib.request
import urllib.error

from pathlib import Path
from uuid import uuid4

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from config import (
    APP_NAME,
    UPLOAD_FOLDER,
    REPORT_FOLDER,
    MAX_CONTENT_LENGTH
)

from backend.upload import validate_zip_file
from backend.analyzer import analyze_project
from backend.diagnosis import diagnose_issues

from backend.test_runner import (
    discover_tests,
    inspect_test_functions
)

from backend.failure_analyzer import analyze_test_failure
from backend.failure_diagnosis import diagnose_failure
from backend.repair_engine import generate_repair_suggestions
from backend.patch_manager import apply_patch

from utils.archive_handler import safe_extract


# =========================================
# PATH CONFIGURATION
# =========================================

BASE_DIR = Path(UPLOAD_FOLDER).parent.resolve()
FRONTEND_FOLDER = BASE_DIR / "frontend"

UPLOAD_FOLDER = Path(UPLOAD_FOLDER).resolve()
REPORT_FOLDER = Path(REPORT_FOLDER).resolve()

UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)
REPORT_FOLDER.mkdir(parents=True, exist_ok=True)


# =========================================
# FLASK CONFIGURATION
# =========================================

app = Flask(__name__)

app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

CORS(app)


# =========================================
# HELPER FUNCTIONS
# =========================================

def normalize_suggestions(result):

    if isinstance(result, list):
        return result

    if isinstance(result, dict):

        suggestions = result.get("suggestions")

        if isinstance(suggestions, list):
            return suggestions

        if result.get("file") or result.get("filename"):
            return [result]

    return []


def get_project_directory(upload_id):

    if not upload_id or not isinstance(upload_id, str):
        return None

    project_path = (UPLOAD_FOLDER / upload_id).resolve()

    if not project_path.is_relative_to(UPLOAD_FOLDER):
        return None

    if not project_path.exists() or not project_path.is_dir():
        return None

    return project_path


def get_runner_result_file(upload_id):

    project_path = get_project_directory(upload_id)

    if project_path is None:
        return None

    return project_path / ".remote_runner_state.json"


def save_runner_state(upload_id, state):

    result_file = get_runner_result_file(upload_id)

    if result_file is None:
        return False

    temporary_file = result_file.with_suffix(".tmp")

    temporary_file.write_text(
        json.dumps(state),
        encoding="utf-8"
    )

    temporary_file.replace(result_file)

    return True


def read_runner_state(upload_id):

    result_file = get_runner_result_file(upload_id)

    if result_file is None or not result_file.exists():
        return None

    try:
        return json.loads(
            result_file.read_text(encoding="utf-8")
        )

    except (OSError, json.JSONDecodeError):
        return None


def verify_runner_token():

    expected_token = os.environ.get(
        "RUNNER_SHARED_TOKEN", ""
    )

    received_token = request.headers.get(
        "Authorization", ""
    )

    if not expected_token:
        return False

    expected_header = f"Bearer {expected_token}"

    return hmac.compare_digest(
        received_token,
        expected_header
    )


# =========================================
# GITHUB ACTIONS DISPATCH
# =========================================

def dispatch_remote_test(upload_id):

    github_token = os.environ.get(
        "GITHUB_ACTIONS_TOKEN", ""
    )

    if not github_token:
        app.logger.error(
            "GITHUB_ACTIONS_TOKEN is not configured."
        )
        return False, "GitHub Actions token is not configured."

    url = (
        "https://api.github.com/repos/"
        "baljotkaur07/FixLoop-Runner/"
        "actions/workflows/runner.yml/dispatches"
    )

    payload = {
        "ref": "main",
        "inputs": {
            "upload_id": upload_id
        }
    }

    data = json.dumps(payload).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Authorization": f"Bearer {github_token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:

        with urllib.request.urlopen(req, timeout=20) as response:

            if response.status == 204:

                app.logger.info(
                    "GitHub Actions workflow dispatched for upload %s",
                    upload_id
                )

                return True, "Remote test execution started."

            return False, (
                f"Unexpected GitHub response: {response.status}"
            )

    except urllib.error.HTTPError as error:

        error_body = error.read().decode(
            "utf-8",
            errors="replace"
        )

        app.logger.error(
            "GitHub workflow dispatch failed: HTTP %s | %s",
            error.code,
            error_body[:1000]
        )

        return False, (
            f"GitHub dispatch failed: HTTP {error.code}"
        )

    except Exception:

        app.logger.exception(
            "GitHub workflow dispatch error"
        )

        return False, "Unable to start GitHub Actions workflow."


# =========================================
# FAILURE ANALYSIS
# =========================================

def generate_failure_details(project_path, test_result):

    failure_analysis = None
    root_cause_analysis = None
    repair_suggestions = []

    if test_result.get("status") != "failed":

        return (
            failure_analysis,
            root_cause_analysis,
            repair_suggestions
        )

    try:

        failure_analysis = analyze_test_failure(
            project_path,
            test_result
        )

        root_cause_analysis = diagnose_failure(
            project_path,
            failure_analysis
        )

        suggestions_result = generate_repair_suggestions(
            root_cause_analysis
        )

        repair_suggestions = normalize_suggestions(
            suggestions_result
        )

    except Exception as error:

        app.logger.exception(
            "Failure diagnosis or repair generation failed"
        )

        failure_analysis = {
            "success": False,
            "message": str(error)
        }

    return (
        failure_analysis,
        root_cause_analysis,
        repair_suggestions
    )


# =========================================
# FRONTEND
# =========================================

@app.route("/")
def home():

    return send_from_directory(
        FRONTEND_FOLDER,
        "index.html"
    )


@app.route("/frontend/<path:filename>")
def frontend_files(filename):

    return send_from_directory(
        FRONTEND_FOLDER,
        filename
    )


# =========================================
# HEALTH CHECK
# =========================================

@app.route("/health")
def health():

    return jsonify({
        "success": True,
        "status": "healthy",
        "application": APP_NAME
    })


# =========================================
# UPLOAD PROJECT
# =========================================

@app.route("/upload", methods=["POST"])
def upload_project():

    if "file" not in request.files:

        return jsonify({
            "success": False,
            "message": "No file uploaded."
        }), 400

    uploaded_file = request.files["file"]

    if not uploaded_file.filename:

        return jsonify({
            "success": False,
            "message": "No file selected."
        }), 400

    is_valid, result = validate_zip_file(uploaded_file)

    if not is_valid:

        return jsonify({
            "success": False,
            "message": result
        }), 400

    upload_id = uuid4().hex

    zip_path = UPLOAD_FOLDER / f"{upload_id}.zip"
    project_path = UPLOAD_FOLDER / upload_id

    try:

        uploaded_file.save(zip_path)

        success, extract_message = safe_extract(
            zip_path,
            project_path
        )

        if not success:

            if zip_path.exists():
                zip_path.unlink()

            return jsonify({
                "success": False,
                "message": extract_message
            }), 400

        return jsonify({
            "success": True,
            "upload_id": upload_id,
            "filename": result,
            "message": "Project uploaded and extracted successfully."
        }), 200

    except Exception as error:

        app.logger.exception("Project upload failed")

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


# =========================================
# PROJECT ANALYSIS
# =========================================

@app.route("/analyze/<upload_id>", methods=["GET"])
def analyze_uploaded_project(upload_id):

    project_path = get_project_directory(upload_id)

    if project_path is None:

        return jsonify({
            "success": False,
            "message": "Project not found."
        }), 404

    try:

        result = analyze_project(project_path)

        if not result.get("success", False):

            return jsonify({
                "success": False,
                "message": result.get(
                    "error",
                    "Project analysis failed."
                )
            }), 500

        return jsonify({
            "success": True,
            "upload_id": upload_id,
            "analysis": result
        })

    except Exception as error:

        app.logger.exception("Analysis failed")

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


# =========================================
# PROJECT DIAGNOSIS
# =========================================

@app.route("/diagnose/<upload_id>", methods=["GET"])
def diagnose_uploaded_project(upload_id):

    project_path = get_project_directory(upload_id)

    if project_path is None:

        return jsonify({
            "success": False,
            "message": "Project not found."
        }), 404

    try:

        analysis_result = analyze_project(project_path)

        if not analysis_result.get("success", False):

            return jsonify({
                "success": False,
                "message": analysis_result.get(
                    "error",
                    "Unable to analyse project."
                )
            }), 500

        diagnosis_result = diagnose_issues(
            analysis_result.get("code_issues", [])
        )

        return jsonify({
            "success": True,
            "upload_id": upload_id,
            "diagnosis": diagnosis_result
        })

    except Exception as error:

        app.logger.exception("Diagnosis failed")

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


# =========================================
# REMOTE TEST EXECUTION
# =========================================

@app.route("/test/<upload_id>", methods=["GET"])
def test_uploaded_project(upload_id):

    project_path = get_project_directory(upload_id)

    if project_path is None:

        return jsonify({
            "success": False,
            "message": "Project not found."
        }), 404

    try:

        existing_state = read_runner_state(upload_id)

        # Do not dispatch the same upload repeatedly.
        if existing_state:

            return jsonify({
                "success": True,
                "upload_id": upload_id,
                "status": existing_state.get("status", "running"),
                "message": existing_state.get(
                    "message",
                    "Remote test execution is already in progress."
                )
            }), 200

        # Discover test files.

        test_discovery = discover_tests(project_path)

        if isinstance(test_discovery, dict):

            test_files = test_discovery.get(
                "test_files", []
            )

        elif isinstance(test_discovery, list):

            test_files = test_discovery

        else:

            test_files = []

        # No tests found.

        if not test_files:

            return jsonify({
                "success": True,
                "upload_id": upload_id,
                "status": "no_tests_found",
                "message": "No Python pytest test files were found.",
                "total_test_files": 0,
                "test_files": [],
                "test_inspection": [],
                "test_execution": {
                    "success": True,
                    "status": "no_tests_found",
                    "stdout": "",
                    "stderr": ""
                },
                "failure_analysis": None,
                "root_cause_analysis": None,
                "repair_suggestions": []
            }), 200

        # Inspect discovered test files.

        test_inspection = inspect_test_functions(
            project_path,
            test_files
        )

        # Save initial state before dispatch.

        initial_state = {
            "status": "running",
            "message": "Waiting for GitHub Actions remote test runner.",
            "total_test_files": len(test_files),
            "test_files": test_files,
            "test_inspection": test_inspection
        }

        save_runner_state(
            upload_id,
            initial_state
        )

        # Start GitHub Actions workflow.

        dispatched, dispatch_message = dispatch_remote_test(
            upload_id
        )

        if not dispatched:

            error_state = {
                **initial_state,
                "status": "execution_error",
                "message": dispatch_message,
                "test_execution": {
                    "success": False,
                    "status": "execution_error",
                    "message": dispatch_message,
                    "stdout": "",
                    "stderr": ""
                },
                "failure_analysis": None,
                "root_cause_analysis": None,
                "repair_suggestions": []
            }

            save_runner_state(upload_id, error_state)

            return jsonify({
                "success": False,
                "upload_id": upload_id,
                **error_state
            }), 502

        return jsonify({
            "success": True,
            "upload_id": upload_id,
            "status": "running",
            "message": "Remote test execution started on GitHub Actions.",
            "total_test_files": len(test_files),
            "test_files": test_files,
            "test_inspection": test_inspection
        }), 200

    except Exception as error:

        app.logger.exception("Remote test dispatch failed")

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


# =========================================
# REMOTE TEST STATUS
# =========================================

@app.route("/test-status/<upload_id>", methods=["GET"])
def remote_test_status(upload_id):

    project_path = get_project_directory(upload_id)

    if project_path is None:

        return jsonify({
            "success": False,
            "message": "Project not found."
        }), 404

    state = read_runner_state(upload_id)

    if state is None:

        return jsonify({
            "success": False,
            "message": "Test execution has not been started."
        }), 404

    return jsonify({
        "success": True,
        "upload_id": upload_id,
        **state
    }), 200


# =========================================
# RUNNER AUTHENTICATION
# =========================================

@app.route(
    "/internal/runner/project/<upload_id>",
    methods=["GET"]
)
def remote_runner_download(upload_id):

    if not verify_runner_token():

        return jsonify({
            "success": False,
            "message": "Unauthorized."
        }), 401

    project_path = get_project_directory(upload_id)

    if project_path is None:

        return jsonify({
            "success": False,
            "message": "Project not found."
        }), 404

    archive_path = UPLOAD_FOLDER / f"{upload_id}.zip"

    if not archive_path.is_file():

        return jsonify({
            "success": False,
            "message": "Project archive not found."
        }), 404

    return send_from_directory(
        str(UPLOAD_FOLDER),
        archive_path.name,
        as_attachment=True
    )


# =========================================
# RECEIVE REMOTE TEST RESULTS
# =========================================

@app.route(
    "/internal/runner/result/<upload_id>",
    methods=["POST"]
)
def remote_runner_receive_result(upload_id):

    if not verify_runner_token():

        return jsonify({
            "success": False,
            "message": "Unauthorized."
        }), 401

    project_path = get_project_directory(upload_id)

    if project_path is None:

        return jsonify({
            "success": False,
            "message": "Project not found."
        }), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "message": "Invalid result payload."
        }), 400

    return_code = data.get("return_code")

    if not isinstance(return_code, int):

        return jsonify({
            "success": False,
            "message": "Invalid return code."
        }), 400

    if return_code == 0:
        execution_status = "passed"

    elif return_code == 1:
        execution_status = "failed"

    elif return_code == 5:
        execution_status = "no_tests_found"

    else:
        execution_status = "execution_error"

    test_result = {
        "success": return_code in (0, 1, 5),
        "status": execution_status,
        "return_code": return_code,
        "stdout": str(data.get("stdout", ""))[:100000],
        "stderr": str(data.get("stderr", ""))[:30000]
    }

    try:

        state = read_runner_state(upload_id) or {}

        failure_analysis = None
        root_cause_analysis = None
        repair_suggestions = []

        if execution_status == "failed":

            (
                failure_analysis,
                root_cause_analysis,
                repair_suggestions
            ) = generate_failure_details(
                project_path,
                test_result
            )

        if execution_status == "passed":

            message = "All discovered tests passed."

        elif execution_status == "failed":

            message = (
                "Test failures detected. Review the diagnosis "
                "and repair suggestions."
            )

        elif execution_status == "no_tests_found":

            message = "No pytest tests were collected."

        else:

            message = "Remote test execution could not be completed."

        completed_state = {
            "status": execution_status,
            "message": message,
            "total_test_files": state.get(
                "total_test_files", 0
            ),
            "test_files": state.get(
                "test_files", []
            ),
            "test_inspection": state.get(
                "test_inspection", []
            ),
            "test_execution": test_result,
            "failure_analysis": failure_analysis,
            "root_cause_analysis": root_cause_analysis,
            "repair_suggestions": repair_suggestions
        }

        save_runner_state(
            upload_id,
            completed_state
        )

        return jsonify({
            "success": True,
            "message": "Remote test result received.",
            "status": execution_status
        }), 200

    except Exception as error:

        app.logger.exception(
            "Remote test result processing failed"
        )

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


# =========================================
# APPLY APPROVED FIX
# =========================================

@app.route(
    "/apply-fix/<upload_id>",
    methods=["POST"]
)
def apply_approved_fix(upload_id):

    project_path = get_project_directory(upload_id)

    if project_path is None:

        return jsonify({
            "success": False,
            "message": "Project not found."
        }), 404

    data = request.get_json(silent=True) or {}

    relative_file = data.get("file")
    original_code = data.get("original_code")
    replacement = data.get("replacement")
    approved = data.get("approved", False)

    if not approved:

        return jsonify({
            "success": False,
            "message": "Developer approval is required."
        }), 400

    if (
        not relative_file
        or original_code is None
        or replacement is None
    ):

        return jsonify({
            "success": False,
            "message": "Incomplete patch information."
        }), 400

    file_path = (
        project_path / relative_file
    ).resolve()

    if not file_path.is_relative_to(project_path.resolve()):

        return jsonify({
            "success": False,
            "message": "Access outside project directory is not allowed."
        }), 403

    if not file_path.exists() or not file_path.is_file():

        return jsonify({
            "success": False,
            "message": "Source file does not exist."
        }), 404

    if file_path.suffix.lower() != ".py":

        return jsonify({
            "success": False,
            "message": "Only Python files can be modified."
        }), 400

    fix = {
        "file": str(file_path),
        "original_code": original_code,
        "replacement": replacement,
        "status": "pending"
    }

    try:

        result = apply_patch(
            fix,
            approved=True
        )

        return jsonify(result), (
            200 if result.get("success") else 400
        )

    except Exception as error:

        app.logger.exception("Patch application failed")

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


# =========================================
# FILE SIZE ERROR
# =========================================

@app.errorhandler(413)
def file_too_large(error):

    return jsonify({
        "success": False,
        "message": (
            "File is too large. Maximum upload size is 20 MB."
        )
    }), 413


# =========================================
# GENERAL ERROR HANDLER
# =========================================

@app.errorhandler(500)
def internal_server_error(error):

    return jsonify({
        "success": False,
        "message": "An internal server error occurred."
    }), 500


# =========================================
# APPLICATION START
# =========================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
