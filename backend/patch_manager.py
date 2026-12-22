
from pathlib import Path
import ast
import os
import tempfile


def apply_patch(fix, approved=False):

    # 1. Approval check
    if not approved:
        return {
            "success": False,
            "status": "rejected",
            "message": "Patch was not approved."
        }

    if fix.get("status") != "pending":
        return {
            "success": False,
            "status": "invalid",
            "message": "Patch is not pending approval."
        }

    # 2. Read patch information
    file_path = fix.get("file")
    original_code = fix.get("original_code")
    replacement = fix.get("replacement")

    if not file_path or original_code is None or replacement is None:
        return {
            "success": False,
            "status": "invalid",
            "message": "Patch information is incomplete."
        }

    if not original_code.strip():
        return {
            "success": False,
            "status": "invalid",
            "message": "Original code cannot be empty."
        }

    path = Path(file_path).resolve()

    # 3. Validate target file
    if not path.exists() or not path.is_file():
        return {
            "success": False,
            "status": "error",
            "message": f"Source file does not exist: {path}"
        }

    if path.suffix.lower() != ".py":
        return {
            "success": False,
            "status": "error",
            "message": "Only Python files can be modified."
        }

    try:
        # 4. Read original file
        raw_content = path.read_bytes()

        has_bom = raw_content.startswith(b"\xef\xbb\xbf")

        source_code = raw_content.decode("utf-8-sig")

        # Normalize Windows/Linux line endings
        source_normalized = source_code.replace("\r\n", "\n").replace("\r", "\n")

        original_normalized = (
            original_code
            .replace("\r\n", "\n")
            .replace("\r", "\n")
            .strip("\n")
        )

        replacement_normalized = (
            replacement
            .replace("\r\n", "\n")
            .replace("\r", "\n")
        )

        # 5. Check original code
        occurrences = source_normalized.count(original_normalized)

        if occurrences == 0:
            return {
                "success": False,
                "status": "conflict",
                "message": (
                    "Original code was not found in the target file. "
                    "Copy the exact existing code from the file and try again."
                )
            }

        if occurrences > 1:
            return {
                "success": False,
                "status": "conflict",
                "message": (
                    "Original code appears multiple times. "
                    "Provide a larger, unique code section."
                )
            }

        # 6. Generate updated source
        updated_code = source_normalized.replace(
            original_normalized,
            replacement_normalized,
            1
        )

        # Restore original line-ending format
        if "\r\n" in source_code:
            updated_code = updated_code.replace("\n", "\r\n")

        # 7. Validate Python syntax before modifying file
        try:
            ast.parse(updated_code, filename=str(path))

        except SyntaxError as error:
            return {
                "success": False,
                "status": "invalid_syntax",
                "message": (
                    f"Replacement contains invalid Python syntax: "
                    f"{error.msg} at line {error.lineno}."
                )
            }

        # 8. Prepare updated bytes
        encoding = "utf-8-sig" if has_bom else "utf-8"
        updated_bytes = updated_code.encode(encoding)

        # 9. Create unique backup
        backup_path = path.with_name(path.name + ".bak")
        counter = 1

        while backup_path.exists():
            backup_path = path.with_name(
                f"{path.name}.{counter}.bak"
            )
            counter += 1

        backup_path.write_bytes(raw_content)

        # 10. Write through a temporary file
        temp_path = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=path.parent,
                prefix=f".{path.name}.",
                suffix=".tmp",
                delete=False
            ) as temp_file:

                temp_file.write(updated_bytes)
                temp_path = Path(temp_file.name)

            # Apply changes atomically
            os.replace(temp_path, path)

        except Exception:
            if temp_path and temp_path.exists():
                temp_path.unlink()

            raise

        return {
            "success": True,
            "status": "applied",
            "message": "Approved patch applied successfully.",
            "file": str(path),
            "backup": str(backup_path)
        }

    except (OSError, UnicodeDecodeError) as error:
        return {
            "success": False,
            "status": "error",
            "message": f"Patch application failed: {str(error)}"
        }
