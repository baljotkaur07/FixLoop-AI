
from pathlib import Path


ERROR_EXPLANATIONS = {
    "F401": {
        "title": "Unused Import",
        "explanation": (
            "A module has been imported but is not used "
            "anywhere in the file."
        ),
        "suggestion": (
            "Remove the unused import if it is not required."
        )
    },

    "F821": {
        "title": "Undefined Variable",
        "explanation": (
            "A variable or name is being used without "
            "being defined in the current scope."
        ),
        "suggestion": (
            "Check the variable name and define it before use."
        )
    },

    "I001": {
        "title": "Import Formatting Issue",
        "explanation": (
            "The import statements are not properly "
            "organised or formatted."
        ),
        "suggestion": (
            "Organise imports into the correct order "
            "and remove unnecessary imports."
        )
    }
}


def diagnose_issues(code_issues):

    diagnoses = []

    for issue in code_issues:

        rule_code = issue.get("code", "UNKNOWN")

        explanation = ERROR_EXPLANATIONS.get(
            rule_code,
            {
                "title": "Code Quality Issue",
                "explanation": (
                    issue.get("message", "Unknown issue.")
                ),
                "suggestion": (
                    "Review the reported issue and inspect "
                    "the affected code."
                )
            }
        )

        diagnosis = {
            "rule": rule_code,
            "title": explanation["title"],
            "file": issue.get("filename", "Unknown file"),
            "line": issue.get("location", {}).get("row"),
            "column": issue.get("location", {}).get("column"),
            "severity": issue.get("severity", "unknown"),
            "message": issue.get("message", ""),
            "explanation": explanation["explanation"],
            "suggestion": explanation["suggestion"]
        }

        diagnoses.append(diagnosis)

    return {
        "total_issues": len(diagnoses),
        "diagnoses": diagnoses
    }
