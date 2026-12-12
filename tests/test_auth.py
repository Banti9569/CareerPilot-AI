from app.models.user import UserModel
from app.models.reset_token import ResetTokenModel
from app.utils.validators import check_password_strength

def test_login_success(client):
    res = client.post("/login", data={
        "email": "test@example.com",
        "password": "Password@123"
    }, follow_redirects=True)
    assert res.status_code == 200
    assert b"Dashboard" in res.data or b"Welcome back" in res.data

def test_legacy_password_auto_upgrade(client, app):
    # Before login: password is plain text
    with app.app_context():
        user = UserModel.get_by_email("legacy@example.com")
        assert user["password"] == "plainsecret123"

    # Login with legacy plaintext credentials
    res = client.post("/login", data={
        "email": "legacy@example.com",
        "password": "plainsecret123"
    }, follow_redirects=True)
    assert res.status_code == 200

    # After login: password is now securely hashed with werkzeug!
    with app.app_context():
        updated_user = UserModel.get_by_email("legacy@example.com")
        assert updated_user["password"] != "plainsecret123"
        assert updated_user["password"].startswith("scrypt:") or updated_user["password"].startswith("pbkdf2:")

def test_login_invalid_password(client):
    res = client.post("/login", data={
        "email": "test@example.com",
        "password": "WrongPassword"
    })
    assert res.status_code == 200
    assert b"Incorrect email address or password" in res.data

def test_registration_success(client, app):
    res = client.post("/register", data={
        "name": "New Student",
        "email": "student@example.com",
        "password": "SecurePass@123",
        "confirm_password": "SecurePass@123",
        "terms": "1"
    }, follow_redirects=True)
    assert res.status_code == 200
    with app.app_context():
        user = UserModel.get_by_email("student@example.com")
        assert user is not None
        assert user["name"] == "New Student"

def test_registration_duplicate_email(client):
    res = client.post("/register", data={
        "name": "Duplicate Tester",
        "email": "test@example.com",
        "password": "SecurePass@123",
        "confirm_password": "SecurePass@123",
        "terms": "1"
    })
    assert res.status_code == 200
    assert b"An account with this email address already exists" in res.data

def test_password_strength_validator():
    weak = check_password_strength("abc")
    assert not weak["is_acceptable"]

    seven = check_password_strength("Ab1@567")
    assert not seven["is_acceptable"]

    eight_simple = check_password_strength("abcdefgh")
    assert eight_simple["is_acceptable"]

    strong = check_password_strength("MyStrongP@ssw0rd")
    assert strong["is_acceptable"]

def test_password_reset_flow(client, app):
    with app.app_context():
        user = UserModel.get_by_email("test@example.com")
        token = ResetTokenModel.create_token(user["id"])
        assert token is not None

        # Validate token
        valid_user_id = ResetTokenModel.validate_token(token)
        assert valid_user_id == user["id"]

    # Test reset password page GET
    res = client.get(f"/reset-password/{token}")
    assert res.status_code == 200

    # Submit new password
    post_res = client.post(f"/reset-password/{token}", data={
        "password": "NewStrongPassword@2026",
        "confirm_password": "NewStrongPassword@2026"
    }, follow_redirects=True)
    assert post_res.status_code == 200
    assert b"Your password has been successfully reset" in post_res.data


def test_logout_clears_session(auth_client):
    res = auth_client.get("/logout", follow_redirects=False)
    assert res.status_code == 302
    assert "/login" in res.headers["Location"]

    dash = auth_client.get("/dashboard", follow_redirects=False)
    assert dash.status_code == 302
    assert "/login" in dash.headers["Location"]


def test_open_redirect_blocked_on_login(client):
    for bad_next in ["//evil.com", "https://evil.com/phish", "/\\evil.com"]:
        client.get("/logout")
        res = client.post(f"/login?next={bad_next}", data={
            "email": "test@example.com",
            "password": "Password@123"
        }, follow_redirects=False)
        assert res.status_code == 302
        assert res.headers["Location"].endswith("/dashboard")

    # Valid internal relative redirect via form hidden field (browser flow)
    client.get("/logout")
    res_ok = client.post("/login", data={
        "email": "test@example.com",
        "password": "Password@123",
        "next": "/resume"
    }, follow_redirects=False)
    assert res_ok.status_code == 302
    assert res_ok.headers["Location"].endswith("/resume")


def test_reset_link_never_exposed_in_production(app, client, capsys):
    app.config["DEBUG"] = False
    app.config["MAIL_USERNAME"] = ""
    app.config["MAIL_PASSWORD"] = ""
    res = client.post("/forgot-password", data={"email": "test@example.com"})
    assert res.status_code == 200
    assert b"/reset-password/" not in res.data
    captured = capsys.readouterr()
    assert "/reset-password/" not in captured.out


def test_csrf_enforced_when_testing_disabled(app, client):
    app.config["TESTING"] = False
    try:
        res = client.post("/login", data={
            "email": "test@example.com",
            "password": "Password@123"
        })
        assert res.status_code == 400
    finally:
        app.config["TESTING"] = True
