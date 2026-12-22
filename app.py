
import os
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
    inspect_test_functions,
    run_tests_in_docker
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
    """
    Convert repair engine output into a consistent list.
    """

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

    project_path = (
        UPLOAD_FOLDER / upload_id
    ).resolve()

    if not project_path.is_relative_to(
        UPLOAD_FOLDER.resolve()
    ):
        return None

    if not project_path.exists() or not project_path.is_dir():
        return None

    return project_path


# =========================================
# FRONTEND
# =========================================

@app.route("/")
def home():
    return send_from_directory(FRONTEND_FOLDER, "index.html")


@app.route("/frontend/<path:filename>")
def frontend_files(filename):
    return send_from_directory(FRONTEND_FOLDER, filename)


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

        UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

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
# TEST EXECUTION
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

        # ---------------------------------
        # STEP 1: DISCOVER TEST FILES
        # ---------------------------------

        test_discovery = discover_tests(project_path)

        if isinstance(test_discovery, dict):

            test_files = test_discovery.get(
                "test_files", []
            )

        elif isinstance(test_discovery, list):

            test_files = test_discovery

        else:

            test_files = []

        # ---------------------------------
        # NO TEST FILES FOUND
        # ---------------------------------

        if not test_files:

            return jsonify({
                "success": True,
                "upload_id": upload_id,
                "status": "no_tests_found",
                "message": (
                    "No Python pytest test files were found "
                    "in the uploaded project."
                ),
                "total_test_files": 0,
                "test_files": [],
                "test_inspection": [],
                "test_execution": {
                    "success": True,
                    "status": "no_tests_found",
                    "message": "No test files available for execution.",
                    "stdout": "",
                    "stderr": ""
                },
                "failure_analysis": None,
                "root_cause_analysis": None,
                "repair_suggestions": []
            })

        # ---------------------------------
        # STEP 2: INSPECT TEST FUNCTIONS
        # ---------------------------------

        test_inspection = inspect_test_functions(
            project_path,
            test_files
        )

        # ---------------------------------
        # STEP 3: EXECUTE TESTS
        # ---------------------------------

        test_result = run_tests_in_docker(
            project_path
        )

        execution_status = test_result.get(
            "status", "unknown"
        )

        # ---------------------------------
        # STEP 4: INITIALISE DIAGNOSIS
        # ---------------------------------

        failure_analysis = None
        root_cause_analysis = None
        repair_suggestions = []

        # ---------------------------------
        # STEP 5: ANALYSE ACTUAL FAILURES
        # ---------------------------------

        if execution_status == "failed":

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

            except Exception as diagnosis_error:

                app.logger.exception(
                    "Failure diagnosis or repair generation failed"
                )

                failure_analysis = {
                    "success": False,
                    "message": str(diagnosis_error)
                }

        # ---------------------------------
        # STEP 6: RESPONSE MESSAGE
        # ---------------------------------

        if execution_status == "passed":

            message = "All discovered tests passed."

        elif execution_status == "failed":

            message = "Test failures detected. Review the diagnosis and repair suggestions."

        elif execution_status == "no_tests_found":

            message = "No pytest tests were collected."

        elif execution_status == "docker_unavailable":

            message = (
                "Test files were discovered, but Docker Engine "
                "is unavailable on this deployment."
            )

        elif execution_status == "image_missing":

            message = (
                "The Docker test runner image is not available "
                "on this deployment."
            )

        elif execution_status == "timeout":

            message = "Test execution exceeded the time limit."

        else:

            message = test_result.get(
                "message",
                "Test execution could not be completed."
            )

        # ---------------------------------
        # STEP 7: FINAL RESPONSE
        # ---------------------------------

        return jsonify({

            "success": True,

            "upload_id": upload_id,

            "status": execution_status,

            "message": message,

            "total_test_files": len(test_files),

            "test_files": test_files,

            "test_inspection": test_inspection,

            "test_execution": test_result,

            "failure_analysis": failure_analysis,

            "root_cause_analysis": root_cause_analysis,

            "repair_suggestions": repair_suggestions

        }), 200

    except Exception as error:

        app.logger.exception("Test execution failed")

        return jsonify({
            "success": False,
            "message": str(error)
        }), 500


# =========================================
# APPLY APPROVED FIX
# =========================================

@app.route("/apply-fix/<upload_id>", methods=["POST"])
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
        "message": "File is too large. Maximum upload size is 20 MB."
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
