
import zipfile
from werkzeug.utils import secure_filename


def validate_zip_file(file):
    """Validate uploaded ZIP file and reset its stream position."""

    if not file or not file.filename:
        return False, "No file selected."

    filename = secure_filename(file.filename)

    if not filename.lower().endswith(".zip"):
        return False, "Only ZIP files are allowed."

    try:
        # Always start reading from the beginning.
        file.stream.seek(0)

        with zipfile.ZipFile(file.stream, "r") as archive:

            corrupted_file = archive.testzip()

            if corrupted_file is not None:
                return False, f"ZIP file is corrupted: {corrupted_file}"

    except zipfile.BadZipFile:
        return False, "Invalid ZIP file."

    except (OSError, ValueError) as exc:
        return False, f"Unable to read ZIP file: {exc}"

    finally:
        # IMPORTANT: Reset pointer before app.py saves the upload.
        file.stream.seek(0)

    return True, filename
