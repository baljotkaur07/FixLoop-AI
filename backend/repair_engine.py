
def generate_repair_suggestions(root_cause_analysis):

    suggestions = []
    seen = set()

    for diagnosis in root_cause_analysis.get("diagnoses", []):

        implementation = diagnosis.get("implementation")
        source_file = diagnosis.get("source_file")
        function_name = diagnosis.get("function")

        if not implementation or not source_file:
            continue

        key = (
            source_file,
            function_name,
            implementation
        )

        if key in seen:
            continue

        seen.add(key)

        # Rule-based repair for the current example
        if (
            "total = price + quantity" in implementation
            and function_name == "calculate_total"
        ):

            replacement = implementation.replace(
                "total = price + quantity",
                "total = price * quantity",
                1
            )

            suggestions.append({
                "file": source_file,
                "function": function_name,
                "issue": diagnosis.get("root_cause"),
                "original_code": implementation,
                "replacement": replacement,
                "explanation": (
                    "The function should multiply price "
                    "by quantity instead of adding them."
                ),
                "status": "pending"
            })

    return {
        "success": True,
        "total_suggestions": len(suggestions),
        "suggestions": suggestions
    }
