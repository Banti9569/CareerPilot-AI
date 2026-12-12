from unittest.mock import patch
import pytest
from app import create_app
from app.services.ai_service import (
    extract_json_from_text,
    _get_cache,
    _set_cache,
    generate_ai,
    clean_ai_data,
    AIServiceError,
)


def test_extract_json_markdown_blocks():
    raw_markdown = """Here is the response you asked for:
```json
{
    "ats_score": 85,
    "strengths": ["Clear formatting", "Strong Python experience"]
}
```
Hope this is helpful!"""
    data = extract_json_from_text(raw_markdown)
    assert data["ats_score"] == 85
    assert len(data["strengths"]) == 2


def test_extract_json_raw():
    raw = '{"target_career": "Backend Engineer", "skills": ["Python", "SQL"]}'
    data = extract_json_from_text(raw)
    assert data["target_career"] == "Backend Engineer"
    assert "Python" in data["skills"]


def test_extract_json_embedded():
    raw = 'Random preamble {"job_roles": ["Frontend Dev", "Full Stack"]} random suffix'
    data = extract_json_from_text(raw)
    assert len(data["job_roles"]) == 2


def test_ai_cache_read_write(app):
    db_path = app.config["DB_PATH"]
    test_key = "test_prompt_hash_12345"
    test_response = '{"cached": true, "result": "sample output"}'

    assert _get_cache(test_key, db_path) is None
    _set_cache(test_key, test_response, db_path)
    assert _get_cache(test_key, db_path) == test_response


def test_generate_ai_missing_key_raises_friendly_error(app):
    app.config["GEMINI_API_KEY"] = ""
    with app.app_context():
        with pytest.raises(AIServiceError) as exc:
            generate_ai("Unique uncached test prompt 12345")
        assert "GEMINI_API_KEY" in exc.value.message


def test_generate_ai_quota_error_handled(app):
    app.config["GEMINI_API_KEY"] = "fake_key_for_test"

    class FakeModels:
        def generate_content(self, **kwargs):
            raise Exception("429 RESOURCE_EXHAUSTED quota exceeded")

    class FakeClient:
        models = FakeModels()

    with app.app_context():
        with patch("app.services.ai_service.genai.Client", return_value=FakeClient()):
            with patch("app.services.ai_service.time.sleep"):
                with pytest.raises(AIServiceError) as exc:
                    generate_ai("Unique quota test prompt 67890")
                assert "quota" in exc.value.message.lower() or "rate limit" in exc.value.message.lower()


def test_clean_ai_data_strips_html_and_scripts():
    dirty = {
        "career_path": "Backend <script>alert(1)</script>Engineer",
        "roles": ["<b>Python</b> Developer", "API Engineer\x00"]
    }
    cleaned = clean_ai_data(dirty)
    assert "<script>" not in cleaned["career_path"]
    assert "alert(1)" not in cleaned["career_path"]
    assert cleaned["career_path"] == "Backend Engineer"
    assert cleaned["roles"] == ["Python Developer", "API Engineer"]


def test_generate_ai_fallback_from_404_503_to_backup_model(app):
    app.config["GEMINI_API_KEY"] = "fake_key_for_test"
    app.config["GEMINI_MODELS"] = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]
    called_models = []

    class FakeResp:
        text = '{"ok": true}'

    class FakeModels:
        def generate_content(self, **kwargs):
            called_models.append(kwargs["model"])
            if kwargs["model"] == "gemini-3.8-flash":
                raise Exception("503 UNAVAILABLE")
            return FakeResp()

    class FakeClient:
        models = FakeModels()

    with app.app_context():
        with patch("app.services.ai_service.genai.Client", return_value=FakeClient()):
            with patch("app.services.ai_service.time.sleep"):
                out = generate_ai("Unique fallback test prompt 24680")
                assert out == '{"ok": true}'
                assert "gemini-3.8-flash" in called_models
                assert "gemini-3.5-flash-lite" in called_models


def test_startup_logs_gemini_key_presence_without_exposing_key(capsys, tmp_path):
    import hashlib
    db_file = str(tmp_path / "startup_test.db")
    secret_sentinel = "SECRET_SENTINEL_NEVER_LOG_THIS_KEY_98765"
    expected_sha8 = hashlib.sha256(secret_sentinel.encode("utf-8")).hexdigest()[:8]

    create_app("development", {"TESTING": True, "DB_PATH": db_file, "GEMINI_API_KEY": secret_sentinel})
    out_yes = capsys.readouterr().out
    assert "GEMINI_KEY_FOUND: True" in out_yes
    assert "GEMINI_KEY_INFO:" in out_yes
    assert f"len={len(secret_sentinel)}" in out_yes
    assert "prefix=SEC" in out_yes
    assert f"sha256={expected_sha8}" in out_yes
    assert secret_sentinel not in out_yes

    create_app("development", {"TESTING": True, "DB_PATH": db_file, "GEMINI_API_KEY": ""})
    out_no = capsys.readouterr().out
    assert "GEMINI_KEY_FOUND: False" in out_no
    assert "GEMINI_KEY_INFO: len=0 prefix= sha256=none" in out_no


def test_gemini_error_prints_to_stdout_with_model_type_and_message(app, capsys):
    secret_sentinel = "AIzaTestSecretKeyShouldNeverAppear"
    app.config["GEMINI_API_KEY"] = secret_sentinel
    app.config["GEMINI_MODELS"] = ["gemini-3.8-flash"]

    class FakeModels:
        def generate_content(self, **kwargs):
            raise RuntimeError(f"simulated render timeout using {secret_sentinel}")

    class FakeClient:
        models = FakeModels()

    with app.app_context():
        with patch("app.services.ai_service.genai.Client", return_value=FakeClient()):
            with patch("app.services.ai_service.time.sleep"):
                with pytest.raises(AIServiceError):
                    generate_ai("Unique stdout log test 13579")

    stdout = capsys.readouterr().out
    assert "GEMINI_ERROR:" in stdout
    assert "gemini-3.8-flash" in stdout
    assert "RuntimeError" in stdout
    assert "simulated render timeout" in stdout
    assert secret_sentinel not in stdout
