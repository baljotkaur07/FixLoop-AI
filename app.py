
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from uuid import uuid4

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

BASE_DIR = UPLOAD_FOLDER.parent.resolve()
FRONTEND_FOLDER = BASE_DIR / "frontend"


# =========================================
# FLASK CONFIGURATION
# =========================================

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

CORS(app)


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
        "status": "healthy"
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
# PROJECT DIRECTORY
# =========================================

def get_project_directory(upload_id):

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

        # FIX: Pass only the code issues list.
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

        test_discovery = discover_tests(project_path)

        if isinstance(test_discovery, dict):
            test_files = test_discovery.get("test_files", [])

        elif isinstance(test_discovery, list):
            test_files = test_discovery

        else:
            test_files = []

        if not test_files:
            return jsonify({
                "success": True,
                "upload_id": upload_id,
                "status": "no_tests_found",
                "message": "No Python test files were found.",
                "total_test_files": 0,
                "test_files": [],
                "test_inspection": []
            })

        test_inspection = inspect_test_functions(
            project_path,
            test_files
        )

        test_result = run_tests_in_docker(
            project_path
        )

        failure_analysis = analyze_test_failure(
            project_path,
            test_result
        )

        root_cause_analysis = diagnose_failure(
            project_path,
            failure_analysis
        )

        repair_suggestions = generate_repair_suggestions(
            root_cause_analysis
        )

        return jsonify({
            "success": True,
            "upload_id": upload_id,
            "total_test_files": len(test_files),
            "test_files": test_files,
            "test_inspection": test_inspection,
            "test_execution": test_result,
            "failure_analysis": failure_analysis,
            "root_cause_analysis": root_cause_analysis,
            "repair_suggestions": repair_suggestions
        })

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

    result = apply_patch(
        fix,
        approved=approved
    )

    return jsonify(result), (
        200 if result.get("success") else 400
    )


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
# APPLICATION START
# =========================================

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )
