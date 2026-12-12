import pytest
import os
import gc
import tempfile
from app import create_app
from app.extensions import get_db, close_db
from app.models.schema import init_db
from app.models.user import UserModel

@pytest.fixture
def app():
    db_fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(db_fd)

    test_app = create_app("development", config_overrides={
        "TESTING": True,
        "DB_PATH": db_path,
        "AI_CACHE_ENABLED": True,
        "SECRET_KEY": "test_secret_key"
    })

    with test_app.app_context():
        init_db(db_path)
        # Create a test user
        UserModel.create("Test User", "test@example.com", "Password@123")
        # Create a legacy plaintext user to test transparent migration
        db = get_db()
        db.execute(
            "INSERT INTO user (name, email, password) VALUES (?, ?, ?)",
            ("Legacy User", "legacy@example.com", "plainsecret123")
        )
        db.commit()

    yield test_app

    # Teardown safely on Windows
    gc.collect()
    try:
        if os.path.exists(db_path):
            os.remove(db_path)
    except Exception:
        pass

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def auth_client(app, client):
    with app.app_context():
        user = UserModel.get_by_email("test@example.com")
        user_id = user["id"]
        user_name = user["name"]
        user_email = user["email"]

    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["user_name"] = user_name
        sess["user_email"] = user_email

    return client
