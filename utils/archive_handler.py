
import zipfile
import traceback
from pathlib import Path, PurePosixPath
from io import BytesIO


MAX_FILES = 1000
MAX_EXTRACTED_SIZE = 100 * 1024 * 1024  # 100 MB


def safe_extract(zip_path, destination):
    """
    Safely extract a ZIP archive.

    Protections:
    - Blocks path traversal.
    - Blocks symbolic links.
    - Limits file count and extracted size.
    - Rejects encrypted ZIP entries.
    """

    zip_path = Path(zip_path)
    destination = Path(destination).resolve()

    try:
        if not zip_path.is_file():
            return False, "Uploaded ZIP file was not found."

        destination.mkdir(parents=True, exist_ok=True)

        # Read ZIP into a stable, seekable memory stream.
        zip_data = zip_path.read_bytes()

        with zipfile.ZipFile(BytesIO(zip_data), "r") as archive:

            members = archive.infolist()

            # Check maximum number of entries.
            if len(members) > MAX_FILES:
                return False, "ZIP contains too many files."

            # Check total extracted size.
            total_size = sum(item.file_size for item in members)

            if total_size > MAX_EXTRACTED_SIZE:
                return False, "Extracted project exceeds 100 MB."

            # Validate every entry before extracting anything.
            for item in members:

                name = item.filename

                if not name or "\\" in name or "\x00" in name:
                    return False, "Invalid file path in ZIP."

                relative_path = PurePosixPath(name)

                if (
                    relative_path.is_absolute()
                    or ".." in relative_path.parts
                    or ":" in name
                ):
                    return False, "Unsafe file path detected."

                # Reject symbolic links.
                unix_mode = item.external_attr >> 16

                if (unix_mode & 0o170000) == 0o120000:
                    return False, "Symbolic links are not allowed."

                # Reject encrypted entries.
                if item.flag_bits & 0x1:
                    return False, "Password-protected ZIP files are not supported."

                target = (
                    destination / Path(*relative_path.parts)
                ).resolve()

                if not target.is_relative_to(destination):
                    return False, "Path traversal attempt detected."

            # Extract validated entries.
            for item in members:

                relative_path = PurePosixPath(item.filename)

                target = destination / Path(*relative_path.parts)

                if item.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue

                target.parent.mkdir(parents=True, exist_ok=True)

                # Read using the stable in-memory ZIP stream.
                with archive.open(item, "r") as source:
                    with target.open("xb") as output:

                        while True:
                            chunk = source.read(64 * 1024)

                            if not chunk:
                                break

                            output.write(chunk)

        return True, "Project extracted successfully."

    except zipfile.BadZipFile:
        return False, "Invalid or corrupted ZIP archive."

    except (OSError, RuntimeError, ValueError, EOFError) as exc:

        print("\n--- FIXLOOP EXTRACTION ERROR ---")
        traceback.print_exc()

        return False, (
            f"Extraction failed: {type(exc).__name__}: {exc}"
        )
