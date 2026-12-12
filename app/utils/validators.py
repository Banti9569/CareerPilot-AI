import re
import os
import uuid
from urllib.parse import urlsplit
from werkzeug.utils import secure_filename

EMAIL_REGEX = re.compile(r"^[\w\.\+\-]+@[a-zA-Z0-9\-]+\.[a-zA-Z0-9\-\.]+$")


def is_valid_email(email: str) -> bool:
    if not email or len(email) > 254:
        return False
    return bool(EMAIL_REGEX.match(email.strip()))


def is_safe_redirect_url(target: str) -> bool:
    """Allow only relative internal paths (blocks external URLs and //protocol-relative redirects)."""
    if not target or not isinstance(target, str):
        return False
    cleaned = target.strip()
    if not cleaned.startswith("/") or cleaned.startswith("//") or "\\" in cleaned:
        return False
    parsed = urlsplit(cleaned)
    return not parsed.scheme and not parsed.netloc


def check_password_strength(password: str) -> dict:
    """Validate password using the single beginner-friendly rule: at least 8 characters."""
    is_valid = isinstance(password, str) and len(password) >= 8
    feedback = [] if is_valid else ["At least 8 characters"]
    return {
        "score": 4 if is_valid else 0,
        "label": "Valid" if is_valid else "Too Short",
        "feedback": feedback,
        "is_acceptable": is_valid,
    }


def validate_pdf_upload(file_storage, max_bytes: int = 2 * 1024 * 1024) -> tuple[bool, str, str]:
    """
    Validate uploaded PDF (extension, non-empty, <= 2 MB, %PDF- header).
    Returns (is_valid, error_message, safe_stored_filename).
    """
    if not file_storage or file_storage.filename == "":
        return False, "Please select a PDF resume file to upload.", ""

    original_name = file_storage.filename
    clean_name = secure_filename(original_name)

    ext = os.path.splitext(clean_name)[1].lower()
    if ext != ".pdf":
        return False, "Only PDF (.pdf) documents are accepted.", ""

    file_storage.seek(0, os.SEEK_END)
    size = file_storage.tell()
    file_storage.seek(0)

    if size <= 0:
        return False, "The uploaded file is empty.", ""

    if size > max_bytes:
        max_mb = max(1, max_bytes // (1024 * 1024))
        return False, f"File size exceeds the {max_mb} MB limit.", ""

    header = file_storage.read(5)
    file_storage.seek(0)
    if header != b"%PDF-":
        return False, "The file does not appear to be a valid PDF document.", ""

    unique_prefix = uuid.uuid4().hex[:10]
    safe_name = f"{unique_prefix}_{clean_name}"

    return True, "", safe_name
